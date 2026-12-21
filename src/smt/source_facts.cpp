#include "smt/source_facts.hpp"

#include <algorithm>
#include <cstddef>
#include <ostream>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "core/term.hpp"
#include "core/term_manager.hpp"
#include "smt/preprocessing.hpp"
#include "smtlib/term_printer.hpp"
#include "theory/arithmetic/lra_atom.hpp"

namespace primo::smt {
namespace {
using core::TermId;
using core::TermKind;

// A one-variable order atom has a readable endpoint. Its equivalence to the
// actual prepared literal is checked separately by the proof consumer.
std::pair<TermId, util::Rational> isolated_bound(core::TermManager& terms, TermId bound) {
  const auto kind = terms.get(bound).kind;
  if (kind != TermKind::Le && kind != TermKind::Lt) return {bound, util::Rational(1)};
  const auto atom = theory::arithmetic::normalize_atom(terms, bound);
  const auto& coeffs = atom.polynomial.terms();
  if (coeffs.size() != 1) return {bound, util::Rational(1)};
  const auto& [variable, weight] = *coeffs.begin();
  const auto endpoint = terms.mk_rational(atom.rhs / weight);
  const auto [left, right] =
      weight.sign() > 0 ? std::pair{variable, endpoint} : std::pair{endpoint, variable};
  return {kind == TermKind::Le ? terms.mk_le(left, right) : terms.mk_lt(left, right),
          weight.sign() > 0 ? weight : -weight};
}
}  // namespace

std::size_t SourceFacts::add(Fact fact) {
  const auto [it, inserted] = by_term_.try_emplace(fact.conclusion, facts_.size());
  if (inserted) facts_.push_back(std::move(fact));
  return it->second;
}
std::size_t SourceFacts::add_source(TermId term) {
  // Preserve a direct source if an earlier assertion also contained this term.
  const auto id = facts_.size();
  facts_.push_back({Rule::Source, term, source_count_++, {}, {}});
  by_term_.insert_or_assign(term, id);
  return id;
}
std::vector<TermId> SourceFacts::source_roots() const {
  std::vector<TermId> roots(source_count_);
  for (const auto& entry : facts_)
    if (entry.rule == Rule::Source) roots.at(entry.source_index) = entry.conclusion;
  return roots;
}

void SourceFacts::add_projection(TermId term, std::size_t root, std::string path) {
  if (by_term_.contains(term)) return;
  add({Rule::Project, term, paths_.size(), {root}, {}});
  paths_.push_back(std::move(path));
}

// Both AMO and equality definitions forbid choosing two edges of a
// triangle while denying the third. Record only the transitive implication;
// replay must discharge the missing endpoint disequality from source.
void SourceFacts::record_domain_clause(const core::TermManager& terms, TermId clause) {
  if (!native_) return;
  const auto& node = terms.get(clause);
  if (node.kind != TermKind::Or) return;
  std::vector<TermId> edges;
  for (const auto literal : node.children) {
    const auto& sign = terms.get(literal);
    if (sign.kind != TermKind::Not) continue;
    const auto edge = sign.children.at(0);
    const auto& eq = terms.get(edge);
    if (eq.kind != TermKind::Equality ||
        terms.get(eq.children.at(0)).sort != terms.symbols().real_sort())
      return;
    edges.push_back(edge);
  }
  if (edges.size() != 2) return;
  const auto& first = terms.get(edges[0]).children;
  const auto& second = terms.get(edges[1]).children;
  for (std::size_t i = 0; i != 2; ++i)
    for (std::size_t j = 0; j != 2; ++j)
      if (first[i] == second[j]) {
        domain_paths_.push_back({first[1 - i], first[i], second[1 - j]});
        return;
      }
}

void SourceFacts::add_implication(std::vector<TermId> premises, TermId conclusion) {
  if (premises.empty() || std::ranges::find(premises, conclusion) != premises.end()) return;
  implications_.push_back({std::move(premises), conclusion});
}

void SourceFacts::record_solved(core::TermManager& terms, const std::vector<TermId>& before,
                                const SolvedConstantSubstitutionResult& after,
                                const std::vector<SolvedRealEquality>& witnesses) {
  if (witnesses.empty() && ((!native_ && !record_implications_) || after.substitutions.empty()))
    return;
  struct Definition {
    std::size_t fact;
    TermId replacement;
  };
  std::unordered_map<TermId, Definition> definitions;
  for (const auto& w : witnesses) {
    // Capture the combination only when every current equation has an earlier
    // derivation. A changed term is never silently treated as a source root.
    if (!std::ranges::all_of(w.premises,
                             [&](const auto& p) { return by_term_.contains(p.first); })) {
      if (native_) conditional_pivots_.push_back({w.variable, w.definition, w.premises});
      continue;
    }
    Fact fact{Rule::Linear, terms.mk_eq(w.variable, w.definition), 0, {}, {}};
    for (const auto& [term, weight] : w.premises) {
      fact.premises.push_back(by_term_.at(term));
      fact.weights.push_back(weight);
    }
    definitions.emplace(w.variable, Definition{add(std::move(fact)), w.definition});
  }
  if (definitions.empty() && !native_ && !record_implications_) return;
  std::unordered_set<TermId> replaced;
  for (const auto& substitution : after.substitutions) replaced.insert(substitution.first);
  const auto selected_variables = [&](TermId original, bool guarded) {
    std::vector<TermId> todo{original};
    std::unordered_set<TermId> seen;
    std::vector<TermId> variables;
    bool complete = true;
    while (!todo.empty() && complete) {
      const auto t = todo.back();
      todo.pop_back();
      if (!seen.insert(t).second) continue;
      if (definitions.contains(t) || (guarded && replaced.contains(t))) {
        variables.push_back(t);
        if (!guarded && variables.size() > 8) complete = false;
      } else if (replaced.contains(t)) {
        complete = false;
      } else {
        const auto& children = terms.get(t).children;
        todo.insert(todo.end(), children.begin(), children.end());
      }
    }
    if (!complete) variables.clear();
    std::ranges::sort(variables);
    return variables;
  };
  if (native_ || record_implications_) {
    std::vector<TermId> changed_atoms;
    for (const auto& [from, to] : after.proof_rewrites) {
      if (from == to) continue;
      const auto& node = terms.get(from);
      if ((!record_implications_ && (node.kind == TermKind::Le || node.kind == TermKind::Lt)) ||
          (node.kind == TermKind::Equality &&
           (record_implications_
                ? terms.get(node.children.front()).sort != terms.symbols().bool_sort()
                : terms.get(node.children.front()).sort == terms.symbols().real_sort())))
        changed_atoms.push_back(from);
    }
    std::ranges::sort(changed_atoms);
    const std::unordered_map<TermId, TermId> replacements(after.substitutions.begin(),
                                                          after.substitutions.end());
    for (auto from : changed_atoms) {
      AtomRewrite rewrite{from, after.proof_rewrites.at(from), {}};
      const auto variables = selected_variables(from, true);
      if (record_implications_) {
        // Transport either polarity through the actual source orientation
        // of the definitions. Do not treat a solved variable as an axiom.
        std::vector<TermId> guards;
        for (auto var : variables) {
          const auto definition = after.proof_definitions.find(var);
          if (definition == after.proof_definitions.end()) break;
          guards.push_back(definition->second);
        }
        // A theory-specific substitution may have no direct equality witness.
        if (guards.empty() || guards.size() != variables.size()) continue;
        const auto& target = terms.get(rewrite.to);
        if (target.kind == TermKind::Equality) {
          auto forward = guards;
          forward.push_back(from);
          add_implication(std::move(forward), rewrite.to);
          guards.push_back(rewrite.to);
        } else if (target.kind != TermKind::BoolValue || !target.bool_value) {
          continue;
        }
        add_implication(std::move(guards), from);
        continue;
      }
      for (const auto var : variables) {
        const auto eq = terms.mk_eq(var, replacements.at(var));
        const auto it = definitions.find(var);
        rewrite.equalities.push_back(
            {eq, it == definitions.end() ? std::nullopt : std::optional{it->second.fact}});
      }
      if (!rewrite.equalities.empty()) atom_rewrites_.push_back(std::move(rewrite));
    }
  }
  if (record_implications_) return;
  std::vector<TermId> pending(before.rbegin(), before.rend());
  std::unordered_set<TermId> visited;
  while (!pending.empty()) {
    const auto original = pending.back();
    pending.pop_back();
    if (!visited.insert(original).second) continue;
    const auto& node = terms.get(original);
    if (node.kind == TermKind::And)
      pending.insert(pending.end(), node.children.rbegin(), node.children.rend());
    const auto source = by_term_.find(original);
    const auto outcome = after.proof_rewrites.find(original);
    if (outcome == after.proof_rewrites.end()) continue;
    const TermId changed = outcome->second;
    if (source == by_term_.end() || changed == original || by_term_.contains(changed)) continue;
    const auto kind = terms.get(changed).kind;
    const bool contradiction = kind == TermKind::BoolValue && !terms.get(changed).bool_value;
    // A negative prepared unit is keyed by its signed formula. Keep the
    // negation in the substitution conclusion so use_unit can select it.
    const auto atom_kind =
        kind == TermKind::Not ? terms.get(terms.get(changed).children[0]).kind : kind;
    if (atom_kind != TermKind::Le && atom_kind != TermKind::Lt && !contradiction) continue;
    const auto source_id = source->second;
    const auto variables = selected_variables(original, false);
    if (variables.empty()) continue;
    std::vector<std::pair<TermId, std::size_t>> steps;
    TermId intermediate = original;
    for (const auto variable : variables) {
      const auto definition = definitions.at(variable);
      const auto next =
          variables.size() == 1
              ? changed
              : apply_one_solved_definition(terms, intermediate, variable, definition.replacement);
      if (next != intermediate) steps.emplace_back(next, definition.fact);
      intermediate = next;
    }
    if (steps.empty() || intermediate != changed) continue;
    const auto [isolated, scale] = isolated_bound(terms, changed);
    steps.back().first = isolated;
    auto id = source_id;
    for (const auto& [target, equality] : steps) {
      Fact step{Rule::Substitute, target, 0, {id, equality}, {}};
      if (target == isolated && scale != util::Rational(1))
        step.weights = {util::Rational(1), scale};
      id = add(std::move(step));
    }
    if (isolated != changed) add({Rule::Normalize, changed, 0, {id}, {scale, util::Rational(1)}});
  }
}

void SourceFacts::record_normalization(TermId from, TermId to) {
  const auto premise = by_term_.find(from);
  if (from != to && premise != by_term_.end() && !by_term_.contains(to))
    add({Rule::Normalize, to, 0, {premise->second}, {}});
}

void SourceFacts::use_unit(TermId term, std::size_t clause) {
  const auto found = by_term_.find(term);
  if (found != by_term_.end() && facts_[found->second].rule != Rule::Source &&
      facts_[found->second].rule != Rule::Project)
    uses_.emplace_back(clause, found->second);
}
void SourceFacts::record_bound_conflict(core::TermManager& terms,
                                        const std::vector<std::pair<TermId, bool>>& support) {
  if (native_ && std::ranges::any_of(support, [&](const auto& row) {
        return terms.get(row.first).kind == TermKind::Equality;
      })) {
    add_bound(terms.mk_bool(false), support);
    return;
  }
  for (const auto& [term, positive] : support)
    if (!by_term_.contains(positive ? term : terms.mk_not(term))) return;
  bound_conflict_ = support;
}

bool SourceFacts::close(core::TermManager& terms) {
  const auto falsity = terms.mk_bool(false);
  if (const auto found = by_term_.find(falsity); found != by_term_.end()) {
    std::size_t id = found->second;
    if (facts_[id].rule == Rule::Source) {
      // The frontend folded an original assertion. Prove from its actual
      // occurrence that the original formula normalizes to false.
      facts_.push_back({Rule::Normalize, falsity, 0, {id}, {}});
      id = facts_.size() - 1;
    }
    uses_.emplace_back(0, id);
    return true;
  }
  for (std::size_t i = 0; i < facts_.size(); ++i) {
    const auto t = facts_[i].conclusion;
    const auto node = terms.get(t);
    TermId opposite;
    if (node.kind == TermKind::Le)
      opposite = terms.mk_lt(node.children[1], node.children[0]);
    else if (node.kind == TermKind::Lt)
      opposite = terms.mk_le(node.children[1], node.children[0]);
    else
      opposite = terms.mk_not(t);
    const auto p = by_term_.find(opposite);
    if (p == by_term_.end() || i == p->second) continue;
    if (node.kind == TermKind::BoolValue) continue;
    const auto id = add({Rule::Close, falsity, 0, {i, p->second}, {}});
    if (facts_[id].rule != Rule::Close) continue;
    uses_.emplace_back(0, id);
    return true;
  }
  return false;
}

bool SourceFacts::write(std::ostream& out, const core::TermManager& terms) const {
  std::vector<bool> needed(facts_.size());
  for (const auto& use : uses_) needed[use.second] = true;
  for (std::size_t i = facts_.size(); i-- > 0;)
    if (needed[i])
      for (auto p : facts_[i].premises) needed[p] = true;
  std::vector<std::size_t> ids(facts_.size());
  std::size_t next = 0;
  bool projected = false;
  for (std::size_t i = 0; i < facts_.size(); ++i) {
    if (!needed[i]) continue;
    const auto& f = facts_[i];
    ids[i] = ++next;
    if (f.rule == Rule::Source) {
      out << "\n    (source " << f.source_index << ')';
      continue;
    }
    const char* name = f.rule == Rule::Project      ? "project"
                       : f.rule == Rule::Linear     ? "linear"
                       : f.rule == Rule::Substitute ? "substitute"
                       : f.rule == Rule::Normalize  ? "normalize"
                                                    : "close";
    out << "\n    (" << name << ' ';
    smtlib::print_ground_term(out, terms, f.conclusion);
    for (std::size_t j = 0; j < f.premises.size(); ++j) {
      const auto id = ids[f.premises[j]];
      if (f.rule == Rule::Linear) {
        out << " (weight " << id << ' ';
        smtlib::print_rational(out, f.weights[j]);
        out << ')';
      } else
        out << ' ' << id;
    }
    if (f.rule == Rule::Project) {
      projected = true;
      out << ' ' << paths_.at(f.source_index);
    }
    out << ')';
  }
  for (const auto& [clause, fact] : uses_)
    out << "\n    (use " << clause << ' ' << ids[fact] << ')';
  return projected;
}
}  // namespace primo::smt
