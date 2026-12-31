#include "smt/alethe_symmetry.hpp"

#include <array>
#include <cstddef>
#include <cstdlib>
#include <map>
#include <ostream>
#include <sstream>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "core/symbol_table.hpp"
#include "core/term.hpp"
#include "core/term_manager.hpp"
#include "smt/alethe_lemma.hpp"
#include "smt/alethe_lrat.hpp"
#include "smt/alethe_problem.hpp"
#include "smt/alethe_replay.hpp"
#include "smt/check_sat.hpp"
#include "smt/cnf_export.hpp"
#include "smt/frontend.hpp"
#include "smt/preprocessing.hpp"
#include "smt/solver_error.hpp"
#include "smt/solver_session.hpp"
#include "smtlib/ast.hpp"
#include "smtlib/commands.hpp"
#include "smtlib/conflict_spool.hpp"
#include "smtlib/parser.hpp"
#include "smtlib/term_printer.hpp"

namespace primo::smt {
namespace {
using core::TermId;
using core::TermKind;
using std::string;

void require_pattern(bool ok) {
  if (!ok) throw UnsupportedInput("expected a single symmetric two-value QF_UF exclusion");
}

string neg(const string& x) { return "(not " + x + ")"; }
string eq(const string& x, const string& y) { return "(= " + x + " " + y + ")"; }

// See "Producing a two-value exclusion proof" in the Alethe coverage note.
// The same formula constructors serve the binder and its two substitutions.
struct Branch {
  string p, q;
  string choice = "(or " + p + " " + q + ")";
  string implication = "(=> " + p + " " + q + ")";
  string guard = "(and " + choice + " " + implication + ")";
  string body = "(=> " + guard + " " + q + ")";
};

class Proof {
 public:
  std::ostringstream out;

  void step(const string& id, const string& clause, const string& rule, const string& premises = {},
            const string& args = {}) {
    out << "(step " << id << " (cl " << clause << ") :rule " << rule;
    if (!premises.empty()) out << " :premises (" << premises << ")";
    if (!args.empty()) out << " :args (" << args << ")";
    out << ")\n";
  }

  void bind(const string& prefix) {
    const Branch b{prefix + "p", prefix + "q"};
    const string params = "((" + b.p + " Bool) (" + b.q + " Bool))";
    out << "(anchor :step gen :args " << params << ")\n";
    step("s1", neg(b.guard) + " " + b.choice, "and_pos", {}, "0");
    step("s2", neg(b.guard) + " " + b.implication, "and_pos", {}, "1");
    step("s3", neg(b.choice) + " " + b.p + " " + b.q, "or_pos");
    step("s4", neg(b.implication) + " " + neg(b.p) + " " + b.q, "implies_pos");
    step("s5", neg(b.guard) + " " + b.q, "resolution", "s1 s3 s4 s2");
    step("s6", b.body + " " + b.guard, "implies_neg1");
    step("s7", b.body + " " + neg(b.q), "implies_neg2");
    step("s8", b.body, "resolution", "s5 s6 s7");
    const auto fact = eq(b.body, "true");
    step("s9", eq(fact, b.body), "equiv_simplify");
    step("s10", fact + " " + neg(b.body), "equiv2", "s9");
    step("s11", fact, "resolution", "s10 s8");
    universal_ = "(forall " + params + " " + b.body + ")";
    const string trivial = "(forall " + params + " true)";
    step("gen", eq(universal_, trivial), "bind");
    step("tr", eq(trivial, "true"), "qnt_simplify");
    step("eq", eq(universal_, "true"), "trans", "gen tr");
    step("ut", universal_ + " (not true)", "equiv2", "eq");
    step("truth", "true", "true");
    step("lemma", universal_, "resolution", "ut truth");
  }

  void apply(const string& i, const Branch& b, std::size_t projection) {
    const string pair = neg(universal_) + " " + b.body;
    step("i" + i, "(or " + pair + ")", "forall_inst", {}, b.p + " " + b.q);
    step("j" + i, pair, "or", "i" + i);
    step("l" + i, b.body, "resolution", "j" + i + " lemma");
    step("m" + i, neg(b.guard) + " " + b.q, "implies", "l" + i);
    step("n" + i, b.implication, "and", "directions", std::to_string(projection));
    step("d" + i, b.guard + " " + neg(b.choice) + " " + neg(b.implication), "and_neg");
    step("u" + i, b.choice + " " + neg(b.p), "or_neg", {}, "0");
    step("v" + i, b.choice + " " + neg(b.q), "or_neg", {}, "1");
    step("a" + i, b.choice, "resolution", "dis u" + i + " v" + i);
    step("e" + i, b.q, "resolution", "m" + i + " d" + i + " a" + i + " n" + i);
  }

 private:
  string universal_;
};

// See "Lifting the restricted SAT refutation" in the Alethe coverage note.
// Each consecutive triple names the two domain literals and the consequence.
using Words = std::vector<string>;
string join(const Words& xs) {
  string s;
  for (const auto& x : xs) {
    if (!s.empty()) s += ' ';
    s += x;
  }
  return s;
}
string conjunction(const Words& xs) { return "(and " + join(xs) + ")"; }
string arrow(const string& a, const string& b) { return "(=> " + a + " " + b + ")"; }

struct Selection {
  std::size_t kept, forward;
};
struct Statement {
  Words parts;
  string guard, goal, body;
  Statement(const Words& args, const std::vector<Selection>& rows, std::size_t restricted) {
    Words goals;
    for (std::size_t i = 0; i < rows.size(); ++i) {
      const auto base = 3 * i;
      const string& p = args[base + rows[i].kept];
      const string& q = args[base + 1 - rows[i].kept];
      const string& r = args[base + 2];
      parts.push_back("(or " + args[base] + " " + args[base + 1] + ")");
      parts.push_back(arrow(p, r));
      parts.push_back(i < restricted ? neg(q) : arrow(q, r));
      goals.push_back(r);
    }
    guard = conjunction(parts);
    goal = conjunction(goals);
    body = arrow(guard, goal);
  }
};

// See certificate-symmetry.md. Each binder owns one guard assumption.
// Resolve under that guard and discharge it before closing the binder.
class NestedProof : public Proof {
  std::vector<Selection> rows_;
  Words ground_;
  string previous_, lemma_;
  std::size_t serial_ = 0;

