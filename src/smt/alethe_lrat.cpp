#include "smt/alethe_lrat.hpp"

#include <algorithm>
#include <charconv>
#include <cstdlib>
#include <istream>
#include <limits>
#include <ostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>

namespace primo::smt {
namespace {

[[noreturn]] void invalid() { throw std::runtime_error("invalid or unsupported RUP LRAT trace"); }

template <class T>
T number(const std::string& word) {
  T value{};
  const char* end = word.data() + word.size();
  const auto result = std::from_chars(word.data(), end, value);
  if (result.ec != std::errc{} || result.ptr != end) invalid();
  return value;
}

}  // namespace

// Positive-hint subset of Cruz-Filipe et al., Efficient Certified RAT
// Verification, section 3. See docs/leads/alethe-certificate-coverage.md.
AletheLratSlice read_alethe_lrat(std::istream& trace, std::span<const std::vector<int>> inputs,
                                 std::size_t variable_count) {
  using Rule = AletheResolution::Rule;
  std::vector<AletheResolution> additions;
  std::unordered_map<std::size_t, std::size_t> index;
  std::unordered_set<std::size_t> deleted;
  std::size_t last = inputs.size();
  std::size_t empty = 0;
  const auto active = [&](std::size_t id) {
    return id && (id <= inputs.size() || index.contains(id)) && !deleted.contains(id);
  };
  const auto clause = [&](std::size_t id) -> const std::vector<int>& {
    return id <= inputs.size() ? inputs[id - 1] : additions[index.at(id)].clause;
  };
  std::string line;
  while (std::getline(trace, line)) {
    std::istringstream row(line);
    std::string word;
    if (!(row >> word)) continue;
    const auto id = number<std::size_t>(word);
    if (!id || !(row >> word)) invalid();
    if (word == "d") {
      if (id != last) invalid();
      while (row >> word && word != "0") {
        const auto parent = number<std::size_t>(word);
        if (!active(parent)) invalid();
        deleted.insert(parent);
      }
      if (word != "0" || row >> word) invalid();
      continue;
    }
    if (id <= last) invalid();
    AletheResolution step{id, {}, {}, Rule::Resolution};
    while (word != "0") {
      const auto lit = number<int>(word);
      if (!lit || lit == std::numeric_limits<int>::min() ||
          static_cast<std::size_t>(std::abs(lit)) > variable_count)
        invalid();
      step.clause.push_back(lit);
      if (!(row >> word)) invalid();
    }
    do {
      if (!(row >> word)) invalid();
      if (word == "0") break;
      const auto parent = number<std::size_t>(word);
      if (!active(parent)) invalid();
      step.parents.push_back(parent);
    } while (true);
    if (step.parents.empty() || row >> word) invalid();
    last = id;
    if (!empty && step.clause.empty()) empty = id;
    index.emplace(id, additions.size());
    additions.push_back(std::move(step));
  }
  if (!trace.eof() || trace.bad() || !empty) invalid();

  std::vector<std::size_t> todo{empty};
  std::unordered_set<std::size_t> used;
  AletheLratSlice slice;
  while (!todo.empty()) {
    const auto id = todo.back();
    todo.pop_back();
    if (!used.insert(id).second) continue;
    if (id <= inputs.size()) {
      slice.input_ids.push_back(id);
      continue;
    }
    auto& step = additions[index.at(id)];
    auto first = step.parents.begin();
    while (first + 1 != step.parents.end()) {
      const auto& premise = clause(*first);
      if (premise.size() != 1 ||
          std::ranges::find(step.clause, -premise.front()) == step.clause.end())
        break;
      ++first;
    }
    step.parents.erase(step.parents.begin(), first);
    todo.insert(todo.end(), step.parents.begin(), step.parents.end());
  }
  std::ranges::sort(slice.input_ids);
  // Keep source clauses alive until every single-parent rule has been classified.
  for (auto& step : additions) {
    if (!used.contains(step.id) || step.parents.size() != 1) continue;
    const auto& before = clause(step.parents.front());
    const std::unordered_set<int> target(step.clause.begin(), step.clause.end());
    std::unordered_set<int> seen;
    std::vector<int> unique;
    for (int lit : before)
      if (seen.insert(lit).second) unique.push_back(lit);
    if (target.size() == step.clause.size() && seen == target) {
      if (before.size() == unique.size()) {
        step.rule = Rule::Reordering;
      } else {
        step.rule = Rule::Contraction;
        step.clause = std::move(unique);
      }
    }
  }
  for (auto& step : additions)
    if (used.contains(step.id)) slice.steps.push_back(std::move(step));
  return slice;
}

void AletheLratSlice::write(std::ostream& scoped, std::span<const std::string> labels,
                            std::span<const std::string> atoms, std::string_view prefix,
                            AletheSharedSteps* shared) const {
  std::unordered_map<std::size_t, std::string> global;
  for (const auto& step : steps) {
    const bool independent =
        shared && !step.clause.empty() && std::ranges::all_of(step.parents, [&](std::size_t id) {
          return id <= shared->common_inputs || global.contains(id);
        });
    if (independent) {
      auto [it, inserted] =
          shared->labels.try_emplace(step.clause, std::string(prefix) + std::to_string(step.id));
      global.emplace(step.id, it->second);
      if (!inserted) continue;
    }
    auto& out = independent ? shared->output : scoped;
    out << "(step " << prefix << step.id << " (cl";
    for (int lit : step.clause) {
      const auto var = static_cast<std::size_t>(std::abs(lit));
      if (!var || var > atoms.size()) throw std::out_of_range("unbound LRAT variable");
      out << ' ';
      if (lit < 0) out << "(not ";
      out << atoms[var - 1];
      if (lit < 0) out << ')';
    }
    const char* rule = "resolution";
    if (step.rule == AletheResolution::Rule::Reordering) rule = "reordering";
    if (step.rule == AletheResolution::Rule::Contraction) rule = "contraction";
    out << ") :rule " << rule << " :premises (";
    for (auto it = step.parents.rbegin(); it != step.parents.rend(); ++it) {
      if (it != step.parents.rbegin()) out << ' ';
      if (const auto mapped = global.find(*it); mapped != global.end())
        out << mapped->second;
      else if (*it <= labels.size())
        out << labels[*it - 1];
      else
        out << prefix << *it;
    }
    out << "))\n";
  }
}
}  // namespace primo::smt
