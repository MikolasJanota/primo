#pragma once

#include <cstddef>
#include <functional>
#include <iosfwd>
#include <span>
#include <string>
#include <utility>

#include "core/ids.hpp"
#include "theory/arithmetic/lia_certificate.hpp"

namespace primo::core {
class TermManager;
}
namespace primo::smt {
bool write_alethe_equality_lemma(std::ostream& out, std::size_t index,
                                 const core::TermManager& terms,
                                 std::span<const std::pair<core::TermId, bool>> facts,
                                 const std::function<bool()>& cancelled);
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