  string emit(const string& clause, const string& rule, const Words& parents = {},
              const string& args = {}) {
    string id = string("s") + std::to_string(++serial_);
    step(id, clause, rule, join(parents), args);
    return id;
  }
  string guard_label_;
  string project(const Statement& s, std::size_t i) {
    return emit(s.parts[i], "and", {guard_label_}, std::to_string(i));
  }
  string combine(const Statement& s) {
    Words clause{s.guard};
    for (const auto& part : s.parts) clause.push_back(neg(part));
    return emit(join(clause), "and_neg");
  }
  void branch(const Words& args, const Statement& s, const AletheSolve& solve) {
    struct Lift {
      string id;
      bool goal;
    };
    std::map<std::size_t, Lift> labels;
    std::vector<std::vector<int>> cnf;
    std::vector<int> denied;
    auto add = [&](std::vector<int> c, string label, bool goal = false) {
      cnf.push_back(std::move(c));
      labels.emplace(cnf.size(), Lift{std::move(label), goal});
    };
    Words last{s.goal};
    for (std::size_t i = 0; i < rows_.size(); ++i) {
      const auto b = 3 * i, p = b + rows_[i].kept, q = b + 1 - rows_[i].kept;
      const int x = static_cast<int>(b) + 1, r = x + 2;
      const string domain = args[b] + " " + args[b + 1];
      string d = emit(neg(s.parts[b]) + " " + domain, "or_pos");
      add({x, x + 1}, emit(domain, "resolution", {d, project(s, b)}));
      string impl = neg(args[p]) + " " + args[b + 2];
      string a = emit(neg(s.parts[b + 1]) + " " + impl, "implies_pos");
      add({-static_cast<int>(p + 1), r}, emit(impl, "resolution", {a, project(s, b + 1)}));
      add({-static_cast<int>(q + 1)}, project(s, b + 2));
      denied.push_back(-r);
      last.push_back(neg(args[b + 2]));
    }
    add(denied, emit(join(last), "and_neg"), true);
    auto trace = solve(cnf, args.size(), 0);
    require_pattern(!trace.steps.empty());
    Lift result{};
    for (const auto& row : trace.steps) {
      require_pattern(row.rule == AletheResolution::Rule::Resolution && row.parents.size() > 1);
      Words premises, clause;
      result = {};
      for (auto it = row.parents.rbegin(); it != row.parents.rend(); ++it) {
        const auto& link = labels.at(*it);
        result.goal |= link.goal;
        premises.push_back(link.id);
      }
      if (result.goal) clause.push_back(s.goal);
      for (int lit : row.clause) {
        const auto& x = args.at(static_cast<std::size_t>(std::abs(lit)) - 1);
        clause.push_back(lit < 0 ? neg(x) : x);
      }
      result.id = emit(join(clause), "resolution", premises);
      require_pattern(labels.emplace(row.id, result).second);
    }
    require_pattern(trace.steps.back().clause.empty() && result.goal);
  }
  string instantiate(const Words& args, const Statement& old) {
    string pair = neg(previous_) + " " + old.body;
    string instance = emit("(or " + pair + ")", "forall_inst", {}, join(args));
    string opened = emit(pair, "or", {instance});
    string law = emit(old.body, "resolution", {opened, lemma_});
    return emit(neg(old.guard) + " " + old.goal, "implies", {law});
  }
  void discharge(const Words& args, const Statement& s, std::size_t row) {
    const auto b = 3 * row;
    Words shared;
    for (std::size_t j = 0; j < args.size(); ++j) shared.push_back(project(s, j));
    string bottom = emit("(not false)", "false");
    Words split{shared[b]};
    for (std::size_t i = 0; i < 2; i++) {
      Words sub = args;
      const auto& selected = args[b + (i == 0 ? rows_[row].kept : 1 - rows_[row].kept)];
      sub[b + rows_[row].kept] = selected;
      sub[b + 1 - rows_[row].kept] = "false";
      Statement old(sub, rows_, row + 1);
      Words links{instantiate(sub, old), combine(old)};
      for (std::size_t j = 0; j < args.size(); ++j) {
        if (j == b)
          links.push_back(emit(old.parts[b] + " " + neg(selected), "or_neg", {},
                               std::to_string(rows_[row].kept)));
        else if (j == b + 1)
          links.push_back(shared[b + 1 + i]);
        else if (j == b + 2)
          links.push_back(bottom);
        else
          links.push_back(shared[j]);
      }
      split.push_back(emit(s.goal + " " + neg(selected), "resolution", links));
    }
    string open = emit(neg(s.parts[b]) + " " + args[b] + " " + args[b + 1], "or_pos");
    split[0] = emit(args[b] + " " + args[b + 1], "resolution", {open, shared[b]});
    emit(s.goal, "resolution", split);
  }

  void close(const string& anchor, const string& params, const Statement& s,
             const string& implication) {
    const string& body = s.body;
    auto a = emit(body + " " + s.guard, "implies_neg1");
    auto b = emit(body + " " + neg(s.goal), "implies_neg2");
    auto fact = emit(body, "resolution", {implication, a, b});
    auto e = eq(body, "true");
    auto simp = emit(eq(e, body), "equiv_simplify");
    auto link = emit(e + " " + neg(body), "equiv2", {simp});
    emit(e, "resolution", {link, fact});
    previous_ = "(forall " + params + " " + body + ")";
    const string trivial = "(forall " + params + " true)";
    step(anchor, eq(previous_, trivial), "bind");
    auto t = emit(eq(trivial, "true"), "qnt_simplify");
    auto u = emit(eq(previous_, "true"), "trans", {anchor, t});
    auto v = emit(previous_ + " (not true)", "equiv2", {u});
    lemma_ = emit(previous_, "resolution", {v, emit("true", "true")});
  }

