#include <algorithm>
#include <iterator>
#include <map>
#include <ostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "core/term_manager.hpp"
#include "smt/alethe_lemma.hpp"
#include "smtlib/term_printer.hpp"
#include "theory/equality/union_find.hpp"

namespace primo::smt {
namespace {
using core::TermId;

class EqualityProof {
 public:
  EqualityProof(std::ostream& out, const core::TermManager& terms, std::string prefix)
      : out_(out), terms_(terms), prefix_(std::move(prefix)), classes_(terms.size()) {}

  std::string term(TermId id) const {
    std::ostringstream text;
    smtlib::print_ground_term(text, terms_, id);
    return text.str();
  }
  void collect(TermId root) {
    std::vector<TermId> pending{root};
    while (!pending.empty()) {
      const auto id = pending.back();
      pending.pop_back();
      if (!edges_.try_emplace(id).second) continue;
      const auto& node = terms_.get(id);
      pending.insert(pending.end(), node.children.begin(), node.children.end());
    }
  }
  void join(TermId a, TermId b, const std::string& reference) {
    if (!classes_.unite(a, b)) return;
    edges_.at(a).push_back({b, reference, false});
    edges_.at(b).push_back({a, reference, true});
  }
  std::string explain(TermId a, TermId b) {
    if (a == b) return step(a, b, "refl", {});
    std::map<TermId, Edge> previous;
    std::vector<TermId> queue{a};
    previous.emplace(a, Edge{a, {}, false});
    for (std::size_t i = 0; i < queue.size() && !previous.contains(b); ++i) {
      for (const auto& edge : edges_.at(queue[i])) {
        if (previous.emplace(edge.other, Edge{queue[i], edge.id, edge.reverse}).second)
          queue.push_back(edge.other);
      }
    }
    std::vector<std::string> path;
    for (auto id = b; id != a;) {
      const auto& edge = previous.at(id);
      path.push_back(edge.reverse ? step(edge.other, id, "symm", {edge.id}) : edge.id);
      id = edge.other;
    }
    std::ranges::reverse(path);
    return path.size() == 1 ? path.front() : step(a, b, "trans", path);
  }
  bool connected(TermId a, TermId b) const { return classes_.same(a, b); }
  bool saturate(const std::function<bool()>& cancelled) {
    bool changed = true;
    while (changed) {
      changed = false;
      for (auto i = edges_.begin(); i != edges_.end(); ++i) {
        if (cancelled && cancelled()) return false;
        const auto& left = terms_.get(i->first);
        if (left.kind != core::TermKind::Application) continue;
        for (auto j = std::next(i); j != edges_.end(); ++j) {
          const auto& right = terms_.get(j->first);
          if (left.kind != right.kind || left.symbol != right.symbol ||
              connected(i->first, j->first))
            continue;
          if (!std::ranges::equal(left.children, right.children,
                                  [this](auto a, auto b) { return connected(a, b); }))
            continue;
          std::vector<std::string> args;
          for (std::size_t k = 0; k < left.children.size(); ++k)
            args.push_back(explain(left.children[k], right.children[k]));
          join(i->first, j->first, step(i->first, j->first, "cong", args));
          changed = true;
        }
      }
    }
    return true;
  }

 private:
  struct Edge {
    TermId other;
    std::string id;
    bool reverse;
  };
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
  std::ostream& out_;
  const core::TermManager& terms_;
  std::string prefix_;
  theory::equality::UnionFind classes_;
  std::map<TermId, std::vector<Edge>> edges_;
  std::size_t next_ = 0;
};
}  // namespace

bool write_alethe_equality_lemma(std::ostream& out, std::size_t index,
                                 const core::TermManager& terms,
                                 std::span<const std::pair<TermId, bool>> facts,
                                 const std::function<bool()>& cancelled) {
  const auto name = "lemma." + std::to_string(index);
  const auto prefix = name + ".";
  EqualityProof proof(out, terms, prefix);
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
    if (!predicate && !negative) proof.join(node.children[0], node.children[1], ids.back());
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
