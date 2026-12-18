#pragma once

#include <memory>
#include <optional>
#include <span>
#include <string>
#include <vector>

namespace primo::sat {

// One immutable DIMACS base, many independent sets of unit assumptions.
// The returned LRAT slice numbers originals first, then this call's units.
// SAT returns nullopt. Unsupported proof events and timeouts are errors.
class IncrementalRup {
 public:
  static bool available();
  explicit IncrementalRup(std::span<const std::vector<int>> base);
  ~IncrementalRup();
  IncrementalRup(const IncrementalRup&) = delete;
  IncrementalRup& operator=(const IncrementalRup&) = delete;

  std::optional<std::string> solve(std::span<const int> assumptions);

 private:
  struct Session;
  std::unique_ptr<Session> session_;
};

}  // namespace primo::sat
