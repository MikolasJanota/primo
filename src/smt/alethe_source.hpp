#pragma once

#include <iosfwd>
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
};

struct AletheSource {
  std::vector<std::variant<AletheDeclaration, smtlib::SExpr>> records;

  // Compatibility transport for the pinned Python qualification driver.
  void write_reference_stream(std::ostream& output) const;
};

}  // namespace primo::smt
