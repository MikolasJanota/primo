#ifdef NDEBUG
#undef NDEBUG
#endif

#include <cassert>
#include <cstddef>
#include <fstream>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "smt/alethe_lrat.hpp"
#include "smt/alethe_replay.hpp"
#include "smt/alethe_source.hpp"
#include "smt/alethe_terms.hpp"
#include "smt/check_sat.hpp"
#include "smt/cnf_export.hpp"
#include "smtlib/parser.hpp"
#include "util/statistics.hpp"

int main(int argc, char** argv) {
  assert(argc == 2);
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
