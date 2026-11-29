#ifdef NDEBUG
#undef NDEBUG
#endif

#include <array>
#include <cassert>
#include <cstdint>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>

#include "cli/response_printer.hpp"
#include "smt/check_sat.hpp"
#include "smt/inconclusive_reason.hpp"
#include "smt/smt_session.hpp"
#include "smt/solver_runtime.hpp"
#include "smtlib/language.hpp"
#include "smtlib/lexer.hpp"
#include "smtlib/parser.hpp"
#include "smtlib/parser_metrics.hpp"
#include "util/statistics.hpp"

using primo::smt::CheckSatResult;
using primo::smt::ResponseKind;
using primo::smt::SmtSession;

namespace {
void accept(SmtSession& session, const std::string& text) {
  const auto response = session.execute(text);
  if (response.kind != ResponseKind::Success)
    throw std::runtime_error("command failed: " + text + ": " + response.message);
}

void expect(SmtSession& session, CheckSatResult result) {
  const auto response = session.execute("(check-sat)");
  assert(response.kind == ResponseKind::CheckSat);
  assert(response.outcome->result == result);
}

void arithmetic_auxiliaries_keep_scoped_definitions() {
  for (const auto preprocessing :
       {primo::smt::PreprocessingMode::Off, primo::smt::PreprocessingMode::Auto}) {
    primo::smt::CheckSatOptions options;
    options.preprocessing_mode = preprocessing;
    SmtSession session(options);
    accept(session, "(set-logic QF_LIA)");
    accept(session, "(declare-const x Int)");
    // Reuse the same extended terms after popping their first constraints.
    for (const std::string value : {"5", "(- 5)"}) {
      accept(session, "(push 1)");
      accept(session, "(assert (= x " + value + "))");
      expect(session, CheckSatResult::Sat);
      accept(session, "(push 1)");
      accept(session, "(assert (= (mod x 3) 0))");
      expect(session, CheckSatResult::Unsat);
      accept(session, "(pop 1)");
      accept(session, "(assert (= (mod x 3) " + std::string(value == "5" ? "2" : "1") + "))");
      accept(session, "(assert (= (+ (* 3 (div x 3)) (mod x 3)) x))");
      expect(session, CheckSatResult::Sat);
      accept(session, "(assert (< (mod x 3) 0))");
      expect(session, CheckSatResult::Unsat);
      accept(session, "(pop 1)");
    }
  }
}

void uf_assumption_scopes_and_preparation() {
  for (const auto preprocessing :
       {primo::smt::PreprocessingMode::Off, primo::smt::PreprocessingMode::Auto}) {
    for (const auto propagation :
         {primo::smt::EufPropagationMode::Online, primo::smt::EufPropagationMode::Conflict}) {
      primo::smt::CheckSatOptions options;
      options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
      options.preprocessing_mode = preprocessing;
      options.euf_propagation = propagation;
      options.produce_model = true;
      options.check_model = true;
      SmtSession session(options);
      accept(session, "(set-option :produce-models true)");
      accept(session, "(set-logic QF_UF)");
      accept(session, "(declare-sort U 0)");
      accept(session, "(declare-const a U)");
      accept(session, "(declare-const b U)");
      accept(session, "(declare-const p Bool)");
      accept(session, "(declare-fun f (U U) U)");
      accept(session, "(declare-fun g (Bool) U)");
      accept(session, "(define-fun d () U (ite p (g (not p)) a))");
      accept(session, "(assert (= a b))");
      expect(session, CheckSatResult::Sat);
      const auto saved = session.execute("(get-model)").outcome;
      accept(session, "(push 2)");
      accept(session, "(assert (distinct (f a (f a b)) (f b (f b a))))");
      expect(session, CheckSatResult::Unsat);
      accept(session, "(pop 1)");
      expect(session, CheckSatResult::Sat);
      accept(session, "(declare-sort Local 0)");
      accept(session, "(declare-const local Local)");
      accept(session, "(assert p)");
      accept(session, "(assert (= d (g false)))");
      expect(session, CheckSatResult::Sat);
      const auto scoped = session.execute("(get-model)").outcome;
      accept(session, "(assert (distinct (g p) (g true)))");
      expect(session, CheckSatResult::Unsat);
      accept(session, "(pop 1)");
      accept(session, "(declare-sort Local 0)");
      accept(session, "(declare-const local Bool)");
      accept(session, "(assert local)");
      accept(session, "(push 1)");
      accept(session, "(assert (not p))");
      accept(session, "(assert (= d a))");
      expect(session, CheckSatResult::Sat);
      accept(session, "(pop 1)");
      accept(session, "(assert p)");
      accept(session, "(assert (distinct d (g false)))");
      expect(session, CheckSatResult::Unsat);
      const auto repeated = session.execute("(check-sat)").outcome;
      assert(repeated->statistics.get(":session.engine-builds") == 1);
      assert(repeated->statistics.get(":session.frontend-builds") == 1);
      assert(repeated->statistics.get(":session.euf-new-prepared-atoms") == 0);
      assert(repeated->statistics.get(":session.euf-registration-atoms-scanned") == 0);
      assert(repeated->statistics.get(":session.euf-preparation-atoms-scanned") == 0);
      assert(repeated->statistics.get(":session.retired-selectors") == 3);
      accept(session, "(reset)");
      assert(saved->model.find("local") == std::string::npos);
      assert(scoped->model.find("local () Local") != std::string::npos);
    }
  }
}

void uf_assumption_atom_scans_follow_only_registry_growth() {
  for (const auto preprocessing :
       {primo::smt::PreprocessingMode::Off, primo::smt::PreprocessingMode::Auto}) {
    primo::smt::CheckSatOptions options;
    options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
    options.preprocessing_mode = preprocessing;
    options.produce_model = true;
    options.check_model = true;
    SmtSession session(options);
    accept(session, "(set-logic QF_UF)");
    accept(session, "(declare-sort U 0)");
    accept(session, "(declare-fun f (Bool) U)");
    accept(session, "(declare-const p Bool)");
    accept(session, "(assert p)");
    std::uint64_t retained = 0;
    const auto check = [&](CheckSatResult expected) {
      const auto outcome = session.execute("(check-sat)").outcome;
      assert(outcome->result == expected);
      const auto after = outcome->statistics.get(":session.retained-atoms");
      assert(outcome->statistics.get(":session.euf-registration-atoms-scanned") ==
             after - retained);
      assert(outcome->statistics.get(":session.euf-preparation-atoms-scanned") == after - retained);
      retained = after;
    };
    check(CheckSatResult::Sat);
    // An old atom becomes a Bool argument only after its root was scanned.
    accept(session, "(push 1)");
    accept(session, "(assert (distinct (f p) (f true)))");
    check(CheckSatResult::Unsat);
    accept(session, "(pop 1)");
    check(CheckSatResult::Sat);
    for (int i = 0; i < 96; ++i) {
      accept(session, "(push 1)");
      accept(session, "(declare-const q Bool)");
      // Registration grows the registry itself; each redeclaration has a fresh ID.
      accept(session, "(assert (distinct (f q) (f false)))");
      check(CheckSatResult::Sat);
      check(CheckSatResult::Sat);
      accept(session, "(assert (not q))");
      check(CheckSatResult::Unsat);
      accept(session, "(pop 1)");
      check(CheckSatResult::Sat);
    }
    // The retained f(p) root is reused without rescanning or losing registration.
    accept(session, "(assert (distinct (f p) (f true)))");
    check(CheckSatResult::Unsat);
    accept(session, "(reset)");
    retained = 0;
    accept(session, "(set-logic QF_UF)");
    accept(session, "(declare-const p Bool)");
    accept(session, "(assert p)");
    check(CheckSatResult::Sat);
  }
}

void uf_assumption_growth_cancellation_and_options() {
  primo::smt::CheckSatOptions options;
  options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
  options.produce_model = true;
  options.check_model = true;
  bool cancelled = true;
  options.cancelled = [&cancelled] { return cancelled; };
  SmtSession session(options);
  accept(session, "(set-logic QF_UF)");
  accept(session, "(declare-const p Bool)");
  expect(session, CheckSatResult::Unknown);
  cancelled = false;
  expect(session, CheckSatResult::Sat);
  for (int i = 0; i < 64; ++i) {
    accept(session, "(push 1)");
    accept(session, "(declare-sort U 0)");
    accept(session, "(declare-fun f (Bool) U)");
    accept(session, "(define-fun d () U (f (not p)))");
    accept(session, "(assert (distinct (f p) d))");
    expect(session, CheckSatResult::Sat);
    accept(session, "(assert (= (f true) (f false)))");
    expect(session, CheckSatResult::Unsat);
    accept(session, "(pop 1)");
  }
  const auto final = session.execute("(check-sat)").outcome;
  assert(final->result == CheckSatResult::Sat);
  assert(final->typed_model->visible_symbols().size() == 1);
  assert(final->statistics.get(":session.retired-selectors") == 64);
  accept(session, "(reset-assertions)");
  accept(session, "(declare-const p Bool)");
  expect(session, CheckSatResult::Sat);
  assert(session.execute("(pop 1)").kind == ResponseKind::Error);
  options.max_theory_conflicts = 1;
  options.euf_propagation = primo::smt::EufPropagationMode::Conflict;
  SmtSession bounded(options);
  accept(bounded, "(set-logic QF_UF)");
  accept(bounded, "(declare-sort U 0)");
  accept(bounded, "(declare-const a U)");
  accept(bounded, "(declare-const b U)");
  accept(bounded, "(declare-fun f (U) U)");
  accept(bounded, "(assert (= a b))");
  accept(bounded, "(push 1)");
  accept(bounded, "(assert (distinct (f a) (f b)))");
  const auto exhausted = bounded.execute("(check-sat)").outcome;
  assert(exhausted->result == CheckSatResult::Unknown);
  assert(exhausted->reason == primo::smt::InconclusiveReason::ResourceLimit);
  assert(exhausted->statistics.get(":theory.conflicts") == 1);
  accept(bounded, "(pop 1)");
  const auto resumed = bounded.execute("(check-sat)").outcome;
  assert(resumed->result == CheckSatResult::Sat);
  assert(resumed->statistics.get(":theory.conflicts") == 0);
  for (int invalid = 0; invalid < 3; ++invalid) {
    auto rejected_options = options;
    if (invalid == 0) rejected_options.pure_theory_filter = primo::smt::PureTheoryFilterMode::On;
    if (invalid == 1) rejected_options.euf_engine = primo::smt::EufEngine::Lazy;
    if (invalid == 2) rejected_options.euf_propagation = primo::smt::EufPropagationMode::Model;
    SmtSession rejected(rejected_options);
    assert(rejected.execute("(set-logic QF_UF)").kind == ResponseKind::Error);
  }
}

void uf_assumption_models_use_active_lowered_roots() {
  for (const auto preprocessing :
       {primo::smt::PreprocessingMode::Off, primo::smt::PreprocessingMode::Auto}) {
    primo::smt::CheckSatOptions options;
    options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
    options.preprocessing_mode = preprocessing;
    options.produce_model = true;
    options.check_model = true;
    SmtSession session(options);
    accept(session, "(set-option :produce-models true)");
    accept(session, "(set-logic QF_UF)");
    accept(session, "(declare-sort U 0)");
    accept(session, "(declare-const a U)");
    accept(session, "(declare-const c U)");
    accept(session, "(declare-const b Bool)");
    accept(session, "(declare-fun f (U) Bool)");
    expect(session, CheckSatResult::Sat);
    accept(session, "(push 2)");
    accept(session, "(assert (f (ite b a c)))");
    expect(session, CheckSatResult::Sat);
    const auto saved = session.execute("(get-model)").outcome;
    const auto saved_text = saved->model;
    expect(session, CheckSatResult::Sat);
    accept(session, "(assert (not (f (ite b a c))))");
    expect(session, CheckSatResult::Unsat);
    accept(session, "(pop 1)");
    const auto empty = session.execute("(check-sat)").outcome;
    assert(empty->result == CheckSatResult::Sat);
    assert(empty->statistics.get(":session.active-model-roots") == 0);
    accept(session, "(push 1)");
    accept(session, "(assert (not (f (ite b a c))))");
    expect(session, CheckSatResult::Sat);
    accept(session, "(pop 2)");
    expect(session, CheckSatResult::Sat);
    accept(session, "(reset)");
    assert(saved->model == saved_text);
    assert(saved->typed_model != nullptr);
  }
}

void assumption_mode_scopes_and_reuse() {
  for (const auto mode :
       {primo::smt::PreprocessingMode::Off, primo::smt::PreprocessingMode::Auto}) {
    primo::smt::CheckSatOptions options;
    options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
    options.preprocessing_mode = mode;
    options.check_model = true;
    SmtSession session(options);
    accept(session, "(set-option :produce-models true)");
    accept(session, "(set-logic QF_LRA)");
    accept(session, "(declare-const x Real)");
    accept(session, "(declare-const b Bool)");
    accept(session, "(define-fun f ((v Real)) Real (+ x v))");
    accept(session, "(define-fun d () Real (ite b (f 1) (f 2)))");
    accept(session, "(assert (>= x 0))");
    expect(session, CheckSatResult::Sat);
    const auto saved = session.execute("(get-model)").outcome;
    accept(session, "(push 2)");
    accept(session, "(assert (< x 0))");
    expect(session, CheckSatResult::Unsat);
    accept(session, "(pop 1)");
    expect(session, CheckSatResult::Sat);
    accept(session, "(declare-const y Real)");
    accept(session, "(assert (= y d))");
    accept(session, "(assert b)");
    expect(session, CheckSatResult::Sat);
    const auto scoped = session.execute("(get-model)").outcome;
    accept(session, "(assert (<= y x))");
    expect(session, CheckSatResult::Unsat);
    accept(session, "(pop 1)");
    accept(session, "(declare-const y Bool)");
    accept(session, "(assert y)");
    accept(session, "(push 1)");
    accept(session, "(assert (> d x))");
    expect(session, CheckSatResult::Sat);
    accept(session, "(pop 1)");
    accept(session, "(assert (<= d x))");
    expect(session, CheckSatResult::Unsat);
    const auto last = session.execute("(check-sat)").outcome;
    assert(last->statistics.get(":session.frontend-builds") == 1);
    assert(last->statistics.get(":session.engine-builds") == 1);
    assert(last->statistics.get(":session.retired-selectors") == 3);
    assert(last->statistics.get(":session.active-selectors") == 0);
    assert(last->statistics.get(":session.translated-assertions") == 8);
    accept(session, "(reset)");
    assert(saved->model.find("y") == std::string::npos);
    assert(scoped->model.find("y () Real") != std::string::npos);
  }
}

void assumption_mode_cancellation_and_options() {
  bool cancelled = true;
  primo::smt::CheckSatOptions options;
  options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
  options.cancelled = [&cancelled] { return cancelled; };
  SmtSession session(options);
  accept(session, "(set-logic QF_LRA)");
  accept(session, "(declare-const x Real)");
  accept(session, "(assert (> x 1))");
  expect(session, CheckSatResult::Unknown);
  cancelled = false;
  expect(session, CheckSatResult::Sat);
  accept(session, "(push 1)");
  accept(session, "(assert (< x 1))");
  expect(session, CheckSatResult::Unsat);
  accept(session, "(pop 1)");
  expect(session, CheckSatResult::Sat);
  accept(session, "(reset-assertions)");
  accept(session, "(declare-const x Bool)");
  accept(session, "(assert x)");
  expect(session, CheckSatResult::Sat);
  assert(session.execute("(pop 1)").kind == ResponseKind::Error);
  for (const auto mode :
       {primo::smt::PreprocessingMode::Basic, primo::smt::PreprocessingMode::Strong}) {
    options.preprocessing_mode = mode;
    SmtSession rejected(options);
    assert(rejected.execute("(set-logic QF_LRA)").kind == ResponseKind::Error);
  }
  options.preprocessing_mode = primo::smt::PreprocessingMode::Auto;
  for (const std::string invalid :
       {"(define-fun f ((v Real)) Bool (+ v 1))", "(define-fun f ((v Real)) Real (+ v future))"}) {
    SmtSession definitions(options);
    accept(definitions, "(set-logic QF_LRA)");
    assert(definitions.execute(invalid).kind == ResponseKind::Error);
  }
  options.preprocessing_mode = primo::smt::PreprocessingMode::Auto;
  SmtSession rejected(options);
  assert(rejected.execute("(set-logic QF_UFLRA)").kind == ResponseKind::Unsupported);
}

void assumption_scope_storage_growth_and_budget() {
  primo::smt::CheckSatOptions options;
  options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
  options.produce_model = true;
  options.check_model = true;
  SmtSession session(options);
  accept(session, "(set-logic QF_LRA)");
  accept(session, "(declare-const base Real)");
  accept(session, "(assert (>= base 0))");
  for (int i = 0; i < 64; ++i) {
    accept(session, "(push 1)");
    accept(session, "(declare-const reused Real)");
    accept(session, "(define-fun delta () Real (+ base " + std::to_string(i + 1) + "))");
    accept(session, "(assert (= reused delta))");
    expect(session, CheckSatResult::Sat);
    accept(session, "(pop 1)");
  }
  const auto final = session.execute("(check-sat)").outcome;
  assert(final->typed_model->visible_symbols().size() == 1);
  assert(final->statistics.get(":session.engine-builds") == 1);
  assert(final->statistics.get(":session.retired-selectors") == 64);
  assert(final->model.find("reused") == std::string::npos);
  assert(session.execute("(assert (= reused base))").kind == ResponseKind::Error);

  options.max_theory_conflicts = 1;
  options.lra_propagation = false;
  SmtSession bounded(options);
  accept(bounded, "(set-logic QF_LRA)");
  accept(bounded, "(declare-const x Real)");
  accept(bounded, "(assert (>= x 0))");
  accept(bounded, "(push 1)");
  accept(bounded, "(assert (< x 0))");
  const auto exhausted = bounded.execute("(check-sat)").outcome;
  assert(exhausted->result == CheckSatResult::Unknown);
  assert(exhausted->reason == primo::smt::InconclusiveReason::ResourceLimit);
  assert(exhausted->statistics.get(":theory.conflicts") == 1);
  accept(bounded, "(pop 1)");
  const auto resumed = bounded.execute("(check-sat)").outcome;
  assert(resumed->result == CheckSatResult::Sat);
  assert(resumed->statistics.get(":theory.conflicts") == 0);
}

void scopes_and_unsafe_simplification() {
  for (const std::string logic : {"QF_LIA", "QF_LRA", "QF_UFLIA", "QF_UFLRA"}) {
    primo::smt::CheckSatOptions options;
    options.check_model = true;
    SmtSession session(options);
    accept(session, "(set-option :produce-models true)");
    accept(session, "(set-logic " + logic + ")");
    const std::string sort = logic.ends_with("LIA") ? "Int" : "Real";
    accept(session, "(declare-const x " + sort + ")");
    accept(session, "(assert (>= x 0))");
    expect(session, CheckSatResult::Sat);
    const auto saved = session.execute("(get-model)").outcome;
    assert(saved && saved->typed_model);
    accept(session, "(push 2)");
    accept(session, "(assert (<= x (- 1)))");
    expect(session, CheckSatResult::Unsat);
    accept(session, "(pop 1)");
    expect(session, CheckSatResult::Sat);
    accept(session, "(declare-const y " + sort + ")");
    accept(session, "(assert (= y (+ x 1)))");
    expect(session, CheckSatResult::Sat);
    accept(session, "(assert (<= y x))");
    expect(session, CheckSatResult::Unsat);
    accept(session, "(pop 1)");
    expect(session, CheckSatResult::Sat);
    // Old models own their signature even after both translation generations die.
    assert(saved->model.find("x") != std::string::npos);
    assert(saved->model.find("y") == std::string::npos);
  }
}

void declarations_definitions_and_side_constraints() {
  SmtSession session;
  accept(session, "(set-logic QF_UF)");
  accept(session, "(declare-const b Bool)");
  accept(session, "(push 1)");
  accept(session, "(declare-sort U 0)");
  accept(session, "(declare-fun f (Bool) Bool)");
  accept(session, "(define-fun d () Bool (f (not b)))");
  accept(session, "(assert d)");
  expect(session, CheckSatResult::Sat);
  accept(session, "(pop 1)");
  accept(session, "(push 1)");
  accept(session, "(declare-sort U 0)");
  accept(session, "(declare-fun f (Bool) Bool)");
  accept(session, "(define-fun d () Bool (f (not b)))");
  accept(session, "(assert (not d))");
  accept(session, "(assert (f (not b)))");
  expect(session, CheckSatResult::Unsat);
  accept(session, "(pop 1)");
  accept(session, "(declare-const d Bool)");
  expect(session, CheckSatResult::Sat);
  accept(session, "(reset-assertions)");
  accept(session, "(declare-sort U 0)");
  accept(session, "(declare-const b U)");
  expect(session, CheckSatResult::Sat);
  accept(session, "(reset)");
  accept(session, "(set-logic QF_LIA)");
  accept(session, "(declare-const b Int)");
  expect(session, CheckSatResult::Sat);
}

void protocol_errors() {
  for (const std::string command :
       {"(pop 1)", "(push -1)", "(push 01)", "(pop)", "(push 184467440737095516160)", "(get-model)",
        "(reset 1)", "(exit 2)", "(set-logic QF_LIA)", "(set-option :produce-models true)"}) {
    SmtSession session;
    accept(session, "(set-logic QF_UF)");
    assert(session.execute(command).kind == ResponseKind::Error);
    assert(session.terminated());
  }
  for (const std::string command : {"(declare-const d Bool)", "(define-fun d () Bool false)"}) {
    SmtSession session;
    accept(session, "(set-logic QF_UF)");
    accept(session, "(define-fun d () Bool true)");
    assert(session.execute(command).kind == ResponseKind::Error);
  }
  SmtSession session;
  assert(session.execute("(set-option :global-declarations true)").kind ==
         ResponseKind::Unsupported);
  accept(session, "(set-option :global-declarations false)");
  accept(session, "(set-option :produce-models true)");
  accept(session, "(set-logic QF_UF)");
  expect(session, CheckSatResult::Sat);
  assert(session.execute("(get-model)").kind == ResponseKind::Model);
  accept(session, "(push 0)");
  accept(session, "(pop 0)");
  assert(session.execute("(get-model)").kind == ResponseKind::Error);
}

void quoting_and_responses() {
  std::istringstream input(R"(; outside
    (set-info :source "a ""quoted"" ); text")
    (set-logic QF_UF)(declare-const |p(;)| Bool)
    (assert |p(;)|)(check-sat)(exit) garbage ignored
  )");
  primo::smtlib::Parser parser(input);
  SmtSession session;
  std::ostringstream output;
  while (!session.terminated()) {
    auto command = parser.next_command();
    assert(command);
    auto response = session.execute(std::move(*command));
    assert(response.kind != ResponseKind::Error);
    primo::cli::print_response(output, response);
  }
  assert(output.str() == "sat\n");
  SmtSession success;
  auto response = success.execute("(set-option :print-success true)");
  assert(response.print_success);
  response = success.execute("(set-option :print-success false)");
  assert(!response.print_success);
}

void versioned_sessions_and_responses() {
  using primo::smtlib::ParserOptions;
  using primo::smtlib::SmtLibVersion;
  for (const auto version :
       {SmtLibVersion::V2_0, SmtLibVersion::V2_5, SmtLibVersion::V2_6, SmtLibVersion::V2_7}) {
    for (const bool strict : {false, true}) {
      SmtSession selected({}, ParserOptions{version, strict});
      const bool success_default = version < SmtLibVersion::V2_6;
      auto response = selected.execute("(set-info :smt-lib-version " +
                                       std::string(primo::smtlib::version_text(version)) + ")");
      assert(response.kind == ResponseKind::Success);
      assert(response.print_success == success_default);
      assert(selected.language_policy().version == version);
      accept(selected, "(set-option :print-success false)");
      accept(selected, "(set-logic QF_UF)");
      accept(selected, "(declare-fun lambda-name () Bool)");
      accept(selected, "(assert lambda-name)");
      accept(selected, "(push 1)");
      accept(selected, "(pop 1)");
      if (version >= SmtLibVersion::V2_5) {
        response = selected.execute("(reset-assertions)");
        assert(response.kind == ResponseKind::Success && !response.print_success);
        response = selected.execute("(reset)");
        assert(response.kind == ResponseKind::Success);
        assert(response.print_success == success_default);
        assert(selected.language_policy().version == version);
        assert(selected.execute("(set-info :smt-lib-version 2.7)").kind == ResponseKind::Error);
      }
      SmtSession automatic({}, ParserOptions{{}, strict});
      response = automatic.execute("(set-info :smt-lib-version " +
                                   std::string(primo::smtlib::version_text(version)) + ")");
      assert(response.kind == ResponseKind::Success && response.print_success == success_default);
      assert(automatic.language_policy().version == version);
      if (version == SmtLibVersion::V2_6) {
        accept(automatic, "(set-logic QF_UF)");
        accept(automatic, "(declare-const lambda Bool)");
        accept(automatic, "(assert lambda)");
      }
      SmtSession bad({}, ParserOptions{version, strict});
      accept(bad, "(set-logic QF_UF)");
      response = bad.execute("(declare-fun |a\"\\b| () Missing)");
      assert(response.kind == ResponseKind::Error);
      std::ostringstream encoded;
      response.message = "a\"\\b";
      primo::cli::print_response(encoded, response);
      assert(encoded.str() == (version == SmtLibVersion::V2_0 ? "(error \"a\\\"\\\\b\")\n"
                                                              : "(error \"a\"\"\\b\")\n"));
      response.message = "line\ncontrol\001delete\177";
      std::ostringstream sanitized;
      primo::cli::print_response(sanitized, response);
      const std::string wire = sanitized.str();
      // A legal multiline quoted name can reach a legacy diagnostic. Its
      // response must still lex as a valid string under strict 2.0 rules.
      primo::smtlib::Lexer lexer(wire, {version, true});
      using primo::smtlib::TokenKind;
      assert(lexer.next().kind == TokenKind::LParen);
      assert(lexer.next().text == "error");
      assert(lexer.next().kind == TokenKind::String);
      assert(lexer.next().kind == TokenKind::RParen);
      assert(lexer.next().kind == TokenKind::End);
      if (version >= SmtLibVersion::V2_5) {
        SmtSession model({}, ParserOptions{version, strict});
        accept(model, "(set-option :produce-models true)");
        accept(model, "(set-logic QF_UF)");
        accept(model, "(declare-fun p () Bool)");
        accept(model, "(assert p)");
        expect(model, CheckSatResult::Sat);
        const auto printed = model.execute("(get-model)");
        assert(printed.kind == ResponseKind::Model);
        assert(printed.outcome->model.starts_with(strict ? "(\n" : "(model\n"));
      }
    }
  }
  SmtSession first;
  accept(first, "(set-info :smt-lib-version 2.0)");
  SmtSession fresh;
  assert(!fresh.execute("(set-info :source \"modern\")").print_success);
  SmtSession strict({}, ParserOptions{{}, true});
  accept(strict, "(set-logic QF_UF)");
  assert(strict.execute("(assert (let ((x true) (|x| false)) x))").kind == ResponseKind::Error);
}

void annotation_attribute_grammar() {
  for (const std::string attributes :
       {":flag", ":first :second", ":first 0 :second :third |let|", ":custom ()",
        ":custom (:key let (assert (! true bogus)))", ":custom #b01 :hex #x0f",
        ":custom \"a\"\"b\" :decimal 0.01 :quoted |:keyword|"}) {
    SmtSession session;
    accept(session, "(set-logic QF_UF)");
    accept(session, "(assert (! true " + attributes + "))");
    expect(session, CheckSatResult::Sat);
    accept(session, "(assert (! (! false :inner) " + attributes + "))");
    expect(session, CheckSatResult::Unsat);
  }
  for (const std::string term :
       {"(!)", "(! true)", "(! true bogus)", "(! true |:flag|)", "(! true (:flag))",
        "(! true :a 0 1)", "(! true :a let)", "(! true :a 0 bogus)", "(! (! true bogus) :outer)"}) {
    for (const std::string& command :
         {"(assert " + term + ")", "(define-fun f ((x Bool)) Bool " + term + ")"}) {
      SmtSession session;
      accept(session, "(set-logic QF_UF)");
      assert(session.execute(command).kind == ResponseKind::Error);
      assert(session.terminated());
    }
  }
}

void one_shot_rejects_multi_query() {
  const auto outcome =
      primo::smt::check_sat_smtlib("(set-logic QF_UF)(check-sat)(assert false)(check-sat)");
  assert(outcome.result == CheckSatResult::Unsupported);
}

void definition_validation_and_portfolio() {
  for (const std::string definition :
       {"(define-fun f ((x Bool)) Bool missing)", "(define-fun f ((x Bool)) Int x)",
        "(define-fun f ((x Bool) (x Bool)) Bool x)"}) {
    SmtSession session;
    accept(session, "(set-logic QF_UFLIA)");
    assert(session.execute(definition).kind == ResponseKind::Error);
  }
  primo::smt::CheckSatOptions options;
  options.experimental_split_bools = 2;
  options.check_model = true;
  options.qf_uf_portfolio = primo::smt::QfUfPortfolioMode::BasicPolarity;
  SmtSession session(options);
  accept(session, "(set-option :produce-models true)");
  accept(session, "(set-logic QF_UF)");
  accept(session, "(declare-const a Bool)");
  accept(session, "(declare-const b Bool)");
  accept(session, "(define-fun f ((x Bool)) Bool (not x))");
  accept(session, "(assert (or a b))");
  expect(session, CheckSatResult::Sat);
  accept(session, "(push 1)");
  accept(session, "(assert (and (f a) (f b)))");
  expect(session, CheckSatResult::Unsat);
  accept(session, "(pop 1)");
  expect(session, CheckSatResult::Sat);
}

void definitions_are_lexical_not_dynamic() {
  SmtSession session;
  accept(session, "(set-logic QF_UF)");
  accept(session, "(declare-const a Bool)");
  accept(session, "(define-fun f ((v Bool)) Bool a)");
  accept(session, "(define-fun g ((a Bool)) Bool (f a))");
  accept(session, "(assert (not a))");
  accept(session, "(push 1)");
  accept(session, "(assert (let ((a true)) (g a)))");
  expect(session, CheckSatResult::Unsat);
  accept(session, "(pop 1)");
  accept(session, "(define-fun h ((a Bool)) Bool (let ((z (f a))) (and (not z) a)))");
  accept(session, "(assert (h true))");
  expect(session, CheckSatResult::Sat);
}
void canonical_names_and_categories() {
  for (const bool reversed : {false, true}) {
    SmtSession session;
    accept(session, "(set-logic QF_UF)");
    const std::string global = reversed ? "|gate|" : "gate";
    const std::string local = reversed ? "gate" : "|gate|";
    accept(session, "(declare-const " + global + " Bool)");
    accept(session, "(assert " + global + ")");
    accept(session, "(assert (let ((" + local + " false)) " + global + "))");
    expect(session, CheckSatResult::Unsat);
  }
  SmtSession session;
  accept(session, "(set-logic QF_UF)");
  accept(session, "(declare-sort |U| 0)");
  accept(session, "(declare-const || U)");
  accept(session, "(declare-fun |let| (U) Bool)");
  accept(session, "(define-fun |same| ((|17| U)) Bool (|let| |17|))");
  accept(session, "(assert (same ||))");
  accept(session, "(push 1)");
  accept(session, "(declare-const |x| Bool)");
  accept(session, "(assert x)");
  expect(session, CheckSatResult::Sat);
  accept(session, "(pop 1)");
  accept(session, "(declare-const x Bool)");
  accept(session, "(assert (not |x|))");
  expect(session, CheckSatResult::Sat);
  accept(session, "(assert (not (|let| ||)))");
  expect(session, CheckSatResult::Unsat);

  SmtSession parallel;
  accept(parallel, "(set-logic QF_UF)");
  accept(parallel, "(declare-const x Bool)");
  accept(parallel, "(assert x)");
  accept(parallel, "(assert (let ((|x| false) (x x)) |x|))");
  expect(parallel, CheckSatResult::Sat);
  accept(parallel, "(assert (let ((x true) (|x| false)) x))");
  expect(parallel, CheckSatResult::Unsat);

  for (const std::string input : {"(declare-const |x| Bool)", "(define-fun |x| () Bool false)"}) {
    SmtSession duplicates;
    accept(duplicates, "(set-logic QF_UF)");
    accept(duplicates, "(declare-const x Bool)");
    assert(duplicates.execute(input).kind == ResponseKind::Error);
  }
  for (const std::string input :
       {"(assert \"false\")", "(assert let)", "(assert (let ((17 true)) true))",
        "(assert (\"and\" true false))"}) {
    SmtSession invalid;
    accept(invalid, "(set-logic QF_UF)");
    assert(invalid.execute(input).kind == ResponseKind::Error);
  }
}

void automatic_lra_heuristics_do_not_leak_across_reset_or_assumptions() {
  primo::smt::CheckSatOptions options;
  options.check_model = true;
  SmtSession session(options);
  for (const std::string logic : {"QF_LRA", "QF_UFLRA", "QF_LRA"}) {
    accept(session, "(set-logic " + logic + ")");
    accept(session, "(declare-const x Real)");
    accept(session, "(declare-const p Bool)");
    accept(session, "(assert (or (>= x 10) p))");
    const auto response = session.execute("(check-sat)");
    assert(response.kind == ResponseKind::CheckSat);
    assert(response.outcome->result == CheckSatResult::Sat);
    const auto eliminated =
        response.outcome->statistics.get(primo::util::StatKey::MonotoneEliminationVariables);
    assert(logic == "QF_LRA" ? eliminated > 0 : eliminated == 0);
    accept(session, "(reset)");
  }
  // Explicit false must remain an opt-out, not optional<bool>'s presence test.
  options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
  options.monotone_elimination = false;
  options.lra_model_phase = false;
  SmtSession incremental(options);
  accept(incremental, "(set-logic QF_LRA)");
  accept(incremental, "(declare-const x Real)");
  accept(incremental, "(assert (>= x 10))");
  expect(incremental, CheckSatResult::Sat);
  accept(incremental, "(push 1)");
  accept(incremental, "(assert (< x 0))");
  expect(incremental, CheckSatResult::Unsat);
  accept(incremental, "(pop 1)");
  expect(incremental, CheckSatResult::Sat);
}

void uniform_conflict_limits_cover_ground_and_quantified_routes() {
  using primo::smt::InconclusiveReason;
  const std::array inputs{
      R"((set-logic QF_UF) (declare-sort U 0) (declare-const a U) (declare-const b U)
         (declare-fun f (U) U) (assert (= a b)) (assert (distinct (f a) (f b))))",
      R"((set-logic QF_UF) (declare-sort U 0) (declare-const q Bool)
         (declare-const a U) (declare-fun tb (Bool) U)
         (assert (= (tb q) a)) (assert (= (tb true) (tb false)))
         (assert (distinct a (tb false))))",
      R"((set-logic QF_LRA) (declare-const x Real)
         (assert (or (<= x 0) (>= x 3))) (assert (<= x 2)) (assert (>= x 1)))",
      R"((set-logic QF_LIA) (declare-const x Int)
         (assert (or (<= x 0) (>= x 3))) (assert (<= x 2)) (assert (>= x 1)))",
      R"((set-logic QF_LRA) (declare-const x Real)
         (assert (<= x 0)) (assert (>= x 1)))",
      R"((set-logic QF_LIA) (declare-const x Int) (declare-const y Int)
         (assert (= (- (* 2 x) (* 2 y)) 1)))",
      R"((set-logic QF_UFLRA) (declare-const x Real) (declare-const y Real)
         (declare-fun f (Real) Real) (assert (<= x y)) (assert (>= x y))
         (assert (distinct (f x) (f y))))",
      R"((set-logic QF_UFLIA) (declare-const x Int) (declare-const y Int)
         (declare-fun f (Int) Int) (assert (<= x y)) (assert (>= x y))
         (assert (distinct (f x) (f y))))",
      R"((set-logic UF) (declare-sort U 0) (declare-const a U) (declare-const b U)
         (declare-fun f (U) U) (assert (forall ((x U)) (= (f x) x)))
         (assert (= a b)) (assert (distinct (f a) b)))"};
  for (const auto* input : inputs) {
    for (const bool online : {false, true}) {
      primo::smt::CheckSatOptions options;
      options.preprocessing_mode = primo::smt::PreprocessingMode::Off;
      options.solved_constant_substitution = false;
      options.euf_engine =
          online ? primo::smt::EufEngine::Incremental : primo::smt::EufEngine::Lazy;
      options.euf_propagation = primo::smt::EufPropagationMode::Conflict;
      options.lra_propagation = false;
      options.qf_uflia_online_components = online;
      options.qf_uflra_online_euf = online;
      const std::string query = std::string(input) + "(check-sat)";
      const auto unlimited = primo::smt::check_sat_smtlib(query, options);
      if (unlimited.result != CheckSatResult::Unsat)
        throw std::runtime_error("unlimited conflict fixture failed: " + query + unlimited.message);
      assert(unlimited.statistics.get(":theory.conflicts") > 0);
      options.max_theory_conflicts = 1;
      const auto bounded = primo::smt::check_sat_smtlib(query, options);
      if (bounded.result != CheckSatResult::Unknown ||
          bounded.reason != InconclusiveReason::ResourceLimit)
        throw std::runtime_error("bounded conflict fixture failed: " + query + bounded.message);
      assert(bounded.message == "theory conflict limit reached");
      assert(bounded.statistics.get(":theory.conflicts") == 1);
      options.max_theory_conflicts = unlimited.statistics.get(":theory.conflicts") + 1;
      assert(primo::smt::check_sat_smtlib(query, options).result == CheckSatResult::Unsat);
      // Force complete-arrangement fallback under the same small budget.
      if (std::string(input).find("QF_UFLIA") != std::string::npos) {
        options.qf_uflia_model_decision_budget = 0;
        options.max_theory_conflicts = 1;
        const auto fallback = primo::smt::check_sat_smtlib(query, options);
        assert(fallback.reason == InconclusiveReason::ResourceLimit);
        assert(fallback.statistics.get(":theory.conflicts") == 1);
      }
    }
  }
}

