#pragma once

#include <cstddef>
#include <optional>
#include <utility>
#include <vector>

#include "smtlib/lexer.hpp"
#include "smtlib/parse_error.hpp"
#include "smtlib/parser_metrics.hpp"

namespace primo::smtlib {

// Original handler framing design/checklist in docs/papers/blazing-smtlib.md,
// motivated by Onderka et al. sections3/4.2. Values and frames belong entirely
// to the handler. No syntax/core type or semantic scope is imposed here.
// begin_frame may inspect its parent only during that call: pushing the new
// frame can invalidate every borrowed frame address. Handlers must not retain
// references into frames/values across any append or frame-stack mutation.
template <class Handler>
std::optional<typename Handler::Value> parse_syntax(Lexer& lexer, Handler& handler) {
  struct OpenFrame {
    typename Handler::Frame value;
    std::size_t offset;
  };
  std::vector<OpenFrame> stack;
  for (;;) {
    Token token = lexer.next();
    if (token.kind == TokenKind::End) {
      if (stack.empty()) return std::nullopt;
      throw ParseError("unexpected end of input in list", stack.back().offset);
    }
    if (token.kind == TokenKind::LParen) {
      auto frame = handler.begin_frame(stack.empty() ? nullptr : &stack.back().value);
      stack.push_back({std::move(frame), token.offset});
      max_parser_metric(&ParserMetrics::max_nesting, stack.size());
      continue;
    }
    if (token.kind == TokenKind::RParen) {
      if (stack.empty()) throw ParseError("unexpected closing parenthesis", token.offset);
      auto value = handler.end_frame(std::move(stack.back().value));
      stack.pop_back();
      // Preserve the REPL and lexical-mode boundary. Never fetch another token
      // before the caller handles this complete top-level value.
      if (stack.empty()) return value;
      handler.append(stack.back().value, std::move(value));
      continue;
    }
    if (stack.empty()) throw ParseError("command must start with '('", token.offset);
    auto value = handler.atom(std::move(token), stack.back().value);
    handler.append(stack.back().value, std::move(value));
  }
}

}  // namespace primo::smtlib
