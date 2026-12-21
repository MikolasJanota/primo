#include "smt/cnf_export.hpp"

#include <sys/resource.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <fstream>
#include <functional>
#include <limits>
#include <memory>
#include <optional>
#include <ostream>
#include <span>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "core/sort.hpp"
#include "core/symbol_table.hpp"
#include "core/term.hpp"
#include "core/term_manager.hpp"
#include "sat/cadical_backend.hpp"
#include "sat/clause.hpp"
#include "sat/clause_subset.hpp"
#include "sat/ipasir_up.hpp"
#include "sat/lit.hpp"
#include "smt/alethe_lemma.hpp"
#include "smt/alethe_problem.hpp"
#include "smt/alethe_source.hpp"
#include "smt/check_sat.hpp"
#include "smt/clausifier.hpp"
#include "smt/frontend.hpp"
#include "smt/inconclusive_reason.hpp"
#include "smt/numeric_clause_spool.hpp"
#include "smt/solver_error.hpp"
#include "smt/solver_runtime.hpp"
#include "smt/solver_session.hpp"
#include "smt/source_facts.hpp"
#include "smtlib/commands.hpp"
#include "smtlib/conflict_spool.hpp"
#include "smtlib/parser.hpp"
#include "smtlib/term_printer.hpp"
#include "theory/arithmetic/lia_certificate.hpp"
#include "theory/arithmetic/lra_atom.hpp"
#include "theory/arithmetic/lra_certificate.hpp"
#include "util/statistics.hpp"

namespace primo::smt {
namespace {

// Original bounded diagnostics/storage design: docs/leads/cnf-export-memory.md.
// Sampling uses fixed buffers, including on the allocation-failure path. Failure
// RSS is sampled after stack unwinding; peak RSS is the observed resident high
// water mark, not the size of an allocation that the OS refused.
struct ExportDiagnostics {
  struct Memory {
    std::uint64_t rss = 0;
    std::uint64_t virtual_size = 0;
    std::uint64_t peak_rss = 0;
    bool captured = false;
  };
  enum Phase : std::size_t { Parse, Solve, Core, Reconstruct, Publish, Complete, Failure };
  std::array<Memory, 7> samples{};
  Phase phase = Parse;
  std::uint64_t failed_phase = 0;
  void (*observer)(std::size_t) noexcept = nullptr;

