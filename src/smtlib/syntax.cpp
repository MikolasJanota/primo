#include "smtlib/syntax.hpp"

#include <cstddef>
#include <span>
#include <string>
#include <unordered_set>
#include <vector>

#include "smtlib/attributes.hpp"
#include "smtlib/lexer.hpp"
#include "smtlib/parser.hpp"

namespace primo::smtlib {
namespace {

enum class Category { Term, Sort, Identifier, Qualified };
struct Task {
  const SExpr* node;
  Category category;
};

bool reserved(const SExpr& expr, const char* text) {
  return expr.kind == SExpr::Kind::Atom && expr.atom_kind == TokenKind::Reserved &&
         expr.atom == text;
}

bool validate(const SExpr& root, Category category, LanguagePolicy policy) {
  // SMT-LIB Sections 3.3--3.6, pinned revisions in blazing-smtlib.md.
  // Tasks borrow only immutable command syntax; growing the worklist cannot
  // invalidate those nodes. Each task descends to strict subexpressions.
  std::vector<Task> pending{{&root, category}};
  bool supported = true;
  while (!pending.empty()) {
    const Task task = pending.back();
    pending.pop_back();
    const SExpr& expr = *task.node;
    if (expr.is_symbol()) continue;
    if (expr.kind == SExpr::Kind::Atom) {
      if (task.category != Category::Term || expr.atom_kind == TokenKind::Reserved ||
          expr.atom_kind == TokenKind::Keyword)
        throw ParseError("expected identifier or term constant", 0);
      // Constants are grammatical terms. Whether their theory is available and
      // their sort is valid here belongs to the frontend: e.g. (assert "false")
      // in QF_UF is an error, not a valid unsupported command.
      continue;
    }
    const auto& parts = expr.list;
    if (parts.empty()) throw ParseError("empty sort, identifier or term", 0);
    if (task.category == Category::Identifier) {
      if (parts.size() < 3 || !reserved(parts[0], "_") || !parts[1].is_symbol())
        throw ParseError("malformed indexed identifier", 0);
      for (std::size_t i = 2; i < parts.size(); ++i) {
        if (parts[i].kind != SExpr::Kind::Atom ||
            (parts[i].atom_kind != TokenKind::Numeral &&
             (policy.version == SmtLibVersion::V2_0 || !parts[i].is_symbol())))
          throw ParseError("invalid index for selected SMT-LIB version", 0);
      }
      supported = false;
      continue;
    }
    if (task.category == Category::Qualified) {
      if (reserved(parts[0], "as")) {
        if (parts.size() != 3) throw ParseError("qualified identifier expects name and sort", 0);
        pending.push_back({&parts[1], Category::Identifier});
        pending.push_back({&parts[2], Category::Sort});
        supported = false;
      } else {
        pending.push_back({&expr, Category::Identifier});
      }
      continue;
    }
    if (task.category == Category::Sort) {
      if (reserved(parts[0], "_")) {
        pending.push_back({&expr, Category::Identifier});
      } else {
        if (parts.size() < 2) throw ParseError("sort application requires arguments", 0);
        pending.push_back({&parts[0], Category::Identifier});
        for (std::size_t i = 1; i < parts.size(); ++i)
          pending.push_back({&parts[i], Category::Sort});
      }
      supported = false;
      continue;
    }
    if (reserved(parts[0], "_") || reserved(parts[0], "as")) {
      pending.push_back({&expr, Category::Qualified});
      continue;
    }
    if (reserved(parts[0], "!")) {
      if (parts.size() < 3 || !valid_attributes(std::span<const SExpr>(parts).subspan(2), policy))
        throw ParseError("annotated term expects body and attributes", 0);
      pending.push_back({&parts[1], Category::Term});
      continue;
    }
    const bool let = reserved(parts[0], "let");
    const bool lambda = reserved(parts[0], "lambda");
    if (let || lambda || reserved(parts[0], "forall") || reserved(parts[0], "exists")) {
      if (parts.size() != 3 || parts[1].kind != SExpr::Kind::List || parts[1].list.empty())
        throw ParseError("binder expects nonempty bindings and a body", 0);
      std::unordered_set<std::string> names;
      for (const SExpr& binding : parts[1].list) {
        if (binding.kind != SExpr::Kind::List || binding.list.size() != 2 ||
            !binding.list[0].is_symbol())
          throw ParseError("malformed binder declaration", 0);
        if (let && policy.strict && !names.insert(binding.list[0].atom).second)
          throw ParseError("duplicate parallel let binding: " + binding.list[0].atom, 0);
        pending.push_back({&binding.list[1], let ? Category::Term : Category::Sort});
      }
      pending.push_back({&parts[2], Category::Term});
      if (lambda) supported = false;
      continue;
    }
    if (reserved(parts[0], "match")) {
      if (parts.size() != 3 || parts[2].kind != SExpr::Kind::List || parts[2].list.empty())
        throw ParseError("match expects a term and nonempty cases", 0);
      pending.push_back({&parts[1], Category::Term});
      for (const auto& match_case : parts[2].list) {
        if (match_case.kind != SExpr::Kind::List || match_case.list.size() != 2)
          throw ParseError("malformed match case", 0);
        const auto& pattern = match_case.list[0];
        if (!pattern.is_symbol() && !reserved(pattern, "_")) {
          if (pattern.kind != SExpr::Kind::List || pattern.list.size() < 2 ||
              !pattern.list[0].is_symbol())
            throw ParseError("malformed match pattern", 0);
          for (std::size_t i = 1; i < pattern.list.size(); ++i)
            if (!pattern.list[i].is_symbol() && !reserved(pattern.list[i], "_"))
              throw ParseError("malformed match pattern variable", 0);
        }
        pending.push_back({&match_case.list[1], Category::Term});
      }
      supported = false;
      continue;
    }
    if (policy.strict && parts.size() < 2)
      throw ParseError("application requires at least one argument", 0);
    pending.push_back({&parts[0], Category::Qualified});
    for (std::size_t i = 1; i < parts.size(); ++i) pending.push_back({&parts[i], Category::Term});
  }
  return supported;
}

}  // namespace

bool validate_term_syntax(const SExpr& expr, LanguagePolicy policy) {
  return validate(expr, Category::Term, policy);
}

bool validate_sort_syntax(const SExpr& expr, LanguagePolicy policy) {
  return validate(expr, Category::Sort, policy);
}

void validate_declaration_name(const Command& command, LanguagePolicy policy) {
  if (!policy.strict) return;
  if (command.kind != CommandKind::DeclareSort && command.kind != CommandKind::DeclareFun &&
      command.kind != CommandKind::DefineFun)
    return;
  if (!command.name.empty() && (command.name.front() == '@' || command.name.front() == '.'))
    throw ParseError("declaration uses solver-reserved name: " + command.name, 0);
}

}  // namespace primo::smtlib
