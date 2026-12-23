#include <cstddef>
#include <functional>
#include <map>
#include <ostream>
#include <span>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "core/term.hpp"
#include "core/term_manager.hpp"
#include "smt/alethe_lemma.hpp"
#include "smtlib/term_printer.hpp"
#include "theory/equality/union_find.hpp"

namespace primo::smt {
using core::TermId;

class AletheEqualityWriter::Proof {
 public:
  Proof(std::ostream& out, AletheEqualityWriter& writer, std::string prefix)
      : writer_(writer), out_(out), terms_(writer.terms_), prefix_(std::move(prefix)) {}

  std::string term(TermId id) const {
    if (const auto it = writer_.cache_.find(id); it != writer_.cache_.end()) return it->second;
    std::ostringstream text;
    smtlib::print_ground_term(text, terms_, id, writer_.names_.empty() ? nullptr : &writer_.names_);
    auto result = std::move(text).str();
    if (writer_.cache_.size() < 65536 && result.size() <= writer_.remaining_bytes_) {
      writer_.remaining_bytes_ -= result.size();
      writer_.cache_.emplace(id, result);
    }
    return result;
  }
  void collect(TermId root) {
    std::vector<TermId> pending{root};
    while (!pending.empty()) {
      const auto id = pending.back();
      pending.pop_back();
      if (!index_.try_emplace(id, vertices_.size()).second) continue;
      vertices_.push_back(Vertex{id});
      const auto& node = terms_.get(id);
      pending.insert(pending.end(), node.children.begin(), node.children.end());
    }
  }

  void initialize() { classes_.reset(vertices_.size()); }

  void join(TermId a, TermId b, std::string reference) {
    auto i = index_.at(a), j = index_.at(b);
    if (!classes_.unite(i, j)) return;
    vertices_[i].edges.push_back(edges_.size());
    vertices_[j].edges.push_back(edges_.size());
    edges_.push_back({i, j, std::move(reference)});
  }

  bool connected(TermId a, TermId b) const { return classes_.same(index_.at(a), index_.at(b)); }

  // docs/implementation/frontend.md, "Building an equality explanation".
  // A stale key can miss a new equality but cannot justify a false one.
  bool saturate(const std::function<bool()>& cancelled) {
    std::size_t before = 0;
    do {
      before = edges_.size();
      std::map<std::vector<std::size_t>, TermId> signatures;
      for (const auto& vertex : vertices_) {
        if (cancelled && cancelled()) return false;
        const auto& node = terms_.get(vertex.id);
        if (node.kind != core::TermKind::Application || node.children.empty()) continue;
        std::vector<std::size_t> key;
        key.reserve(node.children.size() + 1);
        key.push_back(node.symbol);
        for (auto child : node.children) key.push_back(classes_.find(index_.at(child)));
        const auto [pos, inserted] = signatures.try_emplace(std::move(key), vertex.id);
        if (!inserted) join(pos->second, vertex.id, {});
      }
    } while (before != edges_.size());
    return true;
  }

  std::string explain(TermId a, TermId b) {
    root_forest();
    mark(a, b);
    // A unique path between already connected children never changes.
    // Therefore every dependency precedes the edge that needs it.
    for (auto it = edges_.rbegin(); it != edges_.rend(); ++it) {
      if (!it->needed || !it->id.empty()) continue;
      arguments(*it, [&](TermId l, TermId r) { mark(l, r); });
    }
    for (auto& edge : edges_) {
      if (!edge.needed || !edge.id.empty()) continue;
      std::vector<std::string> args;
      arguments(edge, [&](TermId l, TermId r) { args.push_back(path(l, r)); });
      edge.id = step(vertices_[edge.left].id, vertices_[edge.right].id, "cong", args);
    }
    return path(a, b);
  }

 private:
  struct Vertex {
    TermId id;
    std::vector<std::size_t> edges{};
    std::size_t depth = 0;
    std::size_t parent_edge = 0;
  };
  struct Edge {
    std::size_t left, right;
    std::string id;
    bool needed = false;
  };

  template <class F>
  void arguments(const Edge& edge, F visit) const {
    const auto& left = terms_.get(vertices_[edge.left].id).children;
    const auto& right = terms_.get(vertices_[edge.right].id).children;
    for (std::size_t i = 0; i < left.size(); ++i) visit(left[i], right[i]);
  }

  void root_forest() {
    std::vector<std::size_t> pending;
    for (std::size_t root = 0; root < vertices_.size(); ++root) {
      if (vertices_[root].depth) continue;
      vertices_[root].depth = 1;
      pending.push_back(root);
      while (!pending.empty()) {
        const auto next = pending.back();
        pending.pop_back();
        for (auto index : vertices_[next].edges) {
          const auto& edge = edges_[index];
          auto child = edge.left == next ? edge.right : edge.left;
          if (vertices_[child].depth) continue;
          vertices_[child].depth = vertices_[next].depth + 1;
          vertices_[child].parent_edge = index;
          pending.push_back(child);
        }
      }
    }
  }

  template <class F>
  void walk(TermId a, TermId b, F visit) {
    auto i = index_.at(a), j = index_.at(b);
    while (i != j) {
      bool backward = vertices_[i].depth < vertices_[j].depth;
      auto& child = backward ? j : i;
      if (vertices_[child].depth <= 1) throw std::logic_error("disconnected equality path");
      auto& edge = edges_[vertices_[child].parent_edge];
      const bool from_left = child == edge.left;
      visit(edge, backward, from_left == backward);
      child = from_left ? edge.right : edge.left;
    }
  }