 public:
  string construct(const core::TermManager& terms, TermId root,
                   const UfSymmetryBreakingResult& result, const std::unordered_set<string>& names,
                   const AletheSolve& solve) {
    auto children = [&](TermId id, TermKind kind, std::size_t arity) -> const auto& {
      const auto& t = terms.get(id);
      require_pattern(t.kind == kind && t.children.size() == arity);
      return t.children;
    };
    const auto n = result.constraints.size();
    require_pattern(n >= 2 && n <= 16 && result.accepted_sets == n && result.values == 2 * n &&
                    result.terms == n);
    const auto& input = children(root, TermKind::And, 2);
    const auto& groups = children(input[0], TermKind::And, n);
    const auto& goals = children(children(input[1], TermKind::Not, 1)[0], TermKind::And, n);
    std::map<TermId, TermId> exclusions;
    for (auto c : result.constraints) {
      const auto& e = children(children(c, TermKind::Not, 1)[0], TermKind::Equality, 2);
      require_pattern(exclusions.emplace(e[0], e[1]).second);
    }
    std::unordered_set<TermId> used;
    auto print = [&](TermId t) { return smtlib::print_term(terms, t); };
    for (std::size_t i = 0; i < n; ++i) {
      const auto& row = children(groups[i], TermKind::And, 2);
      const auto& facts = children(row[0], TermKind::And, 2);
      const auto& d = children(facts[0], TermKind::Or, 2);
      const auto& arrows = children(facts[1], TermKind::And, 2);
      const auto& lhs = children(d[0], TermKind::Equality, 2);
      const auto& rhs = children(d[1], TermKind::Equality, 2);
      const auto& diff = children(children(row[1], TermKind::Not, 1)[0], TermKind::Equality, 2);
      const auto& goal = children(goals[i], TermKind::Equality, 2);
      const TermId t = lhs[1];
      require_pattern(
          rhs[1] == t && goal[0] == t && exclusions.contains(t) &&
          ((diff[0] == lhs[0] && diff[1] == rhs[0]) || (diff[0] == rhs[0] && diff[1] == lhs[0])));
      for (auto id : {lhs[0], rhs[0], t, goal[1]})
        require_pattern(terms.get(id).kind == TermKind::Constant && used.insert(id).second);
      const auto blocked = exclusions.at(t);
      require_pattern(blocked == lhs[0] || blocked == rhs[0]);
      const std::size_t keep = blocked == lhs[0] ? 1 : 0;
      const std::size_t forward = children(arrows[0], TermKind::Implies, 2)[0] == d[keep] ? 0 : 1;
      for (std::size_t j = 0; j < 2; ++j) {
        const auto& implication = children(arrows[j], TermKind::Implies, 2);
        require_pattern(implication[0] == d[j == forward ? keep : 1 - keep] &&
                        implication[1] == goals[i]);
      }
      rows_.push_back({keep, forward});
      for (auto id : {d[0], d[1], goals[i]}) ground_.push_back(print(id));
    }
    out << "(assume input0 " << print(root) << ")\n";
    string prefix = "primo!";
    for (const auto& name : names)
      if (name.starts_with(prefix)) {
        while (prefix.size() < name.size() && name[prefix.size()] == '!') prefix += '!';
        prefix += '!';
      }
    for (std::size_t level = n;; --level) {
      Words args, binders;
      for (std::size_t j = 0; j < ground_.size(); ++j) {
        args.push_back(prefix + std::to_string(level) + "x" + std::to_string(j));
        binders.push_back("(" + args.back() + " Bool)");
      }
      string params = "(" + join(binders) + ")", anchor = "bind" + std::to_string(level);
      out << "(anchor :step " << anchor << " :args " << params << ")\n";
      Statement s(args, rows_, level);
      const string implication = "local" + std::to_string(level);
      guard_label_ = "guard" + std::to_string(level);
      out << "(anchor :step " << implication << ")\n(assume " << guard_label_ << " " << s.guard
          << ")\n";
      if (level == n)
        branch(args, s, solve);
      else
        discharge(args, s, level);
      out << "(step " << implication << " (cl " << neg(s.guard) << " " << s.goal
          << ") :rule subproof :discharge (" << guard_label_ << "))\n";
      close(anchor, params, s, implication);
      if (!level) break;
    }
    Statement goal(ground_, rows_, 0);
    Words links{instantiate(ground_, goal), combine(goal)};
    auto projection = [&](const string& label, TermId id, std::size_t i) {
      return emit(print(id), "and", {label}, std::to_string(i));
    };
    auto all = projection("input0", input[0], 0);
    for (std::size_t i = 0; i < n; ++i) {
      const auto& row = terms.get(groups[i]).children;
      const auto& facts = terms.get(row[0]).children;
      const auto& arrows = terms.get(facts[1]).children;
      auto group = projection(all, groups[i], i);
      auto pair = projection(group, row[0], 0);
      links.push_back(projection(pair, facts[0], 0));
      auto arr = projection(pair, facts[1], 1);
      for (auto j : {rows_[i].forward, 1 - rows_[i].forward})
        links.push_back(projection(arr, arrows[j], j));
    }
    links.push_back(projection("input0", input[1], 1));
    emit("", "resolution", links);
    return out.str();
  }
};

}  // namespace

// docs/leads/uf-symmetry-composition.md, restricted refutation boundary.
CheckSatResult collect_restricted_uf(Frontend& frontend, std::vector<TermId> assertions,
                                     bool precedence, const AletheSolve& solve,
                                     RestrictedUfProof& proof) {
  proof = {};
  if (frontend.logic() != "QF_UF" || !frontend.saw_check_sat())
    throw UnsupportedInput("expected a complete QF_UF query");
  auto& terms = frontend.terms();
  RestrictedUfProof candidate;
  candidate.symmetry = UfSymmetryBreaker(terms).break_symmetries(
      assertions, {.value_precedence = precedence, .record_proof = true});
  const auto& constraints = candidate.symmetry.constraints;
  candidate.roots = assertions;
  assertions.insert(assertions.end(), constraints.begin(), constraints.end());
  for (const auto& group : candidate.symmetry.proof.value())
    for (const auto& entry : group.restrictions)
      if (entry.emitted) candidate.roots.push_back(entry.formula);
  AletheProblem problem;
  smtlib::ConflictSpool spool(false, smtlib::ConflictFormat::QfUfV1);
  CnfConflictCollector collector(terms, spool, ExportCnfReduction::None, false, ExportCnfTheory::Uf,
                                 &problem);
  CheckSatOptions options;
  options.preprocessing_mode = PreprocessingMode::Off;
  options.uf_symmetry_breaking = false;
  const auto outcome =
      check_sat_frontend_export_once(frontend, std::move(assertions), options, collector);
  if (outcome.result != CheckSatResult::Unsat) return outcome.result;

  candidate.bindings = std::move(problem.bindings);
  candidate.input_count = problem.clauses.size();
  candidate.clauses = std::move(problem.clauses);
  for (auto& clause : problem.uf_conflicts) candidate.clauses.push_back(std::move(clause));
  candidate.slice = solve(candidate.clauses, candidate.bindings.size(), 0);
  std::size_t fresh = 0;
  for (const auto& group : candidate.symmetry.proof.value()) {
    for (auto value : group.values) {
      if (candidate.names.contains(value)) continue;
      const auto& node = terms.get(value);
      if (node.kind != TermKind::Constant || node.sort == terms.symbols().bool_sort())
        throw UnsupportedInput("expected interchangeable object constants");
      string name;
      do {
        name = "primo!value" + std::to_string(fresh++);
      } while (terms.symbols().lookup_symbol(name) || terms.symbols().lookup_sort(name));
      candidate.parameters.push_back(value);
      candidate.names.emplace(value, std::move(name));
    }
  }
  AletheEqualityWriter writer(terms, candidate.names);
  std::ostringstream out;
  for (auto id : candidate.slice.input_ids) {
    if (!id || id > candidate.clauses.size()) throw UnsupportedInput("bad restricted input ID");
    if (id <= candidate.input_count) continue;
    std::vector<std::pair<TermId, bool>> facts;
    for (int lit : candidate.clauses.at(id - 1))
      facts.emplace_back(candidate.bindings.at(static_cast<std::size_t>(std::abs(lit) - 1)),
                         lit > 0);
    if (!writer.write(out, id, facts, {})) throw UnsupportedInput("incomplete UF explanation");
  }
  candidate.explanations = std::move(out).str();
  proof = std::move(candidate);
  return outcome.result;
}

namespace {
using Names = std::unordered_map<TermId, string>;

// See "Clause-level discharge checklist" in the UF symmetry composition note.
// Only proof labels cross a scope boundary, and only after discharge or bind.
class Exchange {
 public:
  Exchange(const core::TermManager& manager, const RestrictedUfProof& proof,
           std::ostringstream& out, string universal)
      : terms_(manager), proof_(proof), out_(out), universal_(std::move(universal)) {}

