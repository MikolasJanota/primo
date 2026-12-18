#include "smt/component_solver.hpp"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <map>
#include <optional>
#include <set>
#include <stdexcept>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

#include "core/term.hpp"
#include "sat/cadical_backend.hpp"
#include "smt/assignment_coordinator.hpp"
#include "smt/component_dispatcher.hpp"
#include "smt/component_model_assembler.hpp"
#include "smt/component_model_coordinator.hpp"
#include "smt/integer_bound_links.hpp"
#include "smt/solver_runtime.hpp"
#include "smt/solver_support.hpp"
#include "smt/theory_combination_plan.hpp"
#include "theory/arithmetic/lra_atom.hpp"

namespace primo::smt {
namespace {

class CombinationTimer {
 public:
  CombinationTimer(util::Statistics& statistics, std::optional<util::StatKey> key)
      : statistics_(statistics), key_(key), start_(std::chrono::steady_clock::now()) {}
  ~CombinationTimer() {
    if (!key_) return;
    statistics_.increment(
        *key_, static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
                                              std::chrono::steady_clock::now() - start_)
                                              .count()));
  }

 private:
  util::Statistics& statistics_;
  std::optional<util::StatKey> key_;
  std::chrono::steady_clock::time_point start_;
};

using PairKey = std::tuple<core::SortId, core::TermId, core::TermId>;

theory::ComponentAtom component_atom(const BooleanClausifier::TheoryAtom& atom) {
  return {atom.term, atom.lit, atom.occurs_positive, atom.occurs_negative,
          atom.theory_relevant_at_both_polarities};
}

void publish(const ComponentModelStatistics& source, util::Statistics& statistics) {
  statistics.set(util::StatKey::CombinationComponentChecks, source.component_checks);
  statistics.set(util::StatKey::CombinationLearnedClauses, source.learned_clauses);
  statistics.set(util::StatKey::CombinationModelComponentChecks, source.component_checks);
  statistics.set(util::StatKey::CombinationModelSnapshots, source.snapshots);
  statistics.set(util::StatKey::CombinationModelMutations, source.mutations);
  statistics.set(util::StatKey::CombinationModelFixedPoints, source.fixed_points);
  statistics.set(util::StatKey::CombinationModelCarePairs, source.care_pairs);
  statistics.set(util::StatKey::CombinationModelCarePairAgreements, source.care_pair_agreements);
  statistics.set(util::StatKey::CombinationModelSpanningPairChecks, source.spanning_pair_checks);
  statistics.set(util::StatKey::CombinationModelDisagreements, source.disagreements);
  statistics.set(util::StatKey::CombinationModelLearnedClauses, source.learned_clauses);
  statistics.set(util::StatKey::CombinationModelDecisions, source.model_decisions);
  statistics.set(util::StatKey::CombinationModelFreshDecisions, source.fresh_decisions);
  statistics.set(util::StatKey::CombinationModelStaleSnapshots, source.stale_snapshots);
  statistics.set(util::StatKey::CombinationModelRejectedMutations, source.rejected_mutations);
}

