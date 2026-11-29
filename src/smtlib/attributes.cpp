#include "smtlib/attributes.hpp"

#include <cstddef>
#include <span>
#include <vector>

#include "smtlib/ast.hpp"
#include "smtlib/lexer.hpp"

namespace primo::smtlib {

bool is_attribute_value(const SExpr& expr, LanguagePolicy policy) {
  if (expr.kind == SExpr::Kind::List) {
    if (policy.version >= SmtLibVersion::V2_6) return true;
    std::vector<const SExpr*> pending{&expr};
    while (!pending.empty()) {
      const auto* node = pending.back();
      pending.pop_back();
      if (node->kind == SExpr::Kind::Atom) {
        if (node->atom_kind == TokenKind::Reserved) return false;
      } else {
        for (const auto& child : node->list) pending.push_back(&child);
      }
    }
    return true;
  }
  switch (expr.atom_kind) {
    case TokenKind::Symbol:
    case TokenKind::Numeral:
    case TokenKind::Decimal:
    case TokenKind::Binary:
    case TokenKind::Hexadecimal:
    case TokenKind::String:
      return true;
    default:
      return false;
  }
}

bool valid_attributes(std::span<const SExpr> attributes, LanguagePolicy policy) {
  if (attributes.empty()) return false;
  for (std::size_t i = 0; i < attributes.size();) {
    if (attributes[i].kind != SExpr::Kind::Atom || attributes[i].atom_kind != TokenKind::Keyword)
      return false;
    ++i;
    if (i < attributes.size() && is_attribute_value(attributes[i], policy)) ++i;
  }
  return true;
}

}  // namespace primo::smtlib
