#pragma once

#include <filesystem>
#include <functional>
#include <istream>

namespace primo::cli {

// Return true if a checked refutation was published, false for SAT.
bool export_checked_alethe(std::istream& input, const std::filesystem::path& destination,
                           const std::function<bool()>& cancelled, bool symmetry);
}  // namespace primo::cli
