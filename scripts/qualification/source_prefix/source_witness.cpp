// Qualification adapter for the exact LP described in
// docs/leads/lra-conflict-certificates.md. Inputs are signed affine premises.
#include <cstddef>
#include <exception>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

#include "theory/arithmetic/lra_certificate.hpp"
#include "util/rational.hpp"

namespace {
using primo::util::Rational;

Rational read_number() {
  std::string numerator;
  std::string denominator;
  if (!(std::cin >> numerator >> denominator)) throw std::runtime_error("missing rational");
  const bool negative = numerator.starts_with('-');
  const auto n = Rational::parse(negative ? numerator.substr(1) : numerator);
  const auto d = Rational::parse(denominator);
  if (!n || !d || d->sign() <= 0) throw std::runtime_error("invalid rational");
  return (negative ? -*n : *n) / *d;
}

int solve() {
  using primo::theory::arithmetic::LraCertificatePremise;
  using primo::theory::arithmetic::LraCertificateStatus;
  std::size_t count = 0;
  if (!(std::cin >> count) || count > 8192) throw std::runtime_error("invalid premise count");
  std::vector<LraCertificatePremise> rows(count);
  for (auto& row : rows) {
    std::size_t terms = 0;
    int strict = 0;
    if (!(std::cin >> strict >> terms) || (strict != 0 && strict != 1) || terms > 1024) {
      throw std::runtime_error("invalid premise");
    }
    row.strict = strict == 1;
    row.rhs = read_number();
    for (std::size_t k = 0; k < terms; ++k) {
      std::size_t variable = 0;
      if (!(std::cin >> variable)) throw std::runtime_error("missing variable");
      row.coefficients.emplace_back(variable, read_number());
    }
  }
  std::string trailing;
  if (std::cin >> trailing) throw std::runtime_error("trailing premise data");
  const auto result = reconstruct_lra_certificate(rows);
  if (result.status == LraCertificateStatus::Infeasible) {
    std::cout << "no-witness\n";
    return 0;
  }
  if (result.status != LraCertificateStatus::Verified) throw std::runtime_error("interrupted");
  for (std::size_t i = 0; i < result.weights.size(); ++i) {
    if (result.weights[i].sign() > 0)
      std::cout << i << ' ' << result.weights[i].to_string() << '\n';
  }
  return 0;
}
}  // namespace

int main() {
  try {
    return solve();
  } catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
  }
}
