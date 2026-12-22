#include "smt/alethe_replay.hpp"

#include <algorithm>
#include <cstdlib>
#include <iterator>
#include <map>
#include <memory>
#include <ostream>
#include <ranges>
#include <set>
#include <span>
#include <sstream>
#include <string>
#include <tuple>
#include <utility>
#include <variant>
#include <vector>

#include "core/ids.hpp"
#include "core/term.hpp"
#include "core/term_manager.hpp"
#include "sat/incremental_rup.hpp"
#include "smt/alethe_lemma.hpp"
#include "smt/alethe_lrat.hpp"
#include "smt/alethe_problem.hpp"
#include "smt/alethe_terms.hpp"
#include "smt/solver_error.hpp"
#include "smtlib/ast.hpp"
#include "theory/arithmetic/lra_atom.hpp"
#include "theory/arithmetic/lra_certificate.hpp"
#include "util/rational.hpp"

namespace primo::smt {
namespace {
using Clause = std::vector<int>;
using util::Rational;

std::string weight(const Rational& value) {
  return value.to_string() + (value.is_integer() ? ".0" : "");
}

class Replay {
 public:
  Replay(const AletheProblem& p, const core::TermManager& m, const AletheSolve& solve,
         AletheReplayCounts* counts)
      : terms(p.source), problem(p), manager(m), solve_(solve), counts_(counts) {
    for (const auto& [aux, body] : p.definitions) terms.define(aux, terms.lower(manager, body));
  }

  enum class Mode { Full, Compact, Sliced };
  std::string build(bool prepared, bool incremental, Mode mode = Mode::Full);

 private:
  void lower_assertions(const std::vector<bool>& keep = {});
  void slice_sources(std::set<core::TermId>& selected);
  bool sliced = false;
  std::string lits(const Clause& clause) const {
    std::string result;
    for (int lit : clause) result += " " + terms.literal(lit);
    return result;
  }

  std::size_t add(Clause clause, const std::string& rule, const std::string& args = {},
                  std::string label = {}, std::string proof = {}) {
    const auto id = clauses.size();
    if (label.empty()) label = terms.prefix() + "s" + std::to_string(id + 1);
    if (proof.empty() && !rule.empty())
      proof = "(step " + label + " (cl" + lits(clause) + ") :rule " + rule + args + ")\n";
    if (!rule.empty()) {
      std::vector<std::string> printed;
      for (int lit : clause) printed.push_back(terms.literal(lit));
      for (std::size_t k = 0; k < clause.size(); ++k) {
        int atom = std::abs(clause[k]);
        int depth = clause[k] < 0 ? 1 : 0;
        while (terms.node(atom).op == "not" && !terms.node(atom).children.empty()) {
          atom = terms.node(atom).children.front();
          ++depth;
        }
        while (depth >= 2) {
          depth -= 2;
          auto reduced = terms.literal(atom);
          for (int d = 0; d < depth; ++d) reduced = "(not " + reduced + ")";
          const auto tag = label + ".nn" + std::to_string(k) + "." + std::to_string(depth);
          proof +=
              "(step " + tag + " (cl (not " + printed[k] + ") " + reduced + ") :rule not_not)\n";
          printed[k] = std::move(reduced);
          proof += "(step " + tag + ".r (cl";
          for (const auto& lit : printed) proof += " " + lit;
          proof += ") :rule resolution :premises (" + label + " " + tag + "))\n";
          label = tag + ".r";
        }
      }
    }
    for (auto& lit : clause) lit = terms.variable(lit);
    clauses.push_back(std::move(clause));
    labels.push_back(std::move(label));
    lines.push_back(std::move(proof));
    return id;
  }

  Clause native_literals(std::size_t index) {
    Clause result;
    for (const auto& [atom, negative] : problem.lemmas.at(index).facts) {
      const int id = terms.lower(manager, atom);
      result.push_back(negative ? id : -id);
    }
    return result;
  }

  std::string render_native(std::size_t index, const std::string& label) {
    if (counts_) ++counts_->rendered_lemmas;
    std::vector<std::string> atoms;
    for (int lit : native_literals(index)) atoms.push_back(terms.literal(lit));
    std::ostringstream out;
    write_alethe_real_clause(out, label, atoms, problem.lemmas[index].weights);
    return out.str();
  }

  std::map<std::size_t, std::vector<std::size_t>> shared_parents;
  void derive_common_units();
  void derive_branch_implications(const std::set<int>& targets);
  std::map<std::size_t, std::size_t> bound_inputs;
  std::string render_bound(std::size_t index, const std::string& label) {
    const auto& [target, support] = problem.preprocessing.bounds().at(index);
    std::vector<theory::arithmetic::LraCertificatePremise> premises;
    std::vector<std::pair<std::size_t, int>> contributions;
    std::vector<std::string> literals;
    const auto append = [&](core::TermId term, bool positive) {
      auto atom = theory::arithmetic::normalize_atom(manager, term);
      const Rational sign(positive ? 1 : -1);
      theory::arithmetic::LraCertificatePremise row;
      row.rhs = sign * atom.rhs;
      const bool equality = atom.relation == theory::arithmetic::LraRelation::Eq;
      row.strict =
          !equality && ((atom.relation == theory::arithmetic::LraRelation::Lt) == positive);
      for (const auto& [var, c] : atom.polynomial.terms())
        row.coefficients.emplace_back(var, sign * c);
      // Reconstruction uses <= rows. In la_generic the equality multiplier
      // has the opposite sign for that orientation and the same sign for >=.
      contributions.emplace_back(literals.size(), equality ? -1 : 1);
      if (equality) {
        if (!positive) throw UnsupportedInput("disequality in interval support");
        premises.push_back(row);
        for (auto& entry : row.coefficients) entry.second = -entry.second;
        row.rhs = -row.rhs;
        contributions.emplace_back(literals.size(), 1);
      }
      premises.push_back(std::move(row));
      const int id = terms.lower(manager, term);
      literals.push_back(terms.literal(positive ? -id : id));
    };
    for (const auto& [term, positive] : support) append(term, positive);
    if (manager.get(target).kind != core::TermKind::BoolValue) append(target, false);
    const auto proof = theory::arithmetic::reconstruct_lra_certificate(premises);
    if (proof.status != theory::arithmetic::LraCertificateStatus::Verified)
      throw UnsupportedInput("unverified interval endpoint");
    std::ostringstream out;
    std::vector<Rational> weights(literals.size());
    for (std::size_t i = 0; i < contributions.size(); ++i)
      weights[contributions[i].first] += Rational(contributions[i].second) * proof.weights.at(i);
    write_alethe_real_clause(out, label, literals, weights);
    return out.str();
  }
  bool compact_replay = false;
  bool restrict_order_bridges = false;
  std::set<std::pair<int, int>> compared;
  void boolean(int id);
  void real_ite(int id, const Clause& args);
  void orders(const Clause& bindings);
  void conditionals();
  using Unit = std::pair<int, std::string>;
  Unit substitute(int atom, int variable, int replacement, const std::string& equality,
                  const std::string& tag, std::ostream& out, bool skip_ite);
  Unit derive(std::size_t id, const std::string& tag, std::ostream& out,
              std::set<std::size_t>& used);
  Unit fact_unit(std::size_t root);
  std::ostringstream fact_steps;
  std::set<std::size_t> fact_assumptions;
  std::map<std::size_t, std::size_t> fact_inputs;
  std::map<std::size_t, Unit> units;
  std::vector<std::size_t> assertion_ids;
  int branch(int atom, int conditional, int child);
  bool affine_bridge(const SourceFacts::AtomRewrite& rewrite);
  void solved_atom_bridges(const std::set<core::TermId>& selected);
  Unit substitute_many(int atom, std::map<int, Unit> replaced, const std::string& tag,
                       std::ostream& out, bool skip_ite);
  void simultaneous_rewrite(int atom, const std::vector<int>& equalities, const std::string& tag);
  int guarded_rewrite(int atom, int lhs, int rhs, const std::string& tag, bool skip_ite);
  std::string selected(const std::set<std::size_t>& input_ids);

