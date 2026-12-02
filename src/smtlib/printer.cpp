#include "smtlib/printer.hpp"

#include <algorithm>
#include <cstddef>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <utility>
#include <variant>
#include <vector>

#include "core/model.hpp"
#include "core/symbol_table.hpp"
#include "smtlib/term_printer.hpp"
#include "util/rational.hpp"

namespace primo::smtlib {
namespace {

std::string identifier(const std::string& name, LanguagePolicy policy) {
  try {
    return symbol_text(name, policy);
  } catch (const std::invalid_argument& error) {
    throw core::ModelError(error.what());
  }
}

std::string numeral(const util::Rational& value) {
  const std::string text = value.to_string();
  const auto slash = text.find('/');
  const bool negative = text.starts_with('-');
  if (slash == std::string::npos) return negative ? "(- " + text.substr(1) + ")" : text;
  const std::size_t start = negative ? 1U : 0U;
  const std::string quotient =
      "(/ " + text.substr(start, slash - start) + " " + text.substr(slash + 1) + ")";
  return negative ? "(- " + quotient + ")" : quotient;
}

std::string value_text(const core::Model& model, const core::ModelValue& value,
                       LanguagePolicy policy) {
  if (const auto* boolean = std::get_if<bool>(&value.payload)) return *boolean ? "true" : "false";
  if (const auto* rational = std::get_if<util::Rational>(&value.payload)) return numeral(*rational);
  return "(as @uc_" + std::to_string(value.sort) + "_" +
         std::to_string(std::get<core::DomainValue>(value.payload).index) + " " +
         identifier(model.sorts().at(value.sort).name, policy) + ")";
}

}  // namespace

std::string print_model(const core::Model& model, LanguagePolicy policy) {
  // Original read-only serialization contract: docs/model-interpretation.md.
  std::ostringstream out;
  // The pinned 2.5--2.7 get-model response is a list of definitions. Keep
  // the historical model marker only in the default compatibility policy.
  out << (policy.strict ? "(\n" : "(model\n");
  std::unordered_set<std::string> names;
  std::unordered_set<core::SymbolId> visible(model.visible_symbols().begin(),
                                             model.visible_symbols().end());
  for (const auto id : model.visible_symbols()) names.insert(model.symbols().at(id).name);
  std::vector<const core::ModelInterpretation*> interpretations;
  for (const auto& interpretation : model.interpretations())
    if (visible.contains(interpretation.symbol)) interpretations.push_back(&interpretation);
  std::ranges::sort(interpretations, {},
                    [](const auto* interpretation) { return interpretation->symbol; });
  for (const auto* interpretation : interpretations) {
    const auto& symbol = model.symbols().at(interpretation->symbol);
    if (symbol.internal) continue;
    std::vector<std::string> parameters;
    out << "  (define-fun " << identifier(symbol.name, policy) << " (";
    for (std::size_t index = 0; index < symbol.arg_sorts.size(); ++index) {
      std::string parameter = "x" + std::to_string(index);
      if (names.contains(parameter)) {
        parameter = "@primo_model_arg_" + std::to_string(index);
        while (names.contains(parameter)) parameter += "_";
      }
      parameters.push_back(parameter);
      if (index != 0) out << " ";
      out << "(" << parameter << " "
          << identifier(model.sorts().at(symbol.arg_sorts[index]).name, policy) << ")";
    }
    out << ") " << identifier(model.sorts().at(symbol.result_sort).name, policy) << " ";
    struct Row {
      std::vector<std::string> args;
      std::string result;
    };
    std::vector<Row> rows;
    for (const auto& row : interpretation->rows) {
      if (row.result == interpretation->default_value) continue;
      Row printed;
      for (const auto& argument : row.arguments)
        printed.args.push_back(value_text(model, argument, policy));
      printed.result = value_text(model, row.result, policy);
      rows.push_back(std::move(printed));
    }
    std::ranges::sort(rows, {}, &Row::args);
    for (const auto& row : rows) {
      out << "(ite ";
      if (row.args.empty()) out << "true";
      if (row.args.size() > 1) out << "(and";
      for (std::size_t index = 0; index < row.args.size(); ++index) {
        if (row.args.size() > 1) out << " ";
        out << "(= " << parameters[index] << " " << row.args[index] << ")";
      }
      if (row.args.size() > 1) out << ")";
      out << " " << row.result << " ";
    }
    out << value_text(model, interpretation->default_value, policy);
    for (std::size_t index = 0; index < rows.size(); ++index) out << ")";
    out << ")\n";
  }
  out << ")";
  return out.str();
}

}  // namespace primo::smtlib
