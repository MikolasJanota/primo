#include "smtlib/parser.hpp"

#include <charconv>
#include <cstddef>
#include <istream>
#include <memory>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <system_error>
#include <unordered_set>
#include <utility>
#include <vector>

#include "smtlib/ast.hpp"
#include "smtlib/attributes.hpp"
#include "smtlib/commands.hpp"
#include "smtlib/lexer.hpp"
#include "smtlib/parser_metrics.hpp"
#include "smtlib/syntax.hpp"

namespace primo::smtlib {

namespace {

class TokenSExprParser {
 public:
  explicit TokenSExprParser(Lexer& lexer) : lexer_(lexer) {}

  // Iterative, explicit-stack-based (deliberately not recursive descent):
  // one Frame per currently-open '(' rather than one call stack frame,
  // so deeply-nested input (fuzzer-generated QF_LRA in particular tends
  // to nest deeply, e.g. long chains of `let`) can't stack-overflow this.
  std::optional<SExpr> parse_one() {
    if (stack_.capacity() != 0) count_parser_metric(&ParserMetrics::frame_scratch_reuses);

    for (;;) {
      Token token = lexer_.next();
      if (token.kind == TokenKind::End) {
        if (stack_.empty()) return std::nullopt;
        throw ParseError("unexpected end of input in list", stack_.back().open_offset);
      }
      if (token.kind == TokenKind::LParen) {
        stack_.push_back(Frame{{}, token.offset});
        max_parser_metric(&ParserMetrics::max_nesting, stack_.size());
        continue;
      }
      if (token.kind == TokenKind::RParen) {
        if (stack_.empty()) {
          throw ParseError("unexpected closing parenthesis", token.offset);
        }
        Frame frame = std::move(stack_.back());
        stack_.pop_back();
        auto result = SExpr::make_list(std::move(frame.elements));
        // Never fetch a token here: an interactive client may be waiting for
        // this command's response before supplying any more bytes.
        if (stack_.empty()) return result;
        stack_.back().elements.push_back(std::move(result));
        continue;
      }
      if (stack_.empty()) throw ParseError("command must start with '('", token.offset);
      stack_.back().elements.push_back(SExpr::make_atom(std::move(token.text), token.kind));
    }
  }

 private:
  struct Frame {
    std::vector<SExpr> elements;
    std::size_t open_offset;
  };