  void mark(TermId a, TermId b) {
    walk(a, b, [](Edge& edge, bool, bool) { edge.needed = true; });
  }

  std::string path(TermId a, TermId b) {
    if (a == b) return step(a, b, "refl", {});
    std::vector<std::string> head, tail;
    walk(a, b, [&](const Edge& edge, bool backward, bool reverse) {
      if (edge.id.empty()) throw std::logic_error("forward congruence reference");
      (backward ? tail : head)
          .push_back(
              reverse ? step(vertices_[edge.right].id, vertices_[edge.left].id, "symm", {edge.id})
                      : edge.id);
    });
    head.insert(head.end(), tail.rbegin(), tail.rend());
    return head.size() == 1 ? head.front() : step(a, b, "trans", head);
  }
  std::string step(TermId a, TermId b, std::string_view rule,
                   const std::vector<std::string>& refs) {
    const auto id = prefix_ + "e" + std::to_string(next_++);
    out_ << "(step " << id << " (cl (= " << term(a) << ' ' << term(b) << ")) :rule " << rule;
    if (!refs.empty()) {
      out_ << " :premises (";
      for (std::size_t k = 0; k < refs.size(); ++k) out_ << (k ? " " : "") << refs[k];
      out_ << ')';
    }
    out_ << ")\n";
    return id;
  }
  AletheEqualityWriter& writer_;
  std::ostream& out_;
  const core::TermManager& terms_;
  std::string prefix_;
  theory::equality::UnionFind classes_;
  std::unordered_map<TermId, std::size_t> index_;
  std::vector<Vertex> vertices_;
  std::vector<Edge> edges_;
  std::size_t next_ = 0;
};

bool AletheEqualityWriter::write(std::ostream& out, std::size_t index,
                                 std::span<const std::pair<TermId, bool>> facts,
                                 const std::function<bool()>& cancelled) {
  const auto name = "lemma." + std::to_string(index);
  const auto prefix = name + ".";
  const auto& terms = terms_;
  Proof proof(out, *this, prefix);
  out << "(anchor :step " << prefix << "discharge)\n";
  std::vector<std::string> signed_facts, complements, ids;
  for (const auto& [atom, negative] : facts) {
    const auto& node = terms.get(atom);
    // Predicate congruence in source UF replay (docs/implementation/frontend.md).
    const bool predicate = node.kind == core::TermKind::Application &&
                           node.sort == terms.symbols().bool_sort() && !node.children.empty();
    if (predicate) {
      proof.collect(atom);
    } else {
      if (node.kind != core::TermKind::Equality || node.children.size() != 2 ||
          terms.get(node.children[0]).sort == terms.symbols().bool_sort())
        throw std::invalid_argument("expected object equality or predicate application");
      for (auto child : node.children) proof.collect(child);
    }
    const auto expression = proof.term(atom);
    signed_facts.push_back(negative ? "(not " + expression + ")" : expression);
    complements.push_back(negative ? expression : "(not " + expression + ")");
    ids.push_back(prefix + "p" + std::to_string(ids.size()));
    out << "(assume " << ids.back() << ' ' << signed_facts.back() << ")\n";
  }
  proof.initialize();
  for (std::size_t i = 0; i < facts.size(); ++i) {
    const auto [atom, negative] = facts[i];
    const auto& node = terms.get(atom);
    if (node.kind == core::TermKind::Equality && !negative)
      proof.join(node.children[0], node.children[1], ids[i]);
  }
  if (!proof.saturate(cancelled)) return false;
  for (std::size_t i = 0; i < facts.size(); ++i) {
    const auto& [atom, negative] = facts[i];
    const auto& sides = terms.get(atom).children;
    if (!negative) continue;
    if (terms.get(atom).kind == core::TermKind::Application) {
      for (std::size_t j = 0; j < facts.size(); ++j) {
        const auto [other, negated] = facts[j];
        if (negated || terms.get(other).kind != core::TermKind::Application ||
            !proof.connected(other, atom))
          continue;
        const auto path = proof.explain(other, atom);
        const auto lhs = proof.term(other);
        const auto rhs = proof.term(atom);
        out << "(step " << prefix << "forward (cl (not (= " << lhs << ' ' << rhs << ")) (not "
            << lhs << ") " << rhs << ") :rule equiv_pos2)\n"
            << "(step " << prefix << "empty (cl) :rule resolution :premises (" << prefix
            << "forward " << path << ' ' << ids[j] << ' ' << ids[i] << "))\n";
        write_alethe_discharge(out, name, ids, signed_facts, complements);
        return true;
      }
      continue;
    }
    if (!proof.connected(sides[0], sides[1])) continue;
    const auto path = proof.explain(sides[0], sides[1]);
    out << "(step " << prefix << "empty (cl) :rule resolution :premises (" << path << ' ' << ids[i]
        << "))\n";
    write_alethe_discharge(out, name, ids, signed_facts, complements);
    return true;
  }
  throw std::invalid_argument("ground equality facts have no explained contradiction");
}
}  // namespace primo::smt
