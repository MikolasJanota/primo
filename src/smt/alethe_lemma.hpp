#pragma once

#include <cstddef>
#include <iosfwd>
#include <span>
#include <utility>

#include "core/ids.hpp"
#include "theory/arithmetic/lia_certificate.hpp"

namespace primo::core {
class TermManager;
}
namespace primo::smt {
void write_alethe_lemma(std::ostream& out, std::size_t index, const core::TermManager& terms,
                        std::span<const std::pair<core::TermId, bool>> facts,
                        std::span<const theory::arithmetic::LiaCertificatePremise> premises,
                        const theory::arithmetic::LiaCertificateResult& proof);
}