void retained_uf_stops_callback_reports_and_resets_after_pop() {
  primo::smt::CheckSatOptions options;
  options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
  options.max_theory_conflicts = 1;
  SmtSession session(options);
  for (const auto* command :
       {"(set-logic QF_UF)", "(declare-sort U 0)", "(declare-const q Bool)", "(declare-const a U)",
        "(declare-fun tb (Bool) U)", "(assert (= (tb true) (tb false)))", "(push 1)",
        "(assert (= (tb q) a))", "(assert (distinct a (tb false)))"})
    accept(session, command);
  const auto exhausted = session.execute("(check-sat)").outcome;
  assert(exhausted->reason == primo::smt::InconclusiveReason::ResourceLimit);
  assert(exhausted->statistics.get(":theory.conflicts") == 1);
  accept(session, "(pop 1)");
  const auto resumed = session.execute("(check-sat)").outcome;
  assert(resumed->result == CheckSatResult::Sat);
  assert(resumed->statistics.get(":theory.conflicts") == 0);
}

void conflict_runtime_keeps_query_consumption_and_ignores_diagnostics() {
  primo::util::Statistics statistics;
  primo::smt::SolveTerminator first({}, statistics, 2);
  statistics.increment(primo::util::StatKey::TheoryConflicts, 100);
  statistics.increment(primo::util::StatKey::LraTheoryConflicts, 100);
  assert(!first.terminate());
  primo::smt::record_theory_conflict(statistics);
  assert(!first.terminate());
  primo::smt::SolveTerminator retry({}, statistics, 2);
  primo::smt::record_theory_conflict(statistics);
  // No backend poll is needed to observe a final conflict.
  assert(retry.conflict_limit_reached());
  assert(retry.stop_outcome()->reason == primo::smt::InconclusiveReason::ResourceLimit);
  assert(statistics.get(":theory.conflicts") == 2);
  primo::util::Statistics next;
  primo::smt::SolveTerminator fresh({}, next, 2);
  assert(!fresh.terminate());
  assert(next.get(":theory.conflicts") == 0);
}