  void sample(Phase at) noexcept {
    auto& value = samples[at];
    value.captured = true;
    rusage usage{};
    if (::getrusage(RUSAGE_SELF, &usage) == 0)
      value.peak_rss = static_cast<std::uint64_t>(usage.ru_maxrss);
    if (auto* file = std::fopen("/proc/self/status", "r")) {
      std::array<char, 256> line{};
      while (std::fgets(line.data(), static_cast<int>(line.size()), file) != nullptr) {
        unsigned long long count = 0;
        if (std::sscanf(line.data(), "VmRSS: %llu kB", &count) == 1)
          value.rss = static_cast<std::uint64_t>(count);
        if (std::sscanf(line.data(), "VmSize: %llu kB", &count) == 1)
          value.virtual_size = static_cast<std::uint64_t>(count);
      }
      static_cast<void>(std::fclose(file));
    }
  }
  void enter(Phase next) noexcept {
    phase = next;
    sample(next);
    if (observer != nullptr) observer(static_cast<std::size_t>(next) + 1);
  }
  void fail() noexcept {
    failed_phase = static_cast<std::uint64_t>(phase) + 1;
    sample(Failure);
  }
  void append(util::Statistics& statistics) const {
    static constexpr std::array<std::string_view, 7> names{
        "parse", "solve", "core", "reconstruct", "publish", "complete", "failure"};
    statistics.set(util::StatKey::ExportFailedPhase, failed_phase);
    for (std::size_t i = 0; i < samples.size(); ++i) {
      const auto& value = samples[i];
      if (!value.captured) continue;
      const auto prefix = std::string(":export.memory.") + std::string(names[i]);
      statistics.set_dynamic(prefix + ".rss-kib", value.rss);
      statistics.set_dynamic(prefix + ".virtual-kib", value.virtual_size);
      statistics.set_dynamic(prefix + ".peak-rss-kib", value.peak_rss);
    }
  }
};

class CertificateUnavailable final : public std::runtime_error {
 public:
  CertificateUnavailable(const char* message, InconclusiveReason cause)
      : std::runtime_error(message), reason(cause) {}
  InconclusiveReason reason;
};

core::SortKind object_sort(ExportCnfTheory theory) {
  if (theory == ExportCnfTheory::Uf) return core::SortKind::Uninterpreted;
  return theory == ExportCnfTheory::Lra ? core::SortKind::Real : core::SortKind::Int;
}

// Original ground-QF_UF model argument and invariants:
// docs/leads/experimental-sort-erasure.md. Only the printed signature changes.
void append_signature(const core::SymbolTable& symbols, smtlib::ConflictSpool& document,
                      bool erase_sorts, ExportCnfTheory theory) {
  std::string common_sort;
  if (erase_sorts) {
    std::unordered_set<std::string> names;
    for (const auto& sort : symbols.sorts()) names.insert(sort.name);
    for (const auto& symbol : symbols.symbols()) names.insert(symbol.name);
    common_sort = "primo_uf_sort";
    std::size_t suffix = 0;
    while (names.contains(common_sort)) common_sort = "primo_uf_sort_" + std::to_string(suffix++);
    document.declaration("(declare-sort " + common_sort + " 0)");
  } else {
    for (const auto& sort : symbols.sorts()) {
      if (sort.kind == core::SortKind::Uninterpreted) {
        document.declaration("(declare-sort " + smtlib::symbol_text(sort.name) + " 0)");
      }
    }
  }
  const auto printed_sort = [&](core::SortId id) {
    const auto kind = symbols.get_sort(id).kind;
    if (kind != core::SortKind::Bool && kind != object_sort(theory)) {
      throw UnsupportedInput("unsupported sort in CNF certificate signature");
    }
    return erase_sorts && kind == core::SortKind::Uninterpreted ? common_sort
                                                                : smtlib::print_sort(symbols, id);
  };
  for (const auto& symbol : symbols.symbols()) {
    std::string declaration = "(declare-fun " + smtlib::symbol_text(symbol.name) + " (";
    bool first = true;
    for (const auto sort : symbol.arg_sorts) {
      if (!first) declaration += ' ';
      declaration += printed_sort(sort);
      first = false;
    }
    declaration += ") " + printed_sort(symbol.result_sort) + ")";
    document.declaration(declaration);
  }
}

}  // namespace

CnfConflictCollector::CnfConflictCollector(core::TermManager& terms,
                                           smtlib::ConflictSpool& document,
                                           ExportCnfReduction reduction, bool erase_sorts,
                                           ExportCnfTheory theory, AletheProblem* proof)
    : terms_(terms),
      document_(document),
      reduction_(reduction),
      erase_sorts_(erase_sorts),
      theory_(theory),
      proof_(proof) {
  input_clauses_ = std::make_unique<NumericClauseSpool>(false);
  if (document_.is_alethe() || theory_ != ExportCnfTheory::Uf ||
      reduction != ExportCnfReduction::None)
    numeric_ = std::make_unique<NumericClauseSpool>(reduction != ExportCnfReduction::None);
}

CnfConflictCollector::~CnfConflictCollector() = default;

std::size_t CnfConflictCollector::collected_count() const {
  return numeric_ ? numeric_->size() : document_.conflict_count();
}

void CnfConflictCollector::register_integer_split(core::TermId term, sat::Lit literal) {
  if (!bound_ || theory_ != ExportCnfTheory::Lia || literal.value == 0)
    throw std::logic_error("late split outside a bound integer certificate");
  const int var = literal.value < 0 ? -literal.value : literal.value;
  const auto entry = std::make_pair(term, literal.value);
  const auto [found, inserted] = atoms_.emplace(var, entry);
  if (!inserted && found->second != entry)
    throw std::logic_error("inconsistent signed binding for generated integer atom");
}

void CnfConflictCollector::record_input_clause(const sat::Clause& clause) {
  if (bound_) throw std::logic_error("clausifier emitted a clause after CNF export was sealed");
  input_clauses_->append(clause);
  if (proof_) {
    auto& captured = proof_->clauses.emplace_back();
    captured.reserve(clause.size());
    for (auto lit : clause) captured.push_back(lit.value);
  }
}

void CnfConflictCollector::bind(const BooleanClausifier& clausifier) {
  const auto started = std::chrono::steady_clock::now();
  if (bound_) throw std::logic_error("CNF export cannot bind multiple solver goals");
  const auto finish = [&] {
    bound_ = true;
    input_format_microseconds_ =
        static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
                                       std::chrono::steady_clock::now() - started)
                                       .count());
  };
  atoms_.clear();
  for (const auto& atom : clausifier.theory_atoms()) {
    const int variable = atom.lit.value > 0 ? atom.lit.value : -atom.lit.value;
    if (!atoms_.emplace(variable, std::make_pair(atom.term, atom.lit.value)).second) {
      throw std::logic_error("duplicate atom mapping in QF_UF conflict export");
    }
  }
  if (proof_) {
    const auto variables = clausifier.sat_variable_terms();
    for (std::size_t i = 1; i < variables.size(); ++i) {
      if (variables[i] == core::kInvalidTermId)
        throw UnsupportedInput("unmapped SAT variable in Alethe export");
      proof_->bindings.push_back(variables[i]);
    }
    for (std::size_t i = 0; i < proof_->clauses.size(); ++i) {
      const auto& clause = proof_->clauses[i];
      if (clause.size() != 1) continue;
      const auto lit = clause.front();
      const auto term = variables.at(static_cast<std::size_t>(std::abs(lit)));
      source_facts_.use_unit(lit < 0 ? terms_.mk_not(term) : term, i);
    }
    finish();
    return;
  }
  if (document_.is_source_prefix()) {
    for (const auto& [auxiliary, source] : ite_definitions_) {
      std::ostringstream definition;
      definition << "(:define-real ";
      smtlib::print_ground_term(definition, terms_, auxiliary);
      definition << ' ';
      smtlib::print_ground_term(definition, terms_, source);
      definition << ')';
      document_.prefix_definition(definition.str());
    }
    const auto variables = clausifier.sat_variable_terms();
    for (std::size_t i = 1; i < variables.size(); ++i) {
      if (variables[i] == core::kInvalidTermId)
        throw UnsupportedInput("source prefix has an unmapped SAT variable");
      std::ostringstream binding;
      smtlib::print_ground_term(binding, terms_, variables[i]);
      document_.declaration(binding.str());
    }
    for (std::size_t i = 0; i < input_clauses_->size(); ++i) {
      const auto clause = input_clauses_->read(i);
      if (clause.size() == 1) {
        const auto lit = clause.front().value;
        const auto term = variables.at(static_cast<std::size_t>(std::abs(lit)));
        source_facts_.use_unit(lit < 0 ? terms_.mk_not(term) : term, i);
      }
      document_.clause(
          [&](std::ostream& out) {
            for (auto lit : clause) {
              const auto id = static_cast<std::size_t>(lit.value < 0 ? -lit.value : lit.value);
              if (id == 0 || id >= variables.size())
                throw UnsupportedInput("source prefix clause uses an unmapped SAT variable");
              out << ' ' << lit.value;
            }
          },
          clause.size());
    }
    if (source_facts_.used())
      document_.prefix_facts([&](std::ostream& out) { return source_facts_.write(out, terms_); });
    finish();
    return;
  }
  append_signature(terms_.symbols(), document_, erase_sorts_, theory_);
  std::unordered_set<std::string> names;
  for (const auto& symbol : terms_.symbols().symbols()) names.insert(symbol.name);
  for (const auto& sort : terms_.symbols().sorts()) names.insert(sort.name);
  std::unordered_map<int, std::string> auxiliaries;
  std::size_t next_name = 0;
  // Discover auxiliary names before callbacks; callbacks cannot reenter the spool.
  for (std::size_t index = 0; index < input_clauses_->size(); ++index) {
    const auto clause = input_clauses_->read(index);
    for (const auto literal : clause) {
      if (literal.value == 0) throw std::logic_error("zero literal in exported input clause");
      const int variable = literal.value > 0 ? literal.value : -literal.value;
      if (atoms_.contains(variable) || auxiliaries.contains(variable)) continue;
      std::string name;
      do {
        name = "primo_cnf_" + std::to_string(next_name++);
      } while (!names.insert(name).second);
      document_.declaration("(declare-fun " + name + " () Bool)");
      auxiliaries.emplace(variable, std::move(name));
    }
  }
  input_clauses_->rewind();
  for (std::size_t index = 0; index < input_clauses_->size(); ++index) {
    const auto clause = input_clauses_->read(index);
    document_.clause(
        [&](std::ostream& output) {
          for (const auto literal : clause) {
            const int variable = literal.value > 0 ? literal.value : -literal.value;
            const auto atom = atoms_.find(variable);
            output << ' ';
            if (atom != atoms_.end()) {
              const bool negative = literal.value != atom->second.second;
              if (negative) output << "(not ";
              smtlib::print_ground_term(output, terms_, atom->second.first);
              if (negative) output << ')';
            } else {
              if (literal.value < 0) output << "(not ";
              output << auxiliaries.at(variable);
              if (literal.value < 0) output << ')';
            }
          }
        },
        clause.size());
  }
  if (reduction_ == ExportCnfReduction::None) input_clauses_.reset();
  finish();
}

