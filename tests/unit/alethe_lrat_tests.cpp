#ifdef NDEBUG
#undef NDEBUG
#endif

#include <cassert>
#include <cstddef>
#include <fstream>
#include <iostream>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/symbol_table.hpp"
#include "core/term_manager.hpp"
#include "sat/incremental_rup.hpp"
#include "smt/alethe_lrat.hpp"
#include "smt/alethe_problem.hpp"
#include "smt/alethe_replay.hpp"
#include "smt/alethe_source.hpp"
#include "smt/alethe_symmetry.hpp"
#include "smt/alethe_terms.hpp"
#include "smt/check_sat.hpp"
#include "smt/cnf_export.hpp"
#include "smt/frontend.hpp"
#include "smtlib/parser.hpp"
#include "util/statistics.hpp"

namespace {
void restricted_predicate_refutation(bool print, bool original = false) {
  using namespace primo::smt;
  using primo::sat::IncrementalRup;
  if (!IncrementalRup::available()) return;
  RestrictedUfProof proof;
  for (bool contradiction : {true, false}) {
    const std::string source = std::string(R"(
      (set-logic QF_UF)
      (declare-sort U 0)
      (declare-const primo!value0 U)
      (declare-const a U)
      (declare-const b U)
      (declare-const x U)
      (declare-fun p (U) Bool)
      (assert (not (= a b)))
      (assert (or (= x a) (= x b)))
      (assert (p a))
      (assert (p b))
    )") + (contradiction ? "(assert (not (p x)))" : "") +
                               "(check-sat)";
    Frontend frontend;
    primo::smtlib::Parser parser(source);
    std::vector<primo::core::TermId> roots;
    while (auto cmd = parser.next_command()) frontend.process_command(*cmd, roots);
    int calls = 0;
    const auto result = collect_restricted_uf(
        frontend, roots, true,
        [&](const auto& clauses, std::size_t count, std::size_t common) {
          assert(common == 0);
          ++calls;
          IncrementalRup solver(clauses);
          auto trace = solver.solve({});
          assert(trace);
          std::istringstream stream(*trace);
          return read_alethe_lrat(stream, clauses, count);
        },
        proof);
    if (!contradiction) {
      assert(result == CheckSatResult::Sat && calls == 0 && proof.clauses.empty());
      continue;
    }
    assert(result == CheckSatResult::Unsat && calls == 1);
    assert(proof.symmetry.constraints.size() == 1 && proof.symmetry.proof);
    assert(proof.explanations.find(":rule cong") != std::string::npos);
    assert(proof.slice.steps.back().clause.empty());
    const auto fragment = render_restricted_uf(frontend.terms(), proof);
    assert(proof.parameters.size() == 2);
    assert(fragment.find("primo!value0") == std::string::npos);
    assert(fragment.find(":rule forall_inst") != std::string::npos);
    assert(fragment.find(":discharge (restricted.guard)") != std::string::npos);
    assert(fragment.find("(step restricted (cl (not (and ") != std::string::npos);
    const auto complete = render_restricted_uf(frontend.terms(), proof, true);
    assert(complete.find(":rule trans") != std::string::npos);
    if (original)
      std::cout << complete;
    else if (print) {
      std::cout << "(assume premise (and (not (= a b)) (or (= x a) (= x b)) (p a) (p b) (not (p "
                   "x)) (not (= x b))))\n"
                << fragment << "(step end (cl) :rule resolution :premises (restricted premise))\n";
    }

    const std::vector<std::vector<int>> base(
        proof.clauses.begin(),
        proof.clauses.begin() + static_cast<std::ptrdiff_t>(proof.input_count));
    IncrementalRup without_theory(base);
    assert(!without_theory.solve({}));
  }
}

void incremental_refutations() {
  using primo::sat::IncrementalRup;
  if (!IncrementalRup::available()) return;
  // Root propagation derives 2 before the last original is inserted.
  // The two ternary/binary clauses together imply -3.
  const std::vector<std::vector<int>> base{{1}, {-1, 2}, {-2, -3, 4}, {-3, -4}, {-5, 6}};
  IncrementalRup solver(base);
  const auto refute = [&](std::vector<int> units) {
    auto proof = solver.solve(units);
    assert(proof);
    auto inputs = base;
    for (int lit : units) inputs.push_back({lit});
    std::istringstream trace(*proof);
    auto slice = primo::smt::read_alethe_lrat(trace, inputs, 7);
    assert(!slice.steps.empty() && slice.steps.back().clause.empty());
    return slice;
  };
  auto first = refute({3});
  assert((first.input_ids == std::vector<std::size_t>{1, 2, 3, 4, 6}));
  assert(!solver.solve(std::vector<int>{-3, 5}));
  assert((refute({5, -6}).input_ids == std::vector<std::size_t>{5, 6, 7}));
  assert((refute({-2}).input_ids == std::vector<std::size_t>{1, 2, 6}));
  assert(!solver.solve({}));
  // A clause learned during the first query may now be a root unit.
  // Its entire earlier derivation must still be reachable with new IDs.
  auto again = refute({7, 3});
  assert((again.input_ids == std::vector<std::size_t>{1, 2, 3, 4, 7}));
  assert((refute({7, -7}).input_ids == std::vector<std::size_t>{6, 7}));
  assert(!solver.solve(std::vector<int>{7}));
  try {
    static_cast<void>(solver.solve(std::vector<int>{3, 0}));
    assert(false);
  } catch (const std::invalid_argument&) {
  }
  assert(!solver.solve({}));
  const std::vector<std::vector<int>> contradictory{{1}, {-1}};
  IncrementalRup closed(contradictory);
  auto proof = closed.solve(std::vector<int>{2});
  assert(proof);
  std::istringstream trace(*proof);
  assert((primo::smt::read_alethe_lrat(trace, contradictory, 2).input_ids ==
          std::vector<std::size_t>{1, 2}));
}

void sliced_source_limit() {
  primo::core::SymbolTable symbols;
  primo::core::TermManager manager(symbols);
  primo::smt::AletheProblem problem;
  const auto constant = [&](const std::string& name) {
    problem.source.records.emplace_back(primo::smt::AletheDeclaration{name, "Bool", std::nullopt});
    return manager.mk_constant(symbols.declare_constant(name, symbols.bool_sort()));
  };
  const auto p = constant("p"), q = constant("q"), r = constant("r");
  // Even unused let bindings are lowered. Only the unrelated occurrence
  // mentioning q should be skipped when it exhausts the syntax budget.
  std::string input = "(assert (let ((dead (+";
  for (int i = 0; i <= 100000; ++i) input += " " + std::to_string(i);
  input += "))) q))(assert (and p r))(assert p)(assert (not p))";
  primo::smtlib::Parser parser(input);
  while (auto cmd = parser.next_command())
    problem.source.records.emplace_back(std::move(cmd->assertion));
  for (auto term : {q, manager.mk_and({p, r}), p, manager.mk_not(p)})
    problem.preprocessing.add_source(term);
  problem.bindings = {p};
  problem.clauses = {{1}, {-1}};
  const auto solve = [&](const auto& clauses, std::size_t variables, std::size_t common) {
    assert(!common && variables == 1 && clauses == problem.clauses);
    std::istringstream trace("3 0 1 2 0\n");
    return primo::smt::read_alethe_lrat(trace, clauses, variables);
  };
  primo::smt::AletheReplayCounts counts;
  const auto proof = primo::smt::construct_alethe(problem, manager, solve, true, &counts);
  assert(counts.omitted_source_assertions == 1 && counts.sliced_source_assertions == 3);
  assert(counts.justified_prepared_clauses == 2);
  assert(proof.find("(cl) :rule resolution") != std::string::npos);
  // Keeping the same oversized assertion mandatory must still fail closed.
  problem.preprocessing.add_source(q);
  primo::smtlib::Parser duplicate("(assert q)");
  problem.source.records.emplace_back(duplicate.next_command()->assertion);
  bool rejected = false;
  try {
    static_cast<void>(primo::smt::construct_alethe(problem, manager, solve, true));
  } catch (const primo::smt::AletheTermLimit&) {
    rejected = true;
  }
  assert(rejected);
}
}  // namespace