void direct_parallel_let_and_opaque_definition_scopes() {
  using primo::smt::ParserBackend;
  using primo::smtlib::ParserOptions;
  using primo::smtlib::SmtLibVersion;
  for (const auto version :
       {SmtLibVersion::V2_0, SmtLibVersion::V2_5, SmtLibVersion::V2_6, SmtLibVersion::V2_7}) {
    for (const bool strict : {false, true}) {
      const ParserOptions policy{version, strict};
      SmtSession arithmetic({}, policy, ParserBackend::Events);
      accept(arithmetic, "(set-logic QF_LIA)");
      accept(arithmetic, "(assert (distinct (let ((x 10)) (let ((x 1) (y x)) (+ x y))) 11))");
      expect(arithmetic, CheckSatResult::Unsat);
      SmtSession definitions({}, policy, ParserBackend::Events);
      accept(definitions, "(set-logic QF_UF)");
      accept(definitions, "(declare-fun p () Bool)");
      accept(definitions, "(define-fun f ((x Bool)) Bool (or p x))");
      accept(definitions, "(assert p)");
      accept(definitions, "(assert (not (let ((p false)) (f false))))");
      expect(definitions, CheckSatResult::Unsat);
    }
  }
  SmtSession quantified({}, {}, ParserBackend::Events);
  accept(quantified, "(set-logic UF)");
  accept(quantified, "(declare-sort U 0)");
  accept(quantified, "(declare-const a U)");
  accept(quantified, "(define-fun f ((z U)) Bool (forall ((x U)) (let ((z x)) (= z x))))");
  accept(quantified, "(assert (let ((x true)) (not (f a))))");
  expect(quantified, CheckSatResult::Unsat);
}