void CnfConflictCollector::record_preprocessing_unsat() {
  if (document_.is_source_prefix()) {
    if (bound_) throw std::logic_error("multiple source-prefix goals");
    if (theory_ == ExportCnfTheory::Lra && !source_facts_.bound_conflict().empty()) {
      // Feed the actual interval support to the existing signed-unit/LRAT and
      // exact Farkas reconstruction path. Each source unit is checked by uM.
      if (source_facts_.bound_conflict().size() >
          static_cast<std::size_t>(std::numeric_limits<int>::max()))
        throw UnsupportedInput("too many variables in interval conflict certificate");
      sat::Clause denied;
      for (const auto& [term, positive] : source_facts_.bound_conflict()) {
        const int var = static_cast<int>(denied.size()) + 1;
        const int unit = positive ? var : -var;
        if (proof_) proof_->bindings.push_back(term);
        std::ostringstream binding;
        smtlib::print_ground_term(binding, terms_, term);
        document_.declaration(binding.str());
        document_.clause([&](std::ostream& out) { out << ' ' << unit; }, 1);
        source_facts_.use_unit(positive ? term : terms_.mk_not(term), denied.size());
        record_input_clause({sat::Lit{unit}});
        atoms_.emplace(var, std::make_pair(term, var));
        denied.push_back({-unit});
      }
      record(denied);
      if (source_facts_.used())
        document_.prefix_facts([&](std::ostream& out) { return source_facts_.write(out, terms_); });
      bound_ = true;
      return;
    }
    if (source_facts_.close(terms_)) {
      if (proof_)
        proof_->closing_fact = source_facts_.uses().back().second;
      else
        document_.prefix_facts([&](std::ostream& out) { return source_facts_.write(out, terms_); });
    }
    document_.declaration("(:early-false)");
    document_.clause([](std::ostream&) {}, 0);
    record_input_clause({});
    bound_ = true;
    return;
  }
  // Native preprocessing returned false without invoking SAT. Use the same
  // clausifier to serialize that prepared result; conversion proof is deferred.
  sat::CadicalBackend backend;
  BooleanClausifier clausifier(backend, terms_, false,
                               [this](const sat::Clause& clause) { record_input_clause(clause); });
  clausifier.assert_formula(terms_.mk_bool(false));
  bind(clausifier);
}

void CnfConflictCollector::record(const sat::Clause& clause) {
  const auto started = std::chrono::steady_clock::now();
  if (numeric_) numeric_->append(clause);
  if (theory_ == ExportCnfTheory::Uf && !document_.is_alethe())
    document_.conflict([&](std::ostream& output) {
      for (const auto literal : clause) {
        const int variable = literal.value > 0 ? literal.value : -literal.value;
        const auto found = atoms_.find(variable);
        if (found == atoms_.end())
          throw std::logic_error("unmapped SAT literal in QF_UF conflict export");
        output << ' ';
        // Learned-clause polarity is the complement of the conflicting fact.
        const bool negative = literal.value == found->second.second;
        if (negative) output << "(not ";
        smtlib::print_ground_term(output, terms_, found->second.first);
        if (negative) output << ')';
      }
    });
  conflict_format_microseconds_ +=
      static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
                                     std::chrono::steady_clock::now() - started)
                                     .count());
}

