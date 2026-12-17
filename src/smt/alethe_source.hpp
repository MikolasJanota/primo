#pragma once

#include <optional>
#include <string>
#include <variant>
#include <vector>

#include "smtlib/ast.hpp"

namespace primo::smt {

// Per-query proof input. Declarations use canonical symbol interiors and
// assertions retain the parser's token categories and scoped syntax.
struct AletheDeclaration {
  std::string name;
  std::string sort;
  std::optional<smtlib::SExpr> nullary_body;
};

struct AletheSource {
  std::vector<std::variant<AletheDeclaration, smtlib::SExpr>> records;
};

}  // namespace primo::smt