  string run() {
    for (const auto& group : proof_.symmetry.proof.value()) {
      for (const auto& entry : group.restrictions) {
        if (!entry.emitted) throw UnsupportedInput("duplicate restriction in exchange");
        entries_.emplace_back(&group, &entry);
      }
    }
    if (entries_.size() >= proof_.roots.size()) throw UnsupportedInput("empty UF source");
    const auto source = proof_.roots.size() - entries_.size();
    for (std::size_t i = 0; i < entries_.size(); ++i)
      if (entries_[i].second->formula != proof_.roots.at(source + i))
        throw UnsupportedInput("unsorted restriction prefix");
    for (auto n = entries_.size(); n > 0; --n) discharge(source + n - 1, n - 1);
    Names original;
    std::ostringstream prefix;
    const bool projected = proof_.projected_source != core::kInvalidTermId;
    if (projected) source_bridge(prefix, source);
    std::vector<string> assumptions;
    for (std::size_t i = 0; i < source; ++i) {
      const auto name = fresh();
      if (projected) {
        prefix << "(step " << name << " (cl " << text(proof_.roots[i], original)
               << ") :rule and :premises (normalized) :args (" << i << "))\n";
      } else
        prefix << "(assume " << name << ' ' << text(proof_.roots[i], original) << ")\n";
      assumptions.push_back(name);
    }
    contradict(source, original, assumptions);
    return std::move(prefix).str();
  }

