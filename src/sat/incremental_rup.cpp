#include "sat/incremental_rup.hpp"

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <memory>
#include <optional>
#include <set>
#include <span>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#if PRIMO_HAVE_IPASIR && __has_include(<cadical/tracer.hpp>)
#include <cadical.hpp>
#include <cadical/tracer.hpp>
#define PRIMO_RUP_TRACER 1
#else
#define PRIMO_RUP_TRACER 0
#endif

namespace primo::sat {

bool IncrementalRup::available() { return PRIMO_RUP_TRACER; }

#if PRIMO_RUP_TRACER
namespace {
using Id = std::int64_t;
using Clock = std::chrono::steady_clock;

void check_literal(int lit) {
  if (!lit || lit == std::numeric_limits<int>::min())
    throw std::invalid_argument("invalid incremental proof literal");
}

struct Reason {
  std::size_t input = 0;
  std::vector<int> clause;
  std::vector<Id> hints;
  bool active = true;
  bool empty_input = false;
};

// See the incremental refutation design in docs/leads/alethe-certificate-coverage.md.
// IDs in this graph are backend events, not DIMACS input positions.
class Journal final : public CaDiCaL::Tracer {
 public:
  std::size_t inputs = 0;
  std::unordered_map<Id, Reason> reasons;
  std::optional<Reason> core;
  Id core_id = 0;
  Id conclusion = 0;
  bool invalid = false;

  void add_original_clause(Id id, bool, const std::vector<int>& clause, bool restored) override {
    if (restored || id <= 0 ||
        !reasons.emplace(id, Reason{inputs + 1, {}, {}, true, clause.empty()}).second) {
      invalid = true;
      return;
    }
    ++inputs;
  }

  bool supported(Id id, const std::vector<Id>& hints) const {
    return id > 0 && !reasons.contains(id) && std::ranges::all_of(hints, [&](Id parent) {
             auto it = reasons.find(parent);
             return parent < id && it != reasons.end() && it->second.active;
           });
  }

  void add_derived_clause(Id id, bool, int witness, const std::vector<int>& clause,
                          const std::vector<Id>& hints) override {
    if (witness || hints.empty() || !supported(id, hints)) {
      invalid = true;
      return;
    }
    reasons.emplace(id, Reason{0, clause, hints});
  }

  void delete_clause(Id id, bool, const std::vector<int>&) override {
    auto it = reasons.find(id);
    if (it != reasons.end()) it->second.active = false;
  }

  void add_assumption_clause(Id id, const std::vector<int>& clause,
                             const std::vector<Id>& hints) override {
    if (core || !supported(id, hints)) {
      invalid = true;
      return;
    }
    core_id = id;
    core = Reason{0, clause, hints};
  }

  void conclude_unsat(CaDiCaL::ConclusionType type, const std::vector<Id>& ids) override {
    if (conclusion || ids.size() != 1 || ids.front() <= 0) {
      invalid = true;
      return;
    }
    if (type == CaDiCaL::ASSUMPTIONS) {
      if (!core || ids.front() != core_id) invalid = true;
    } else {
      const auto it = reasons.find(ids.front());
      if (type != CaDiCaL::CONFLICT || core || it == reasons.end() || !it->second.active ||
          (it->second.input ? !it->second.empty_input : !it->second.clause.empty()))
        invalid = true;
    }
    conclusion = ids.front();
  }

