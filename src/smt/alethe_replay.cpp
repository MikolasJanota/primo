#include "smt/alethe_replay.hpp"

#include <algorithm>
#include <cstdlib>
#include <map>
#include <ranges>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <utility>
#include <variant>
#include <vector>

#include "smt/alethe_lemma.hpp"
#include "smt/alethe_lrat.hpp"
#include "smt/alethe_problem.hpp"
#include "smt/alethe_terms.hpp"
#include "smtlib/ast.hpp"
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

  void boolean(int id);
  void real_ite(int id, const Clause& args);
  void orders();
  void conditionals();
  int branch(int atom, int conditional, int child);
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
  const int eq = terms.intern("=", {conditional, arm}, false);
  const auto tag = terms.prefix() + "branch" + std::to_string(atom) + "_" + std::to_string(arm);
  std::ostringstream out;
  out << "(anchor :step " << tag << ")\n(assume " << tag << ".a " << terms.literal(eq) << ")\n";
  std::map<int, std::pair<int, std::string>> replaced{{conditional, {arm, tag + ".a"}}};
  std::vector<std::pair<int, bool>> stack{{atom, false}};
  while (!stack.empty()) {
    const auto [i, visited] = stack.back();
    stack.pop_back();
    if (replaced.contains(i)) continue;
    const auto n = terms.node(i);
    if (n.op == "ite" || n.children.empty()) {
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
  const auto other = replaced.at(atom).first;
  const int equiv = terms.intern("=", {atom, other}, false);
  out << "(step " << tag << " (cl (not " << terms.literal(eq) << ") " << terms.literal(equiv)
      << ") :rule subproof :discharge (" << tag << ".a))\n";
  add({-eq, equiv}, "", {}, tag, out.str());
  return other;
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
  const int last = terms.size();
  for (int i = 1; i < last; ++i) {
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

std::string Replay::selected(const std::set<std::size_t>& ids) {
  std::string head, body;
  for (auto id : ids) {
    if (assumptions.contains(id))
      head += lines.at(id);
    else if (native.contains(id))
      body += render_native(native.at(id), labels.at(id));
    else
      body += lines.at(id);
  }
  return head + body;
}

std::string Replay::build(bool prepared) {
  std::vector<Clause> prepared_clauses;
  Clause bindings;
  std::vector<std::string> prepared_atoms, prepared_labels;
  AletheLratSlice closing;
  if (prepared) {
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
    assumptions.insert(add({assertion}, "", {}, label,
                           "(assume " + label + " " + terms.literal(assertion) + ")\n"));
  }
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
    for (auto id : closing.input_ids) {
      if (id > problem.clauses.size()) continue;
      if (counts_) ++counts_->justified_prepared_clauses;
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