bool CnfConflictCollector::reconstruct(std::optional<std::span<const std::size_t>> selected,
                                       const std::function<bool()>& cancelled,
                                       util::Statistics& statistics) {
  if (!numeric_) return true;
  if (theory_ == ExportCnfTheory::Lia) return reconstruct_lia(selected, cancelled, statistics);
  if (theory_ == ExportCnfTheory::Uf) {
    const auto retained = selected ? selected->size() : numeric_->size();
    statistics.set(util::StatKey::ExportReconstructionSelected, retained);
    // The writer consumes the signed assumptions synchronously. Reuse the
    // buffer and numbering across prepared conflicts and source implications.
    std::vector<std::pair<core::TermId, bool>> facts;
    const auto emit = [&](std::size_t index) {
      bool complete = false;
      document_.conflict([&](std::ostream& out) {
        complete = write_alethe_equality_lemma(out, index, terms_, facts, cancelled);
      });
      return complete;
    };
    for (std::size_t i = 0; i < retained; ++i) {
      if (cancelled && cancelled()) return false;
      facts.clear();
      for (const auto lit : numeric_->read(selected ? (*selected)[i] : i)) {
        const auto [term, positive] = atoms_.at(lit.value > 0 ? lit.value : -lit.value);
        facts.emplace_back(term, lit.value == positive);
      }
      if (!emit(i)) return false;
      statistics.set(util::StatKey::ExportReconstructionLemmas, i + 1);
    }
    // Source lemmas supplement the selected prepared core. The equality
    // writer reconstructs each conditional proof before publication.
    std::size_t extra = 0;
    for (const auto& implication : source_facts_.implications()) {
      if (cancelled && cancelled()) return false;
      facts.clear();
      facts.reserve(implication.premises.size() + 1);
      for (const auto premise : implication.premises) facts.emplace_back(premise, false);
      facts.emplace_back(implication.conclusion, true);
      if (!emit(retained + extra)) return false;
      statistics.set(util::StatKey::ExportPreprocessingLemmas, ++extra);
    }
    statistics.set(util::StatKey::ExportReconstructionCompleted, 1);
    return true;
  }
  using theory::arithmetic::LraCertificatePremise;
  using theory::arithmetic::LraCertificateStatus;
  const auto poll = [&] { return cancelled && cancelled(); };
  statistics.set(util::StatKey::ExportSpoolNumericLemmaBytes, numeric_->bytes());
  const auto retained = selected ? selected->size() : numeric_->size();
  statistics.set(util::StatKey::ExportReconstructionSelected, retained);
  statistics.set(util::StatKey::ExportReconstructionCompleted, 0);
  statistics.set(util::StatKey::ExportReconstructionLemmas, 0);
  std::size_t pivots = 0;
  std::size_t entries = 0;
  std::size_t nonzeros = 0;
  std::size_t largest_weight_bytes = 0;
  std::size_t largest_variables = 0;
  for (std::size_t position = 0; position < retained; ++position) {
    if (poll()) return false;
    const auto index = selected ? (*selected)[position] : position;
    const auto clause = numeric_->read(index);
    std::vector<LraCertificatePremise> premises;
    std::vector<std::pair<core::TermId, bool>> facts;
    for (const auto literal : clause) {
      if (poll()) return false;
      const int variable = literal.value > 0 ? literal.value : -literal.value;
      const auto found = atoms_.find(variable);
      if (found == atoms_.end()) throw std::logic_error("unmapped LRA certificate literal");
      const auto [atom, positive_literal] = found->second;
      const bool negative = literal.value == positive_literal;
      const auto kind = terms_.get(atom).kind;
      if (kind != core::TermKind::Le && kind != core::TermKind::Lt)
        throw UnsupportedInput("non-inequality premise in LRA certificate");
      std::vector<core::TermId> pending = terms_.get(atom).children;
      std::unordered_set<core::TermId> seen;
      while (!pending.empty()) {
        if (poll()) return false;
        const auto id = pending.back();
        pending.pop_back();
        if (!seen.insert(id).second) continue;
        const auto& term = terms_.get(id);
        if (term.kind != core::TermKind::Constant && term.kind != core::TermKind::Rational &&
            term.kind != core::TermKind::Plus && term.kind != core::TermKind::Times)
          throw UnsupportedInput("non-affine premise in LRA certificate");
        pending.insert(pending.end(), term.children.begin(), term.children.end());
      }
      auto normalized = theory::arithmetic::normalize_atom(terms_, atom);
      LraCertificatePremise premise;
      premise.rhs = normalized.rhs;
      premise.strict = normalized.relation == theory::arithmetic::LraRelation::Lt;
      if (negative) {
        normalized.polynomial.scale(util::Rational(-1));
        premise.rhs = -premise.rhs;
        premise.strict = !premise.strict;
      }
      for (const auto& [id, coefficient] : normalized.polynomial.terms())
        premise.coefficients.emplace_back(id, coefficient);
      premises.push_back(std::move(premise));
      facts.emplace_back(atom, negative);
    }
    statistics.set(util::StatKey::ExportReconstructionAttempted, position + 1);
    // Native export requires Core. An absent selection here means the
    // optional reduction exhausted its budget. Copy the checked result
    // before growing lemmas, which owns the borrowed previous weights.
    const auto witness = theory::arithmetic::reconstruct_lra_certificate(
        premises, cancelled,
        proof_ && !selected && !proof_->lemmas.empty()
            ? std::span<const util::Rational>(proof_->lemmas.back().weights)
            : std::span<const util::Rational>{});
    if (witness.status == LraCertificateStatus::Interrupted) return false;
    if (witness.status != LraCertificateStatus::Verified)
      throw std::logic_error("selected LRA lemma has no weighted contradiction");
    pivots += witness.pivots;
    nonzeros += witness.nonzeros;
    entries += witness.weights.size();
    largest_variables = std::max(largest_variables, witness.variables);
    for (const auto& weight : witness.weights)
      largest_weight_bytes = std::max(largest_weight_bytes, weight.to_string().size());
    if (proof_) {
      if (witness.reused_weights) ++proof_->reused_witnesses;
      auto& lemma = proof_->lemmas.emplace_back();
      lemma.facts = std::move(facts);
      lemma.weights = witness.weights;
      lemma.clause.reserve(clause.size());
      for (auto literal : clause) lemma.clause.push_back(literal.value);
    } else
      document_.conflict([&](std::ostream& output) {
        if (document_.is_source_prefix()) {
          output << " (clause";
          for (auto lit : clause) output << ' ' << lit.value;
          output << ")\n";
        }
        if (document_.is_alethe() || document_.is_source_prefix()) {
          write_alethe_real_lemma(output, position, terms_, facts, witness.weights);
          return;
        }
        for (std::size_t i = 0; i < facts.size(); ++i) {
          output << " (";
          if (facts[i].second) output << "(not ";
          smtlib::print_ground_term(output, terms_, facts[i].first);
          if (facts[i].second) output << ')';
          const auto& value = witness.weights[i];
          const auto text = value.to_string();
          const auto slash = text.find('/');
          if (slash == std::string::npos) {
            output << ' ' << text;
          } else {
            output << " (/ " << text.substr(0, slash) << ' ' << text.substr(slash + 1) << ')';
          }
          output << ')';
        }
      });
    statistics.set(util::StatKey::ExportReconstructionLemmas, position + 1);
    statistics.set(util::StatKey::ExportReconstructionPivots, pivots);
    statistics.set(util::StatKey::ExportReconstructionEntries, entries);
    statistics.set(util::StatKey::ExportReconstructionNonzeros, nonzeros);
    statistics.set(util::StatKey::ExportReconstructionMaxVariables, largest_variables);
    statistics.set(util::StatKey::ExportReconstructionMaxWeightBytes, largest_weight_bytes);
  }
  statistics.set(util::StatKey::ExportReconstructionPivots, pivots);
  statistics.set(util::StatKey::ExportReconstructionEntries, entries);
  statistics.set(util::StatKey::ExportReconstructionNonzeros, nonzeros);
  if (poll()) return false;
  statistics.set(util::StatKey::ExportReconstructionCompleted, 1);
  return true;
}

