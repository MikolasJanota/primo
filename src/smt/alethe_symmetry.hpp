#pragma once

#include <cstddef>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "core/ids.hpp"
#include "smt/alethe_lrat.hpp"
#include "smt/alethe_replay.hpp"
#include "smt/check_sat.hpp"
#include "smt/preprocessing.hpp"

namespace primo::smt {

class Frontend;

// Internal proof input only. The frontend owns all referenced terms.
struct RestrictedUfProof {
  UfSymmetryBreakingResult symmetry;
  std::vector<core::TermId> roots;
  std::vector<core::TermId> bindings;
  std::vector<std::vector<int>> clauses;
  std::size_t input_count = 0;
  AletheLratSlice slice;
  std::vector<core::TermId> parameters;
  std::unordered_map<core::TermId, std::string> names;
  std::string explanations;
  // A single source conjunction whose leading binary distinct lowered to Not(Eq).
  core::TermId projected_source = core::kInvalidTermId;
};

CheckSatResult collect_restricted_uf(Frontend& frontend, std::vector<core::TermId> assertions,
                                     bool precedence, const AletheSolve& solve,
                                     RestrictedUfProof& proof);

// With discharge disabled the final unit negates the restricted conjunction.
// With discharge enabled the result is an unchecked original-input candidate.
std::string render_restricted_uf(const core::TermManager& terms, const RestrictedUfProof& proof,
                                 bool discharge = false);

// Produce a candidate for the two-value patterns in the coverage note.
// The checked exporter must validate this against the original input.
std::string construct_symmetry_alethe(std::string_view input, const AletheSolve& solve);

}  // namespace primo::smt
