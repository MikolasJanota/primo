#include "smt/alethe_symmetry.hpp"

#include <array>
#include <cstddef>
#include <sstream>
#include <string>
#include <string_view>
#include <unordered_set>
#include <vector>

#include "core/ids.hpp"
#include "core/symbol_table.hpp"
#include "core/term.hpp"
#include "core/term_manager.hpp"
#include "smt/frontend.hpp"
#include "smt/preprocessing.hpp"
#include "smt/solver_error.hpp"
#include "smtlib/commands.hpp"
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

}  // namespace

string construct_symmetry_alethe(std::string_view input) {
  Frontend frontend;
  smtlib::Parser parser(input);
  std::vector<TermId> roots;
  std::unordered_set<string> names;
  bool exited = false;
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
        require_pattern(cmd->arg_sorts.empty());
        names.insert(cmd->name);
      } else
        require_pattern(cmd->kind == Kind::Assert || cmd->kind == Kind::CheckSat);
    }
    frontend.process_command(*cmd, roots);
  }
  require_pattern(frontend.saw_check_sat() && roots.size() == 3);
  auto& terms = frontend.terms();
  // Run the real detector before borrowing any term children.
  const auto result = UfSymmetryBreaker(terms).break_symmetries(roots);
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
