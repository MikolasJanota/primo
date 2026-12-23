#pragma once

#include <cstddef>
#include <functional>
#include <iosfwd>
#include <span>
#include <string>
#include <unordered_map>
#include <utility>

#include "core/ids.hpp"
#include "theory/arithmetic/lia_certificate.hpp"

namespace primo::core {
class TermManager;
}
namespace primo::smt {
// One export of a frozen term graph. Only bounded term spellings survive
// between anchors, never local proof names or equivalence classes.
class AletheEqualityWriter {
 public:
  explicit AletheEqualityWriter(const core::TermManager& terms) : terms_(terms) {}
  AletheEqualityWriter(const core::TermManager& terms,
                       const std::unordered_map<core::TermId, std::string>& names)
      : terms_(terms), names_(names) {}
  bool write(std::ostream& out, std::size_t index,
             std::span<const std::pair<core::TermId, bool>> facts,
             const std::function<bool()>& cancelled);

 private:
  class Proof;
  const core::TermManager& terms_;
  std::unordered_map<core::TermId, std::string> names_;
  std::unordered_map<core::TermId, std::string> cache_;
  std::size_t remaining_bytes_ = 16 * 1024 * 1024;
};
void write_alethe_discharge(std::ostream& out, const std::string& name,
                            std::span<const std::string> ids, std::span<const std::string> facts,
                            std::span<const std::string> complements);
void write_alethe_real_clause(std::ostream& out, const std::string& name,
                              std::span<const std::string> literals,
                              std::span<const util::Rational> weights);
void write_alethe_real_lemma(std::ostream& out, std::size_t index, const core::TermManager& terms,
                             std::span<const std::pair<core::TermId, bool>> facts,
                             std::span<const util::Rational> weights);
void write_alethe_lemma(std::ostream& out, std::size_t index, const core::TermManager& terms,
                        std::span<const std::pair<core::TermId, bool>> facts,
                        std::span<const theory::arithmetic::LiaCertificatePremise> premises,
                        const theory::arithmetic::LiaCertificateResult& proof);
}  // namespace primo::smt