  Lexer& lexer_;
  std::vector<Frame> stack_;
};

}  // namespace

// Original framing-resource subset in docs/papers/blazing-smtlib.md. Lexer
// construction precedes this owner, and the lexer outlives it.
struct Parser::Scratch {
  explicit Scratch(Lexer& lexer) : framer(lexer) {}
  TokenSExprParser framer;
};

Parser::~Parser() = default;

ParseError::ParseError(std::string message, std::size_t offset)
    : std::runtime_error(std::move(message)), offset_(offset) {}

std::size_t ParseError::offset() const { return offset_; }

Parser::Parser(std::string_view input, ParserOptions options)
    : Parser(input, InputLanguage(options)) {}
Parser::Parser(std::string_view input, InputLanguage language)
    : input_(input),
      language_(language),
      lexer_(std::string_view(input_), language_.policy()),
      scratch_(std::make_unique<Scratch>(lexer_)) {
  count_parser_metric(&ParserMetrics::copied_bytes, input.size());
}
Parser::Parser(std::istream& input, ParserOptions options)
    : language_(options),
      lexer_(input, language_.policy()),
      scratch_(std::make_unique<Scratch>(lexer_)) {}

LanguagePolicy Parser::policy() const { return language_.policy(); }

std::optional<Command> Parser::next_command() {
  if (stopped_) return std::nullopt;
  try {
    auto expr = scratch_->framer.parse_one();
    if (!expr) return std::nullopt;
    auto command = parse_command(*expr);
    validate_declaration_name(command, policy());
    if (command.kind == CommandKind::Assert)
      command.supported_syntax = validate_term_syntax(command.assertion, policy());
    if (command.kind == CommandKind::DefineFun) {
      const bool supported = validate_term_syntax(command.body, policy());
      command.supported_syntax = command.supported_syntax && supported;
    }
    try {
      language_.consume_command(command.version);
    } catch (const std::invalid_argument& error) {
      throw ParseError(error.what(), 0);
    }
    lexer_.set_policy(language_.policy());
    stopped_ = command.kind == CommandKind::Exit;
    return command;
  } catch (...) {
    stopped_ = true;
    scratch_.reset();
    throw;
  }
}

std::vector<Command> Parser::parse_commands() {
  std::vector<Command> commands;
  while (auto command = next_command()) commands.push_back(std::move(*command));
  return commands;
}

// Original ownership-transfer design: docs/papers/blazing-smtlib.md. The caller
// discards this temporary tree; moved payloads become durable Command owners.
Command Parser::parse_command(SExpr& expr) const {
  if (expr.kind != SExpr::Kind::List || expr.list.empty()) {
    throw ParseError("command must be a non-empty list", 0);
  }
  const std::string head = require_atom(expr.list[0], "command head");
  if (expr.list[0].atom_kind != TokenKind::Reserved) {
    // Unknown ordinary command names still receive the unsupported response;
    // quoted spellings of known command words are not command syntax.
    if (!expr.list[0].is_symbol() || is_reserved_word(head, policy().version))
      throw ParseError("expected unquoted command name", 0);
    if (policy().strict)
      throw ParseError("unknown command in selected SMT-LIB version: " + head, 0);
    Command command;
    command.kind = CommandKind::Unsupported;
    command.name = head;
    return command;
  }

  if (head == "push" || head == "pop") {
    if (expr.list.size() != 2) throw ParseError(head + " expects one numeral", 0);
    const std::string numeral = require_atom(expr.list[1], "scope count");
    if (expr.list[1].atom_kind != TokenKind::Numeral)
      throw ParseError(head + " expects a numeral", 0);
    Command command;
    command.kind = head == "push" ? CommandKind::Push : CommandKind::Pop;
    if (numeral.empty() || (numeral.size() > 1 && numeral.front() == '0') ||
        numeral.find_first_not_of("0123456789") != std::string::npos) {
      throw ParseError(head + " expects a nonnegative numeral", 0);
    }
    const auto result =
        std::from_chars(numeral.data(), numeral.data() + numeral.size(), command.count);
    if (result.ec != std::errc{}) throw ParseError("scope count overflow", 0);
    return command;
  }
  if (head == "reset" || head == "reset-assertions" || head == "exit") {
    if (expr.list.size() != 1) throw ParseError(head + " expects no arguments", 0);
    Command command;
    command.kind = head == "reset"  ? CommandKind::Reset
                   : head == "exit" ? CommandKind::Exit
                                    : CommandKind::ResetAssertions;
    return command;
  }
  if (head == "set-info") {
    if (expr.list.size() < 2 || expr.list.size() > 3 || expr.list[1].kind != SExpr::Kind::Atom ||
        expr.list[1].atom_kind != TokenKind::Keyword ||
        (expr.list.size() == 3 && !is_attribute_value(expr.list[2], policy())))
      throw ParseError("set-info expects an attribute keyword and optional value", 0);
    Command command;
    if (expr.list[1].atom == ":smt-lib-version") {
      if (expr.list.size() != 3 || expr.list[2].atom_kind != TokenKind::Decimal ||
          expr.list[2].kind != SExpr::Kind::Atom)
        throw ParseError("smt-lib-version expects an exact version decimal", 0);
      command.version = parse_version(expr.list[2].atom);
      if (!command.version) throw ParseError("unsupported SMT-LIB version", 0);
      command.kind = CommandKind::SetVersion;
      return command;
    }
    command.kind = CommandKind::Ignored;
    return command;
  }

  if (head == "set-option") {
    // SMT-LIB 2.6: (set-option <option>), <option> ::= <attribute>, and
    // <attribute> ::= <keyword> | <keyword> <attribute_value>. So a bare
    // keyword is legal, and <attribute_value> ::= <spec_constant> | <symbol>
    // | ( <s_expr>* ) -- the value may be a list. Requiring exactly a keyword
    // and an *atom* rejected conforming scripts such as
    // (set-option :verbosity (- 1)), which z3 accepts.
    //
    // Interpretation belongs to the session. A non-atom value is recorded as
    // empty: currently supported options all require Boolean atom values.
    if (expr.list.size() < 2 || expr.list.size() > 3) {
      throw ParseError("set-option expects a single option", 0);
    }
    Command command;
    command.kind = CommandKind::SetOption;
    command.option = require_atom(expr.list[1], "option keyword");
    if (expr.list[1].atom_kind != TokenKind::Keyword)
      throw ParseError("set-option expects an option keyword", 0);
    if (expr.list.size() == 3 && !is_attribute_value(expr.list[2], policy()))
      throw ParseError("set-option expects an attribute value", 0);
    if (expr.list.size() == 3 && expr.list[2].kind == SExpr::Kind::Atom) {
      // Strings/numerals must not masquerade as a Boolean option value.
      if (expr.list[2].is_symbol() || expr.list[2].atom_kind == TokenKind::Numeral ||
          expr.list[2].atom_kind == TokenKind::Decimal)
        command.value = expr.list[2].atom;
    }
    return command;
  }

  if (head == "set-logic") {
    if (expr.list.size() != 2) {
      throw ParseError("set-logic expects one argument", 0);
    }
    Command command;
    command.kind = CommandKind::SetLogic;
    command.logic = require_symbol(expr.list[1], "logic");
    return command;
  }

  if (head == "declare-sort") {
    if (expr.list.size() != 3 || expr.list[2].kind != SExpr::Kind::Atom ||
        expr.list[2].atom_kind != TokenKind::Numeral) {
      throw ParseError("declare-sort expects a name and numeral arity", 0);
    }
    Command command;
    command.kind = CommandKind::DeclareSort;
    command.name = require_symbol(expr.list[1], "sort name");
    command.supported_syntax = expr.list[2].atom == "0";
    return command;
  }

  if (head == "declare-const") {
    if (expr.list.size() != 3) {
      throw ParseError("declare-const expects name and result sort", 0);
    }
    Command command;
    command.kind = CommandKind::DeclareFun;
    command.name = require_symbol(expr.list[1], "constant name");
    command.result_sort = require_sort(expr.list[2], "result sort", command.supported_syntax);
    return command;
  }

  if (head == "declare-fun") {
    if (expr.list.size() != 4 || expr.list[2].kind != SExpr::Kind::List) {
      throw ParseError("declare-fun expects name, argument sort list, and result sort", 0);
    }
    Command command;
    command.kind = CommandKind::DeclareFun;
    command.name = require_symbol(expr.list[1], "function name");
    for (const SExpr& arg_sort : expr.list[2].list) {
      command.arg_sorts.push_back(
          require_sort(arg_sort, "argument sort", command.supported_syntax));
    }
    command.result_sort = require_sort(expr.list[3], "result sort", command.supported_syntax);
    return command;
  }

  if (head == "define-fun") {
    if (expr.list.size() != 5 || expr.list[2].kind != SExpr::Kind::List) {
      throw ParseError("define-fun expects name, parameter list, result sort, and body", 0);
    }
    Command command;
    command.kind = CommandKind::DefineFun;
    command.name = require_symbol(expr.list[1], "function name");
    std::unordered_set<std::string> names;
    for (const SExpr& parameter : expr.list[2].list) {
      if (parameter.kind != SExpr::Kind::List || parameter.list.size() != 2) {
        throw ParseError("define-fun parameter must be a sorted variable", 0);
      }
      auto name = require_symbol(parameter.list[0], "parameter name");
      if (policy().strict && !names.insert(name).second)
        throw ParseError("duplicate function parameter: " + name, 0);
      command.parameters.push_back(
          SortedVar{std::move(name),
                    require_sort(parameter.list[1], "parameter sort", command.supported_syntax)});
    }
    command.result_sort = require_sort(expr.list[3], "result sort", command.supported_syntax);
    command.body = std::move(expr.list[4]);
    return command;
  }

  if (head == "assert") {
    if (expr.list.size() != 2) {
      throw ParseError("assert expects one expression", 0);
    }
    Command command;
    command.kind = CommandKind::Assert;
    command.assertion = std::move(expr.list[1]);
    return command;
  }

  if (head == "check-sat") {
    if (expr.list.size() != 1) {
      throw ParseError("check-sat expects no arguments", 0);
    }
    Command command;
    command.kind = CommandKind::CheckSat;
    return command;
  }

  if (head == "get-model") {
    if (expr.list.size() != 1) {
      throw ParseError("get-model expects no arguments", 0);
    }
    Command command;
    command.kind = CommandKind::GetModel;
    return command;
  }

  Command command;
  command.kind = CommandKind::Unsupported;
  command.name = head;
  return command;
}

std::string Parser::require_atom(const SExpr& expr, std::string_view context) const {
  if (expr.kind != SExpr::Kind::Atom) {
    std::ostringstream out;
    out << context << " must be an atom";
    throw ParseError(out.str(), 0);
  }
  return expr.atom;
}

std::string Parser::require_symbol(const SExpr& expr, std::string_view context) const {
  if (!expr.is_symbol()) throw ParseError(std::string(context) + " must be a symbol", 0);
  return expr.atom;
}

std::string Parser::require_sort(const SExpr& expr, std::string_view context,
                                 bool& supported) const {
  if (expr.is_symbol()) return expr.atom;
  if (!validate_sort_syntax(expr, policy())) {
    supported = false;
    return {};
  }
  throw ParseError(std::string(context) + " must be a sort", 0);
}

}  // namespace primo::smtlib