CheckSatOutcome solve_component_recipe_impl(core::TermManager& terms,
                                            std::span<const core::TermId> assertions,
                                            const ModelConversionChain& conversions,
                                            const CheckSatOptions& options,
                                            util::Statistics& statistics,
                                            const CombinationRecipe& recipe,
                                            std::size_t& fresh_integer_atoms) try {
  sat::CadicalBackend backend(options.cadical_options);
  SolveTerminator terminator(options.cancelled, statistics, options.max_theory_conflicts);
  const ScopedTerminatorConnection terminator_connection(backend, terminator);
  BooleanClausifier clausifier(backend, terms, options.top_level_or_tseitin);
  for (const auto assertion : assertions) clausifier.assert_formula(assertion);
  if (recipe.prepare_boolean) recipe.prepare_boolean(clausifier);

  sat::Trail completed_assignment;
  std::vector<std::unique_ptr<theory::TheoryComponent>> owned;
  std::vector<theory::TheoryComponent*> components;
  for (const auto& factory : recipe.factories) {
    owned.push_back(factory(recipe.model_guided));
    components.push_back(owned.back().get());
  }
  const auto boolean_constant = [&](core::TermId term) {
    const auto& node = terms.get(term);
    return node.kind == core::TermKind::Constant && node.sort == terms.symbols().bool_sort();
  };
  std::vector<theory::ComponentAtom> initial_atoms;
  for (const auto& atom : clausifier.theory_atoms()) {
    if (atom.term == core::kInvalidTermId) continue;
    // Keep Boolean arguments with EUF when it owns them. Only otherwise
    // unowned Boolean constants are purely propositional driver assignments.
    if (boolean_constant(atom.term) &&
        std::none_of(components.begin(), components.end(),
                     [&](const auto* component) { return component->owns_atom(atom.term); }))
      continue;
    initial_atoms.push_back(component_atom(atom));
  }
  std::optional<TheoryCombinationPlan> planned;
  try {
    planned.emplace(terms, components, initial_atoms, recipe.model_guided);
    planned->register_interfaces(components);
  } catch (const UnsupportedCombination& error) {
    return {CheckSatResult::Unsupported, error.what(), statistics, "",
            InconclusiveReason::Unsupported};
  }
  const auto& plan = *planned;
  if (recipe.online) {
    for (const auto& descriptor : plan.descriptors()) {
      if (!descriptor.capabilities.incremental) {
        throw UnsupportedCombination("online recipe requires incremental components");
      }
    }
  }
  if (options.produce_model) {
    for (const auto& descriptor : plan.descriptors()) {
      if (!descriptor.capabilities.model_export) {
        throw UnsupportedCombination("component does not support model export");
      }
    }
  }
  const bool guided = plan.policy() == CombinationPolicy::ModelGuided;
  std::size_t total_pairs = 0;
  std::size_t shared_terms = 0;
  for (const auto& scope : plan.scopes()) {
    shared_terms += scope.terms.size();
    total_pairs += scope.terms.size() * (scope.terms.size() - 1) / 2;
  }
  std::map<PairKey, theory::InterfaceRelation> registered;
  std::size_t bridge_clauses = 0;
  std::unique_ptr<ComponentDispatcher> dispatcher;
  if (recipe.growth_ready) {
    terminator.set_yield([&] {
      return recipe.growth_ready() && (!dispatcher || !dispatcher->clause_stream_open());
    });
  }
  std::unique_ptr<ComponentDispatcher> detached;
  std::unique_ptr<AssignmentConnection> assignment_connection;
  const auto detach_dispatcher = [&]() {
    assignment_connection.reset();
    // A batch can materialize several pairs before the next install.
    if (dispatcher) detached = std::move(dispatcher);
  };
  const auto materialize = [&](const theory::InterfacePair& requested) -> std::optional<sat::Lit> {
    const theory::InterfacePair pair{std::min(requested.lhs, requested.rhs),
                                     std::max(requested.lhs, requested.rhs), requested.sort};
    const auto scope_index = plan.scope_for(pair);
    if (!scope_index.has_value()) return std::nullopt;
    const PairKey key{pair.sort, pair.lhs, pair.rhs};
    if (const auto found = registered.find(key); found != registered.end())
      return found->second.equality_lit;
    detach_dispatcher();
    const auto equality = terms.mk_eq(pair.lhs, pair.rhs);
    for (const auto participant : plan.scopes()[*scope_index].participants) {
      const auto encoding = components[participant]->encode_equality(pair);
      if (encoding == equality) continue;
      // Boolean syntax optimization, independent of the component's theory:
      // e iff conjunction needs the existing k+1 direct implication clauses.
      const auto kind = terms.get(encoding).kind;
      const auto children = terms.get(encoding).children;
      if (kind == core::TermKind::And) {
        for (const auto child : children) {
          clausifier.assert_formula(terms.mk_implies(equality, child));
          ++bridge_clauses;
        }
        clausifier.assert_formula(terms.mk_implies(encoding, equality));
        ++bridge_clauses;
      } else {
        clausifier.assert_formula(terms.mk_implies(equality, encoding));
        clausifier.assert_formula(terms.mk_implies(encoding, equality));
        bridge_clauses += 2;
      }
    }
    const auto literal = clausifier.ensure_theory_atom(equality).lit;
    registered.emplace(key, theory::InterfaceRelation{pair.lhs, pair.rhs, pair.sort, literal,
                                                      theory::InterfaceRelationValue::Equal});
    return literal;
  };
  if (guided) {
    for (const auto& atom : initial_atoms) {
      const auto kind = terms.get(atom.term).kind;
      const auto children = terms.get(atom.term).children;
      if (kind == core::TermKind::Equality && children.size() == 2) {
        const auto sort = terms.get(children[0]).sort;
        static_cast<void>(materialize({children[0], children[1], sort}));
      }
    }
  } else {
    for (const auto& scope : plan.scopes()) {
      for (std::size_t lhs = 0; lhs < scope.terms.size(); ++lhs) {
        for (std::size_t rhs = lhs + 1; rhs < scope.terms.size(); ++rhs) {
          static_cast<void>(materialize({scope.terms[lhs], scope.terms[rhs], scope.sort}));
        }
      }
    }
  }

  statistics.set(util::StatKey::CombinationComponents, components.size());
  statistics.set(util::StatKey::CombinationSharedTerms, shared_terms);
  statistics.set(util::StatKey::CombinationArrangementPairs, total_pairs);
  statistics.set(util::StatKey::CombinationModelEnabled, guided ? 1 : 0);
  statistics.set(util::StatKey::CombinationModelTotalPairs, total_pairs);
  for (const auto* key :
       {":combination.model.complete-fallbacks", ":combination.model.fallback-budget",
        ":combination.model.fallback-unsupported", ":combination.model.fallback-unknown",
        ":combination.model.fallback-resource-limit", ":combination.component-checks",
        ":combination.online-components.integer-completions",
        ":combination.online-components.rebuilds", ":combination.components.full-builds",
        ":combination.components.incremental-growths"}) {
    statistics.set_dynamic(key, 0);
  }
  std::vector<std::vector<theory::ComponentAtom>> atoms_by_component(components.size());
  std::vector<theory::TheoryComponent*> online_components;
  std::vector<std::size_t> online_order = recipe.online_order;
  if (recipe.online) {
    auto sorted = online_order;
    std::sort(sorted.begin(), sorted.end());
    if (sorted.size() != components.size())
      throw std::logic_error("incomplete online recipe order");
    for (std::size_t index = 0; index < sorted.size(); ++index) {
      if (sorted[index] != index)
        throw std::logic_error("online recipe order is not a permutation");
    }
    for (const auto index : online_order) online_components.push_back(components[index]);
  }
  std::vector<theory::ComponentAtom> propositional_atoms;
  std::size_t installed_atoms = 0;
  IntegerBounds integer_bounds;
  std::unordered_map<core::TermId, std::size_t> bound_counts;
  const auto register_bound = [&](IntegerBoundKey key, sat::Lit literal) {
    auto [position, inserted] = integer_bounds.try_emplace(std::move(key), literal);
    if (inserted && recipe.integer_bound_lemmas) {
      const auto prior = bound_counts[position->first.first]++;
      const auto cutoff = recipe.integer_bound_lemma_cutoff;
      if (cutoff != 0 && prior > cutoff) {
        if (installed_atoms == 0 && prior - 1 == cutoff)
          statistics.increment(util::StatKey::LiaInitialClippedTerms);
        position->second.eligible = false;
        statistics.increment(util::StatKey::LiaSkippedBoundLinks);
      }
    }
    return position;
  };
  const auto link_bound = [&](IntegerBounds::const_iterator position, bool initial) {
    link_integer_bound(integer_bounds, position, initial, [&](const sat::Clause& clause) {
      backend.add_clause(clause);
      statistics.increment(initial ? util::StatKey::LiaInitialBoundLemmas
                                   : util::StatKey::LiaSplitBoundLemmas);
    });
  };
  std::set<int> integer_choice_variables;
  std::size_t installed_pairs = 0;
  const auto install_atoms = [&]() {
    detach_dispatcher();
    // Every producer uses this boundary, including generated interface
    // encodings. Complete the registry before taking any view of its storage.
    if (recipe.prepare_boolean) recipe.prepare_boolean(clausifier);
    const bool first = statistics.get(util::StatKey::CombinationComponentsFullBuilds) == 0;
    CombinationTimer timer(statistics, recipe.timing_keys[first ? 0 : 1]);
    std::vector<std::vector<theory::ComponentAtom>> additions(components.size());
    const auto& all = clausifier.theory_atoms();
    for (std::size_t atom_index = installed_atoms; atom_index < all.size(); ++atom_index) {
      if (all[atom_index].term == core::kInvalidTermId) continue;
      std::optional<std::size_t> owner;
      for (std::size_t index = 0; index < components.size(); ++index) {
        if (components[index]->owns_atom(all[atom_index].term)) {
          if (owner.has_value()) throw UnsupportedCombination("ambiguous generated atom ownership");
          owner = index;
        }
      }
      if (!owner.has_value()) {
        if (!boolean_constant(all[atom_index].term))
          throw UnsupportedCombination("generated atom has no owner");
        propositional_atoms.push_back(component_atom(all[atom_index]));
        continue;
      }
      const auto atom = component_atom(all[atom_index]);
      // Index exact ordinary input bounds too. Fractional input thresholds may
      // deliberately remain unrounded, so they cannot replace a progress bound.
      const auto& node = terms.get(atom.term);
      if (recipe.integer_splits && node.kind == core::TermKind::Le &&
          terms.get(node.children[0]).sort == terms.symbols().int_sort()) {
        const auto normalized = theory::arithmetic::normalize_atom(terms, atom.term);
        if (normalized.polynomial.terms().size() == 1) {
          const auto [term, coefficient] = *normalized.polynomial.terms().begin();
          const auto threshold = normalized.rhs / coefficient;
          if (threshold.is_integer()) {
            const bool lower_branch = coefficient.sign() > 0;
            auto floor = lower_branch ? threshold : threshold - util::Rational(1);
            register_bound(IntegerBoundKey{term, std::move(floor)},
                           lower_branch ? atom.lit : sat::Lit{-atom.lit.value});
          }
        }
      }
      additions[*owner].push_back(atom);
      atoms_by_component[*owner].push_back(atom);
    }
    if (recipe.integer_bound_lemmas && installed_atoms == 0) {
      statistics.increment(util::StatKey::LiaInitialBoundTerms, bound_counts.size());
      for (auto it = integer_bounds.begin(); it != integer_bounds.end(); ++it) link_bound(it, true);
    }
    for (std::size_t index = 0; index < components.size(); ++index) {
      components[index]->register_atoms(additions[index]);
      const auto& id = plan.descriptors()[index].id;
      statistics.set_dynamic(":no.mixed." + id + "-atoms", atoms_by_component[index].size());
      if (!first)
        statistics.increment_dynamic(":combination.components.incremental-" + id + "-atoms",
                                     additions[index].size());
    }
    if (recipe.online) {
      dispatcher = std::make_unique<ComponentDispatcher>(
          online_components, [&](sat::Lit phase) { backend.phase(phase); },
          [&] {
            record_theory_conflict(statistics);
            return terminator.conflict_limit_reached();
          },
          recipe.forgettable_clauses);
      const bool growing = detached != nullptr;
      if (growing) {
        dispatcher->take_routes_from(*detached);
        detached.reset();
      }
      std::size_t writes = 0;
      const auto registration_start = std::chrono::steady_clock::now();
      for (std::size_t index = 0; index < online_order.size(); ++index) {
        const auto& batch = additions[online_order[index]];
        dispatcher->register_atoms(index, batch);
        writes += batch.size();
      }
      const auto elapsed = std::chrono::steady_clock::now() - registration_start;
      statistics.increment(
          util::StatKey::TimeCombinationRouteRegistrationNs,
          static_cast<std::uint64_t>(
              std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count()));
      statistics.increment(util::StatKey::CombinationRouteWrites, writes);
      statistics.increment(util::StatKey::CombinationGrowthRouteWrites, growing ? writes : 0);
      for (std::size_t index = 0; index < online_order.size(); ++index) {
        for (const auto phase : online_components[index]->phase_literals()) backend.phase(phase);
      }
      assignment_connection = std::make_unique<AssignmentConnection>(backend, *dispatcher);
      if (propositional_atoms.empty()) {
        for (const auto& atoms : atoms_by_component) {
          for (const auto& atom : atoms)
            backend.add_observed_var(atom.lit.value < 0 ? -atom.lit.value : atom.lit.value);
        }
      } else {
        // Driver-owned Boolean atoms need the same SAT observation contract as
        // component atoms. Preserve registry order for the standalone recipe;
        // dropping these observations changes SAT elimination and search.
        for (const auto& atom : all) {
          if (atom.term != core::kInvalidTermId)
            backend.add_observed_var(atom.lit.value < 0 ? -atom.lit.value : atom.lit.value);
        }
      }
      statistics.increment(util::StatKey::CombinationOnlineComponentsRebuilds);
    } else {
      for (auto* component : components)
        component->bind_assignment_view(sat::TrailView(completed_assignment));
    }
    statistics.increment(first ? util::StatKey::CombinationComponentsFullBuilds
                               : util::StatKey::CombinationComponentsIncrementalGrowths);
    installed_atoms = all.size();
    installed_pairs = registered.size();
    statistics.set(util::StatKey::CombinationArrangementBridgeClauses, bridge_clauses);
    statistics.set(util::StatKey::CombinationModelMaterializedPairs, installed_pairs);
    statistics.set(util::StatKey::TheoryAtoms, all.size());
  };
  install_atoms();
  statistics.set(util::StatKey::CombinationOnlineComponentsEnabled, recipe.online ? 1 : 0);
  std::vector<sat::Lit> active_choices;
  std::size_t decision_batches = 0;
  std::uint64_t epoch = 0;
  ComponentModelCoordinator coordinator;
  const auto fallback = [&](util::StatKey reason) {
    auto complete = recipe;
    complete.model_guided = false;
    CheckSatOutcome outcome;
    {
      CombinationTimer timer(statistics, recipe.timing_keys[2]);
      outcome = solve_component_recipe_impl(terms, assertions, conversions, options, statistics,
                                            complete, fresh_integer_atoms);
    }
    statistics.set(util::StatKey::CombinationModelEnabled, 1);
    statistics.increment(util::StatKey::CombinationModelCompleteFallbacks);
    statistics.increment(reason);
    outcome.statistics = statistics;
    return outcome;
  };
  while (true) {
    if (auto stop = terminator.stop_outcome()) return *stop;
    if (guided && decision_batches >= recipe.decision_budget)
      return fallback(util::StatKey::CombinationModelFallbackBudget);
    if (installed_pairs != registered.size()) install_atoms();
    for (const auto choice : active_choices) backend.assume(choice);
    statistics.increment(util::StatKey::SatSolveCalls);
    sat::SatResult sat_result;
    {
      CombinationTimer timer(statistics, recipe.timing_keys[3]);
      const auto resume_start = std::chrono::steady_clock::now();
      sat_result = backend.solve();
      if (statistics.get(util::StatKey::LiaBranchingSatResumes) != 0)
        statistics.increment(
            util::StatKey::TimeLiaBranchingResumedSatUs,
            static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
                                           std::chrono::steady_clock::now() - resume_start)
                                           .count()));
    }
    publish_sat_stats(backend.statistics(), statistics);
    if (auto stop = terminator.stop_outcome()) return *stop;
    if (sat_result != sat::SatResult::Unsat && recipe.growth_pending && recipe.growth_pending() &&
        (!dispatcher || !dispatcher->failure().has_value())) {
      detach_dispatcher();
      recipe.grow(clausifier, [&](core::TermId lhs, core::TermId rhs) {
        const auto sort = terms.get(lhs).sort;
        // The wrapper retains its interface eligibility check. Non-interface
        // equalities are subsequently registered by ordinary clausification.
        static_cast<void>(materialize({lhs, rhs, sort}));
      });
      install_atoms();
      statistics.increment(util::StatKey::EufConflictAckDemandSatResumes);
      continue;
    }
    // Lemma queue: an online component that must add consequences over new
    // atoms stops the search; its queue is drained here, at the established
    // growth boundary, and the problem is solved again. An UNSAT result with a
    // stop pending is still UNSAT, since lemmas only strengthen the formula.
    if (dispatcher && dispatcher->lemmas_pending().has_value() &&
        sat_result == sat::SatResult::Sat) {
      if (!recipe.prepare_lemmas) {
        return {CheckSatResult::Unsupported,
                "a component queued lemmas but the recipe cannot prepare them", statistics, "",
                InconclusiveReason::Unsupported};
      }
      const std::size_t owner = online_order.at(*dispatcher->lemmas_pending());
      std::vector<core::TermId> lemmas = components[owner]->take_lemmas(recipe.lemma_batch);
      if (lemmas.empty()) {
        throw std::logic_error("a component reported queued lemmas but supplied none");
      }
      detach_dispatcher();
      statistics.increment(util::StatKey::CombinationLemmasBatches);
      statistics.increment(util::StatKey::CombinationLemmasFormulas, lemmas.size());
      {
        CombinationTimer timer(statistics, recipe.timing_keys[4]);
        for (const auto formula : recipe.prepare_lemmas(std::move(lemmas))) {
          clausifier.assert_formula(formula);
        }
      }
      install_atoms();
      continue;
    }
    if (dispatcher && dispatcher->failure().has_value()) {
      const auto& failure = *dispatcher->failure();
      const bool unsupported = failure.status == theory::TheoryCheckStatus::Unsupported;
      const auto reason = unsupported ? InconclusiveReason::Unsupported
                          : failure.status == theory::TheoryCheckStatus::Cancelled
                              ? InconclusiveReason::Cancelled
                          : failure.status == theory::TheoryCheckStatus::ResourceLimit
                              ? InconclusiveReason::ResourceLimit
                              : InconclusiveReason::Unknown;
      return {unsupported ? CheckSatResult::Unsupported : CheckSatResult::Unknown,
              failure.diagnostic, statistics, "", reason};
    }
    if (sat_result == sat::SatResult::Unsat && !active_choices.empty()) {
      if (std::ranges::any_of(active_choices, [&](sat::Lit choice) {
            return backend.failed(choice) &&
                   integer_choice_variables.contains(std::abs(choice.value));
          }))
        statistics.increment(util::StatKey::LiaBranchingChoiceConflicts);
      sat::Clause clause;
      std::vector<sat::Lit> surviving;
      for (const auto choice : active_choices) {
        if (backend.failed(choice))
          clause.push_back(sat::Lit{-choice.value});
        else
          surviving.push_back(choice);
      }
      if (clause.empty()) {
        for (const auto choice : active_choices) clause.push_back(sat::Lit{-choice.value});
        surviving.clear();
      }
      backend.add_clause(clause);
      active_choices = std::move(surviving);
      statistics.increment(util::StatKey::NoInterfaceModelEqualityBlockingClauses);
      continue;
    }
    if (sat_result != sat::SatResult::Sat) return {map_sat_result(sat_result), "", statistics, ""};
    ++epoch;
    statistics.increment(util::StatKey::CombinationRounds);
    std::vector<theory::InterfaceRelation> arrangement;
    for (const auto& [key, relation] : registered) {
      static_cast<void>(key);
      auto assigned = relation;
      const auto value =
          backend.value(relation.equality_lit.value < 0 ? -relation.equality_lit.value
                                                        : relation.equality_lit.value);
      if (!value.has_value()) throw std::logic_error("SAT model omitted an interface equality");
      assigned.value = (*value == (relation.equality_lit.value > 0))
                           ? theory::InterfaceRelationValue::Equal
                           : theory::InterfaceRelationValue::Disequal;
      arrangement.push_back(assigned);
    }
    {
      CombinationTimer timer(statistics, recipe.timing_keys[5]);
      if (!recipe.online) {
        completed_assignment.clear();
        for (const auto& atoms : atoms_by_component) {
          for (const auto& atom : atoms) {
            const int var = std::abs(atom.lit.value);
            const auto value = backend.value(var);
            if (!value) throw std::logic_error("SAT model omitted a component atom");
            completed_assignment.assign(*value ? var : -var);
          }
        }
        for (std::size_t index = 0; index < components.size(); ++index) {
          std::vector<theory::AssignedTheoryLiteral> assignment;
          for (const auto& atom : atoms_by_component[index]) {
            const auto literal = completed_assignment.literal(std::abs(atom.lit.value));
            assignment.push_back({atom.term, atom.lit, literal == atom.lit.value});
          }
          components[index]->reset();
          components[index]->assign(assignment);
        }
      }
    }
    ModelBasedCombinationResult combined;
    {
      CombinationTimer timer(statistics, recipe.timing_keys[6]);
      combined = coordinator.reconcile(plan, epoch, components, arrangement, materialize);
    }
    publish(coordinator.statistics(), statistics);
    switch (combined.status) {
      case ModelBasedCombinationStatus::Accept:
        break;
      case ModelBasedCombinationStatus::LearnClause:
        statistics.increment(util::StatKey::TheoryConflicts);
        if (std::all_of(combined.clause.begin(), combined.clause.end(), [&](sat::Lit literal) {
              const auto value = backend.value(std::abs(literal.value));
              return value && *value != (literal.value > 0);
            }))
          record_theory_conflict(statistics);
        backend.add_clause(combined.clause);
        continue;
      case ModelBasedCombinationStatus::PropagateEqualities: {
        // Snapshot every model-dependent fact before materialize() can add
        // clauses/variables and invalidate CaDiCaL's last-model query state.
        std::vector<bool> conflicts;
        conflicts.reserve(combined.equalities.size());
        for (const auto& equality : combined.equalities) {
          for (const auto reason : equality.reasons) {
            const int var = std::abs(reason.value);
            const int actual = dispatcher ? dispatcher->assignment_view().literal(var)
                                          : completed_assignment.literal(var);
            if (actual != reason.value) {
              return {CheckSatResult::Unknown, "equality antecedent is not currently true",
                      statistics, "", InconclusiveReason::Unknown};
            }
          }
          const PairKey key{equality.pair.sort, std::min(equality.pair.lhs, equality.pair.rhs),
                            std::max(equality.pair.lhs, equality.pair.rhs)};
          const auto known = registered.find(key);
          if (!recipe.learn_exported_equalities && known != registered.end()) {
            throw std::logic_error("naming-only equality batch contains an existing pair");
          }
          const int literal = known == registered.end() ? 0 : known->second.equality_lit.value;
          const int actual = literal == 0 ? 0
                             : dispatcher ? dispatcher->assignment_view().literal(std::abs(literal))
                                          : completed_assignment.literal(std::abs(literal));
          conflicts.push_back(literal != 0 && actual == -literal);
        }
        detach_dispatcher();
        statistics.increment(util::StatKey::CombinationEqualityBatches);
        for (std::size_t index = 0; index < combined.equalities.size(); ++index) {
          const auto& equality = combined.equalities[index];
          const auto before = registered.size();
          const auto literal = materialize(equality.pair);
          if (!literal.has_value()) {
            throw std::logic_error("validated equality could not be materialized");
          }
          statistics.increment(util::StatKey::CombinationEqualityFreshPairs,
                               registered.size() - before);
          if (!recipe.learn_exported_equalities) {
            statistics.increment(util::StatKey::CombinationEqualityNamedWithoutProof);
            continue;
          }
          sat::Clause clause{*literal};
          for (const auto reason : equality.reasons) clause.push_back(sat::Lit{-reason.value});
          backend.add_clause(clause);
          statistics.increment(util::StatKey::CombinationEqualityClauses);
          if (conflicts[index]) {
            statistics.increment(util::StatKey::CombinationEqualityConflicts);
            statistics.increment(util::StatKey::TheoryConflicts);
            record_theory_conflict(statistics);
          }
        }
        install_atoms();
        continue;
      }
      case ModelBasedCombinationStatus::DecideEquality:
        ++decision_batches;
        active_choices.insert(active_choices.end(), combined.decision_lits.begin(),
                              combined.decision_lits.end());
        continue;
      case ModelBasedCombinationStatus::IntegerSplit: {
        // Griggio Section 5 ordinary splitting on demand. Neither polarity is
        // implied: manage it as a SAT assumption, retaining failed-choice recovery.
        if (!recipe.integer_splits)
          throw std::logic_error("integer split requested by a disabled recipe");
        const auto request = combined.integer_split;
        if (request.term == core::kInvalidTermId || !request.floor.is_integer() ||
            terms.get(request.term).sort != terms.symbols().int_sort())
          throw std::logic_error("invalid ordinary integer split request");
        IntegerBoundKey key{request.term, request.floor};
        if (const auto found = integer_bounds.find(key); found != integer_bounds.end()) {
          statistics.increment(util::StatKey::LiaBranchingReusedAtoms);
          // Complete checks receive every registered atom. Either polarity
          // excludes this open integer gap, so requesting it again is a bug.
          throw std::logic_error("assigned integer split made no arithmetic progress");
        }
        if (recipe.integer_split_atom_limit != 0 &&
            fresh_integer_atoms >= recipe.integer_split_atom_limit) {
          statistics.increment(util::StatKey::LiaBranchingSplitBudgetExhaustions);
          return {CheckSatResult::Unknown, "integer split atom limit", statistics, "",
                  InconclusiveReason::ResourceLimit};
        }
        detach_dispatcher();
        // Each operation may grow term/atom storage. Retain only owning IDs/values.
        const auto threshold = terms.mk_rational(request.floor, terms.symbols().int_sort());
        const auto bound = terms.mk_le(request.term, threshold);
        const auto literal = clausifier.ensure_theory_atom(bound).lit;
        const auto position = register_bound(std::move(key), literal);
        if (recipe.integer_bound_lemmas) link_bound(position, false);
        ++fresh_integer_atoms;
        statistics.increment(util::StatKey::LiaBranchingUniqueAtoms);
        statistics.set(util::StatKey::LiaBranchingPeakGeneratedAtoms, fresh_integer_atoms);
        install_atoms();
        active_choices.push_back(literal);
        integer_choice_variables.insert(std::abs(literal.value));
        statistics.increment(util::StatKey::LiaBranchingSatResumes);
        continue;
      }
      case ModelBasedCombinationStatus::FreshDecision:
        if (const auto literal = materialize(combined.decision.pair); literal.has_value()) {
          active_choices.push_back(combined.decision.preferred_value ==
                                           theory::InterfaceRelationValue::Equal
                                       ? *literal
                                       : sat::Lit{-literal->value});
          ++decision_batches;
          continue;
        }
        [[fallthrough]];
      case ModelBasedCombinationStatus::Unsupported:
        if (guided) return fallback(util::StatKey::CombinationModelFallbackUnsupported);
        return {CheckSatResult::Unsupported, combined.diagnostic, statistics, "",
                InconclusiveReason::Unsupported};
      case ModelBasedCombinationStatus::Unknown:
        if (guided) return fallback(util::StatKey::CombinationModelFallbackUnknown);
        return {CheckSatResult::Unknown, combined.diagnostic, statistics, "",
                InconclusiveReason::Unknown};
      case ModelBasedCombinationStatus::Cancelled:
        return {CheckSatResult::Unknown, "cancelled", statistics, "",
                InconclusiveReason::Cancelled};
      case ModelBasedCombinationStatus::ResourceLimit:
        if (guided) return fallback(util::StatKey::CombinationModelFallbackResourceLimit);
        return {CheckSatResult::Unknown, combined.diagnostic, statistics, "",
                InconclusiveReason::ResourceLimit};
    }
    CheckSatOutcome outcome{CheckSatResult::Sat, "", statistics, ""};
    if (options.produce_model) {
      std::vector<theory::ComponentModelFragment> fragments;
      for (std::size_t index = 0; index < components.size(); ++index) {
        auto fragment = components[index]->export_model(coordinator.model_tokens()[index]);
        validate_component_fragment(terms, plan.descriptors()[index], plan.component_scopes(index),
                                    coordinator.model_tokens()[index],
                                    guided ? &coordinator.model_projections()[index] : nullptr,
                                    arrangement, fragment);
        fragments.push_back(std::move(fragment));
      }
      std::size_t completed = 0;
      std::vector<theory::ComponentModelFact> propositional_facts;
      propositional_facts.reserve(propositional_atoms.size());
      for (const auto& atom : propositional_atoms) {
        const auto value = backend.value(std::abs(atom.lit.value));
        propositional_facts.push_back({atom.term, value.value_or(false) == (atom.lit.value > 0)});
      }
      outcome.typed_model = assemble_component_model(terms, assertions, fragments, conversions,
                                                     &completed, &statistics, propositional_facts);
      statistics.set(util::StatKey::ModelInventedIntValues, completed);
      outcome.statistics = statistics;
    }
    return outcome;
  }
} catch (const UnsupportedCombination& error) {
  return {CheckSatResult::Unsupported, error.what(), statistics, "",
          InconclusiveReason::Unsupported};
}

}  // namespace

CheckSatOutcome solve_component_recipe(core::TermManager& terms,
                                       std::span<const core::TermId> assertions,
                                       const ModelConversionChain& conversions,
                                       const CheckSatOptions& options, util::Statistics& statistics,
                                       const CombinationRecipe& recipe) {
  // Complete fallback creates a second SAT space while the first is still alive.
  // Charge both spaces to this solve; their bound-to-literal maps remain separate.
  std::size_t fresh_integer_atoms = 0;
  return solve_component_recipe_impl(terms, assertions, conversions, options, statistics, recipe,
                                     fresh_integer_atoms);
}

}  // namespace primo::smt