int main(int argc, char** argv) {
  if (argc == 3 &&
      (std::string_view(argv[1]) == "--exchange" || std::string_view(argv[1]) == "--weak")) {
    using namespace primo::smt;
    assert(primo::sat::IncrementalRup::available());
    std::ifstream input(argv[2]);
    assert(input);
    std::ostringstream buffer;
    buffer << input.rdbuf();
    const auto source = std::move(buffer).str();
    primo::smtlib::Parser parser(source);
    Frontend frontend;
    std::vector<primo::core::TermId> roots;
    while (auto cmd = parser.next_command()) frontend.process_command(*cmd, roots);
    RestrictedUfProof proof;
    const auto result = collect_restricted_uf(
        frontend, roots, std::string_view(argv[1]) == "--exchange",
        [](const auto& clauses, std::size_t count, std::size_t common) {
          assert(common == 0);
          primo::sat::IncrementalRup solver(clauses);
          auto trace = solver.solve({});
          assert(trace);
          std::istringstream stream(*trace);
          return read_alethe_lrat(stream, clauses, count);
        },
        proof);
    if (result == CheckSatResult::Sat) {
      std::cout << "sat\n";
      return 0;
    }
    assert(result == CheckSatResult::Unsat);
    std::cout << render_restricted_uf(frontend.terms(), proof, true);
    return 0;
  }
  assert(argc == 2);
  if (std::string_view(argv[1]) == "--print-original") {
    assert(primo::sat::IncrementalRup::available());
    restricted_predicate_refutation(false, true);
    return 0;
  }
  if (std::string_view(argv[1]) == "--print-restricted") {
    assert(primo::sat::IncrementalRup::available());
    restricted_predicate_refutation(true);
    return 0;
  }
  {
    primo::smt::AletheProblem order;
    order.lemmas.resize(4);
    order.reused_witnesses = 2;
    assert(!order.prefer_prepared());
    ++order.reused_witnesses;
    assert(order.prefer_prepared());
  }
  restricted_predicate_refutation(false);
  incremental_refutations();
  sliced_source_limit();
  {
    // The global x in f must survive both an intervening definition and a
    // use under let. After expansion the caller's local x must be restored.
    primo::smtlib::Parser parser(
        "(define-fun f () Real (+ x 1.0))(define-fun g () Real f)"
        "(assert (let ((x 12.0)) (= g x)))(assert (= (+ x 1.0) 12.0))"
        "(assert (let ((g 12.0)) (= g 12.0)))(assert (= 12.0 12.0))"
        "(assert (= g 12.0))");
    const auto commands = parser.parse_commands();
    primo::smt::AletheSource source;
    source.records.emplace_back(primo::smt::AletheDeclaration{"x", "Real", std::nullopt});
    for (std::size_t i = 0; i < 2; ++i)
      source.records.emplace_back(
          primo::smt::AletheDeclaration{commands[i].name, "Real", commands[i].body});
    primo::smt::AletheTerms terms(source);
    const int first = terms.lower(commands[2].assertion);
    assert(first == terms.lower(commands[3].assertion));
    const int shadowed = terms.lower(commands[4].assertion);
    assert(shadowed != first);
    assert(shadowed == terms.lower(commands[5].assertion));
    assert(first == terms.lower(commands[6].assertion));
  }
  std::ifstream fixture(argv[1]);
  assert(fixture);
  std::ostringstream query;
  query << fixture.rdbuf();
  primo::smt::CheckSatOptions options;
  options.preprocessing_mode = primo::smt::PreprocessingMode::Off;
  options.export_source_prefix = true;
  options.export_cnf_reduction = primo::smt::ExportCnfReduction::Core;
  std::size_t retained = 0;
  const auto result = primo::smt::export_cnf_once(
      query.view(), options, [&](const auto& problem, const auto& manager) {
        retained = problem.lemmas.size();
        assert(retained > 0);
        // Inject a dependency selection at the replay boundary, without publishing
        // a candidate. Exactly one retained theory clause is requested.
        const auto select = [&](const auto&, std::size_t, std::size_t) {
          return primo::smt::AletheLratSlice{{problem.clauses.size() + 1}, {}};
        };
        // A second clause number carrying the same witness is deliberately
        // absent from the slice. Rendering it would produce an unused step.
        auto replay_problem = problem;
        replay_problem.lemmas.push_back(problem.lemmas.front());
        primo::smt::AletheReplayCounts counts;
        const auto proof =
            primo::smt::construct_alethe(replay_problem, manager, select, true, &counts);
        assert(counts.rendered_lemmas == 1 && counts.justified_prepared_clauses == 0);
        assert(proof.find("(step lemma.0") != std::string::npos);
      });
  assert(result.result == primo::smt::CheckSatResult::Unsat);
  using Key = primo::util::StatKey;
  assert(result.statistics.get(Key::ExportReductionCoreRemoved) > 0);
  assert(result.statistics.get(Key::ExportReconstructionAttempted) == retained);
  assert(result.statistics.get(Key::ExportReconstructionLemmas) == retained);

  // Clause 6 is a contraction of input 2. The unit -p is already assumed
  // when deriving it. Clause 7 reorders it. Both refer to earlier live IDs.
  const std::vector<std::vector<int>> inputs{{-1}, {2, 1, 2}, {-2}, {-1}, {3}};
  std::istringstream trace("6 1 2 0 1 2 0\n6 d 2 0\n7 1 2 0 6 0\n8 0 4 3 7 0\n");
  const auto slice = primo::smt::read_alethe_lrat(trace, inputs, 3);
  assert((slice.input_ids == std::vector<std::size_t>{2, 3, 4}));
  const std::vector<std::string> labels{"a", "b", "c", "d", "e"};
  const std::vector<std::string> atoms{"p", "q", "unused"};
  std::ostringstream out;
  slice.write(out, labels, atoms, "r");
  assert(out.str() ==
         "(step r6 (cl q p) :rule contraction :premises (b))\n"
         "(step r7 (cl p q) :rule reordering :premises (r6))\n"
         "(step r8 (cl) :rule resolution :premises (r7 c d))\n");
  // Premises a and b are unconditional. The final refutation also needs
  // the scoped assumptions c and d. A second anchor can cite the earlier
  // contraction and reordering while retaining its own closing inference.
  std::ostringstream global, first, second;
  primo::smt::AletheSharedSteps shared{2, global, {}};
  slice.write(first, labels, atoms, "first", &shared);
  slice.write(second, labels, atoms, "second", &shared);
  assert(global.str() ==
         "(step first6 (cl q p) :rule contraction :premises (b))\n"
         "(step first7 (cl p q) :rule reordering :premises (first6))\n");
  assert(first.str() == "(step first8 (cl) :rule resolution :premises (first7 c d))\n");
  assert(second.str() == "(step second8 (cl) :rule resolution :premises (first7 c d))\n");
  for (const char* malformed :
       {"6 0 1 3", "6 0 -1 0", "6 0 8 0", "6 4 0 1 0", "6 0 1 0 junk", "5 d 2 0\n6 0 2 0", "6 0 0",
        "6 0 1 0\n6 0 1 0", "6 0 1 0\n7 0 -6 0"}) {
    std::istringstream bad(malformed);
    try {
      static_cast<void>(primo::smt::read_alethe_lrat(bad, inputs, 3));
      assert(false);
    } catch (const std::runtime_error&) {
    }
  }
}
