#include "theory/arithmetic/lia_split_certificate.hpp"

#include <cstddef>
#include <functional>
#include <iterator>
#include <map>
#include <optional>
#include <span>
#include <stdexcept>
#include <utility>
#include <vector>

#include "sat/lit.hpp"
#include "theory/arithmetic/lia_certificate.hpp"
#include "theory/arithmetic/lra_certificate.hpp"
#include "theory/arithmetic/lra_tableau.hpp"
#include "util/rational.hpp"

namespace primo::theory::arithmetic {
namespace {
using util::Rational;
using Coefficients = std::map<std::size_t, Rational>;

struct Row {
  Coefficients coefficients;
  Rational rhs;
};
struct Stopped {
  LiaCertificateStatus status;
};

Row canonical(const LiaCertificatePremise& premise) {
  Row row{{}, premise.rhs};
  if (!row.rhs.is_integer()) throw std::invalid_argument("noninteger split-certificate bound");
  for (const auto& [variable, coefficient] : premise.coefficients) {
    if (!coefficient.is_integer())
      throw std::invalid_argument("noninteger split-certificate coefficient");
    row.coefficients[variable] += coefficient;
  }
  std::erase_if(row.coefficients, [](const auto& entry) { return entry.second.is_zero(); });
  return row;
}

LiaCertificatePremise premise(const Row& row) {
  return {{row.coefficients.begin(), row.coefficients.end()}, row.rhs};
}

Row evaluate(const std::vector<Row>& rows, const LiaCertificateCut& cut,
             const std::function<void()>& poll) {
  Row result;
  for (const auto& [reference, weight] : cut.antecedents) {
    poll();
    const auto& row = rows.at(reference);
    result.rhs += weight * row.rhs;
    for (const auto& [variable, coefficient] : row.coefficients) {
      poll();
      result.coefficients[variable] += weight * coefficient;
    }
  }
  std::erase_if(result.coefficients, [](const auto& entry) { return entry.second.is_zero(); });
  for (auto& [variable, coefficient] : result.coefficients) {
    static_cast<void>(variable);
    coefficient /= cut.divisor;
    if (!coefficient.is_integer()) throw std::logic_error("split cut has noninteger coefficient");
  }
  result.rhs = (result.rhs / cut.divisor).floor();
  return result;
}

void finish(std::span<const LiaCertificatePremise> premises, LiaCertificateResult& proof,
            std::size_t contradiction, const std::function<void()>& poll) {
  std::vector<bool> needed(proof.cuts.size(), false);
  std::vector<std::size_t> pending{contradiction};
  while (!pending.empty()) {
    poll();
    const auto reference = pending.back();
    pending.pop_back();
    if (reference < premises.size() || needed[reference - premises.size()]) continue;
    needed[reference - premises.size()] = true;
    for (const auto& [parent, weight] : proof.cuts[reference - premises.size()].antecedents) {
      static_cast<void>(weight);
      pending.push_back(parent);
    }
  }
  std::vector<std::size_t> remapped(premises.size() + proof.cuts.size());
  for (std::size_t i = 0; i < premises.size(); ++i) remapped[i] = i;
  std::vector<LiaCertificateCut> retained;
  for (std::size_t i = 0; i < proof.cuts.size(); ++i) {
    poll();
    if (!needed[i]) continue;
    auto cut = proof.cuts[i];
    for (auto& [parent, weight] : cut.antecedents) {
      static_cast<void>(weight);
      parent = remapped[parent];
    }
    remapped[premises.size() + i] = premises.size() + retained.size();
    retained.push_back(std::move(cut));
  }
  proof.pruned_steps = proof.cuts.size() - retained.size();
  proof.cuts = std::move(retained);
  proof.contradiction = remapped[contradiction];
  if (!check_lia_certificate(premises, proof))
    throw std::logic_error("split elimination failed independent integer-cut replay");
  poll();
  proof.status = LiaCertificateStatus::Verified;
  proof.split_successes = 1;
}

}  // namespace

std::optional<LiaCertificateCut> eliminate_lia_split(
    std::span<const LiaCertificatePremise> root_rows, const LiaCertificatePremise& assumption,
    std::span<const Rational> weights) {
  if (weights.size() != root_rows.size() + 1) return std::nullopt;
  std::vector<LraCertificatePremise> linear;
  try {
    for (const auto& row : root_rows) {
      const auto normalized = canonical(row);
      linear.push_back({{normalized.coefficients.begin(), normalized.coefficients.end()},
                        normalized.rhs,
                        false});
    }
    const auto split = canonical(assumption);
    if (split.coefficients.empty()) return std::nullopt;
    linear.push_back({{split.coefficients.begin(), split.coefficients.end()}, split.rhs, false});
  } catch (const std::invalid_argument&) {
    return std::nullopt;
  }
  if (!check_lra_certificate(linear, weights)) return std::nullopt;
  const auto scale = Rational::primitive_integer_scale(weights);
  const auto alpha = scale * weights.back();
  LiaCertificateCut cut;
  cut.divisor = alpha.is_zero() ? Rational(1) : alpha;
  for (std::size_t i = 0; i < root_rows.size(); ++i) {
    if (!weights[i].is_zero()) cut.antecedents.emplace_back(i, scale * weights[i]);
  }
  return cut;
}

LiaCertificateResult reconstruct_lia_split_certificate(
    std::span<const LiaCertificatePremise> premises, const std::function<bool()>& cancelled,
    LiaCertificateLimits limits) {
  LiaCertificateResult proof;
  const auto poll = [&] {
    if (cancelled && cancelled()) throw Stopped{LiaCertificateStatus::Interrupted};
  };
  const auto check_size = [&](const Rational& value) {
    poll();
    const auto digits = value.to_string().size() - (value.sign() < 0 ? 1 : 0);
    if (digits > limits.integer_digits) throw Stopped{LiaCertificateStatus::ResourceLimit};
  };
  const auto check_row = [&](const Row& row) {
    check_size(row.rhs);
    for (const auto& [variable, value] : row.coefficients) {
      static_cast<void>(variable);
      check_size(value);
    }
  };
  try {
    poll();
    if (limits.split_checks == 0 || premises.size() > limits.split_rows) return proof;
    if (premises.size() > limits.active_rows) throw Stopped{LiaCertificateStatus::ResourceLimit};
    std::vector<Row> rows;
    std::map<std::size_t, LraVarId> variables;
    for (const auto& source : premises) {
      poll();
      auto row = canonical(source);
      check_row(row);
      for (const auto& [variable, coefficient] : row.coefficients) {
        static_cast<void>(coefficient);
        variables.emplace(variable, 0);
      }
      rows.push_back(std::move(row));
    }
    if (variables.size() > limits.split_variables) return proof;
    using Active = std::map<Coefficients, std::size_t>;
    Active active;
    std::optional<std::size_t> contradiction;
    const auto insert = [&](std::size_t reference) {
      const auto& row = rows[reference];
      if (row.coefficients.empty()) {
        if (row.rhs.sign() < 0) contradiction = reference;
        return;
      }
      const auto [found, added] = active.emplace(row.coefficients, reference);
      if (!added && row.rhs < rows[found->second].rhs) found->second = reference;
      if (active.size() > limits.active_rows) throw Stopped{LiaCertificateStatus::ResourceLimit};
    };
    const auto append = [&](LiaCertificateCut cut, Row row) {
      poll();
      if (proof.cuts.size() >= limits.steps) throw Stopped{LiaCertificateStatus::ResourceLimit};
      check_row(row);
      check_size(cut.divisor);
      for (const auto& [reference, weight] : cut.antecedents) {
        static_cast<void>(reference);
        check_size(weight);
      }
      proof.cuts.push_back(std::move(cut));
      ++proof.generated_steps;
      rows.push_back(std::move(row));
      const auto reference = rows.size() - 1;
      insert(reference);
      return reference;
    };
    for (std::size_t i = 0; i < premises.size(); ++i) {
      insert(i);
      std::vector<Rational> coefficients;
      for (const auto& [variable, coefficient] : rows[i].coefficients) {
        static_cast<void>(variable);
        coefficients.push_back(coefficient);
      }
      if (coefficients.empty()) continue;
      const auto divisor = Rational::gcd(coefficients);
      if (divisor == Rational(1)) continue;
      LiaCertificateCut cut{divisor, {{i, Rational(1)}}};
      auto row = evaluate(rows, cut, poll);
      append(std::move(cut), std::move(row));
    }
    // Primitive sparse integer forms: x_i, x_i+x_j, x_i-x_j. This bounded
    // heuristic chooses probes, not admissible proof rules; see the design note.
    std::vector<Coefficients> directions;
    for (auto first = variables.begin(); first != variables.end(); ++first) {
      directions.push_back({{first->first, Rational(1)}});
      for (auto second = std::next(first); second != variables.end(); ++second) {
        directions.push_back({{first->first, Rational(1)}, {second->first, Rational(1)}});
        directions.push_back({{first->first, Rational(1)}, {second->first, Rational(-1)}});
      }
    }
    while (!contradiction && proof.split_checks < limits.split_checks) {
      poll();
      LraTableau tableau;
      for (auto& [variable, id] : variables) {
        static_cast<void>(variable);
        id = tableau.add_variable();
      }
      bool feasible = true;
      constexpr sat::Lit reason{1};  // Private model labels never enter the source SAT layer.
      std::vector<LraCertificatePremise> linear;
      std::vector<LiaCertificatePremise> roots;
      std::vector<std::size_t> references;
      for (const auto& [coefficients, reference] : active) {
        poll();
        linear.push_back({{coefficients.begin(), coefficients.end()}, rows[reference].rhs, false});
        roots.push_back(premise(rows[reference]));
        references.push_back(reference);
        std::vector<std::pair<LraVarId, Rational>> terms;
        for (const auto& [variable, coefficient] : coefficients)
          terms.emplace_back(variables.at(variable), coefficient);
        const auto slack = tableau.add_variable();
        tableau.add_row(slack, terms);
        if (tableau.assert_upper(slack, DeltaRational::from_rational(rows[reference].rhs), reason))
          feasible = false;
      }
      ++proof.split_model_checks;
      if (feasible) feasible = !tableau.check(cancelled).has_value();
      proof.split_model_pivots += tableau.pivot_count();
      if (!feasible) {
        ++proof.split_checks;
        ++proof.linear_checks;
        const auto witness = reconstruct_lra_certificate(linear, cancelled);
        proof.linear_pivots += witness.pivots;
        if (witness.status == LraCertificateStatus::Interrupted)
          throw Stopped{LiaCertificateStatus::Interrupted};
        if (witness.status != LraCertificateStatus::Verified)
          throw std::logic_error("infeasible split database has no linear witness");
        const auto scale = Rational::primitive_integer_scale(witness.weights);
        LiaCertificateCut cut;
        for (std::size_t i = 0; i < references.size(); ++i)
          if (!witness.weights[i].is_zero())
            cut.antecedents.emplace_back(references[i], scale * witness.weights[i]);
        auto row = evaluate(rows, cut, poll);
        if (!row.coefficients.empty() || row.rhs.sign() >= 0)
          throw std::logic_error("invalid root split contradiction");
        contradiction = append(std::move(cut), std::move(row));
        break;
      }
      std::map<std::size_t, Rational> model;
      bool integral = true;
      for (const auto& [variable, id] : variables) {
        const auto& value = tableau.assignment(id);
        if (!value.infinitesimal.is_zero()) throw std::logic_error("strict split model");
        model.emplace(variable, value.rational);
        integral = integral && value.rational.is_integer();
      }
      if (integral) break;  // An integer model is inconclusive for proof production, never UNSAT.
      bool learned = false;
      for (const auto& direction : directions) {
        Rational value;
        for (const auto& [variable, coefficient] : direction)
          value += coefficient * model.at(variable);
        const auto floor = value.floor();
        for (const int offset : {0, -1, 1}) {
          for (const bool upper : {true, false}) {
            poll();
            if (proof.split_checks >= limits.split_checks) break;
            Row split{direction, floor + Rational(offset)};
            if (!upper) {
              for (auto& [variable, coefficient] : split.coefficients) {
                static_cast<void>(variable);
                coefficient = -coefficient;
              }
              split.rhs = -split.rhs - Rational(1);
            }
            Coefficients opposite;
            for (const auto& [variable, coefficient] : split.coefficients)
              opposite.emplace(variable, -coefficient);
            const auto known = active.find(opposite);
            if (known != active.end() && rows[known->second].rhs <= -split.rhs - Rational(1))
              continue;
            ++proof.split_checks;
            ++proof.linear_checks;
            linear.push_back(
                {{split.coefficients.begin(), split.coefficients.end()}, split.rhs, false});
            const auto witness = reconstruct_lra_certificate(linear, cancelled);
            linear.pop_back();
            proof.linear_pivots += witness.pivots;
            if (witness.status == LraCertificateStatus::Interrupted)
              throw Stopped{LiaCertificateStatus::Interrupted};
            if (witness.status != LraCertificateStatus::Verified) continue;
            ++proof.split_refutations;
            auto cut = eliminate_lia_split(roots, premise(split), witness.weights);
            if (!cut) throw std::logic_error("invalid linear split refutation");
            for (auto& [reference, weight] : cut->antecedents) {
              static_cast<void>(weight);
              reference = references[reference];
            }
            auto row = evaluate(rows, *cut, poll);
            check_row(row);
            if (!row.coefficients.empty() && row.coefficients != opposite)
              throw std::logic_error("split assumption failed to cancel");
            const auto existing = active.find(row.coefficients);
            if (existing != active.end() && rows[existing->second].rhs <= row.rhs) continue;
            append(std::move(*cut), std::move(row));
            ++proof.split_cuts;
            learned = true;
            break;
          }
          if (learned || proof.split_checks >= limits.split_checks) break;
        }
        if (learned || proof.split_checks >= limits.split_checks) break;
      }
      if (!learned) break;
    }
    if (contradiction) finish(premises, proof, *contradiction, poll);
  } catch (const Stopped& stopped) {
    proof.status = stopped.status;
  } catch (const LraCheckInterrupted&) {
    proof.status = LiaCertificateStatus::Interrupted;
  }
  if (proof.status != LiaCertificateStatus::Verified) proof.cuts.clear();
  return proof;
}

}  // namespace primo::theory::arithmetic