  AletheTerms terms;
  const AletheProblem& problem;
  const core::TermManager& manager;
  const AletheSolve& solve_;
  AletheReplayCounts* counts_;
  Clause assertions;
  std::vector<Clause> clauses;
  std::vector<std::string> labels, lines;
  std::map<std::size_t, std::size_t> native;
  std::set<std::size_t> assumptions;
};

void Replay::lower_assertions(const std::vector<bool>& keep) {
  for (const auto& record : problem.source.records) {
    const auto* expr = std::get_if<smtlib::SExpr>(&record);
    if (!expr) continue;
    const bool retain = !sliced || keep.at(assertions.size());
    // Term zero is reserved. Preserve ordinals for SourceFacts::Rule::Source.
    assertions.push_back(retain ? terms.lower(*expr) : 0);
    if (sliced && counts_) {
      if (retain)
        ++counts_->sliced_source_assertions;
      else
        ++counts_->omitted_source_assertions;
    }
  }
}

// See "Selecting source assertions after the compact term limit" in
// docs/leads/alethe-certificate-coverage.md. This selects candidates only.
// TermManager creates children before their parents and is frozen here.
void Replay::slice_sources(std::set<core::TermId>& selected) {
  const auto roots = problem.preprocessing.source_roots();
  if (roots.empty()) throw AletheTermLimit();
  const auto none = roots.size(), shared = none + 1;
  std::vector<std::size_t> owner(manager.size(), none);
  const auto mark = [&](core::TermId term, std::size_t source) {
    auto& current = owner.at(term);
    if (current == none)
      current = source;
    else if (current != source)
      current = shared;
  };
  for (std::size_t i = 0; i < roots.size(); ++i) mark(roots[i], i);
  std::vector<bool> reached(manager.size());
  for (auto id : selected) reached.at(id) = true;
  for (const auto& term : manager.terms() | std::views::reverse) {
    for (auto child : term.children) {
      if (owner[term.id] != none) mark(child, owner[term.id]);
      if (reached[term.id]) reached[child] = true;
    }
  }

  std::vector<bool> keep(roots.size()), has_private(roots.size()), matches(manager.size());
  for (const auto& term : manager.terms()) {
    const auto index = owner[term.id];
    if (index == none) continue;
    if (term.kind == core::TermKind::Constant && index < roots.size()) {
      has_private[index] = true;
      if (reached[term.id]) keep[index] = true;
    }
    matches[term.id] = (reached[term.id] && term.sort == manager.symbols().bool_sort() &&
                        term.kind != core::TermKind::BoolValue) ||
                       std::ranges::any_of(term.children, [&](auto id) { return matches[id]; });
  }
  std::vector<bool> retained(manager.size());
  for (std::size_t i = 0; i < roots.size(); ++i) {
    keep[i] = keep[i] || !has_private[i] || matches[roots[i]];
    if (keep[i]) retained[roots[i]] = true;
  }
  lower_assertions(keep);
  for (const auto& term : manager.terms() | std::views::reverse) {
    if (!retained[term.id]) continue;
    selected.insert(term.id);
    for (auto child : term.children) retained[child] = true;
  }
  for (const auto& rewrite : problem.preprocessing.atom_rewrites())
    if (selected.contains(rewrite.from)) selected.insert(rewrite.to);
}

void Replay::boolean(int id) {
  // Keep an owned snapshot because equality and ITE bridges intern terms.
  const auto [op, args, real] = terms.node(id);
  if (real) {
    if (op == "ite") real_ite(id, args);
    return;
  }
  // Alethe 94/96. Keep the original term as one endpoint of a checked
  // equivalence. The growing Boolean pass also visits its binary gates.
  const bool distinct = op == "distinct";
  if (distinct || (op == "=" && args.size() > 2)) {
    const auto n = args.size();
    if (n < 2) throw UnsupportedInput("comparison needs two operands");
    int expansion = 0;
    if (distinct && n > 2 && !terms.node(args.front()).real) {
      expansion = terms.intern("false", {}, false);
    } else {
      if (distinct && n > 200000 / (n - 1)) throw AletheTermLimit();
      Clause parts;
      for (std::size_t i = 0; i + 1 < n; ++i) {
        const auto end = distinct ? n : i + 2;
        for (std::size_t j = i + 1; j < end; ++j) {
          const int pair = terms.intern(distinct ? "=" : op, {args[i], args[j]}, false);
          parts.push_back(distinct ? terms.intern("not", {pair}, false) : pair);
        }
      }
      expansion = parts.size() == 1 ? parts.front() : terms.intern("and", std::move(parts), false);
    }
    add({terms.intern("=", {id, expansion}, false)}, distinct ? "distinct_elim" : "nary_elim");
    return;
  }
  if (op == "=>" && args.size() > 2) {
    int acc = args.back();
    for (std::size_t i = args.size() - 1; i > 0; --i)
      acc = terms.intern(op, {args[i - 1], acc}, false);
    add({terms.intern("=", {id, acc}, false)}, "nary_elim");
    return;
  }
  if (op == "true" || op == "false") add({op == "true" ? id : -id}, op);
  if (op == "and" || op == "or") {
    const int sign = op == "and" ? 1 : -1;
    Clause full{sign * id};
    for (std::size_t k = 0; k < args.size(); ++k) {
      add({-sign * id, sign * args[k]}, op == "and" ? "and_pos" : "or_neg",
          " :args (" + std::to_string(k) + ")");
      full.push_back(-sign * args[k]);
    }
    add(std::move(full), op == "and" ? "and_neg" : "or_pos");
  } else if (op == "ite") {
    const int a = args.at(0), b = args.at(1), c = args.at(2);
    add({-id, a, c}, "ite_pos1");
    add({-id, -a, b}, "ite_pos2");
    add({id, a, -c}, "ite_neg1");
    add({id, -a, -b}, "ite_neg2");
  } else if (op == "=>" && args.size() == 2) {
    add({-id, -args[0], args[1]}, "implies_pos");
    add({id, args[0]}, "implies_neg1");
    add({id, -args[1]}, "implies_neg2");
  } else if ((op == "=" || op == "xor") && args.size() == 2) {
    const int a = args[0], b = args[1];
    if (op == "=" && a == b) {
      add({id}, "refl");
      return;
    }
    if (terms.node(a).real) {
      if (restrict_order_bridges && !compared.contains(std::minmax(a, b))) return;
      int lo = terms.intern("<=", {a, b}, false), hi = terms.intern("<=", {b, a}, false);
      add({-id, lo}, "la_generic", " :args ((- 1.0) 1.0)");
      add({-id, hi}, "la_generic", " :args (1.0 1.0)");
      const auto tag = terms.prefix() + "eq" + std::to_string(id);
      const Clause cl{id, -lo, -hi};
      const auto label = terms.prefix() + "s" + std::to_string(clauses.size() + 1);
      add(cl, "or", {}, label,
          "(step " + tag + " (cl (or" + lits(cl) + ")) :rule la_disequality)\n(step " + label +
              " (cl" + lits(cl) + ") :rule or :premises (" + tag + "))\n");
    } else {
      const bool equal = op == "=";
      const auto head = std::string(equal ? "equiv" : "xor");
      add({-id, a, equal ? -b : b}, head + "_pos1");
      add({-id, -a, equal ? b : -b}, head + "_pos2");
      add({id, equal ? -a : a, -b}, head + "_neg1");
      add({id, equal ? a : -a, b}, head + "_neg2");
    }
  }
}

void Replay::real_ite(int id, const Clause& args) {
  const int guard = args.at(0);
  for (int sign : {1, -1}) {
    const int arm = args.at(sign == 1 ? 1U : 2U);
    const int eq = terms.intern("=", {id, arm}, false);
    const auto tag = terms.prefix() + "ite" + std::to_string(clauses.size() + 1);
    const auto cond = terms.literal(sign * guard);
    const std::string c = sign == 1 ? "true" : "false";
    const auto equ = "(= " + terms.literal(guard) + " " + c + ")";
    const auto value =
        "(ite " + c + " " + terms.literal(args[1]) + " " + terms.literal(args[2]) + ")";
    std::ostringstream out;
    out << "(anchor :step " << tag << ")\n(assume " << tag << ".a " << cond << ")\n"
        << "(step " << tag << ".c (cl " << (sign == 1 ? "true" : "(not false)") << ") :rule " << c
        << ")\n"
        << "(step " << tag << ".g (cl " << equ << " " << terms.literal(-sign * guard) << " "
        << (sign == 1 ? "(not true)" : "false") << ") :rule "
        << (sign == 1 ? "equiv_neg1" : "equiv_neg2") << ")\n"
        << "(step " << tag << ".b (cl " << equ << ") :rule resolution :premises (" << tag << ".g "
        << tag << ".a " << tag << ".c))\n"
        << "(step " << tag << ".h (cl (= " << terms.literal(id) << " " << value
        << ")) :rule cong :premises (" << tag << ".b))\n"
        << "(step " << tag << ".v (cl (= " << value << " " << terms.literal(arm)
        << ")) :rule ite_simplify)\n"
        << "(step " << tag << ".r (cl " << terms.literal(eq) << ") :rule trans :premises (" << tag
        << ".h " << tag << ".v))\n"
        << "(step " << tag << " (cl (not " << cond << ") " << terms.literal(eq)
        << ") :rule subproof :discharge (" << tag << ".a))\n";
    const int condition = sign == 1 ? guard : terms.intern("not", {guard}, false);
    add({-condition, eq}, "subproof", {}, tag, out.str());
  }
}

void Replay::orders(const Clause& bindings) {
  using Poly = std::map<int, Rational>;
  using Row = std::tuple<Rational, bool, int, Rational>;
  std::vector<Poly> polys(static_cast<std::size_t>(terms.size()));
  std::map<Poly, std::size_t> group_index;
  std::vector<std::vector<Row>> groups;
  std::map<std::size_t, std::vector<Row>> equations;
  // Index homogeneous representatives of full affine rows, including their constant.
  // A selected comparison between two zero expressions follows from both source equations.
  std::map<Poly, std::vector<std::pair<int, Rational>>> zero_rows;
  const auto representative = [](Poly p) {
    const Rational factor = p.empty() ? Rational(1) : p.begin()->second;
    for (auto& entry : p) entry.second /= factor;
    return std::pair{std::move(p), factor};
  };
  const auto scalar = [](const Poly& p) {
    return p.empty() || (p.size() == 1 && p.begin()->first == 0);
  };
  const auto constant = [](const Poly& p) { return p.contains(0) ? p.at(0) : Rational(0); };
  for (int i = 1; i < terms.size(); ++i) {
    const auto& [op, args, real] = terms.node(i);
    auto& poly = polys.at(static_cast<std::size_t>(i));
    if (real) {
      if (args.empty()) {
        const auto value = terms.number(i);
        if (value) {
          if (!value->is_zero()) poly.emplace(0, *value);
        } else
          poly.emplace(i, 1);
        continue;
      }
      std::vector<Rational> factors(args.size());
      if (op == "+" || op == "-") {
        for (std::size_t k = 0; k < args.size(); ++k)
          factors[k] = (op == "+" || (k == 0 && args.size() > 1)) ? 1 : -1;
      } else if (op == "*" && args.size() == 2 &&
                 (scalar(polys.at(static_cast<std::size_t>(args[0]))) ||
                  scalar(polys.at(static_cast<std::size_t>(args[1]))))) {
        const std::size_t k = scalar(polys.at(static_cast<std::size_t>(args[0]))) ? 0 : 1;
        factors[1 - k] = constant(polys.at(static_cast<std::size_t>(args[k])));
      } else if (op == "/" && args.size() == 2 && !terms.quotients().contains(i) &&
                 scalar(polys.at(static_cast<std::size_t>(args[1]))) &&
                 !constant(polys.at(static_cast<std::size_t>(args[1]))).is_zero()) {
        factors[0] = Rational(1) / constant(polys.at(static_cast<std::size_t>(args[1])));
      } else {
        poly.emplace(i, 1);
        continue;
      }
      for (std::size_t k = 0; k < args.size(); ++k)
        for (const auto& [v, c] : polys.at(static_cast<std::size_t>(args[k])))
          poly[v] += factors[k] * c;
      std::erase_if(poly, [](const auto& item) { return item.second.is_zero(); });
    } else if (args.size() == 2 && (op == "<" || op == "<=" || op == ">" || op == ">=" ||
                                    (compact_replay && op == "=" && terms.node(args[0]).real))) {
      const bool greater = op == ">" || op == ">=";
      Poly normal = polys.at(static_cast<std::size_t>(args[greater ? 0 : 1]));
      for (const auto& [v, c] : polys.at(static_cast<std::size_t>(args[greater ? 1 : 0])))
        normal[v] -= c;
      if (op == "=" && compact_replay) {
        std::erase_if(normal, [](const auto& item) { return item.second.is_zero(); });
        if (!normal.empty()) {
          auto [key, factor] = representative(normal);
          zero_rows[std::move(key)].emplace_back(i, factor);
        }
      }
      const auto bound = -constant(normal);
      normal.erase(0);
      std::erase_if(normal, [](const auto& item) { return item.second.is_zero(); });
      const bool strict = op == "<" || op == ">";
      if (normal.empty()) {
        if (op == "=") continue;
        const bool holds = strict ? bound.sign() < 0 : bound.sign() <= 0;
        add({holds ? i : -i}, "la_generic", " :args (1.0)");
        continue;
      }
      auto scale = normal.begin()->second;
      if (scale.sign() < 0) scale = -scale;
      for (int sign : {1, -1}) {
        Poly coordinate;
        for (const auto& [v, c] : normal) coordinate.emplace(v, Rational(sign) * c / scale);
        auto [where, inserted] = group_index.emplace(std::move(coordinate), groups.size());
        if (inserted) groups.emplace_back();
        if (op == "=") {
          equations[where->second].emplace_back(Rational(sign) * bound / scale, false, i,
                                                Rational(-sign) / scale);
          continue;
        }
        groups[where->second].emplace_back(Rational(sign) * bound / scale,
                                           sign == 1 ? strict : !strict, sign * i,
                                           Rational(1) / scale);
      }
    }
  }
  if (compact_replay) {
    for (const int id : bindings) {
      if (id <= 0) continue;
      const auto& node = terms.node(id);
      if (node.op != "<=" && node.op != "<" && node.op != ">=" && node.op != ">") continue;
      const bool reversed = node.op == ">=" || node.op == ">";
      const bool strict = node.op == "<" || node.op == ">";
      auto [lhs, left_scale] =
          representative(polys.at(static_cast<std::size_t>(node.children.at(reversed ? 1 : 0))));
      auto [rhs, right_scale] =
          representative(polys.at(static_cast<std::size_t>(node.children.at(reversed ? 0 : 1))));
      const auto left = zero_rows.find(lhs), right = zero_rows.find(rhs);
      if (left == zero_rows.end() || right == zero_rows.end()) continue;
      for (const auto& [first, first_scale] : left->second) {
        for (const auto& [second, second_scale] : right->second) {
          if (first == second) continue;
          const Rational sign(strict ? -1 : 1);
          add({-first, -second, strict ? -id : id}, "la_generic",
              " :args (" + weight(sign * left_scale / first_scale) + " " +
                  weight(-sign * right_scale / second_scale) + " 1.0)");
        }
      }
    }
  }
  const auto imply = [&](const Row& a, const Row& b) {
    add({-std::get<2>(a), std::get<2>(b)}, "la_generic",
        " :args (" + weight(std::get<3>(a)) + " " + weight(std::get<3>(b)) + ")");
  };
  for (auto& rows : groups) {
    std::sort(rows.begin(), rows.end());
    const auto group = static_cast<std::size_t>(&rows - groups.data());
    for (const auto& equation : equations[group]) {
      const auto upper = std::ranges::upper_bound(
          rows, std::pair{std::get<0>(equation), false}, {},
          [](const Row& row) { return std::pair{std::get<0>(row), std::get<1>(row)}; });
      if (upper != rows.begin()) imply(equation, *std::prev(upper));
    }
    for (std::size_t k = 1; k < rows.size(); ++k) {
      const auto& a = rows[k];
      const auto& b = rows[k - 1];
      imply(a, b);
      if (std::get<0>(a) == std::get<0>(b) && std::get<1>(a) == std::get<1>(b)) imply(b, a);
    }
  }
}

int Replay::branch(int atom, int conditional, int arm) {
  const auto tag = terms.prefix() + "branch" + std::to_string(atom) + "_" + std::to_string(arm);
  return guarded_rewrite(atom, conditional, arm, tag, true);
}

int Replay::guarded_rewrite(int atom, int lhs, int rhs, const std::string& tag, bool skip_ite) {
  const int eq = terms.intern("=", {lhs, rhs}, false);
  std::ostringstream out;
  out << "(anchor :step " << tag << ")\n(assume " << tag << ".a " << terms.literal(eq) << ")\n";
  const auto [other, congruence] = substitute(atom, lhs, rhs, tag + ".a", tag, out, skip_ite);
  if (congruence.empty()) return atom;
  const int equiv = terms.intern("=", {atom, other}, false);
  out << "(step " << tag << " (cl (not " << terms.literal(eq) << ") " << terms.literal(equiv)
      << ") :rule subproof :discharge (" << tag << ".a))\n";
  add({-eq, equiv}, "", {}, tag, out.str());
  return other;
}

Replay::Unit Replay::substitute(int atom, int variable, int replacement,
                                const std::string& equality, const std::string& tag,
                                std::ostream& out, bool skip_ite) {
  return substitute_many(atom, {{variable, {replacement, equality}}}, tag, out, skip_ite);
}

Replay::Unit Replay::substitute_many(int atom, std::map<int, Unit> replaced, const std::string& tag,
                                     std::ostream& out, bool skip_ite) {
  std::vector<std::pair<int, bool>> stack{{atom, false}};
  while (!stack.empty()) {
    const auto [i, visited] = stack.back();
    stack.pop_back();
    if (replaced.contains(i)) continue;
    const auto n = terms.node(i);
    if ((skip_ite && n.op == "ite") || n.children.empty()) {
      replaced[i] = {i, {}};
      continue;
    }
    if (!visited) {
      stack.emplace_back(i, true);
      for (auto child : n.children | std::views::reverse) stack.emplace_back(child, false);
      continue;
    }
    Clause args;
    std::string parents;
    for (int child : n.children) {
      const auto& [value, parent] = replaced.at(child);
      args.push_back(value);
      if (!parent.empty()) parents += " " + parent;
    }
    if (parents.empty()) {
      replaced[i] = {i, {}};
      continue;
    }
    const int value = terms.intern(n.op, std::move(args), n.real);
    const auto label = tag + ".c" + std::to_string(i);
    out << "(step " << label << " (cl (= " << terms.literal(i) << " " << terms.literal(value)
        << ")) :rule cong :premises (" << parents.substr(1) << "))\n";
    replaced[i] = {value, label};
  }
  return replaced.at(atom);
}

// Congruence with several independently justified equations. Visit each
// source subterm once. Replacements are simultaneous, so replacement bodies
// are leaves in this traversal.
void Replay::simultaneous_rewrite(int atom, const std::vector<int>& equalities,
                                  const std::string& tag) {
  std::ostringstream out;
  out << "(anchor :step " << tag << ")\n";
  std::map<int, Unit> seeds;
  Clause clause;
  std::string discharge;
  for (const auto eq : equalities) {
    const auto& args = terms.node(eq).children;
    const auto label = tag + ".a" + std::to_string(eq);
    if (!seeds.emplace(args.at(0), Unit{args.at(1), label}).second) return;
    clause.push_back(-eq);
    out << "(assume " << label << " " << terms.literal(eq) << ")\n";
    discharge += " " + label;
  }
  const auto [other, ref] = substitute_many(atom, std::move(seeds), tag, out, false);
  if (ref.empty()) return;
  clause.push_back(terms.intern("=", {atom, other}, false));
  out << "(step " << tag << " (cl" << lits(clause) << ") :rule subproof :discharge ("
      << discharge.substr(1) << "))\n";
  add(clause, "", {}, tag, out.str());
}

// Alethe la_generic: combine each defining equation with the source row,
// and check the residual polynomial and constant against the target before
// emitting the two signed implications. Equalities remain hypotheses.
bool Replay::affine_bridge(const SourceFacts::AtomRewrite& rewrite) {
  const auto kind = manager.get(rewrite.from).kind;
  if ((kind != core::TermKind::Le && kind != core::TermKind::Lt) ||
      manager.get(rewrite.to).kind != kind)
    return false;
  const auto polynomial = [&](core::TermId term) {
    auto atom = theory::arithmetic::normalize_atom(manager, term);
    atom.polynomial.add_constant(-atom.rhs);
    return atom.polynomial;
  };
  const auto original = polynomial(rewrite.from);
  auto residual = original;
  Clause hypotheses;
  std::vector<Rational> coefficients;
  for (const auto& equality : rewrite.equalities) {
    const auto variable = manager.get(equality.formula).children.at(0);
    const auto it = original.terms().find(variable);
    if (it == original.terms().end()) continue;
    const auto coefficient = -it->second;
    auto equation = polynomial(equality.formula);
    equation.scale(coefficient);
    residual.add(equation);
    hypotheses.push_back(-terms.lower(manager, equality.formula));
    coefficients.push_back(-coefficient);
  }
  auto target = polynomial(rewrite.to);
  if (hypotheses.empty() || target.terms().empty()) return false;
  const auto& [v, c] = *target.terms().begin();
  const auto entry = residual.terms().find(v);
  if (entry == residual.terms().end()) return false;
  const auto scale = entry->second / c;
  if (scale.sign() <= 0) return false;
  target.scale(scale);
  if (target.terms() != residual.terms() || target.constant() != residual.constant()) return false;
  const int before = terms.lower(manager, rewrite.from), after = terms.lower(manager, rewrite.to);
  for (const int sign : {1, -1}) {
    Clause clause = hypotheses;
    clause.push_back(-sign * before);
    clause.push_back(sign * after);
    auto weights = coefficients;
    if (sign < 0)
      for (auto& w : weights) w = -w;
    weights.emplace_back(1);
    weights.push_back(scale);
    const auto label = terms.prefix() + "linear_subst" + std::to_string(clauses.size());
    std::vector<std::string> literals;
    for (const int literal : clause) literals.push_back(terms.literal(literal));
    std::ostringstream out;
    write_alethe_real_clause(out, label, literals, weights);
    add(clause, "", {}, label, out.str());
  }
  return true;
}

void Replay::solved_atom_bridges(const std::set<core::TermId>& selected) {
  const auto& graph = problem.preprocessing;
  std::set<std::size_t> added;
  std::map<std::pair<int, int>, int> rewritten;
  for (const auto& application : graph.atom_rewrites()) {
    if (sliced && !selected.contains(application.from) && !selected.contains(application.to))
      continue;
    const bool affine = compact_replay && affine_bridge(application);
    if (compact_replay && !affine && !selected.contains(application.to)) continue;
    int atom = terms.lower(manager, application.from);
    // A selected congruence starts with the solver spelling of the equality.
    // Keep both bounds so orders() can derive it from a differently written
    // source equation even when compact replay restricts equality splitting.
    if (compact_replay && terms.node(atom).op == "=") {
      const auto& args = terms.node(atom).children;
      compared.emplace(std::minmax(args.at(0), args.at(1)));
    }
    std::vector<int> equalities;
    for (const auto& [formula, fact] : application.equalities) {
      const int eq = terms.lower(manager, formula);
      if (fact && added.insert(*fact).second) {
        const auto label = terms.prefix() + "solved" + std::to_string(*fact);
        fact_inputs.emplace(add({eq}, "", {}, label), *fact);
      }
      if (affine) continue;
      if (application.equalities.size() > 8) {
        equalities.push_back(eq);
        continue;
      }
      const auto key = std::pair{atom, eq};
      auto [it, fresh] = rewritten.try_emplace(key);
      if (fresh) {
        const auto children = terms.node(eq).children;
        const auto tag = terms.prefix() + "subst" + std::to_string(atom) + "_" + std::to_string(eq);
        it->second = guarded_rewrite(atom, children.at(0), children.at(1), tag, false);
      }
      atom = it->second;
    }
    if (!equalities.empty())
      simultaneous_rewrite(atom, equalities,
                           terms.prefix() + "sim" + std::to_string(clauses.size()));
    // orders() relates the exact rewritten syntax to the normalized target.
    // The application alone does not assert either endpoint.
    terms.lower(manager, application.to);
  }
}

void Replay::conditionals() {
  if (compact_replay) {
    bool has_real_ite = false;
    for (int i = 1; i < terms.size(); ++i) {
      const auto& n = terms.node(i);
      if (n.real && n.op == "ite") {
        has_real_ite = true;
        break;
      }
    }
    if (!has_real_ite) return;
  }
  Clause pending;
  const int count = terms.size();
  for (int i = 1; i < count; ++i) {
    const auto n = terms.node(i);
    if (n.op == "<" || n.op == "<=" || n.op == ">" || n.op == ">=")
      pending.push_back(i);
    else if (n.op == "=" && n.children.size() == 2 && terms.node(n.children[0]).real) {
      pending.push_back(terms.intern("<=", n.children, false));
      pending.push_back(terms.intern("<=", {n.children[1], n.children[0]}, false));
    }
  }
  std::set<int> visited;
  std::vector<int> outer{0};
  while (!pending.empty()) {
    const int atom = pending.back();
    pending.pop_back();
    if (!visited.insert(atom).second) continue;
    while (outer.size() <= static_cast<std::size_t>(atom)) {
      const auto i = static_cast<int>(outer.size());
      const auto& n = terms.node(i);
      int found = n.op == "ite" ? i : 0;
      for (const int c : n.children)
        if (!found) found = outer.at(static_cast<std::size_t>(c));
      outer.push_back(found);
    }
    const int cond = outer.at(static_cast<std::size_t>(atom));
    if (!cond) continue;
    const auto args = terms.node(cond).children;
    pending.push_back(branch(atom, cond, args.at(1)));
    if (args[1] != args.at(2)) pending.push_back(branch(atom, cond, args[2]));
  }
  for (int i = 1; i < terms.size(); ++i) {
    const auto n = terms.node(i);
    if (n.op != "=" || n.children.size() != 2) continue;
    const int x = n.children[0], cond = n.children[1];
    const auto conditional = terms.node(cond);
    if (conditional.op != "ite" || !conditional.real) continue;
    for (std::size_t k = 1; k <= 2; ++k) {
      const int child = conditional.children.at(k);
      const int arm = terms.intern("=", {cond, child}, false);
      const int result = terms.intern("=", {x, child}, false);
      add({-i, -arm, result}, "eq_transitive");
    }
  }
}

Replay::Unit Replay::derive(std::size_t id, const std::string& tag, std::ostream& out,
                            std::set<std::size_t>& used) {
  const auto& graph = problem.preprocessing;
  const auto& f = graph.fact(id);
  using Rule = SourceFacts::Rule;
  if (f.rule == Rule::Source) {
    if (!assertions.at(f.source_index))
      throw UnsupportedInput("prepared proof requires an omitted source assertion");
    const auto index = assertion_ids.at(f.source_index);
    used.insert(index);
    return {assertions.at(f.source_index), labels.at(index)};
  }
  auto [source, premise] = units.at(f.premises.at(0));
  if (f.rule == Rule::Project) {
    const auto& path = graph.projection_path(f);
    std::size_t k = 0;
    while (k < path.size()) {
      const auto& node = terms.node(source);
      if (node.op != "and" || node.children.size() < 2)
        throw UnsupportedInput("invalid source projection");
      std::size_t lo = 0, hi = node.children.size();
      while (hi - lo > 1) {
        const auto mid = lo + (hi - lo) / 2;
        if (k == path.size()) throw UnsupportedInput("incomplete source projection");
        if (path[k++] == 'L')
          hi = mid;
        else
          lo = mid;
      }
      const int child = node.children.at(lo);
      const auto next = tag + ".p" + std::to_string(k);
      out << "(step " << next << ".gate (cl" << lits({-source, child}) << ") :rule and_pos :args ("
          << lo << "))\n"
          << "(step " << next << " (cl " << terms.literal(child) << ") :rule resolution :premises ("
          << next << ".gate " << premise << "))\n";
      source = child;
      premise = next;
    }
    return {source, premise};
  }
  const int target = terms.lower(manager, f.conclusion);
  if (f.rule == Rule::Linear) {
    const auto eq = terms.node(target);
    if (eq.op != "=" || eq.children.size() != 2 || f.weights.size() != f.premises.size())
      throw UnsupportedInput("invalid linear equality");
    int bounds[2];
    for (std::size_t direction = 0; direction < 2; ++direction) {
      const int bound =
          terms.intern("<=", {eq.children[direction], eq.children[1 - direction]}, false);
      bounds[direction] = bound;
      std::vector<std::string> literals;
      std::vector<Rational> weights;
      std::string refs;
      for (std::size_t i = 0; i < f.premises.size(); ++i) {
        const auto& [row, ref] = units.at(f.premises[i]);
        literals.push_back(terms.literal(-row));
        weights.push_back(direction == 0 ? -f.weights[i] : f.weights[i]);
        refs += " " + ref;
      }
      literals.push_back(terms.literal(bound));
      weights.emplace_back(1);
      const auto name = tag + ".b" + std::to_string(direction);
      write_alethe_real_clause(out, name + ".row", literals, weights);
      out << "(step " << name << " (cl " << terms.literal(bound) << ") :rule resolution :premises ("
          << name << ".row" << refs << "))\n";
    }
    const Clause split{target, -bounds[0], -bounds[1]};
    out << "(step " << tag << ".d (cl (or" << lits(split) << ")) :rule la_disequality)\n"
        << "(step " << tag << ".o (cl" << lits(split) << ") :rule or :premises (" << tag << ".d))\n"
        << "(step " << tag << " (cl " << terms.literal(target) << ") :rule resolution :premises ("
        << tag << ".o " << tag << ".b0 " << tag << ".b1))\n";
    return {target, tag};
  }
  if (f.rule == Rule::Close) {
    const auto& [other, ref] = units.at(f.premises.at(1));
    if (terms.variable(source) == -terms.variable(other))
      out << "(step " << tag << ".empty (cl) :rule resolution :premises (" << premise << " " << ref
          << "))\n";
    else
      out << "(step " << tag << ".n (cl" << lits({-source, -other})
          << ") :rule la_generic :args (1.0 1.0))\n"
          << "(step " << tag << ".empty (cl) :rule resolution :premises (" << tag << ".n "
          << premise << " " << ref << "))\n";
    out << "(step " << tag << " (cl false) :rule weakening :premises (" << tag << ".empty))\n";
    return {target, tag};
  }
  if (f.rule == Rule::Substitute) {
    const auto& [eq_id, ref] = units.at(f.premises.at(1));
    const auto eq = terms.node(eq_id);
    if (eq.op != "=" || eq.children.size() != 2)
      throw UnsupportedInput("missing defining equality");
    auto [rewritten, congruence] =
        substitute(source, eq.children[0], eq.children[1], ref, tag, out, false);
    if (congruence.empty()) throw UnsupportedInput("substitution did not rewrite its premise");
    const int equivalence = terms.intern("=", {source, rewritten}, false);
    out << "(step " << tag << ".e (cl" << lits({-equivalence, -source, rewritten})
        << ") :rule equiv_pos2)\n"
        << "(step " << tag << ".r (cl " << terms.literal(rewritten)
        << ") :rule resolution :premises (" << tag << ".e " << congruence << " " << premise
        << "))\n";
    source = rewritten;
    premise = tag + ".r";
  } else if (f.rule != Rule::Normalize) {
    throw UnsupportedInput("unsupported native preprocessing fact");
  }
  if (source == target) return {target, premise};
  if (terms.node(target).op == "false") {
    out << "(step " << tag << ".n (cl " << terms.literal(-terms.variable(source))
        << ") :rule la_generic :args (1.0))\n"
        << "(step " << tag << ".empty (cl) :rule resolution :premises (" << tag << ".n " << premise
        << "))\n"
        << "(step " << tag << " (cl false) :rule weakening :premises (" << tag << ".empty))\n";
    return {target, tag};
  }
  out << "(step " << tag << ".n (cl " << terms.literal(-terms.variable(source)) << " "
      << terms.literal(target) << ") :rule la_generic :args ("
      << (f.weights.empty() ? "1.0 1.0" : weight(f.weights.at(0)) + " " + weight(f.weights.at(1)))
      << "))\n"
      << "(step " << tag << " (cl " << terms.literal(target) << ") :rule resolution :premises ("
      << tag << ".n " << premise << "))\n";
  return {target, tag};
}

Replay::Unit Replay::fact_unit(std::size_t root) {
  std::vector<std::pair<std::size_t, bool>> stack{{root, false}};
  while (!stack.empty()) {
    const auto [id, expanded] = stack.back();
    stack.pop_back();
    if (units.contains(id)) continue;
    if (expanded) {
      units.emplace(id, derive(id, terms.prefix() + "fact" + std::to_string(id), fact_steps,
                               fact_assumptions));
    } else {
      stack.emplace_back(id, true);
      for (const auto p : problem.preprocessing.fact(id).premises) {
        if (p >= id) throw UnsupportedInput("invalid preprocessing predecessor");
        stack.emplace_back(p, false);
      }
    }
  }
  return units.at(root);
}

// Forward unit resolution over the source clauses. A unit's dependencies
// precede its ID. Count occurrences of falsified literals and propagate each
// signed unit once, sharing its derivation across prepared-clause obligations.
void Replay::derive_common_units() {
  const auto base = clauses.size();
  std::map<int, std::vector<std::size_t>> occurrences;
  std::map<int, std::size_t> reason;
  std::vector<int> queue;
  std::vector<std::size_t> remaining(base);
  std::vector<int> residual(base);
  for (std::size_t i = 0; i < base; ++i) {
    const auto& c = clauses[i];
    if (c.size() == 1 && reason.emplace(c.front(), i).second) queue.push_back(c.front());
    if (c.size() < 2) continue;
    std::set<int> distinct(c.begin(), c.end());
    if (distinct.size() != c.size()) continue;
    remaining[i] = c.size();
    for (int lit : c) {
      occurrences[-lit].push_back(i);
      residual[i] ^= lit;
    }
  }
  for (std::size_t pos = 0; pos < queue.size(); ++pos) {
    const auto unit = queue[pos];
    for (const auto i : occurrences[unit]) {
      if (remaining[i] <= 1) continue;
      residual[i] ^= -unit;
      if (--remaining[i] != 1) continue;
      const int result = residual[i];
      if (reason.contains(result) || reason.contains(-result)) continue;
      std::vector<std::size_t> deps{i};
      std::string parents = labels[i];
      for (const int lit : clauses[i]) {
        if (lit == result) continue;
        const auto predecessor = reason.at(-lit);
        deps.push_back(predecessor);
        parents += " " + labels[predecessor];
      }
      const auto id = add({result}, "resolution", " :premises (" + parents + ")");
      shared_parents.emplace(id, std::move(deps));
      reason.emplace(result, id);
      queue.push_back(result);
    }
  }
}

// Search the existing binary implications before discharging a wide disjunction.
// For each source case, share exactly the paths needed by a target conjunction.
void Replay::derive_branch_implications(const std::set<int>& targets) {
  if (targets.empty()) return;
  std::set<int> sources;
  std::vector<int> pending = assertions;
  std::set<int> visited;
  while (!pending.empty()) {
    const int term = pending.back();
    pending.pop_back();
    if (!term || !visited.insert(term).second) continue;
    const auto& node = terms.node(term);
    if (node.op == "and") pending.insert(pending.end(), node.children.begin(), node.children.end());
    if (node.op == "or" && node.children.size() >= 8)
      for (const int child : node.children)
        if (terms.node(child).op == "and") sources.insert(child);
  }
  if (sources.empty()) return;
  std::map<int, std::size_t> units_by_literal, conjunction;
  std::map<int, std::vector<std::pair<int, std::size_t>>> arcs;
  const auto base = clauses.size();
  for (std::size_t i = 0; i < base; ++i)
    if (clauses[i].size() == 1) units_by_literal.try_emplace(clauses[i][0], i);
  for (std::size_t i = 0; i < base; ++i) {
    const auto& clause = clauses[i];
    if (clause.size() >= 2 && targets.contains(clause.front())) {
      const auto& children = terms.node(clause.front()).children;
      if (clause.size() == children.size() + 1 &&
          std::equal(children.begin(), children.end(), clause.begin() + 1,
                     [&](int child, int lit) { return -terms.variable(child) == lit; }))
        conjunction.try_emplace(clause.front(), i);
    }
    Clause live;
    for (const int lit : clause) {
      if (units_by_literal.contains(lit)) {
        live.clear();
        break;
      }
      if (!units_by_literal.contains(-lit)) {
        live.push_back(lit);
        if (live.size() > 2) break;
      }
    }
    if (live.size() == 2 && live[0] != live[1] && live[0] != -live[1]) {
      arcs[-live[0]].emplace_back(live[1], i);
      arcs[-live[1]].emplace_back(live[0], i);
    }
  }
  const auto resolve = [&](Clause result, std::vector<std::size_t> parents) {
    if (parents.size() == 1) return parents.front();
    std::string refs;
    for (const auto parent : parents) {
      if (!refs.empty()) refs += " ";
      refs += labels[parent];
    }
    const auto id = add(std::move(result), "resolution", " :premises (" + refs + ")");
    shared_parents.emplace(id, std::move(parents));
    return id;
  };
  for (const int source : sources) {
    std::map<int, std::pair<int, std::size_t>> reason;
    std::vector<int> queue{source};
    for (std::size_t k = 0; k < queue.size(); ++k) {
      const int pred = queue[k];
      const auto outgoing = arcs.find(pred);
      if (outgoing == arcs.end()) continue;
      for (const auto& [child, origin] : outgoing->second) {
        if (child != source && child != -source && reason.try_emplace(child, pred, origin).second)
          queue.push_back(child);
      }
    }
    std::map<int, std::size_t> proven;
    for (const auto& [target, axiom] : conjunction) {
      if (source == target || reason.contains(target) || units_by_literal.contains(target))
        continue;
      const auto& children = terms.node(target).children;
      if (!std::ranges::all_of(children, [&](int child) {
            const int lit = terms.variable(child);
            return lit == source || units_by_literal.contains(lit) || reason.contains(lit);
          }))
        continue;
      if (std::ranges::all_of(children, [&](int child) {
            return units_by_literal.contains(terms.variable(child));
          }))
        continue;
      std::vector<std::size_t> parents{axiom};
      for (int child : children) {
        child = terms.variable(child);
        if (child == source) continue;
        if (const auto u = units_by_literal.find(child); u != units_by_literal.end()) {
          parents.push_back(u->second);
          continue;
        }
        std::vector<int> path;
        for (int lit = child; lit != source && !proven.contains(lit); lit = reason.at(lit).first)
          path.push_back(lit);
        for (const int lit : path | std::views::reverse) {
          const auto [pred, edge] = reason.at(lit);
          std::vector<std::size_t> deps{edge};
          for (const int term : clauses[edge])
            if (term != lit && term != -pred) deps.push_back(units_by_literal.at(-term));
          if (pred != source) deps.push_back(proven.at(pred));
          proven.emplace(lit, resolve({-source, lit}, std::move(deps)));
        }
        parents.push_back(proven.at(child));
      }
      resolve({-source, target}, std::move(parents));
    }
  }
}

std::string Replay::selected(const std::set<std::size_t>& ids) {
  std::string head, body;
  auto sources = ids;
  std::vector<std::size_t> pending(ids.begin(), ids.end());
  while (!pending.empty()) {
    const auto id = pending.back();
    pending.pop_back();
    const auto found = shared_parents.find(id);
    if (found == shared_parents.end()) continue;
    for (auto dep : found->second)
      if (sources.insert(dep).second) pending.push_back(dep);
  }
  for (auto id : sources) {
    if (const auto input = fact_inputs.find(id); input != fact_inputs.end()) {
      const auto [term, ref] = fact_unit(input->second);
      // Reordering a unit cannot change the pivot used in the RUP trace.
      if (clauses.at(id).size() != 1 || clauses.at(id).front() != terms.variable(term))
        throw UnsupportedInput("preprocessing fact does not match replay unit");
      body += "(step " + labels.at(id) + " (cl " + terms.literal(term) +
              ") :rule reordering :premises (" + ref + "))\n";
    } else if (bound_inputs.contains(id)) {
      body += render_bound(bound_inputs.at(id), labels.at(id));
    } else if (native.contains(id)) {
      body += render_native(native.at(id), labels.at(id));
    } else if (!assumptions.contains(id)) {
      body += lines.at(id);
    }
  }
  sources.insert(fact_assumptions.begin(), fact_assumptions.end());
  for (const auto id : sources)
    if (assumptions.contains(id)) head += lines.at(id);
  return head + fact_steps.str() + body;
}

std::string Replay::build(bool prepared, bool incremental, Mode mode) {
  compact_replay = mode != Mode::Full;
  sliced = mode == Mode::Sliced;
  if (!sliced) lower_assertions();
  std::set<core::TermId> selected_terms;
  std::vector<Clause> prepared_clauses;
  Clause bindings;
  std::vector<std::string> prepared_atoms, prepared_labels;
  AletheLratSlice closing;
  const bool requested_prepared = prepared;
  const bool early = problem.clauses.size() == 1 && problem.clauses.front().empty();
  if (prepared && early && !problem.closing_fact) {
    // No SAT derivation exists for an input already containing false. Rebuild
    // the conditional obligations from source before attempting a Boolean close.
    conditionals();
    prepared = false;
  }
  if (prepared && !problem.closing_fact) {
    prepared_clauses = problem.clauses;
    for (std::size_t i = 0; i < problem.clauses.size(); ++i)
      prepared_labels.push_back("prepared." + std::to_string(i));
    for (std::size_t i = 0; i < problem.lemmas.size(); ++i) {
      prepared_clauses.push_back(problem.lemmas[i].clause);
      prepared_labels.push_back("lemma." + std::to_string(i));
    }
    closing = solve_(prepared_clauses, problem.bindings.size(), 0);
    if (compact_replay) {
      std::set<int> used_variables;
      const auto select = [&](const Clause& clause) {
        for (const int literal : clause) used_variables.insert(std::abs(literal));
      };
      for (const auto index : closing.input_ids) select(prepared_clauses.at(index - 1));
      for (const auto& step : closing.steps) select(step.clause);
      std::vector<core::TermId> pending;
      for (const auto term : problem.bindings) {
        const bool used = used_variables.contains(static_cast<int>(bindings.size() + 1));
        if (used) pending.push_back(term);
        const int id = used ? terms.lower(manager, term) : 0;
        bindings.push_back(id);
        prepared_atoms.push_back(used ? terms.literal(id) : std::string{});
      }
      while (!pending.empty()) {
        const auto id = pending.back();
        pending.pop_back();
        if (!selected_terms.insert(id).second) continue;
        for (const auto child : manager.get(id).children) pending.push_back(child);
      }
      std::set<std::pair<core::TermId, core::TermId>> needed_pairs;
      const auto pair = [&](core::TermId id) {
        const auto& n = manager.get(id);
        return std::minmax(n.children.at(0), n.children.at(1));
      };
      const auto observe = [&](core::TermId id) {
        const auto kind = manager.get(id).kind;
        if (kind == core::TermKind::Le || kind == core::TermKind::Lt ||
            kind == core::TermKind::Equality)
          needed_pairs.emplace(pair(id));
      };
      for (const auto id : selected_terms) observe(id);
      for (const auto& rewrite : problem.preprocessing.atom_rewrites() | std::views::reverse) {
        const auto& n = manager.get(rewrite.to);
        if (!selected_terms.contains(rewrite.to) &&
            !(n.kind == core::TermKind::Equality && needed_pairs.contains(pair(rewrite.to))))
          continue;
        selected_terms.insert(rewrite.to);
        selected_terms.insert(rewrite.from);
        observe(rewrite.from);
        for (const auto& equality : rewrite.equalities) {
          selected_terms.insert(equality.formula);
          observe(equality.formula);
        }
      }
    } else {
      for (auto term : problem.bindings) {
        const int id = terms.lower(manager, term);
        bindings.push_back(id);
        prepared_atoms.push_back(terms.literal(id));
      }
    }
    if (sliced) slice_sources(selected_terms);
    conditionals();
  }
  for (int assertion : assertions) {
    if (!assertion) {
      assertion_ids.push_back(0);
      continue;
    }
    const auto label = terms.prefix() + "a" + std::to_string(assumptions.size());
    assertion_ids.push_back(clauses.size());
    assumptions.insert(add({assertion}, "", {}, label,
                           "(assume " + label + " " + terms.literal(assertion) + ")\n"));
  }
  // See frontend.md, Matching the standard spelling of an assumption.
  // Transport a binary comparison only after proving the factor equation.
  auto products = terms.quotients();
  const int limit = terms.size();
  for (int id = 1; id < limit; ++id) {
    const auto& t = terms.node(id);
    if (t.op != "*" || t.children.size() < 3) continue;
    const auto children = t.children;
    int value = children.front();
    for (std::size_t i = 1; i < children.size(); ++i)
      value = terms.intern("*", {value, children[i]}, true);
    products.emplace(id, value);
  }
  if (!products.empty()) {
    for (int atom = 1; atom < limit; ++atom) {
      const auto t = terms.node(atom);
      if (t.real || t.children.size() != 2 || !terms.node(t.children.front()).real) continue;
      std::map<int, Unit> substitutions;
      std::ostringstream out;
      const auto tag = terms.prefix() + "product" + std::to_string(atom);
      for (int child : t.children) {
        const auto where = products.find(child);
        if (where == products.end() || substitutions.contains(child)) continue;
        const auto premise = tag + ".p" + std::to_string(child);
        out << "(step " << premise << " (cl (= " << terms.literal(child) << " "
            << terms.literal(where->second) << ")) :rule "
            << (terms.quotients().contains(child) ? "poly_simp" : "nary_elim") << ")\n";
        substitutions.emplace(child, Unit{where->second, premise});
      }
      if (substitutions.empty()) continue;
      auto [other, proof] = substitute_many(atom, std::move(substitutions), tag, out, false);
      add({terms.intern("=", {atom, other}, false)}, "", {}, proof, out.str());
    }
  }
  if (prepared && problem.closing_fact) {
    std::ostringstream out;
    std::set<std::size_t> used;
    const auto [term, ref] = fact_unit(*problem.closing_fact);
    if (terms.node(term).op != "false")
      throw UnsupportedInput("invalid preprocessing closing fact");
    out << "(step early.false (cl (not false)) :rule false)\n"
        << "(step early.close (cl) :rule resolution :premises (" << ref << " early.false))\n";
    auto proof = selected(used) + out.str();
    return terms.definitions(proof) + proof;
  }
  // Local RUP obligations can use a derived unit even when its input clause
  // is absent from the final slice. Replay its source graph only if selected.
  for (const auto& [index, fact] : problem.preprocessing.uses()) {
    if (sliced && !selected_terms.contains(problem.preprocessing.fact(fact).conclusion)) continue;
    const auto& clause = problem.clauses.at(index);
    if (clause.size() != 1) continue;
    const int term = terms.lower(manager, problem.preprocessing.fact(fact).conclusion);
    fact_inputs.emplace(add({term}, "", {}, terms.prefix() + "input_fact" + std::to_string(index)),
                        fact);
  }
  for (std::size_t i = 0; i < problem.preprocessing.bounds().size(); ++i) {
    const auto& [target, support] = problem.preprocessing.bounds()[i];
    Clause clause;
    for (const auto& [term, positive] : support) {
      const auto id = terms.lower(manager, term);
      clause.push_back(positive ? -id : id);
    }
    if (manager.get(target).kind != core::TermKind::BoolValue)
      clause.push_back(terms.lower(manager, target));
    bound_inputs.emplace(add(clause, ""), i);
  }
  if (requested_prepared || !early)
    for (const auto& pivot : problem.preprocessing.conditional_pivots()) {
      if (sliced && !selected_terms.contains(pivot.variable)) continue;
      const int x = terms.lower(manager, pivot.variable),
                y = terms.lower(manager, pivot.definition);
      terms.intern("=", {x, y}, false);
      for (int sign : {-1, 1}) {
        Clause clause;
        std::vector<std::string> literals;
        std::vector<Rational> weights;
        for (const auto& [term, multiplier] : pivot.rows) {
          clause.push_back(-terms.lower(manager, term));
          weights.push_back(sign < 0 ? -multiplier : multiplier);
        }
        clause.push_back(terms.intern("<=", sign < 0 ? Clause{x, y} : Clause{y, x}, false));
        weights.emplace_back(1);
        for (const int lit : clause) literals.push_back(terms.literal(lit));
        const auto label = terms.prefix() + "pivot" + std::to_string(clauses.size());
        std::ostringstream line;
        write_alethe_real_clause(line, label, literals, weights);
        add(clause, "", {}, label, line.str());
      }
    }
  std::set<Clause> chains;
  for (const auto& path : problem.preprocessing.domain_paths()) {
    if (sliced && !selected_terms.contains(path[0]) && !selected_terms.contains(path[2])) continue;
    const int x = terms.lower(manager, path[0]);
    const int y = terms.lower(manager, path[1]);
    const int z = terms.lower(manager, path[2]);
    Clause implication{-terms.intern("=", {x, y}, false), -terms.intern("=", {y, z}, false),
                       terms.intern("=", {x, z}, false)};
    if (chains.insert(implication).second) add(implication, "eq_transitive");
  }
  if (compact_replay) {
    solved_atom_bridges(selected_terms);
    // A source branch can connect quadratically many pairs. Start with pairs
    // appearing in a reached comparison or rewrite, then request path edges
    // recursively. Store the adjacency by endpoints without interning every
    // possible transitivity conclusion.
    using Pair = std::pair<int, int>;
    std::map<Pair, std::vector<const SourceFacts::CasePath*>> paths;
    for (const auto& path : problem.preprocessing.case_paths()) {
      if (sliced && !selected_terms.contains(path.nodes.front()) &&
          !selected_terms.contains(path.nodes.back()))
        continue;
      const int first = terms.lower(manager, path.nodes.front());
      const int last = terms.lower(manager, path.nodes.back());
      paths[std::minmax(first, last)].push_back(&path);
    }
    std::vector<Pair> pending;
    for (int i = 1; i < terms.size(); ++i) {
      const auto& node = terms.node(i);
      if (node.children.size() != 2) continue;
      if (node.op == "=" || node.op == "<" || node.op == ">" || node.op == "<=" || node.op == ">=")
        pending.push_back(std::minmax(node.children[0], node.children[1]));
    }

    while (!pending.empty()) {
      const auto pair = pending.back();
      pending.pop_back();
      auto paths_for_pair = paths.extract(pair);
      if (paths_for_pair.empty()) continue;
      for (const auto* path : paths_for_pair.mapped()) {
        Clause chain;
        const int first = terms.lower(manager, path->nodes.front());
        int previous = first;
        for (std::size_t k = 1; k < path->nodes.size(); ++k) {
          const int next = terms.lower(manager, path->nodes[k]);
          pending.push_back(std::minmax(previous, next));
          chain.push_back(-terms.intern("=", {previous, next}, false));
          previous = next;
        }
        chain.push_back(terms.intern("=", {first, previous}, false));
        if (chains.insert(chain).second) add(chain, "eq_transitive");
      }
    }

  } else {
    for (const auto& path : problem.preprocessing.case_paths()) {
      Clause chain;
      const int first = terms.lower(manager, path.nodes.front());
      int previous = first;
      for (std::size_t k = 1; k < path.nodes.size(); ++k) {
        const int next = terms.lower(manager, path.nodes[k]);
        chain.push_back(-terms.intern("=", {previous, next}, false));
        previous = next;
      }
      chain.push_back(terms.intern("=", {first, previous}, false));
      if (chains.insert(chain).second) add(chain, "eq_transitive");
    }
    if (prepared || early) solved_atom_bridges(selected_terms);
  }
  if (!prepared) {
    for (std::size_t i = 0; i < problem.lemmas.size(); ++i) {
      const auto clause = native_literals(i);
      native.emplace(add(clause, "", {}, "lemma." + std::to_string(i)), i);
    }
  }
  if (compact_replay) {
    // If converting all equalities would exceed the syntax budget, first
    // bridge comparisons which actually occur in the source or reached core.
    std::size_t needed_orders = 0;
    for (int i = 1; i < terms.size(); ++i) {
      const auto& n = terms.node(i);
      if (n.children.size() != 2 || !terms.node(n.children.front()).real) continue;
      if (n.op == "=") needed_orders += 2;
      if (n.op == "<" || n.op == ">" || n.op == "<=" || n.op == ">=")
        compared.emplace(std::minmax(n.children.front(), n.children.back()));
    }
    restrict_order_bridges = needed_orders + static_cast<std::size_t>(terms.size()) > 100000;
  }
  for (int i = 1; i < terms.size(); ++i) boolean(i);
  orders(bindings);
  std::set<std::size_t> used;
  std::ostringstream shared_steps, suffix;
  if (!prepared) {
    auto trace = solve_(clauses, terms.atoms().size(), 0);
    for (auto id : trace.input_ids) used.insert(id - 1);
    trace.write(suffix, labels, terms.atoms(), "r");
  } else {
    bool started = false;
    derive_common_units();
    std::set<int> conjunctions;
    for (const auto number : closing.input_ids) {
      if (number > problem.clauses.size()) continue;
      const auto& clause = problem.clauses[number - 1];
      if (clause.size() < 8) continue;
      for (int literal : clause) {
        if (literal <= 0) continue;
        const int term = bindings.at(static_cast<std::size_t>(literal - 1));
        if (term > 0 && terms.node(term).op == "and") conjunctions.insert(term);
      }
    }
    derive_branch_implications(conjunctions);
    std::map<Clause, std::size_t> available;
    for (std::size_t i = 0; i < clauses.size(); ++i) {
      auto key = clauses[i];
      std::ranges::sort(key);
      available.try_emplace(std::move(key), i);
    }
    const auto common = clauses.size();
    // A replay owns exactly one immutable prefix and variable namespace.
    // Compact and sliced retries construct new sessions, even at equal sizes.
    std::unique_ptr<sat::IncrementalRup> session;
    AletheSharedSteps outside{common, shared_steps, {}};
    const auto& uses = problem.preprocessing.uses();
    const std::map<std::size_t, std::size_t> roots(uses.begin(), uses.end());
    for (auto id : closing.input_ids) {
      if (id > problem.clauses.size()) continue;
      if (counts_) ++counts_->justified_prepared_clauses;
      if (const auto root = roots.find(id - 1); root != roots.end()) {
        const auto [term, ref] = fact_unit(root->second);
        const auto& clause = problem.clauses.at(id - 1);
        if (clause.size() != 1) throw UnsupportedInput("expected a prepared unit");
        const int lit = clause.front();
        const auto binding = bindings.at(static_cast<std::size_t>(std::abs(lit) - 1));
        if (terms.variable(term) != terms.variable(lit < 0 ? -binding : binding))
          throw UnsupportedInput("preprocessing fact does not match prepared unit");
        prepared_labels.at(id - 1) = ref;
        continue;
      }
      if (!started) {
        suffix << "(step prepared.false (cl (not false)) :rule false)\n";
        started = true;
      }
      const auto& label = prepared_labels.at(id - 1);
      Clause target;
      for (int lit : problem.clauses.at(id - 1)) {
        const int term = bindings.at(static_cast<std::size_t>(std::abs(lit) - 1));
        target.push_back(terms.variable(lit < 0 ? -term : term));
      }
      auto key = target;
      std::ranges::sort(key);
      if (const auto it = available.find(key); it != available.end()) {
        used.insert(it->second);
        if (clauses[it->second] == target)
          prepared_labels.at(id - 1) = labels[it->second];
        else
          suffix << "(step " << label << " (cl" << lits(target) << ") :rule reordering :premises ("
                 << labels[it->second] << "))\n";
        continue;
      }
      const auto anchor = label + ".sub";
      std::string tags, complements;
      suffix << "(anchor :step " << anchor << ")\n";
      for (std::size_t k = 0; k < target.size(); ++k) {
        const auto tag = label + ".a" + std::to_string(k);
        const auto assumption = terms.literal(-target[k]);
        clauses.push_back({-target[k]});
        labels.push_back(tag);
        suffix << "(assume " << tag << " " << assumption << ")\n";
        tags += (tags.empty() ? "" : " ") + tag;
        complements += " (not " + assumption + ")";
      }
      AletheLratSlice local;
      try {
        if (incremental) {
          if (!session) {
            session = std::make_unique<sat::IncrementalRup>(std::span(clauses).first(common));
            if (counts_) {
              ++counts_->local_sessions;
              counts_->loaded_clauses += common;
            }
          }
          if (counts_) ++counts_->local_queries;
          Clause local_units;
          local_units.reserve(target.size());
          for (int lit : target) local_units.push_back(-lit);
          auto proof = session->solve(local_units);
          if (!proof) throw UnsupportedInput("candidate clauses are propositionally SAT");
          std::istringstream trace(std::move(*proof));
          local = read_alethe_lrat(trace, clauses, terms.atoms().size());
        } else {
          local = solve_(clauses, terms.atoms().size(), common);
        }
      } catch (const UnsupportedInput& error) {
        const std::string mode_name = sliced ? "sliced " : (compact_replay ? "compact " : "");
        throw UnsupportedInput(mode_name + label + " justification failed: " + error.what());
      }
      for (auto dep : local.input_ids)
        if (dep <= common) used.insert(dep - 1);
      local.write(suffix, labels, terms.atoms(), label + ".r", &outside);
      clauses.resize(common);
      labels.resize(common);
      suffix << "(step " << anchor << " (cl" << complements << " false) :rule subproof :discharge ("
             << tags << "))\n"
             << "(step " << label << " (cl" << lits(target) << ") :rule resolution :premises ("
             << anchor << " prepared.false))\n";
    }
    for (auto id : closing.input_ids)
      if (id > problem.clauses.size())
        suffix << render_native(id - problem.clauses.size() - 1, prepared_labels.at(id - 1));
    closing.write(suffix, prepared_labels, prepared_atoms, "prepared.r");
  }
  auto proof = selected(used) + shared_steps.str() + suffix.str();
  return terms.definitions(proof) + proof;
}
}  // namespace

std::string construct_alethe(const AletheProblem& problem, const core::TermManager& manager,
                             const AletheSolve& solve, bool prepared, AletheReplayCounts* counts,
                             bool incremental) {
  try {
    return Replay(problem, manager, solve, counts).build(prepared, incremental);
  } catch (const AletheTermLimit&) {
    if (!prepared) throw;
  }
  try {
    return Replay(problem, manager, solve, counts).build(true, incremental, Replay::Mode::Compact);
  } catch (const AletheTermLimit&) {
    if (problem.closing_fact || (problem.clauses.size() == 1 && problem.clauses.front().empty()))
      throw;
  }
  return Replay(problem, manager, solve, counts).build(true, incremental, Replay::Mode::Sliced);
}
}  // namespace primo::smt
