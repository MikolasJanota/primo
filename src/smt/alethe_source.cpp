#include "smt/alethe_source.hpp"

#include <ostream>
#include <string>
#include <variant>
#include <vector>

#include "smtlib/ast.hpp"
#include "smtlib/lexer.hpp"
#include "smtlib/term_printer.hpp"

namespace primo::smt {
namespace {

// Private framing shared with export_checked_alethe.py. Lengths count bytes, so
// whitespace, quoted names and SMT string escapes need no further lexing.
void write_atom(std::ostream& out, const std::string& atom) { out << atom.size() << '\n' << atom; }

void write_source_assertion(std::ostream& out, const smtlib::SExpr& root) {
  out.put('A');
  std::vector<const smtlib::SExpr*> todo{&root};
  while (!todo.empty()) {
    const auto* node = todo.back();
    todo.pop_back();
    if (!node) {
      out.put(']');
    } else if (node->kind == smtlib::SExpr::Kind::List) {
      out.put('[');
      todo.push_back(nullptr);
      for (auto it = node->list.rbegin(); it != node->list.rend(); ++it) todo.push_back(&*it);
    } else {
      out.put('T');
      if (node->is_symbol() && !smtlib::is_simple_symbol(node->atom))
        write_atom(out, smtlib::symbol_text(node->atom));
      else
        write_atom(out, node->atom);
    }
  }
}

}  // namespace

void AletheSource::write_reference_stream(std::ostream& output) const {
  output << "primo-proof-source-v1\n";
  for (const auto& record : records) {
    if (const auto* declaration = std::get_if<AletheDeclaration>(&record)) {
      output.put('D');
      write_atom(output, smtlib::symbol_text(declaration->name));
      write_atom(output, declaration->sort);
    } else {
      write_source_assertion(output, std::get<smtlib::SExpr>(record));
    }
  }
  output.put('E');
}

}  // namespace primo::smt
