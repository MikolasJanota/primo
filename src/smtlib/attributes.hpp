#pragma once

#include <span>

#include "smtlib/ast.hpp"

namespace primo::smtlib {

// Pinned SMT-LIB Sections 3.2/3.4/3.6, generic syntax only. List values are
// S-expressions, not terms. Older versions need an explicit traversal stack to
// reject reserved tokens inside lists. No syntax borrow escapes these queries.
bool is_attribute_value(const SExpr& expr, LanguagePolicy policy = {});
bool valid_attributes(std::span<const SExpr> attributes, LanguagePolicy policy = {});

}  // namespace primo::smtlib