bool CnfConflictCollector::reconstruct_lia(std::optional<std::span<const std::size_t>> selected,
                                           const std::function<bool()>& cancelled,
                                           util::Statistics& statistics) {
  using theory::arithmetic::LiaCertificatePremise;
  using theory::arithmetic::LiaCertificateStatus;
  const auto poll = [&] { return cancelled && cancelled(); };
  const auto retained = selected ? selected->size() : numeric_->size();
  statistics.set(util::StatKey::ExportSpoolNumericLemmaBytes, numeric_->bytes());
  statistics.set(util::StatKey::ExportReconstructionSelected, retained);
  statistics.set(util::StatKey::ExportReconstructionCompleted, 0);
  statistics.set(util::StatKey::ExportReconstructionLemmas, 0);
  std::size_t cuts = 0;
  std::size_t pairs = 0;
  std::size_t projections = 0;
  std::size_t exact_projections = 0;
  std::size_t linear_checks = 0;
  std::size_t linear_pivots = 0;
  std::size_t pruned = 0;
  std::size_t split_checks = 0;
  std::size_t split_model_checks = 0;
  std::size_t split_model_pivots = 0;
  std::size_t split_refutations = 0;
  std::size_t split_cuts = 0;
  std::size_t split_successes = 0;
  std::size_t entries = 0;
  for (std::size_t position = 0; position < retained; ++position) {
    if (poll()) return false;
    const auto clause = numeric_->read(selected ? (*selected)[position] : position);
    std::vector<LiaCertificatePremise> premises;
    std::vector<std::pair<core::TermId, bool>> facts;
    for (const auto literal : clause) {
      if (poll()) return false;
      const int variable = literal.value > 0 ? literal.value : -literal.value;
      const auto found = atoms_.find(variable);
      if (found == atoms_.end()) throw std::logic_error("unmapped LIA certificate literal");
      const auto [atom, positive_literal] = found->second;
      const bool negative = literal.value == positive_literal;
      const auto kind = terms_.get(atom).kind;
      if (kind != core::TermKind::Le && kind != core::TermKind::Lt)
        throw UnsupportedInput("non-inequality premise in LIA certificate");
      std::vector<core::TermId> pending = terms_.get(atom).children;
      std::unordered_set<core::TermId> seen;
      while (!pending.empty()) {
        if (poll()) return false;
        const auto id = pending.back();
        pending.pop_back();
        if (!seen.insert(id).second) continue;
        const auto& term = terms_.get(id);
        if (term.sort != terms_.symbols().int_sort() ||
            (term.kind != core::TermKind::Constant && term.kind != core::TermKind::Rational &&
             term.kind != core::TermKind::Plus && term.kind != core::TermKind::Times))
          throw UnsupportedInput("non-affine or non-Int premise in LIA certificate");
        pending.insert(pending.end(), term.children.begin(), term.children.end());
      }
      auto normalized = theory::arithmetic::normalize_atom(terms_, atom);
      bool strict = normalized.relation == theory::arithmetic::LraRelation::Lt;
      if (negative) {
        normalized.polynomial.scale(util::Rational(-1));
        normalized.rhs = -normalized.rhs;
        strict = !strict;
      }
      LiaCertificatePremise premise;
      premise.rhs = normalized.rhs - util::Rational(strict ? 1 : 0);
      for (const auto& [id, coefficient] : normalized.polynomial.terms())
        premise.coefficients.emplace_back(id, coefficient);
      premises.push_back(std::move(premise));
      facts.emplace_back(atom, negative);
    }
    statistics.set(util::StatKey::ExportReconstructionAttempted, position + 1);
    const auto proof = theory::arithmetic::reconstruct_lia_certificate(premises, cancelled);
    cuts += proof.generated_steps;
    pairs += proof.pairs;
    projections += proof.projections;
    exact_projections += proof.exact_projections;
    linear_checks += proof.linear_checks;
    linear_pivots += proof.linear_pivots;
    pruned += proof.pruned_steps;
    split_checks += proof.split_checks;
    split_model_checks += proof.split_model_checks;
    split_model_pivots += proof.split_model_pivots;
    split_refutations += proof.split_refutations;
    split_cuts += proof.split_cuts;
    split_successes += proof.split_successes;
    statistics.set(util::StatKey::ExportReconstructionLiaGeneratedCuts, cuts);
    statistics.set(util::StatKey::ExportReconstructionLiaPairs, pairs);
    statistics.set(util::StatKey::ExportReconstructionLiaProjections, projections);
    statistics.set(util::StatKey::ExportReconstructionLiaExactProjections, exact_projections);
    statistics.set(util::StatKey::ExportReconstructionLiaLinearChecks, linear_checks);
    statistics.set(util::StatKey::ExportReconstructionLiaLinearPivots, linear_pivots);
    statistics.set(util::StatKey::ExportReconstructionLiaPrunedCuts, pruned);
    statistics.set(util::StatKey::ExportReconstructionLiaSplitChecks, split_checks);
    statistics.set(util::StatKey::ExportReconstructionLiaSplitModelChecks, split_model_checks);
    statistics.set(util::StatKey::ExportReconstructionLiaSplitModelPivots, split_model_pivots);
    statistics.set(util::StatKey::ExportReconstructionLiaSplitRefutations, split_refutations);
    statistics.set(util::StatKey::ExportReconstructionLiaSplitCuts, split_cuts);
    statistics.set(util::StatKey::ExportReconstructionLiaSplitSuccesses, split_successes);
    if (proof.status == LiaCertificateStatus::Interrupted) return false;
    if (proof.status == LiaCertificateStatus::ResourceLimit)
      throw CertificateUnavailable("LIA cut reconstruction limit reached; no artifact written",
                                   InconclusiveReason::ResourceLimit);
    if (proof.status != LiaCertificateStatus::Verified)
      throw CertificateUnavailable(
          "bounded LIA reconstruction found no cut proof; no artifact written",
          InconclusiveReason::Unknown);
    const auto name = [&](std::size_t reference) {
      return reference < premises.size() ? "p" + std::to_string(reference)
                                         : "s" + std::to_string(reference - premises.size());
    };
    document_.conflict([&](std::ostream& output) {
      if (document_.is_alethe()) {
        write_alethe_lemma(output, position, terms_, facts, premises, proof);
        return;
      }
      output << "\n      (premises";
      for (std::size_t i = 0; i < facts.size(); ++i) {
        output << "\n        (" << name(i) << ' ';
        if (facts[i].second) output << "(not ";
        smtlib::print_ground_term(output, terms_, facts[i].first);
        if (facts[i].second) output << ')';
        output << ')';
      }
      output << ")\n      (proof";
      for (std::size_t i = 0; i < proof.cuts.size(); ++i) {
        const auto& cut = proof.cuts[i];
        output << "\n        (cut " << name(premises.size() + i) << ' ' << cut.divisor.to_string();
        for (const auto& [reference, weight] : cut.antecedents)
          output << " (" << name(reference) << ' ' << weight.to_string() << ')';
        output << ')';
      }
      output << "\n        (contradiction " << name(proof.contradiction) << "))";
    });
    entries += premises.size();
    statistics.set(util::StatKey::ExportReconstructionEntries, entries);
    statistics.set(util::StatKey::ExportReconstructionLemmas, position + 1);
  }
  if (poll()) return false;
  statistics.set(util::StatKey::ExportReconstructionCompleted, 1);
  return true;
}

