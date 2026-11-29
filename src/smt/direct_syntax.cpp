#include "smt/direct_syntax.hpp"

#include <cstddef>
#include <utility>

#include "smt/solver_error.hpp"
#include "smtlib/parser_metrics.hpp"

namespace primo::smt {

DirectSyntaxHandler::DirectSyntaxHandler(Factory factory) : factory_(std::move(factory)) {}

DirectSyntaxHandler::Role DirectSyntaxHandler::child_role(const Frame& parent) const {
  if (!builder_ || error_) return Role::Opaque;
  const auto index = parent.syntax.size();
  if (parent.role == Role::Command)
    return parent.head == "assert" && index == 1 ? Role::Term : Role::Opaque;
  if (parent.role == Role::Bindings) return Role::Binding;
  if (parent.role == Role::Binding) return index == 1 ? Role::Term : Role::Opaque;
  if (parent.role != Role::Term || index == 0) return Role::Opaque;
  if (parent.let) {
    if (index == 1) return Role::Bindings;
    if (index == 2 && parent.scope_open) return Role::Term;
    return Role::Opaque;
  }
  return parent.direct ? Role::Term : Role::Opaque;
}

DirectSyntaxHandler::Frame DirectSyntaxHandler::begin_frame(const Frame* parent) {
  return {
      parent == nullptr ? Role::Command : child_role(*parent), {}, {}, {}, {}, false, false, false};
}

DirectSyntaxHandler::Value DirectSyntaxHandler::atom(smtlib::Token token, const Frame& parent) {
  Value value{smtlib::SExpr::make_atom(std::move(token.text), token.kind), {}, {}};
  if (child_role(parent) == Role::Term)
    attempt([&] { value.term = builder_->atom_or_fallback(value.syntax); });
  return value;
}

void DirectSyntaxHandler::append(Frame& parent, Value value) {
  const std::size_t index = parent.syntax.size();
  if (index == 0 && value.syntax.kind == smtlib::SExpr::Kind::Atom) {
    parent.head = value.syntax.atom;
    if (parent.role == Role::Command && parent.head == "assert" &&
        value.syntax.atom_kind == smtlib::TokenKind::Reserved)
      attempt([&] { builder_ = factory_(); });
    if (parent.role == Role::Term && builder_) {
      parent.let = parent.head == "let" && value.syntax.atom_kind == smtlib::TokenKind::Reserved;
      attempt([&] { parent.direct = builder_->direct_application(value.syntax); });
    }
  }
  if (parent.role == Role::Bindings) {
    attempt([&] {
      if (value.bindings.size() != 1) throw UnsupportedInput("malformed direct let binding");
      parent.bindings.push_back(std::move(value.bindings.front()));
    });
  }
  if (parent.role == Role::Term && parent.let && index == 1) {
    attempt([&] {
      if (value.syntax.kind != smtlib::SExpr::Kind::List || value.bindings.empty())
        throw UnsupportedInput("let requires a nonempty binding list");
      // Every RHS has already been translated in the outer environment.
      builder_->start_let(value.bindings);
      parent.scope_open = true;
    });
  }
  // Opaque syntax and binding-list aggregation never index child term slots.
  // Keep the indexed roles aligned; avoid allocating dummy ID vectors elsewhere.
  if (parent.role == Role::Command || parent.role == Role::Binding ||
      (parent.role == Role::Term && (parent.direct || parent.let))) {
    parent.terms.push_back(value.term.value_or(core::kInvalidTermId));
  } else {
    smtlib::count_parser_metric(&smtlib::ParserMetrics::handler_omitted_id_slots);
  }
  parent.syntax.push_back(std::move(value.syntax));
}

DirectSyntaxHandler::Value DirectSyntaxHandler::end_frame(Frame frame) {
  Value value{smtlib::SExpr::make_list(std::move(frame.syntax)), {}, std::move(frame.bindings)};
  if (frame.role == Role::Binding) {
    attempt([&] {
      if (value.syntax.list.size() != 2 || !value.syntax.list[0].is_symbol() ||
          frame.terms[1] == core::kInvalidTermId)
        throw UnsupportedInput("malformed direct let binding");
      value.bindings.emplace_back(value.syntax.list[0].atom, frame.terms[1]);
    });
  } else if (frame.role == Role::Term) {
    attempt([&] {
      if (frame.let) {
        if (frame.terms.size() != 3 || frame.terms[2] == core::kInvalidTermId || !frame.scope_open)
          throw UnsupportedInput("malformed direct let term");
        value.term = frame.terms[2];
        builder_->end_let();
      } else if (frame.direct) {
        std::vector<core::TermId> operands;
        for (std::size_t i = 1; i < frame.terms.size(); ++i) {
          if (frame.terms[i] == core::kInvalidTermId)
            throw UnsupportedInput("missing direct operand");
          operands.push_back(frame.terms[i]);
        }
        value.term = builder_->application(value.syntax, std::move(operands));
      } else {
        // All descendants of this opaque term were syntax-only. Resolve it
        // once using the iterative builder in the current lexical environment.
        value.term = builder_->atom_or_fallback(value.syntax);
      }
    });
  } else if (frame.role == Role::Command && frame.head == "assert" && frame.terms.size() == 2) {
    if (frame.terms[1] != core::kInvalidTermId) value.term = frame.terms[1];
  }
  return value;
}

smtlib::SExpr& DirectSyntaxHandler::syntax(Value& value) const { return value.syntax; }

DirectSyntaxHandler::CommandValue DirectSyntaxHandler::command(smtlib::Command command,
                                                               Value value) {
  std::vector<core::TermId> side;
  if (builder_) attempt([&] { side = builder_->finish(); });
  return {std::move(command), value.term, std::move(side), error_};
}

}  // namespace primo::smt
