#include "smt/alethe_lemma.hpp"

#include <cstddef>
#include <ostream>
#include <span>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "smtlib/term_printer.hpp"
#include "theory/arithmetic/lia_certificate.hpp"
#include "util/rational.hpp"

namespace primo::smt {
namespace {
using theory::arithmetic::LiaCertificatePremise;

struct Unit {
  std::string id;
  std::string atom;
  bool negative;
  std::string literal(bool complement = false) const {
    return negative != complement ? "(not " + atom + ")" : atom;
  }
};

std::string numeral(const util::Rational& value) {
  return value.sign() < 0 ? "(- " + (-value).to_string() + ")" : value.to_string();
}

std::string inequality(const core::TermManager& terms, const LiaCertificatePremise& row) {
  std::ostringstream s;
  s << "(<= ";
  if (row.coefficients.empty()) s << '0';
  if (row.coefficients.size() > 1) s << "(+";
  for (const auto& [id, coefficient] : row.coefficients) {
    if (row.coefficients.size() > 1) s << ' ';
    if (coefficient != util::Rational(1)) s << "(* " << numeral(coefficient) << ' ';
    smtlib::print_ground_term(s, terms, static_cast<core::TermId>(id));
    if (coefficient != util::Rational(1)) s << ')';
  }
  if (row.coefficients.size() > 1) s << ')';
  s << ' ' << numeral(row.rhs) << ')';
  return s.str();
}
}  // namespace

// Alethe rules 11, 33 and 34. Only a strictly positive multiplier can
// contribute strictness at a zero weighted bound.
void write_alethe_real_lemma(std::ostream& out, std::size_t index, const core::TermManager& terms,
                             std::span<const std::pair<core::TermId, bool>> facts,
                             std::span<const util::Rational> weights) {
  std::vector<std::string> literals;
  literals.reserve(facts.size());
  for (const auto& [atom, negative] : facts) {
    std::ostringstream text;
    if (!negative) text << "(not ";
    smtlib::print_ground_term(text, terms, atom);
    if (!negative) text << ')';
    literals.push_back(text.str());
  }
  write_alethe_real_clause(out, "lemma." + std::to_string(index), literals, weights);
}

void write_alethe_real_clause(std::ostream& out, const std::string& name,
                              std::span<const std::string> literals,
                              std::span<const util::Rational> weights) {
  if (weights.size() != literals.size()) throw std::logic_error("unmatched Alethe weights");
  std::ostringstream used, unused, original, args;
  bool needs_weakening = false;
  for (std::size_t i = 0; i < literals.size(); ++i) {
    original << ' ' << literals[i];
    if (weights[i].is_zero()) {
      unused << ' ' << literals[i];
      needs_weakening = true;
    } else {
      used << ' ' << literals[i];
      if (args.tellp() > 0) args << ' ';
      const auto weight = weights[i].to_string();
      args << weight;
      if (weight.find('/') == std::string::npos) args << ".0";
    }
  }
  out << "(step " << name << (needs_weakening ? ".sum" : "") << " (cl" << used.str()
      << ") :rule la_generic :args (" << args.str() << "))\n";
  if (needs_weakening) {
    out << "(step " << name << ".weak (cl" << used.str() << unused.str()
        << ") :rule weakening :premises (" << name << ".sum))\n";
    out << "(step " << name << " (cl" << original.str() << ") :rule reordering :premises (" << name
        << ".weak))\n";
  }
}

// Alethe specification, rules 4, 5, 7, 10 and 11. Each multiplication of
// the negated rounded bound by its divisor establishes one cut implication.
void write_alethe_lemma(std::ostream& out, std::size_t index, const core::TermManager& terms,
                        std::span<const std::pair<core::TermId, bool>> facts,
                        std::span<const LiaCertificatePremise> premises,
                        const theory::arithmetic::LiaCertificateResult& proof) {
  const std::string lemma = "lemma." + std::to_string(index);
  const auto prefix = lemma + ".";
  out << "(anchor :step " << prefix << "discharge)\n";
  std::vector<Unit> rows;
  for (const auto& [atom, negative] : facts) {
    std::ostringstream s;
    smtlib::print_ground_term(s, terms, atom);
    rows.push_back({prefix + "p" + std::to_string(rows.size()), s.str(), negative});
    out << "(assume " << rows.back().id << ' ' << rows.back().literal() << ")\n";
  }
  const auto conclusions = theory::arithmetic::lia_cut_conclusions(premises, proof);
  for (std::size_t i = 0; i < proof.cuts.size(); ++i) {
    const auto& cut = proof.cuts[i];
    Unit derived{prefix + "s" + std::to_string(i), inequality(terms, conclusions[i]), false};
    out << "(step " << derived.id << ".imp (cl";
    std::ostringstream weights, references;
    for (const auto& [ref, weight] : cut.antecedents) {
      if (weight.is_zero()) continue;
      out << ' ' << rows.at(ref).literal(true);
      weights << weight.to_string() << ".0 ";
      references << ' ' << rows.at(ref).id;
    }
    out << ' ' << derived.atom << ") :rule la_generic :args (" << weights.str()
        << cut.divisor.to_string() << ".0))\n";
    out << "(step " << derived.id << " (cl " << derived.atom << ") :rule resolution :premises ("
        << derived.id << ".imp" << references.str() << "))\n";
    rows.push_back(std::move(derived));
  }
  const auto& bad = rows.at(proof.contradiction);
  out << "(step " << prefix << "gap (cl " << bad.literal(true)
      << ") :rule la_generic :args (1.0))\n"
      << "(step " << prefix << "empty (cl) :rule resolution :premises (" << prefix << "gap "
      << bad.id << "))\n";
  std::vector<std::string> ids, signed_facts, complements;
  for (std::size_t i = 0; i < facts.size(); ++i) {
    ids.push_back(rows[i].id);
    signed_facts.push_back(rows[i].literal());
    complements.push_back(rows[i].literal(true));
  }
  write_alethe_discharge(out, lemma, ids, signed_facts, complements);
}

void write_alethe_discharge(std::ostream& out, const std::string& lemma,
                            std::span<const std::string> ids, std::span<const std::string> facts,
                            std::span<const std::string> complements) {
  const auto prefix = lemma + ".";
  out << "(step " << prefix << "discharge (cl";
  for (const auto& fact : facts) out << " (not " << fact << ')';
  out << " false) :rule subproof :discharge (";
  for (std::size_t i = 0; i < ids.size(); ++i) out << (i ? " " : "") << ids[i];
  out << "))\n(step " << prefix << "false (cl (not false)) :rule false)\n";
  std::ostringstream simplifications;
  for (std::size_t i = 0; i < ids.size(); ++i) {
    if (!facts[i].starts_with("(not ")) continue;
    const auto id = ids[i] + ".dn";
    out << "(step " << id << " (cl (not (not " << facts[i] << ")) " << complements[i]
        << ") :rule not_not)\n";
    simplifications << ' ' << id;
  }
  out << "(step " << lemma << " (cl";
  for (const auto& lit : complements) out << ' ' << lit;
  out << ") :rule resolution :premises (" << prefix << "discharge " << prefix << "false"
      << simplifications.str() << "))\n";
}
}  // namespace primo::smt
