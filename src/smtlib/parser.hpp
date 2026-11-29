#pragma once

#include <istream>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "smtlib/commands.hpp"
#include "smtlib/lexer.hpp"
#include "smtlib/parse_error.hpp"
#include "smtlib/syntax_handler.hpp"

namespace primo::smtlib {

class Parser {
 public:
  explicit Parser(std::string_view input, ParserOptions options = {});
  explicit Parser(std::istream& input, ParserOptions options = {});
  Parser(std::string_view input, InputLanguage language);
  Parser(const Parser&) = delete;
  Parser& operator=(const Parser&) = delete;

  // Single-pass; no token lookahead after the command's outer ')'.
  std::optional<Command> next_command();
  // Evaluation path: the handler keeps its own values/frames and supplies an
  // owned mutable command syntax for the common decoder/grammar boundary.
  // Decoding may move payloads out; no handler borrow may survive that call.
  template <class Handler>
  std::optional<typename Handler::CommandValue> next_command(Handler& handler) {
    if (stopped_) return std::nullopt;
    try {
      auto value = parse_syntax(lexer_, handler);
      if (!value) return std::nullopt;
      auto command = parse_command(handler.syntax(*value));
      accept_command(command);
      return handler.command(std::move(command), std::move(*value));
    } catch (...) {
      stopped_ = true;
      throw;
    }
  }
  std::vector<Command> parse_commands();
  LanguagePolicy policy() const;

 private:
  void accept_command(Command& command);
  Command parse_command(SExpr& expr) const;
  std::string require_atom(const SExpr& expr, std::string_view context) const;
  std::string require_symbol(const SExpr& expr, std::string_view context) const;
  std::string require_sort(const SExpr& expr, std::string_view context, bool& supported) const;

  std::string input_;
  InputLanguage language_;
  Lexer lexer_;
  bool stopped_ = false;
};

}  // namespace primo::smtlib