  std::string slice(std::span<const int> assumptions) const {
    if (invalid || !conclusion)
      throw std::runtime_error("missing or unsupported incremental RUP conclusion");
    std::vector<std::size_t> units;
    if (core) {
      for (int lit : core->clause) {
        check_literal(lit);
        const auto it = std::ranges::find(assumptions, -lit);
        if (it == assumptions.end()) throw std::runtime_error("unmatched failed assumption");
        units.push_back(inputs + 1 + static_cast<std::size_t>(it - assumptions.begin()));
      }
    }
    std::vector<Id> todo = core ? core->hints : std::vector<Id>{conclusion};
    std::set<Id> selected;
    while (!todo.empty()) {
      const Id id = todo.back();
      todo.pop_back();
      const auto& reason = reasons.at(id);
      if (reason.input || !selected.insert(id).second) continue;
      todo.insert(todo.end(), reason.hints.begin(), reason.hints.end());
    }
    std::size_t next = inputs + assumptions.size();
    std::unordered_map<Id, std::size_t> renamed;
    const auto number = [&](Id id) {
      const auto input = reasons.at(id).input;
      return input ? input : renamed.at(id);
    };
    std::ostringstream out;
    for (Id id : selected) {
      const auto& reason = reasons.at(id);
      renamed.emplace(id, ++next);
      out << next << ' ';
      for (int lit : reason.clause) out << lit << ' ';
      out << "0 ";
      for (Id hint : reason.hints) out << number(hint) << ' ';
      out << "0\n";
    }
    if (core) {
      // Assuming the complements of the core turns its RUP chain into
      // a refutation. Only this last step can mention query-local IDs.
      out << ++next << " 0 ";
      for (auto unit : units) out << unit << ' ';
      for (Id hint : core->hints) out << number(hint) << ' ';
      out << "0\n";
    } else if (reasons.at(conclusion).input) {
      out << ++next << " 0 " << number(conclusion) << " 0\n";
    }
    return std::move(out).str();
  }
};
}  // namespace

struct IncrementalRup::Session final : CaDiCaL::Terminator {
  Clock::time_point deadline = Clock::time_point::max();
  Journal journal;
  CaDiCaL::Solver solver;
  bool terminate() override { return Clock::now() >= deadline; }
  Session() {
    if (!solver.configure("plain") || !solver.set("inprocessing", 0) || !solver.set("quiet", 1))
      throw std::runtime_error("unsupported incremental CaDiCaL configuration");
    solver.connect_terminator(this);
    solver.connect_proof_tracer(&journal, true);
  }
  ~Session() override {
    solver.disconnect_proof_tracer(&journal);
    solver.disconnect_terminator();
  }
};

IncrementalRup::IncrementalRup(std::span<const std::vector<int>> base)
    : session_(std::make_unique<Session>()) {
  auto& session = *session_;
  session.journal.reasons.reserve(base.size());
  for (const auto& clause : base) {
    for (int lit : clause) {
      check_literal(lit);
      session.solver.add(lit);
    }
    session.solver.add(0);
  }
  if (session.journal.inputs != base.size() || session.journal.invalid)
    throw std::runtime_error("incomplete incremental proof input mapping");
}

std::optional<std::string> IncrementalRup::solve(std::span<const int> assumptions) {
  auto& session = *session_;
  auto& log = session.journal;
  log.core.reset();
  log.conclusion = 0;
  session.deadline = Clock::now() + std::chrono::seconds(20);
  for (int lit : assumptions) check_literal(lit);
  for (int lit : assumptions) session.solver.assume(lit);
  const int status = session.solver.solve();
  if (log.invalid) throw std::runtime_error("unsupported incremental proof event");
  if (status == 10) return std::nullopt;
  if (status != 20) throw std::runtime_error("incremental proof query interrupted");
  // Some versions emit the conclusion from solve itself.
  if (!log.conclusion) session.solver.conclude();
  return log.slice(assumptions);
}
#else
struct IncrementalRup::Session {};
IncrementalRup::IncrementalRup(std::span<const std::vector<int>>) {
  throw std::runtime_error("incremental proof export requires CaDiCaL 3 tracer headers");
}
std::optional<std::string> IncrementalRup::solve(std::span<const int>) {
  throw std::logic_error("unavailable incremental proof session");
}
#endif
IncrementalRup::~IncrementalRup() = default;
}  // namespace primo::sat