void prepared_commands_reject_foreign_stale_and_dead_generations() {
  using primo::smt::ParserBackend;
  using primo::smt::PreparedCommand;
  SmtSession owner({}, {}, ParserBackend::Events);
  accept(owner, "(set-logic QF_UF)");
  primo::smtlib::Parser before_reset("(assert false)");
  auto stale = owner.prepare_next(before_reset);
  accept(owner, "(reset)");
  accept(owner, "(set-logic QF_UF)");
  assert(owner.execute(std::move(*stale)).kind == ResponseKind::Error);
  assert(!owner.terminated());
  accept(owner, "(assert true)");
  expect(owner, CheckSatResult::Sat);

  // A query consumes the replay frontend. An uncommitted assertion must not
  // reach the journal, either on abandonment or through a stale later commit.
  primo::smtlib::Parser before_query("(assert false)");
  stale = owner.prepare_next(before_query);
  expect(owner, CheckSatResult::Sat);
  assert(owner.execute(std::move(*stale)).kind == ResponseKind::Error);
  {
    primo::smtlib::Parser abandoned("(assert false)");
    const auto ignored = owner.prepare_next(abandoned);
    assert(ignored);
  }
  accept(owner, "(assert true)");
  expect(owner, CheckSatResult::Sat);

  SmtSession other({}, {}, ParserBackend::Events);
  accept(other, "(set-logic QF_UF)");
  primo::smtlib::Parser foreign_source("(assert true)");
  auto foreign = owner.prepare_next(foreign_source);
  primo::smtlib::Parser valid_source("(assert false)");
  auto valid = other.prepare_next(valid_source);
  assert(other.execute(std::move(*foreign)).kind == ResponseKind::Error);
  assert(other.execute(std::move(*valid)).kind == ResponseKind::Success);
  expect(other, CheckSatResult::Unsat);
  expect(owner, CheckSatResult::Sat);

  std::optional<PreparedCommand> orphan;
  {
    SmtSession ephemeral({}, {}, ParserBackend::Events);
    accept(ephemeral, "(set-logic QF_UF)");
    primo::smtlib::Parser source("(assert true)");
    orphan = ephemeral.prepare_next(source);
  }
  SmtSession replacement({}, {}, ParserBackend::Events);
  accept(replacement, "(set-logic QF_UF)");
  primo::smtlib::Parser source("(assert false)");
  valid = replacement.prepare_next(source);
  assert(replacement.execute(std::move(*orphan)).kind == ResponseKind::Error);
  assert(replacement.execute(std::move(*valid)).kind == ResponseKind::Success);
  expect(replacement, CheckSatResult::Unsat);
}

