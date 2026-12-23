#pragma once

#include <string>
#include <string_view>

namespace primo::smt {

// Produce a candidate only for the two-value pattern in the coverage note.
// The checked exporter must validate this against the original input.
std::string construct_symmetry_alethe(std::string_view input);

}  // namespace primo::smt
