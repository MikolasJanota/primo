#pragma once

#include <functional>
#include <optional>
#include <span>

#include "theory/arithmetic/lia_certificate.hpp"

namespace primo::theory::arithmetic {

// Original cancellation/floor derivation in docs/leads/lia-split-elimination.md.
// Weights must refute root_rows followed by one integer split assumption.
// References in the returned cut index root_rows. A zero assumption weight
// produces a direct contradiction; a positive weight produces the opposing
// integer bound. No branch-dependent rounded child proof is accepted here.
std::optional<LiaCertificateCut> eliminate_lia_split(
    std::span<const LiaCertificatePremise> root_rows, const LiaCertificatePremise& assumption,
    std::span<const util::Rational> weights);

// Bounded root-level probing: every learned cut is assumption-free before the
// next query. This does not reconstruct a general nested branching proof.
LiaCertificateResult reconstruct_lia_split_certificate(
    std::span<const LiaCertificatePremise> premises, const std::function<bool()>& cancelled = {},
    LiaCertificateLimits limits = {});

}  // namespace primo::theory::arithmetic
