#include "smt/alethe_replay.hpp"

#include <algorithm>
#include <cstdlib>
#include <map>
#include <ostream>
#include <ranges>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <utility>
#include <variant>
#include <vector>

#include "core/term_manager.hpp"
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
    for (const auto& record : p.source.records)
      if (const auto* expr = std::get_if<smtlib::SExpr>(&record))
        assertions.push_back(terms.lower(*expr));
  }

  std::string build(bool prepared);

 private:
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
  void boolean(int id);
  void real_ite(int id, const Clause& args);
  void orders();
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
  void solved_atom_bridges();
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

void Replay::boolean(int id) {
  // Keep an owned snapshot because equality and ITE bridges intern terms.
  const auto [op, args, real] = terms.node(id);
  if (real) {
    if (op == "ite") real_ite(id, args);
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

void Replay::orders() {
  using Poly = std::map<int, Rational>;
  using Row = std::tuple<Rational, bool, int, Rational>;
  std::vector<Poly> polys(static_cast<std::size_t>(terms.size()));
  std::map<Poly, std::size_t> group_index;
  std::vector<std::vector<Row>> groups;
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
      } else if (op == "/" && args.size() == 2 &&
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
    } else if ((op == "<" || op == "<=" || op == ">" || op == ">=") && args.size() == 2) {
      const bool greater = op == ">" || op == ">=";
      Poly normal = polys.at(static_cast<std::size_t>(args[greater ? 0 : 1]));
      for (const auto& [v, c] : polys.at(static_cast<std::size_t>(args[greater ? 1 : 0])))
        normal[v] -= c;
      const auto bound = -constant(normal);
      normal.erase(0);
      std::erase_if(normal, [](const auto& item) { return item.second.is_zero(); });
      const bool strict = op == "<" || op == ">";
      if (normal.empty()) {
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
        groups[where->second].emplace_back(Rational(sign) * bound / scale,
                                           sign == 1 ? strict : !strict, sign * i,
                                           Rational(1) / scale);
      }
    }
  }
  const auto imply = [&](const Row& a, const Row& b) {
    add({-std::get<2>(a), std::get<2>(b)}, "la_generic",
        " :args (" + weight(std::get<3>(a)) + " " + weight(std::get<3>(b)) + ")");
  };
  for (auto& rows : groups) {
    std::sort(rows.begin(), rows.end());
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

void Replay::solved_atom_bridges() {
  const auto& graph = problem.preprocessing;
  std::set<std::size_t> added;
  std::map<std::pair<int, int>, int> rewritten;
  for (const auto& application : graph.atom_rewrites()) {
    int atom = terms.lower(manager, application.from);
    std::vector<int> equalities;
    for (const auto& [formula, fact] : application.equalities) {
      const int eq = terms.lower(manager, formula);
      if (fact && added.insert(*fact).second) {
        const auto label = terms.prefix() + "solved" + std::to_string(*fact);
        fact_inputs.emplace(add({eq}, "", {}, label), *fact);
      }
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

std::string Replay::selected(const std::set<std::size_t>& ids) {
  std::string head, body;
  auto sources = ids;
  for (auto id : ids) {
    if (const auto input = fact_inputs.find(id); input != fact_inputs.end()) {
      const auto [term, ref] = fact_unit(input->second);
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

std::string Replay::build(bool prepared) {
  std::vector<Clause> prepared_clauses;
  Clause bindings;
  std::vector<std::string> prepared_atoms, prepared_labels;
  AletheLratSlice closing;
  const bool early = problem.clauses.size() == 1 && problem.clauses.front().empty();
  if (prepared && early && !problem.closing_fact) {
    // No SAT derivation exists for an input already containing false. Rebuild
    // the conditional obligations from source before attempting a Boolean close.
    conditionals();
    prepared = false;
  }
  if (prepared && !problem.closing_fact) {
    for (auto term : problem.bindings) {
      const int id = terms.lower(manager, term);
      bindings.push_back(id);
      prepared_atoms.push_back(terms.literal(id));
    }
    prepared_clauses = problem.clauses;
    for (std::size_t i = 0; i < problem.clauses.size(); ++i)
      prepared_labels.push_back("prepared." + std::to_string(i));
    for (std::size_t i = 0; i < problem.lemmas.size(); ++i) {
      prepared_clauses.push_back(problem.lemmas[i].clause);
      prepared_labels.push_back("lemma." + std::to_string(i));
    }
    closing = solve_(prepared_clauses, bindings.size(), 0);
    conditionals();
  }
  for (int assertion : assertions) {
    const auto label = terms.prefix() + "a" + std::to_string(assumptions.size());
    assertion_ids.push_back(clauses.size());
    assumptions.insert(add({assertion}, "", {}, label,
                           "(assume " + label + " " + terms.literal(assertion) + ")\n"));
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
  if (prepared)
    for (const auto& pivot : problem.preprocessing.conditional_pivots()) {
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
    const int x = terms.lower(manager, path[0]);
    const int y = terms.lower(manager, path[1]);
    const int z = terms.lower(manager, path[2]);
    Clause implication{-terms.intern("=", {x, y}, false), -terms.intern("=", {y, z}, false),
                       terms.intern("=", {x, z}, false)};
    if (chains.insert(implication).second) add(implication, "eq_transitive");
  }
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
  if (prepared || early) solved_atom_bridges();
  if (!prepared) {
    for (std::size_t i = 0; i < problem.lemmas.size(); ++i) {
      const auto clause = native_literals(i);
      native.emplace(add(clause, "", {}, "lemma." + std::to_string(i)), i);
    }
  }
  for (int i = 1; i < terms.size(); ++i) boolean(i);
  orders();
  std::set<std::size_t> used;
  std::ostringstream suffix;
  if (!prepared) {
    auto trace = solve_(clauses, terms.atoms().size(), 0);
    for (auto id : trace.input_ids) used.insert(id - 1);
    trace.write(suffix, labels, terms.atoms(), "r");
  } else {
    bool started = false;
    const auto common = clauses.size();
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
      const auto local = solve_(clauses, terms.atoms().size(), common);
      for (auto dep : local.input_ids)
        if (dep <= common) used.insert(dep - 1);
      local.write(suffix, labels, terms.atoms(), label + ".r");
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
  auto proof = selected(used) + suffix.str();
  return terms.definitions(proof) + proof;
}
}  // namespace

std::string construct_alethe(const AletheProblem& problem, const core::TermManager& manager,
                             const AletheSolve& solve, bool prepared, AletheReplayCounts* counts) {
  return Replay(problem, manager, solve, counts).build(prepared);
}
}  // namespace primo::smt