 private:
  // certificate-symmetry.md. Only the leading comparison changes spelling.
  // Each original clause is derived from the resulting unit by position.
  void source_bridge(std::ostream& out, std::size_t source) const {
    const auto& root = terms_.get(proof_.projected_source);
    require_pattern(root.kind == TermKind::And && root.children.size() == source && source >= 2);
    const auto& first = terms_.get(root.children.front());
    require_pattern(first.kind == TermKind::Not);
    const auto& comparison = terms_.get(first.children.at(0));
    require_pattern(comparison.kind == TermKind::Equality && comparison.children.size() == 2);
    const auto distinct = "(distinct " + text(comparison.children[0], {}) + " " +
                          text(comparison.children[1], {}) + ")";
    string before = "(and " + distinct;
    for (std::size_t i = 0; i < source; i++) {
      require_pattern(root.children[i] == proof_.roots[i]);
      if (i) before += " " + text(root.children[i], {});
    }
    before += ")";
    const auto after = text(proof_.projected_source, {});
    out << "(assume source " << before << ")\n"
        << "(step cmp (cl " << eq(distinct, text(root.children.front(), {}))
        << ") :rule distinct_elim)\n"
        << "(step rewrite (cl " << eq(before, after) << ") :rule cong :premises (cmp))\n"
        << "(step bridge (cl " << neg(before) << " " << after
        << ") :rule equiv1 :premises (rewrite))\n"
        << "(step normalized (cl " << after << ") :rule resolution :premises (source bridge))\n";
  }
  string fresh() { return "exchange." + std::to_string(next_++); }
  string text(TermId id, const Names& names) const {
    std::ostringstream out;
    smtlib::print_ground_term(out, terms_, id, &names);
    return std::move(out).str();
  }
  string step(const string& clause, const string& rule, const std::vector<string>& refs = {},
              const string& args = {}, string name = {}) {
    if (name.empty()) name = fresh();
    out_ << "(step " << name << " (cl " << clause << ") :rule " << rule;
    if (!refs.empty()) {
      out_ << (rule == "subproof" ? " :discharge (" : " :premises (");
      for (const auto& ref : refs) out_ << ' ' << ref;
      out_ << ')';
    }
    if (!args.empty()) out_ << " :args (" << args << ')';
    out_ << ")\n";
    return name;
  }
  string conjunction(std::size_t size, const Names& names) const {
    string result = "(and";
    for (std::size_t i = 0; i < size; ++i) result += " " + text(proof_.roots[i], names);
    return result + ")";
  }
  // Resolve the negated conjunction against a prefix of its positive units.
  string contradict(std::size_t size, const Names& names, const std::vector<string>& units) {
    string args;
    for (auto value : proof_.parameters) args += " " + text(value, names);
    const auto guard = conjunction(size, names);
    const string pair = neg(universal_) + " " + neg(guard);
    const auto instance = step("(or " + pair + ")", "forall_inst", {}, args);
    const auto open = step(pair, "or", {instance});
    const auto denied = step(neg(guard), "resolution", {open, lemma_});
    string clause = guard;
    for (std::size_t i = 0; i < size; ++i) clause += " " + neg(text(proof_.roots[i], names));
    std::vector<string> refs{step(clause, "and_neg"), denied};
    refs.insert(refs.end(), units.begin(), units.end());
    return step(units.size() == size ? "" : neg(text(proof_.roots[size - 1], names)), "resolution",
                refs);
  }
  string close(const string& assumption, const string& guard, const string& anchor) {
    const auto end = step(neg(guard) + " false", "subproof", {assumption}, {}, anchor);
    const auto f = step("(not false)", "false");
    return step(neg(guard), "resolution", {end, f});
  }
  void bind(const string& params, const string& anchor, const string& body, const string& unit) {
    const auto fact = eq(body, "true");
    const auto simp = step(eq(fact, body), "equiv_simplify");
    const auto link = step(fact + " " + neg(body), "equiv2", {simp});
    step(fact, "resolution", {link, unit});
    universal_ = "(forall " + params + " " + body + ")";
    const auto trivial = "(forall " + params + " true)";
    step(eq(universal_, trivial), "bind", {}, {}, anchor);
    const auto t = step(eq(trivial, "true"), "qnt_simplify");
    const auto u = step(eq(universal_, "true"), "trans", {anchor, t});
    const auto v = step(universal_ + " (not true)", "equiv2", {u});
    lemma_ = step(universal_, "resolution", {v, step("true", "true")});
  }

  // Recover a permuted input from the conjunction as a whole.
  string image(TermId root, const Names& renamed, const std::map<string, string>& known) {
    const auto target = text(root, renamed);
    if (auto it = known.find(target); it != known.end()) return it->second;
    const auto& node = terms_.get(root);
    const bool negative = node.kind == TermKind::Not;
    const auto& atom = negative ? terms_.get(node.children.at(0)) : node;
    if (atom.kind == TermKind::Equality) {
      auto reverse = eq(text(atom.children.at(1), renamed), text(atom.children.at(0), renamed));
      if (negative) reverse = neg(reverse);
      if (auto it = known.find(reverse); it != known.end())
        return step(target, negative ? "not_symm" : "symm", {it->second});
    }
    if (node.kind == TermKind::Or) {
      std::map<string, std::size_t> positions;
      for (std::size_t i = 0; i < node.children.size(); ++i)
        positions.emplace(text(node.children[i], renamed), i);
      if (positions.size() != node.children.size()) throw UnsupportedInput("duplicate disjunct");
      for (auto other : proof_.roots) {
        const auto& candidate = terms_.get(other);
        if (candidate.kind != TermKind::Or || candidate.children.size() != positions.size())
          continue;
        const auto found = known.find(text(other, names_));
        if (found == known.end()) continue;
        std::vector<string> children;
        string clause;
        for (auto child : candidate.children) {
          auto value = text(child, names_);
          if (!positions.contains(value)) break;
          clause += " " + value;
          children.push_back(std::move(value));
        }
        if (children.size() != positions.size()) continue;
        std::vector<string> refs{step(clause, "or", {found->second})};
        for (const auto& child : children)
          refs.push_back(
              step(target + " " + neg(child), "or_neg", {}, std::to_string(positions.at(child))));
        return step(target, "resolution", refs);
      }
    }
    throw UnsupportedInput("unsupported permutation image of UF premise");
  }