void direct_preparation_owns_syntax_and_side_assertions_across_growth() {
  using primo::smt::ParserBackend;
  SmtSession session({}, {}, ParserBackend::Events);
  accept(session, "(set-logic QF_UF)");
  accept(session, "(declare-fun g (Bool) Bool)");
  std::string body = "(and";
  for (int i = 0; i < 4096; ++i) {
    const std::string name = "p" + std::to_string(i) + std::string(160, 'x');
    accept(session, "(declare-const " + name + " Bool)");
    body += " (or " + name + " (not " + name + "))";
  }
  body += ")";
  std::optional<primo::smt::PreparedCommand> prepared;
  {
    std::string input = "(assert " + body + ")";
    primo::smtlib::Parser parser(input);
    prepared = session.prepare_next(parser);
    input.assign(input.size(), '?');
  }
  assert(session.execute(std::move(*prepared)).kind == ResponseKind::Success);
  // The two Boolean arguments get separate proxies. Without captured proxy
  // equations, their UF applications could incorrectly receive different values.
  accept(session, "(declare-const p Bool)");
  accept(session, "(declare-const q Bool)");
  accept(session, "(assert (and (g (and p q)) (not (g (and p q)))))");
  expect(session, CheckSatResult::Unsat);
  expect(session, CheckSatResult::Unsat);  // Owned journal replays in a new manager.
}

