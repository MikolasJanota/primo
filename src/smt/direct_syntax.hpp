#pragma once

#include <exception>
#include <functional>
#include <memory>
#include <new>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "smt/frontend.hpp"
#include "smtlib/ast.hpp"
#include "smtlib/commands.hpp"
#include "smtlib/lexer.hpp"

namespace primo::smt {

// Original direct-handler checklist in docs/papers/blazing-smtlib.md. This
// synchronous handler retains owned syntax and never commits session state.
class DirectSyntaxHandler {
 public:
  struct Value {
    smtlib::SExpr syntax;
    std::optional<core::TermId> term;
    std::vector<std::pair<std::string, core::TermId>> bindings;
  };
  enum class Role { Command, Term, Bindings, Binding, Opaque };
  struct Frame {
    Role role;
    std::vector<smtlib::SExpr> syntax;
    // Indexed semantic roles align slots with syntax, using the invalid ID for
    // non-term slots. Other roles leave this vector empty.
    std::vector<core::TermId> terms;
    std::vector<std::pair<std::string, core::TermId>> bindings;
    std::string head;
    bool direct = false;
    bool let = false;
    bool scope_open = false;
  };
  struct CommandValue {
    smtlib::Command command;
    std::optional<core::TermId> root;
    std::vector<core::TermId> side_assertions;
    std::exception_ptr error;
  };
  using Factory = std::function<std::unique_ptr<Frontend::DirectBuilder>()>;
  explicit DirectSyntaxHandler(Factory factory);
  Frame begin_frame(const Frame* parent);
  Value atom(smtlib::Token token, const Frame& parent);
  void append(Frame& parent, Value value);
  Value end_frame(Frame frame);
  smtlib::SExpr& syntax(Value& value) const;
  CommandValue command(smtlib::Command command, Value value);

 private:
  Role child_role(const Frame& parent) const;
  template <class Operation>
  void attempt(Operation operation) {
    if (error_) return;
    try {
      operation();
    } catch (const std::bad_alloc&) {
      throw;
    } catch (...) {
      error_ = std::current_exception();
    }
  }
  Factory factory_;
  std::unique_ptr<Frontend::DirectBuilder> builder_;
  std::exception_ptr error_;
};

}  // namespace primo::smt
