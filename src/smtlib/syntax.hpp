#pragma once

#include "smtlib/ast.hpp"
#include "smtlib/commands.hpp"
#include "smtlib/language.hpp"

namespace primo::smtlib {

// Specification-derived, iterative validation before term translation. Returns
// false for unsupported structural forms; constant meaning and sort checking
// belong to the frontend. Malformed syntax throws ParseError. No core terms are
// created or retained here.
bool validate_term_syntax(const SExpr& expr, LanguagePolicy policy);
bool validate_sort_syntax(const SExpr& expr, LanguagePolicy policy);
void validate_declaration_name(const Command& command, LanguagePolicy policy);

}  // namespace primo::smtlib
