#pragma once

#include <utility>
#include <vector>

#include "smtlib/ast.hpp"
#include "smtlib/commands.hpp"
#include "smtlib/lexer.hpp"

namespace primo::smtlib {

// Owned-tree consumer for measuring the generic framing interface separately
// from manager-owned translation. The qualified original tree path is retained.
struct SyntaxTreeHandler {
  using Value = SExpr;
  using Frame = std::vector<SExpr>;
  using CommandValue = Command;
  Frame begin_frame(const Frame*) { return {}; }
  Value atom(Token token, const Frame&) {
    return SExpr::make_atom(std::move(token.text), token.kind);
  }
  void append(Frame& frame, Value value) { frame.push_back(std::move(value)); }
  Value end_frame(Frame frame) { return SExpr::make_list(std::move(frame)); }
  const Value& syntax(const Value& value) const { return value; }
  Command command(Command decoded, Value) { return decoded; }
};

}  // namespace primo::smtlib
