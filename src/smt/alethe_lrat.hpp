#pragma once

#include <cstddef>
#include <iosfwd>
#include <map>
#include <span>
#include <string>
#include <string_view>
#include <vector>

namespace primo::smt {

// IDs are one-based DIMACS clause numbers. The slice owns all of its data.
// input_ids refer to the exact ordered input passed to the external solver.
struct AletheResolution {
  std::size_t id;
  std::vector<int> clause;
  std::vector<std::size_t> parents;
  enum class Rule { Resolution, Reordering, Contraction } rule;
};

// Shared only across local obligations using the same source-variable namespace.
struct AletheSharedSteps {
  std::size_t common_inputs;
  std::ostream& output;
  std::map<std::vector<int>, std::string> labels;
};

struct AletheLratSlice {
  std::vector<std::size_t> input_ids;
  std::vector<AletheResolution> steps;

  // Input labels and variable spellings are zero-based arrays (ID 1 at index 0).
  void write(std::ostream& out, std::span<const std::string> labels,
             std::span<const std::string> atoms, std::string_view prefix,
             AletheSharedSteps* shared = nullptr) const;
};

AletheLratSlice read_alethe_lrat(std::istream& trace, std::span<const std::vector<int>> inputs,
                                 std::size_t variable_count);

}  // namespace primo::smt