void event_streams_unsupported_cleanup_and_assumptions_fallback() {
  using primo::smt::ParserBackend;
  SmtSession session({}, {}, ParserBackend::Events);
  std::istringstream input("(set-logic QF_UF)(assert false)(check-sat)(exit)garbage(");
  primo::smtlib::Parser parser(input);
  int count = 0;
  while (auto command = session.prepare_next(parser)) {
    const auto response = session.execute(std::move(*command));
    assert(response.kind != ResponseKind::Error && response.kind != ResponseKind::Unsupported);
    if (response.kind == ResponseKind::CheckSat)
      assert(response.outcome->result == CheckSatResult::Unsat);
    ++count;
    if (session.terminated()) break;
  }
  assert(count == 4 && input.peek() == 'g');

  SmtSession unsupported({}, {}, ParserBackend::Events);
  accept(unsupported, "(set-logic UF)");
  accept(unsupported, "(declare-sort U 0)");
  const auto rejected = unsupported.execute("(assert (forall ((x U)) (match x ((y true)))))");
  assert(rejected.kind == ResponseKind::Unsupported);
  assert(!unsupported.terminated());
  accept(unsupported, "(assert false)");
  const auto clean = unsupported.execute("(check-sat)");
  assert(clean.kind == ResponseKind::CheckSat && clean.outcome->result == CheckSatResult::Unsat);
  assert(clean.outcome->statistics.get(":session.frontend-builds") == 2);

  primo::smt::CheckSatOptions options;
  options.incremental_mode = primo::smt::IncrementalMode::Assumptions;
  SmtSession incremental(options, {}, ParserBackend::Events);
  accept(incremental, "(set-logic QF_UF)");
  accept(incremental, "(declare-const p Bool)");
  accept(incremental, "(assert p)");
  accept(incremental, "(push 1)");
  accept(incremental, "(assert (not p))");
  expect(incremental, CheckSatResult::Unsat);
  accept(incremental, "(pop 1)");
  expect(incremental, CheckSatResult::Sat);

  SmtSession strict({}, primo::smtlib::ParserOptions{{}, true}, ParserBackend::Events);
  primo::smtlib::Parser mismatched("(set-logic QF_UF)");
  bool rejected_policy = false;
  try {
    strict.prepare_next(mismatched);
  } catch (const std::invalid_argument&) {
    rejected_policy = true;
  }
  assert(rejected_policy && strict.terminated());
}