sat::ClauseSubsetResult CnfConflictCollector::reduce(sat::Terminator* terminator) const {
  if (!bound_ || reduction_ == ExportCnfReduction::None) {
    throw std::logic_error("invalid theory-lemma reduction state");
  }
  const auto mode = reduction_ == ExportCnfReduction::Core ? sat::ClauseSubsetMode::Core
                                                           : sat::ClauseSubsetMode::Mus;
  const auto source = [](NumericClauseSpool& spool) {
    return sat::ClauseSource{spool.size(), [&spool](std::size_t index) {
                               if (index == 0) spool.rewind();
                               return spool.read(index);
                             }};
  };
  return sat::select_unsat_subset_streamed(source(*input_clauses_), source(*numeric_), mode,
                                           terminator);
}

CheckSatOutcome export_cnf_once(std::string_view input, CheckSatOptions options,
                                const AletheConsumer& consume) {
  CheckSatOutcome outcome;
  ExportDiagnostics diagnostics;
  diagnostics.observer = options.export_phase_observer;
  diagnostics.enter(ExportDiagnostics::Parse);
  try {
    if (options.incremental_mode != IncrementalMode::Rebuild ||
        options.qf_uf_portfolio != QfUfPortfolioMode::Off || options.preprocess_only ||
        options.experimental_split_bools != 0) {
      throw UnsupportedInput(
          "--export-cnf does not support incremental, portfolio, branching, or preprocess-only "
          "modes");
    }
    Frontend frontend;
    std::vector<core::TermId> assertions;
    SourceFacts original_facts(consume && options.preprocessing_mode != PreprocessingMode::Off);
    bool checked = false;
    bool exited = false;
    bool logic = false;
    ExportCnfTheory theory = ExportCnfTheory::Uf;
    AletheProblem proof;
    if (consume && (!options.export_source_prefix || options.export_alethe ||
                    options.export_cnf_reduction != ExportCnfReduction::Core))
      throw std::logic_error("native Alethe export requires a core-reduced source query");
    smtlib::Parser parser(input);
    while (auto next = parser.next_command()) {
      auto& command = *next;
      using Kind = smtlib::CommandKind;
      if (exited) throw UnsupportedInput("commands after exit are not supported by --export-cnf");
      if (consume && checked && command.kind != Kind::Exit)
        throw UnsupportedInput("--export-alethe requires a single final check-sat");
      if (command.kind == Kind::Ignored) continue;
      if (command.kind == Kind::Exit) {
        exited = true;
        continue;
      }
      if (checked) throw UnsupportedInput("--export-cnf requires exactly one final check-sat");
      switch (command.kind) {
        case Kind::SetLogic:
          if (logic || (command.logic != "QF_UF" && command.logic != "QF_LRA" &&
                        command.logic != "QF_LIA")) {
            throw UnsupportedInput("--export-cnf requires one QF_UF, QF_LRA or QF_LIA set-logic");
          }
          theory = command.logic == "QF_LRA"   ? ExportCnfTheory::Lra
                   : command.logic == "QF_LIA" ? ExportCnfTheory::Lia
                                               : ExportCnfTheory::Uf;
          logic = true;
          break;
        case Kind::DeclareSort:
        case Kind::DeclareFun:
        case Kind::DefineFun:
        case Kind::Assert:
          if (!logic) throw UnsupportedInput("set-logic must precede declarations and assertions");
          break;
        case Kind::CheckSat:
          checked = true;
          break;
        default:
          throw UnsupportedInput("command unsupported by --export-cnf (no incremental solving)");
      }
      const bool track = options.export_source_prefix && command.kind == Kind::Assert;
      std::vector<SourceConjunct> conjuncts;
      frontend.process_command(command, assertions,
                               track && theory == ExportCnfTheory::Lra ? &conjuncts : nullptr);
      if (consume) {
        if (command.kind == Kind::DeclareFun || command.kind == Kind::DefineFun) {
          AletheDeclaration declaration{std::move(command.name), std::move(command.result_sort),
                                        std::nullopt};
          if (command.kind == Kind::DefineFun && command.parameters.empty())
            declaration.nullary_body.emplace(std::move(command.body));
          proof.source.records.emplace_back(std::move(declaration));
        } else if (command.kind == Kind::Assert) {
          proof.source.records.emplace_back(std::move(command.assertion));
        }
      }
      if (track) {
        const auto root = original_facts.add_source(assertions.back());
        for (auto& conjunct : conjuncts)
          original_facts.add_projection(conjunct.term, root, std::move(conjunct.path));
      }
    }
    if (!logic || !checked)
      throw UnsupportedInput("--export-cnf requires an admitted logic and one check-sat");

    if (options.export_preprocessing_lemmas) {
      if (!options.export_alethe || theory != ExportCnfTheory::Uf)
        throw UnsupportedInput("preprocessing lemmas require a QF_UF Alethe fragment");
      original_facts.enable_equality_implications();
    }
    if (theory != ExportCnfTheory::Uf && options.experimental_export_erase_sorts)
      throw UnsupportedInput("sort erasure is only supported for QF_UF export");
    if (options.export_source_prefix) {
      if (theory != ExportCnfTheory::Lra)
        throw UnsupportedInput("source prefix v1 requires QF_LRA");
      options.uf_symmetry_breaking = false;
    }
    smtlib::ConflictSpool document(
        theory == ExportCnfTheory::Uf && options.export_cnf_reduction != ExportCnfReduction::None,
        options.export_source_prefix ? smtlib::ConflictFormat::SourcePrefix
        : options.export_alethe && theory == ExportCnfTheory::Uf ? smtlib::ConflictFormat::AletheUf
        : options.export_alethe
            ? (theory == ExportCnfTheory::Lra ? smtlib::ConflictFormat::AletheLra
                                              : smtlib::ConflictFormat::AletheLia)
        : theory == ExportCnfTheory::Uf  ? smtlib::ConflictFormat::QfUfV1
        : theory == ExportCnfTheory::Lra ? smtlib::ConflictFormat::QfLraV2
                                         : smtlib::ConflictFormat::QfLiaV3);
    // Validate even unused declarations, including on preprocessing SAT paths.
    const auto& symbols = frontend.terms().symbols();
    if (theory != ExportCnfTheory::Uf) {
      for (const auto& sort : symbols.sorts()) {
        if (sort.kind == core::SortKind::Uninterpreted)
          throw UnsupportedInput("uninterpreted sorts are unsupported in arithmetic certificates");
      }
    }
    if (options.export_alethe && theory == ExportCnfTheory::Uf) {
      // See "Unused sort declarations" in alethe-certificate-coverage.md.
      // The signature is preserved. Only sorts used by symbols need a carrier.
      if (!options.experimental_export_erase_sorts) {
        std::optional<core::SortId> carrier;
        const auto check_carrier = [&](core::SortId sort) {
          if (symbols.get_sort(sort).kind != core::SortKind::Uninterpreted) return;
          if (carrier && *carrier != sort)
            throw UnsupportedInput(
                "Alethe UF replay requires one object sort or explicit sort erasure");
          carrier = sort;
        };
        for (const auto& symbol : symbols.symbols()) {
          check_carrier(symbol.result_sort);
          for (const auto sort : symbol.arg_sorts) check_carrier(sort);
        }
      }
      for (const auto& symbol : symbols.symbols()) {
        if (!symbol.arg_sorts.empty() &&
            (symbol.result_sort == symbols.bool_sort() ||
             std::ranges::find(symbol.arg_sorts, symbols.bool_sort()) != symbol.arg_sorts.end()))
          throw UnsupportedInput(
              "Alethe UF replay requires object-valued functions over object arguments");
      }
    }
    const auto require_sort = [&](core::SortId id) {
      const auto kind = symbols.get_sort(id).kind;
      if (kind != core::SortKind::Bool && kind != object_sort(theory))
        throw UnsupportedInput("unsupported sort in CNF certificate signature");
    };
    for (const auto& symbol : symbols.symbols()) {
      if (theory != ExportCnfTheory::Uf && !symbol.arg_sorts.empty())
        throw UnsupportedInput("arithmetic export requires constant declarations");
      require_sort(symbol.result_sort);
      for (const auto sort : symbol.arg_sorts) require_sort(sort);
    }
    CnfConflictCollector collector(frontend.terms(), document, options.export_cnf_reduction,
                                   options.experimental_export_erase_sorts, theory,
                                   consume ? &proof : nullptr);
    collector.source_facts() = std::move(original_facts);
    const auto solve_started = std::chrono::steady_clock::now();
    diagnostics.enter(ExportDiagnostics::Solve);
    outcome = check_sat_frontend_export_once(frontend, std::move(assertions), options, collector);
    if (options.experimental_export_erase_sorts) {
      std::size_t original_sorts = 0;
      for (const auto& sort : frontend.terms().symbols().sorts()) {
        if (sort.kind == core::SortKind::Uninterpreted) ++original_sorts;
      }
      outcome.statistics.set(util::StatKey::ExportSortErasureEnabled, 1);
      outcome.statistics.set(util::StatKey::ExportSortErasureInputSorts, original_sorts);
    }
    outcome.statistics.set(
        util::StatKey::ExportSolveAndCollectUs,
        static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
                                       std::chrono::steady_clock::now() - solve_started)
                                       .count()));
    outcome.statistics.set(util::StatKey::ExportMainUnsat,
                           outcome.result == CheckSatResult::Unsat ? 1 : 0);
    outcome.statistics.set(util::StatKey::ExportFormatInputUs,
                           collector.input_format_microseconds());
    outcome.statistics.set(util::StatKey::ExportFormatConflictsUs,
                           collector.conflict_format_microseconds());
    outcome.statistics.set(util::StatKey::ExportSpoolSignatureBytes, document.signature_bytes());
    outcome.statistics.set(util::StatKey::ExportSpoolCnfBytes, document.clause_bytes());
    outcome.statistics.set(util::StatKey::ExportSpoolConflictBytes, document.conflict_bytes());
    const auto collected = collector.collected_count();
    std::optional<std::vector<std::size_t>> selected;
    outcome.statistics.set(util::StatKey::ExportTheoryConflictsCollected, collected);
    if (outcome.result == CheckSatResult::Unsat &&
        options.export_cnf_reduction != ExportCnfReduction::None) {
      SolveTerminator terminator(options.cancelled, outcome.statistics);
      diagnostics.enter(ExportDiagnostics::Core);
      const auto reduce_started = std::chrono::steady_clock::now();
      bool core_budget_exhausted = false;
      if (consume && options.preprocessing_mode == PreprocessingMode::Auto) {
        // Proof-size optimization on an already UNSAT query. Preserve the
        // captured clauses when minimizing them would consume the proof budget.
        terminator.set_yield([&] {
          core_budget_exhausted =
              std::chrono::steady_clock::now() - reduce_started >= std::chrono::seconds(5);
          return core_budget_exhausted;
        });
      }
      auto reduction = collector.reduce(&terminator);
      outcome.statistics.set(
          util::StatKey::ExportReductionUs,
          static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
                                         std::chrono::steady_clock::now() - reduce_started)
                                         .count()));
      outcome.statistics.set(util::StatKey::ExportReductionSatCalls, reduction.sat_calls);
      outcome.statistics.set(util::StatKey::ExportReductionCoreRemoved, reduction.core_removed);
      outcome.statistics.set(util::StatKey::ExportReductionBlockQueries,
                             reduction.progression.block_queries);
      outcome.statistics.set(util::StatKey::ExportReductionBinaryQueries,
                             reduction.progression.binary_queries);
      outcome.statistics.set(util::StatKey::ExportReductionMaxBlockSize,
                             reduction.progression.max_block_size);
      if (reduction.result == sat::SatResult::Sat) {
        throw std::logic_error("captured CNF plus theory lemmas is propositionally SAT");
      }
      if (reduction.result == sat::SatResult::Unknown && core_budget_exhausted &&
          !terminator.cancelled_reached() && !(options.cancelled && options.cancelled())) {
        outcome.statistics.set(util::StatKey::ExportNativeCoreBudgetExhausted, 1);
      } else if (reduction.result != sat::SatResult::Unsat) {
        outcome.result = CheckSatResult::Unknown;
        outcome.message = "theory-lemma reduction did not complete; no artifact written";
        outcome.reason = terminator.cancelled_reached() ? InconclusiveReason::Cancelled
                                                        : InconclusiveReason::Unknown;
      } else {
        outcome.statistics.set(util::StatKey::ExportReductionCompleted, 1);
        selected = std::move(reduction.selected);
      }
    }
    const auto retained = selected ? selected->size() : collected;
    outcome.statistics.set(util::StatKey::ExportTheoryConflictsRemoved, collected - retained);
    outcome.statistics.set(util::StatKey::ExportCnfClauses, document.clause_count());
    outcome.statistics.set(util::StatKey::ExportTheoryConflicts, retained);
    if (outcome.result == CheckSatResult::Unsat &&
        (theory != ExportCnfTheory::Uf || options.export_alethe)) {
      diagnostics.enter(ExportDiagnostics::Reconstruct);
      const auto started = std::chrono::steady_clock::now();
      bool timed_out = false;
      const auto stopped = [&] {
        timed_out = std::chrono::steady_clock::now() - started >= std::chrono::seconds(60);
        return timed_out || (options.cancelled && options.cancelled());
      };
      try {
        const std::optional<std::span<const std::size_t>> selection =
            selected ? std::optional<std::span<const std::size_t>>(*selected) : std::nullopt;
        if (!collector.reconstruct(selection, stopped, outcome.statistics)) {
          diagnostics.fail();
          outcome.result = CheckSatResult::Unknown;
          outcome.message = "arithmetic witness reconstruction interrupted; no artifact written";
          outcome.reason =
              timed_out ? InconclusiveReason::ResourceLimit : InconclusiveReason::Cancelled;
        }
      } catch (const CertificateUnavailable& error) {
        diagnostics.fail();
        outcome.result = CheckSatResult::Unknown;
        outcome.reason = error.reason;
        outcome.message = error.what();
      } catch (const std::exception& error) {
        diagnostics.fail();
        outcome.result = CheckSatResult::Unsupported;
        outcome.reason = InconclusiveReason::Unsupported;
        outcome.message = error.what();
      }
      outcome.statistics.set(
          util::StatKey::ExportReconstructionUs,
          static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
                                         std::chrono::steady_clock::now() - started)
                                         .count()));
      outcome.statistics.set(util::StatKey::ExportSpoolConflictBytes, document.conflict_bytes());
    }
    if (outcome.result == CheckSatResult::Unsat) {
      diagnostics.enter(ExportDiagnostics::Publish);
      const auto write_started = std::chrono::steady_clock::now();
      document.seal();
      if (consume) {
        proof.definitions = std::move(collector.source_ite_definitions());
        if (options.preprocessing_mode == PreprocessingMode::Off)
          proof.closing_fact.reset();
        else
          proof.preprocessing = std::move(collector.source_facts());
        consume(proof, frontend.terms());
      } else if (options.export_alethe) {
        document.publish_alethe(options.export_cnf);
      } else {
        std::ofstream output(options.export_cnf);
        if (!output) throw std::runtime_error("cannot open CNF output file: " + options.export_cnf);
        if (selected && theory == ExportCnfTheory::Uf)
          document.write_to(output, *selected);
        else
          document.write_to(output);
        output.close();
        if (!output)
          throw std::runtime_error("cannot write CNF output file: " + options.export_cnf);
      }
      outcome.statistics.set(
          util::StatKey::ExportFinalWriteUs,
          static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
                                         std::chrono::steady_clock::now() - write_started)
                                         .count()));
    }
    diagnostics.enter(ExportDiagnostics::Complete);
    diagnostics.append(outcome.statistics);
    return outcome;
  } catch (const std::exception& error) {
    diagnostics.fail();
    outcome.result = CheckSatResult::Unsupported;
    outcome.reason = InconclusiveReason::Unsupported;
    outcome.message = error.what();
    diagnostics.append(outcome.statistics);
    return outcome;
  }
}

}  // namespace primo::smt