  void discharge(std::size_t size, std::size_t index);
  const core::TermManager& terms_;
  const RestrictedUfProof& proof_;
  std::ostringstream& out_;
  std::vector<std::pair<const UfSymmetryGroupProof*, const UfSymmetryRestriction*>> entries_;
  Names names_;
  string universal_, lemma_ = "schema.closed";
  std::size_t next_ = 0;
};
void Exchange::discharge(std::size_t size, std::size_t index) {
  const auto& [group, entry] = entries_.at(index);
  const auto i = entry->row, j = entry->value;
  names_.clear();
  string params = "(";
  for (auto value : proof_.parameters) {
    string name;
    do {
      name = "primo!" + fresh();
    } while (terms_.symbols().lookup_symbol(name) || terms_.symbols().lookup_sort(name));
    names_.emplace(value, name);
    params +=
        " (" + name + " " + smtlib::print_sort(terms_.symbols(), terms_.get(value).sort) + ")";
  }
  params += ")";
  Names swapped = names_;
  std::swap(swapped.at(group->values.at(j - 1)), swapped.at(group->values.at(j)));
  const auto anchor = fresh(), scope = fresh(), h = fresh(), guard = conjunction(size, names_);
  out_ << "(anchor :step " << anchor << " :args " << params << ")\n"
       << "(anchor :step " << scope << ")\n(assume " << h << ' ' << guard << ")\n";
  std::vector<string> units;
  std::map<string, string> known;
  for (std::size_t k = 0; k < size; ++k) {
    const auto formula = text(proof_.roots[k], names_);
    units.push_back(step(formula, "and", {h}, std::to_string(k)));
    known.emplace(formula, units.back());
  }
  const auto failed = contradict(size + 1, names_, units);
  const auto value = [&](std::size_t a) { return names_.at(group->values.at(a)); };
  const auto at = [&](std::size_t row, std::size_t col) {
    return eq(text(group->fixed_terms.at(row), names_), value(col));
  };
  const auto positive = at(i, j);
  auto dn = entry->guarded ? step(neg(neg(positive)), "not_or", {failed}, "0") : failed;
  const auto eliminate = step(neg(neg(neg(positive))) + " " + positive, "not_not");
  const auto hit = step(positive, "resolution", {dn, eliminate});
  // The failure excludes both labels on every earlier row.
  for (std::size_t k = 0; k < i; ++k) {
    const auto low = neg(at(k, j - 1)), high = neg(at(k, j));
    if (entry->guarded) known[low] = step(low, "not_or", {failed}, std::to_string(k + 1));
    if (!known.contains(low)) throw UnsupportedInput("missing predecessor exclusion");
    if (known.contains(high)) continue;
    string clause = high;
    std::vector<string> refs;
    for (std::size_t r = 0; r < k; ++r) {
      clause += " " + at(r, j - 1);
      refs.push_back(known.at(neg(at(r, j - 1))));
    }
    const auto premise = known.find("(or " + clause + ")");
    if (premise == known.end()) throw UnsupportedInput("missing earlier guard");
    refs.insert(refs.begin(), step(clause, "or", {premise->second}));
    known[high] = step(high, "resolution", refs);
  }
  const auto distinct = neg(eq(value(j - 1), value(j)));
  auto neq =
      image(group->disequalities.at((j - 1) * (2 * group->values.size() - j) / 2), names_, known);
  if (!known.contains(distinct)) neq = step(distinct, "not_symm", {neq});
  const auto pred = at(i, j - 1), local = fresh(), assumption = fresh();
  out_ << "(anchor :step " << local << ")\n(assume " << assumption << ' ' << pred << ")\n";
  const auto reverse =
      step(eq(value(j - 1), text(group->fixed_terms.at(i), names_)), "symm", {assumption});
  const auto clash = step(eq(value(j - 1), value(j)), "trans", {reverse, hit});
  step("", "resolution", {clash, neq});
  known[neg(pred)] = close(assumption, pred, local);

  std::vector<string> exchanged;
  const auto source = size - index;
  for (std::size_t n = 0; n <= size; ++n) {
    const auto root = proof_.roots.at(n);
    if (n < source || entries_.at(n - source).first != group) {
      exchanged.push_back(image(root, swapped, known));
      continue;
    }
    const auto& prev = *entries_[n - source].second;
    const auto target = text(root, swapped);
    if (auto found = known.find(target); found != known.end()) {
      exchanged.push_back(found->second);
      continue;
    }
    if (!prev.guarded) throw UnsupportedInput("missing swapped exclusion");
    const auto test =
        eq(text(group->fixed_terms.at(prev.row), names_), swapped.at(group->values.at(prev.value)));
    const auto absent = neg(test);
    if (!known.contains(absent)) {
      string clause = absent;
      std::vector<string> refs;
      for (std::size_t k = 0; k < prev.row; ++k) {
        const auto old = at(k, prev.value - 1);
        clause += " " + old;
        refs.push_back(known.at(neg(old)));
      }
      refs.insert(refs.begin(), step(clause, "or", {units.at(n)}));
      known[absent] = step(absent, "resolution", refs);
    }
    const auto intro = step(target + " " + neg(absent), "or_neg", {}, "0");
    exchanged.push_back(step(target, "resolution", {intro, known.at(absent)}));
  }
  contradict(size + 1, swapped, exchanged);
  const auto unit = close(h, guard, scope);
  bind(params, anchor, neg(guard), unit);
}
}  // namespace

// See "Checking a restricted clause slice" in the symmetry composition note.
std::string render_restricted_uf(const core::TermManager& terms, const RestrictedUfProof& proof,
                                 bool discharge) {
  if (proof.roots.size() < 2 || proof.slice.steps.empty() ||
      !proof.slice.steps.back().clause.empty())
    throw UnsupportedInput("missing restricted contradiction");
  const auto print = [&](TermId id) {
    std::ostringstream text;
    smtlib::print_ground_term(text, terms, id, &proof.names);
    return std::move(text).str();
  };
  std::vector<string> atoms, labels(proof.clauses.size());
  std::map<TermId, int> variables;
  for (auto term : proof.bindings) {
    atoms.push_back(print(term));
    variables.emplace(term, static_cast<int>(atoms.size()));
  }
  const auto literal = [&](TermId id) {
    const auto& term = terms.get(id);
    const bool negative = term.kind == TermKind::Not;
    const auto found = variables.find(negative ? term.children.at(0) : id);
    if (found == variables.end()) return 0;
    return negative ? -found->second : found->second;
  };
  struct Projection {
    std::size_t index;
    string rule;
  };
  std::map<std::vector<int>, Projection> projections;
  std::ostringstream guard;
  guard << "(and";
  for (std::size_t i = 0; i < proof.roots.size(); ++i) {
    const auto root = proof.roots[i];
    guard << ' ' << print(root);
    const auto& term = terms.get(root);
    std::vector<int> clause;
    string rule;
    if (term.kind == TermKind::Or) {
      for (auto child : term.children) clause.push_back(literal(child));
      rule = "or";
    } else if (term.kind == TermKind::Implies) {
      const int lhs = literal(term.children.at(0));
      if (lhs <= 0) continue;
      clause = {-lhs, literal(term.children.at(1))};
      rule = "implies";
    } else {
      clause.push_back(literal(root));
    }
    projections.try_emplace(std::move(clause), Projection{i, rule});
  }
  guard << ')';
  std::ostringstream out;
  std::ostringstream binders, args;
  for (auto value : proof.parameters) {
    const auto& node = terms.get(value);
    binders << " (" << proof.names.at(value) << ' '
            << smtlib::print_sort(terms.symbols(), node.sort) << ')';
    args << ' ' << smtlib::symbol_text(terms.symbols().get_symbol(node.symbol).name);
  }
  const auto params = "(" + binders.str() + ")";
  if (!proof.parameters.empty()) out << "(anchor :step schema :args " << params << ")\n";
  out << "(anchor :step restricted.close)\n(assume restricted.guard " << guard.str() << ")\n"
      << proof.explanations;
  for (const auto id : proof.slice.input_ids) {
    auto& name = labels.at(id - 1);
    if (id > proof.input_count) {
      name = "lemma." + std::to_string(id);
      continue;
    }
    const auto& clause = proof.clauses.at(id - 1);
    const auto found = projections.find(clause);
    if (found == projections.end()) throw UnsupportedInput("unmatched restricted input clause");
    const auto& [index, rule] = found->second;
    name = "restricted.c" + std::to_string(id);
    out << "(step " << name << " (cl " << print(proof.roots.at(index))
        << ") :rule and :premises (restricted.guard) :args (" << index << "))\n";
    if (!rule.empty()) {
      out << "(step " << name << ".open (cl";
      for (int lit : clause) {
        const auto& atom = atoms.at(static_cast<std::size_t>(std::abs(lit) - 1));
        out << ' ' << (lit < 0 ? neg(atom) : atom);
      }
      out << ") :rule " << rule << " :premises (" << name << "))\n";
      name += ".open";
    }
  }
  proof.slice.write(out, labels, atoms, "restricted.r");
  out << "(step restricted.close (cl (not " << guard.str()
      << ") false) :rule subproof :discharge (restricted.guard))\n"
      << "(step restricted.false (cl (not false)) :rule false)\n"
      << "(step restricted.body (cl (not " << guard.str()
      << ")) :rule resolution :premises (restricted.close restricted.false))\n";
  if (proof.parameters.empty()) throw UnsupportedInput("no restricted proof parameters");
  // Reuse the bind and qnt_simplify closure of NestedProof, now over object sorts.
  const string body = neg(guard.str()), fact = eq(body, "true");
  const auto universal = "(forall " + params + " " + body + ")";
  const auto trivial = "(forall " + params + " true)";
  std::ostringstream ground;
  ground << "(and";
  for (auto root : proof.roots) {
    ground << ' ';
    smtlib::print_ground_term(ground, terms, root);
  }
  ground << ')';
  const auto instance = neg(ground.str());
  const auto pair = neg(universal) + " " + instance;
  const auto emit = [&](const string& id, const string& clause, const string& rule) {
    out << "(step " << id << " (cl " << clause << ") :rule " << rule << ")\n";
  };
  emit("schema.simp", eq(fact, body), "equiv_simplify");
  emit("schema.link", fact + " " + neg(body), "equiv2 :premises (schema.simp)");
  emit("schema.fact", fact, "resolution :premises (schema.link restricted.body)");
  emit("schema", eq(universal, trivial), "bind");
  emit("schema.true", eq(trivial, "true"), "qnt_simplify");
  emit("schema.eq", eq(universal, "true"), "trans :premises (schema schema.true)");
  emit("schema.unit", universal + " (not true)", "equiv2 :premises (schema.eq)");
  emit("schema.truth", "true", "true");
  emit("schema.closed", universal, "resolution :premises (schema.unit schema.truth)");
  if (discharge) {
    auto prefix = Exchange(terms, proof, out, universal).run();
    return prefix + std::move(out).str();
  }
  emit("schema.inst", "(or " + pair + ")", "forall_inst :args (" + args.str() + ")");
  emit("schema.open", pair, "or :premises (schema.inst)");
  emit("restricted", instance, "resolution :premises (schema.open schema.closed)");
  return std::move(out).str();
}

string construct_symmetry_alethe(std::string_view input, const AletheSolve& solve) {
  Frontend frontend;
  smtlib::Parser parser(input);
  std::vector<TermId> roots;
  std::unordered_set<string> names;
  bool exited = false;
  bool functions = false, projected = false;
  while (auto cmd = parser.next_command()) {
    using Kind = smtlib::CommandKind;
    require_pattern(!exited);
    if (cmd->kind == Kind::Exit) {
      exited = true;
      continue;
    }
    require_pattern(!frontend.saw_check_sat());
    if (cmd->kind == Kind::Ignored) continue;
    if (cmd->kind == Kind::SetLogic) {
      require_pattern(!frontend.logic() && cmd->logic == "QF_UF");
    } else {
      require_pattern(frontend.logic().has_value());
      if (cmd->kind == Kind::DeclareSort || cmd->kind == Kind::DeclareFun) {
        functions |= !cmd->arg_sorts.empty();
        names.insert(cmd->name);
      } else
        require_pattern(cmd->kind == Kind::Assert || cmd->kind == Kind::CheckSat);
    }
    if (cmd->kind == Kind::Assert) {
      const auto* body = &cmd->assertion;
      while (body->list.size() == 3 && body->list.front().is_atom("let")) body = &body->list.back();
      projected = body->list.size() >= 3 && body->list.front().is_atom("and") &&
                  body->list[1].list.size() == 3 && body->list[1].list.front().is_atom("distinct");
    }
    frontend.process_command(*cmd, roots);
  }
  require_pattern(frontend.saw_check_sat() && (roots.size() == 3 || roots.size() == 1));
  auto& terms = frontend.terms();
  if (projected && roots.size() == 1) {
    const auto root = roots.front();
    require_pattern(terms.get(root).kind == TermKind::And);
    // Copy children before the detector allocates restrictions. The weak
    // exclusion needs just one exchange for a pair of object values.
    RestrictedUfProof proof;
    if (collect_restricted_uf(frontend, terms.get(root).children, false, solve, proof) !=
        CheckSatResult::Unsat)
      throw UnsupportedInput("expected a restricted UF refutation");
    require_pattern(proof.symmetry.accepted_sets == 1 && proof.parameters.size() == 2 &&
                    proof.symmetry.constraints.size() == 1);
    proof.projected_source = root;
    return render_restricted_uf(terms, proof, true);
  }
  require_pattern(!functions);
  // Run the real detector before borrowing any term children.
  const auto result = UfSymmetryBreaker(terms).break_symmetries(roots);
  if (roots.size() == 1) return NestedProof{}.construct(terms, roots.front(), result, names, solve);
  require_pattern(result.accepted_sets == 1 && result.terms == 1 && result.values == 2 &&
                  result.constraints.size() == 1);
  const auto children = [&](TermId id, TermKind kind,
                            std::size_t arity) -> const std::vector<TermId>& {
    const auto& term = terms.get(id);
    require_pattern(term.kind == kind && term.children.size() == arity);
    return term.children;
  };
  Proof proof;
  TermId choice = core::kInvalidTermId, directions = core::kInvalidTermId,
         distinct = core::kInvalidTermId;
  for (auto root : roots) {
    string label;
    switch (terms.get(root).kind) {
      case TermKind::Or:
        choice = root;
        label = "domain0";
        break;
      case TermKind::And:
        directions = root;
        label = "directions";
        break;
      case TermKind::Not:
        distinct = root;
        label = "distinctValues";
        break;
      default:
        require_pattern(false);
    }
    proof.out << "(assume " << label << " " << smtlib::print_term(terms, root) << ")\n";
  }
  require_pattern(choice != core::kInvalidTermId && directions != core::kInvalidTermId &&
                  distinct != core::kInvalidTermId);
  const auto& atoms = children(choice, TermKind::Or, 2);
  const auto& left = children(atoms[0], TermKind::Equality, 2);
  const auto& right = children(atoms[1], TermKind::Equality, 2);
  const TermId fixed = left[1];
  const std::array values{left[0], right[0]};
  require_pattern(right[1] == fixed && terms.get(fixed).sort != terms.symbols().bool_sort());
  for (auto id : {fixed, values[0], values[1]})
    require_pattern(terms.get(id).kind == TermKind::Constant);
  const auto disequality = [&](TermId id) -> const std::vector<TermId>& {
    return children(children(id, TermKind::Not, 1)[0], TermKind::Equality, 2);
  };
  const auto& excluded = disequality(result.constraints.front());
  require_pattern(excluded[0] == fixed && (excluded[1] == values[0] || excluded[1] == values[1]));
  const auto& different = disequality(distinct);
  require_pattern((different[0] == values[0] && different[1] == values[1]) ||
                  (different[0] == values[1] && different[1] == values[0]));
  const auto& both = children(directions, TermKind::And, 2);
  string prefix = "primo!";
  while (names.contains(prefix + "p") || names.contains(prefix + "q")) prefix += "!";
  proof.bind(prefix);
  const auto print = [&](TermId id) { return smtlib::print_term(terms, id); };
  proof.step("dis", print(atoms[0]) + " " + print(atoms[1]), "or", "domain0");
  // First derive the equality forbidden by the proposed restriction.
  // Its swapped copy must use the opposite implication from the input.
  for (std::size_t i = 0; i < 2; ++i) {
    const std::size_t q = values[i] == excluded[1] ? 0 : 1;
    const TermId p_atom = atoms[1 - q], q_atom = atoms[q];
    const std::size_t index = children(both[0], TermKind::Implies, 2)[0] == p_atom ? 0 : 1;
    const auto& implication = children(both[index], TermKind::Implies, 2);
    require_pattern(implication[0] == p_atom && implication[1] == q_atom);
    proof.apply(std::to_string(i), Branch{print(p_atom), print(q_atom)}, index);
  }
  const bool reverse_first = different[1] == excluded[1];
  proof.step("rev", eq(print(fixed), print(different[1])), "symm", reverse_first ? "e0" : "e1");
  proof.step("eqab", eq(print(different[0]), print(different[1])), "trans",
             reverse_first ? "e1 rev" : "e0 rev");
  proof.step("end", "", "resolution", "eqab distinctValues");
  return proof.out.str();
}
}  // namespace primo::smt