void event_strict_operator_arities_match_tree() {
  using primo::smt::ParserBackend;
  using primo::smtlib::ParserOptions;
  using primo::smtlib::SmtLibVersion;
  for (const auto version :
       {SmtLibVersion::V2_0, SmtLibVersion::V2_5, SmtLibVersion::V2_6, SmtLibVersion::V2_7}) {
    for (const bool strict : {false, true}) {
      for (const auto backend : {ParserBackend::Tree, ParserBackend::Events}) {
        for (const std::string body : {"(and true)", "(or false)", "(distinct 1)", "(= (+ 1) 1)"}) {
          SmtSession session({}, ParserOptions{version, strict}, backend);
          accept(session, "(set-logic QF_LIA)");
          const auto response = session.execute("(assert " + body + ")");
          assert(response.kind == (strict ? ResponseKind::Error : ResponseKind::Success));
        }
        SmtSession product({}, ParserOptions{version, strict}, backend);
        accept(product, "(set-logic QF_LIA)");
        assert(product.execute("(assert (= (* 1) 1))").kind == ResponseKind::Error);
      }
    }
  }
}

void direct_handler_counters_measure_real_operations() {
  primo::smtlib::ParserMetrics metrics;
  {
    const primo::smtlib::ParserMetricsScope scope(metrics);
    direct_parallel_let_and_opaque_definition_scopes();
    prepared_commands_reject_foreign_stale_and_dead_generations();
  }
#if PRIMO_PARSER_METRICS
  assert(metrics.handler_atoms > 0 && metrics.direct_applications > 0);
  assert(metrics.handler_omitted_id_slots > 0);
  assert(metrics.parallel_let_scopes >= 16 && metrics.opaque_terms > 0);
  assert(metrics.prepared_root_commits > 0 && metrics.stale_prepared_rejections >= 4);
#else
  assert(metrics.handler_atoms == 0 && metrics.direct_applications == 0);
  assert(metrics.handler_omitted_id_slots == 0);
  assert(metrics.prepared_root_commits == 0 && metrics.stale_prepared_rejections == 0);
#endif
}

}  // namespace

