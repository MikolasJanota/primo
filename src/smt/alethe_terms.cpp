#include "smt/alethe_terms.hpp"

#include <cstddef>
#include <cstdlib>
#include <map>
#include <optional>
#include <sstream>
#include <string>
#include <utility>
#include <variant>
#include <vector>

#include "core/ids.hpp"
#include "core/term.hpp"
#include "core/term_manager.hpp"
#include "smt/alethe_source.hpp"
#include "smt/solver_error.hpp"
#include "smtlib/ast.hpp"
#include "smtlib/lexer.hpp"
#include "smtlib/term_printer.hpp"

namespace primo::smt {

AletheTerms::AletheTerms(const AletheSource& source) {
  std::vector<const smtlib::SExpr*> todo;
  const auto avoid = [&](const std::string& name) {
    while (name.find(prefix_) != std::string::npos) prefix_ += "_";
  };
  for (const auto& record : source.records) {
    if (const auto* decl = std::get_if<AletheDeclaration>(&record)) {
      avoid(decl->name);
      names_[decl->name] = decl->sort == "Real";
      if (decl->nullary_body) {
        bodies_.emplace(decl->name, &*decl->nullary_body);
        todo.push_back(&*decl->nullary_body);
      }
    } else {
      todo.push_back(&std::get<smtlib::SExpr>(record));
    }
  }
  while (!todo.empty()) {
    const auto* term = todo.back();
    todo.pop_back();
    avoid(term->atom);
    for (const auto& child : term->list) todo.push_back(&child);
  }
}

int AletheTerms::intern(std::string op, std::vector<int> children, bool real) {
  AletheNode key{std::move(op), std::move(children), real};
  const int id = size();
  const auto [where, inserted] = ids_.try_emplace(key, id);
  if (!inserted) return where->second;
  if (id > 100000) throw AletheTermLimit();
  refs_.push_back(key.children.empty() ? key.op : prefix_ + "t" + std::to_string(id));
  const int var = key.op == "not" && !key.children.empty() ? -variable(key.children.front()) : id;
  variables_.push_back(var);
  nodes_.push_back(std::move(key));
  return id;
}

int AletheTerms::rational(const util::Rational& value) {
  if (value.sign() < 0) return intern("-", {rational(-value)}, true);
  const auto text = value.to_string();
  if (const auto slash = text.find('/'); slash != std::string::npos) {
    // Preserve an existing source decimal spelling across resolution.
    if (const auto it = ids_.find(AletheNode{text, {}, true}); it != ids_.end()) return it->second;
    const int numerator = intern(text.substr(0, slash) + ".0", {}, true);
    const int denominator = intern(text.substr(slash + 1) + ".0", {}, true);
    return intern("/", {numerator, denominator}, true);
  }
  return intern(text + ".0", {}, true);
}

std::optional<util::Rational> AletheTerms::number(int id) const {
  const auto it = numbers_.find(id);
  if (it != numbers_.end()) return it->second;
  return util::Rational::parse(node(id).op);
}

int AletheTerms::variable(int id) const {
  const auto value = variables_.at(static_cast<std::size_t>(std::abs(id)));
  return id < 0 ? -value : value;
}

std::string AletheTerms::literal(int id) const {
  const auto& atom = refs_.at(static_cast<std::size_t>(std::abs(id) - 1));
  return id < 0 ? "(not " + atom + ")" : atom;
}

int AletheTerms::lower(const smtlib::SExpr& root) {
  enum class Action { Visit, Apply, Bind, Leave, CacheDefinition };
  struct Frame {
    Action action;
    const smtlib::SExpr* expr;
    std::size_t base;
  };
  std::vector<Frame> stack{{Action::Visit, &root, 0}};
  std::vector<int> results;
  using Scope = std::map<std::string, std::vector<int>>;
  std::vector<Scope> scopes(1);
  while (!stack.empty()) {
    const auto [action, ptr, base] = stack.back();
    stack.pop_back();
    const auto& expr = *ptr;
    if (action == Action::CacheDefinition) {
      expanded_.emplace(expr.atom, results.back());
      scopes.pop_back();
      continue;
    }
    auto& scope = scopes.back();
    if (action == Action::Leave) {
      for (const auto& pair : expr.list[1].list) scope.at(pair.list.front().atom).pop_back();
      continue;
    }
    if (action == Action::Bind) {
      std::size_t i = base;
      for (const auto& pair : expr.list[1].list)
        scope[pair.list.front().atom].push_back(results.at(i++));
      results.resize(base);
      stack.push_back({Action::Leave, ptr, 0});
      stack.push_back({Action::Visit, &expr.list[2], 0});
      continue;
    }
    if (action == Action::Apply) {
      const auto& op = expr.list.front().atom;
      std::vector<int> args(results.begin() + static_cast<std::ptrdiff_t>(base), results.end());
      results.resize(base);
      bool real = false;
      if (op == "+" || op == "-" || op == "*" || op == "/")
        real = true;
      else if (op == "ite" && args.size() == 3)
        real = node(args[1]).real;
      else if (op != "not" && op != "and" && op != "or" && op != "=" && op != "distinct" &&
               op != "xor" && op != "=>" && op != "<" && op != "<=" && op != ">" && op != ">=")
        throw UnsupportedInput("unsupported Alethe operator " + op);
      // Core and Reals attributes, docs/implementation/frontend.md.
      // Stock Carcara checks these spellings against the original premise
      // but does not support these heads in its nary_elim rule.
      if (args.size() > 2 && (op == "xor" || op == "/")) {
        int acc = args.front();
        for (std::size_t i = 1; i < args.size(); ++i) acc = intern(op, {acc, args[i]}, real);
        if (op == "/") {
          util::Rational divisor(1);
          for (std::size_t i = 1; i < args.size(); ++i) {
            const auto value = numbers_.find(args[i]);
            if (value == numbers_.end() || value->second.is_zero())
              throw UnsupportedInput("wide Alethe division requires nonzero numeral divisors");
            divisor *= value->second;
          }
          const int factor = rational(util::Rational(1) / divisor);
          const int product = intern("*", {factor, args.front()}, true);
          quotients_.emplace(acc, product);
        }
        results.push_back(acc);
      } else if (args.size() > 2 && (op == "<" || op == "<=" || op == ">" || op == ">=")) {
        std::vector<int> parts;
        parts.reserve(args.size() - 1);
        for (std::size_t i = 1; i < args.size(); ++i)
          parts.push_back(intern(op, {args[i - 1], args[i]}, false));
        results.push_back(intern("and", std::move(parts), false));
      } else {
        results.push_back(intern(op, std::move(args), real));
      }
      continue;
    }
    if (expr.kind == smtlib::SExpr::Kind::Atom) {
      if (expr.atom_kind == smtlib::TokenKind::Numeral ||
          expr.atom_kind == smtlib::TokenKind::Decimal) {
        const auto value = util::Rational::parse(expr.atom);
        if (!value) throw UnsupportedInput("invalid Alethe numeric literal");
        const int id = intern(value->to_string() + (value->is_integer() ? ".0" : ""), {}, true);
        numbers_.try_emplace(id, *value);
        results.push_back(id);
      } else if (const auto it = scope.find(expr.atom); it != scope.end() && !it->second.empty())
        results.push_back(it->second.back());
      else if (expr.atom == "true" || expr.atom == "false")
        results.push_back(intern(expr.atom, {}, false));
      else if (const auto cached = expanded_.find(expr.atom); cached != expanded_.end())
        results.push_back(cached->second);
      else if (const auto body = bodies_.find(expr.atom); body != bodies_.end()) {
        // Definitions see their declaration environment, never the caller's let.
        // The frontend has already rejected forward references and recursion.
        scopes.emplace_back();
        stack.push_back({Action::CacheDefinition, ptr, 0});
        stack.push_back({Action::Visit, body->second, 0});
      } else if (const auto found = names_.find(expr.atom); found != names_.end())
        results.push_back(intern(smtlib::symbol_text(expr.atom), {}, found->second));
      else
        throw UnsupportedInput("unbound Alethe symbol " + expr.atom);
      continue;
    }
    if (expr.list.empty()) throw UnsupportedInput("empty Alethe expression");
    const auto& head = expr.list.front();
    if (head.atom_kind == smtlib::TokenKind::Reserved && head.atom == "let") {
      if (expr.list.size() != 3) throw UnsupportedInput("invalid proof let");
      stack.push_back({Action::Bind, ptr, results.size()});
      for (auto it = expr.list[1].list.rbegin(); it != expr.list[1].list.rend(); ++it) {
        if (it->list.size() != 2) throw UnsupportedInput("invalid proof binding");
        stack.push_back({Action::Visit, &it->list[1], 0});
      }
    } else if (head.atom_kind == smtlib::TokenKind::Reserved && head.atom == "!") {
      stack.push_back({Action::Visit, &expr.list.at(1), 0});
    } else {
      stack.push_back({Action::Apply, ptr, results.size()});
      for (auto it = expr.list.rbegin(); it != expr.list.rend() - 1; ++it)
        stack.push_back({Action::Visit, &*it, 0});
    }
  }
  if (results.size() != 1) throw UnsupportedInput("invalid proof expression");
  return results.front();
}

void AletheTerms::define(core::TermId auxiliary, int body) {
  if (!solver_ids_.emplace(auxiliary, body).second)
    throw UnsupportedInput("duplicate Alethe definition");
}

int AletheTerms::lower(const core::TermManager& terms, core::TermId root) {
  std::vector<std::pair<core::TermId, bool>> stack{{root, false}};
  using Kind = core::TermKind;
  while (!stack.empty()) {
    const auto [id, expanded] = stack.back();
    stack.pop_back();
    if (solver_ids_.contains(id)) continue;
    const auto& term = terms.get(id);
    if (!expanded && !term.children.empty()) {
      stack.emplace_back(id, true);
      for (auto it = term.children.rbegin(); it != term.children.rend(); ++it)
        stack.emplace_back(*it, false);
      continue;
    }
    std::vector<int> args;
    if (term.kind == Kind::Times) args.push_back(rational(term.rational_value));
    for (auto child : term.children) args.push_back(solver_ids_.at(child));
    std::string op;
    switch (term.kind) {
      case Kind::Rational:
        solver_ids_[id] = rational(term.rational_value);
        continue;
      case Kind::BoolValue:
        op = term.bool_value ? "true" : "false";
        break;
      case Kind::Constant:
        op = smtlib::symbol_text(terms.symbols().get_symbol(term.symbol).name);
        break;
      case Kind::Equality:
        op = "=";
        break;
      case Kind::Not:
        op = "not";
        break;
      case Kind::And:
        op = args.empty() ? "true" : "and";
        break;
      case Kind::Or:
        op = args.empty() ? "false" : "or";
        break;
      case Kind::Implies:
        op = "=>";
        break;
      case Kind::Ite:
        op = "ite";
        break;
      case Kind::Times:
        op = "*";
        break;
      case Kind::Plus:
        op = "+";
        break;
      case Kind::Le:
        op = "<=";
        break;
      case Kind::Lt:
        op = "<";
        break;
      default:
        throw UnsupportedInput("unsupported solver term in Alethe export");
    }
    solver_ids_[id] =
        intern(std::move(op), std::move(args), term.sort == terms.symbols().real_sort());
  }
  return solver_ids_.at(root);
}

std::string AletheTerms::definitions(const std::string& proof) const {
  std::vector<bool> used(nodes_.size());
  // Lexer uses SMT-LIB tokens; Alethe weight atoms such as 1/2 are not
  // SMT-LIB tokens. Scan complete identifiers here, respecting quoted names.
  std::map<std::string, int> macro_ids;
  for (int id = 1; id < size(); ++id)
    if (!node(id).children.empty()) macro_ids.emplace(literal(id), id);
  for (std::size_t i = 0; i < proof.size();) {
    if (proof[i] == '|') {
      const auto end = proof.find('|', i + 1);
      if (end == std::string::npos) throw UnsupportedInput("incomplete quoted proof name");
      i = end + 1;
      continue;
    }
    if (std::string_view("() \t\n\r").find(proof[i]) != std::string_view::npos) {
      ++i;
      continue;
    }
    const auto end = proof.find_first_of("()| \t\n\r", i);
    const auto token = proof.substr(i, end - i);
    if (auto it = macro_ids.find(token); it != macro_ids.end())
      used.at(static_cast<std::size_t>(it->second)) = true;
    i = end == std::string::npos ? proof.size() : end;
  }
  for (int id = size() - 1; id > 0; --id)
    if (used[static_cast<std::size_t>(id)])
      for (int child : node(id).children) used.at(static_cast<std::size_t>(child)) = true;
  std::ostringstream out;
  for (int id = 1; id < size(); ++id) {
    const auto& n = node(id);
    if (!used[static_cast<std::size_t>(id)] || n.children.empty()) continue;
    out << "(define-fun " << literal(id) << " () " << (n.real ? "Real" : "Bool") << " (" << n.op;
    for (int child : n.children) out << ' ' << literal(child);
    out << "))\n";
  }
  return out.str();
}
}  // namespace primo::smt