int main() {
  event_strict_operator_arities_match_tree();
  direct_handler_counters_measure_real_operations();
  direct_preparation_owns_syntax_and_side_assertions_across_growth();
  event_streams_unsupported_cleanup_and_assumptions_fallback();
  versioned_sessions_and_responses();
  automatic_lra_heuristics_do_not_leak_across_reset_or_assumptions();
  conflict_runtime_keeps_query_consumption_and_ignores_diagnostics();
  uniform_conflict_limits_cover_ground_and_quantified_routes();
  retained_uf_stops_callback_reports_and_resets_after_pop();
  arithmetic_auxiliaries_keep_scoped_definitions();
  uf_assumption_scopes_and_preparation();
  uf_assumption_atom_scans_follow_only_registry_growth();
  uf_assumption_growth_cancellation_and_options();
  uf_assumption_models_use_active_lowered_roots();
  assumption_mode_scopes_and_reuse();
  assumption_scope_storage_growth_and_budget();
  assumption_mode_cancellation_and_options();
  annotation_attribute_grammar();
  canonical_names_and_categories();
  scopes_and_unsafe_simplification();
  declarations_definitions_and_side_constraints();
  protocol_errors();
  quoting_and_responses();
  one_shot_rejects_multi_query();
  definition_validation_and_portfolio();
  definitions_are_lexical_not_dynamic();
}
