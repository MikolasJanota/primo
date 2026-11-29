#include "smtlib/lexer.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <istream>
#include <string>
#include <string_view>
#include <utility>

#include "smtlib/parse_error.hpp"
#include "smtlib/parser_metrics.hpp"

namespace primo::smtlib {
namespace {
void record_token(TokenKind kind, std::string_view text) {
  if (kind != TokenKind::End) {
    count_parser_metric(&ParserMetrics::tokens);
    count_parser_metric(&ParserMetrics::copied_bytes, text.size());
    count_parser_metric(&ParserMetrics::batches);
    count_parser_metric(&ParserMetrics::fallback_tokens);
  }
}
bool digit(char ch) { return ch >= '0' && ch <= '9'; }
// ASCII membership from pinned SMT-LIB Section 3.1; original standalone
// table experiment described in docs/papers/blazing-smtlib.md.
constexpr auto kSymbolBytes = [] {
  std::array<bool, 256> bytes{};
  for (unsigned byte = 'a'; byte <= 'z'; ++byte) bytes[byte] = true;
  for (unsigned byte = 'A'; byte <= 'Z'; ++byte) bytes[byte] = true;
  for (unsigned byte = '0'; byte <= '9'; ++byte) bytes[byte] = true;
  for (const char byte : std::string_view("~!@$%^&*_-+=<>.?/"))
    bytes[static_cast<unsigned char>(byte)] = true;
  return bytes;
}();
bool symbol_char(char ch, bool strict) {
  count_parser_metric(&ParserMetrics::symbol_classifications);
  return kSymbolBytes[static_cast<unsigned char>(ch)] || (!strict && ch == ',');
}
bool symbol_body(std::string_view text, bool strict) {
  return !text.empty() && !digit(text.front()) &&
         std::ranges::all_of(text, [strict](char ch) { return symbol_char(ch, strict); });
}
bool quoted_byte(char ch, SmtLibVersion version) {
  const auto byte = static_cast<unsigned char>(ch);
  return (byte >= 32 && byte <= 126) || is_smt_space(ch) ||
         (version != SmtLibVersion::V2_0 && byte >= 128);
}
}  // namespace

bool is_smt_space(char ch) { return ch == ' ' || ch == '\t' || ch == '\n' || ch == '\r'; }

bool is_reserved_word(std::string_view text, SmtLibVersion version) {
  // Command and basic vocabulary additions follow the pinned specifications,
  // not the set of theories implemented by the frontend.
  if (text == "lambda" || text == "declare-sort-parameter" || text == "define-const")
    return version >= SmtLibVersion::V2_7;
  if (text == "match" || text == "declare-datatype" || text == "declare-datatypes")
    return version >= SmtLibVersion::V2_6;
  if (text == "BINARY" || text == "HEXADECIMAL" || text == "check-sat-assuming" ||
      text == "declare-const" || text == "define-fun-rec" || text == "define-funs-rec" ||
      text == "echo" || text == "get-model" || text == "get-unsat-assumptions" || text == "reset" ||
      text == "reset-assertions")
    return version >= SmtLibVersion::V2_5;
  // Section 3.1 plus Section 3.11 command vocabulary, shared with printing.
  static constexpr std::string_view words[] = {"!",
                                               "BINARY",
                                               "DECIMAL",
                                               "HEXADECIMAL",
                                               "NUMERAL",
                                               "STRING",
                                               "_",
                                               "as",
                                               "assert",
                                               "check-sat",
                                               "check-sat-assuming",
                                               "declare-const",
                                               "declare-datatype",
                                               "declare-datatypes",
                                               "declare-fun",
                                               "declare-sort",
                                               "declare-sort-parameter",
                                               "define-fun",
                                               "define-fun-rec",
                                               "define-funs-rec",
                                               "define-sort",
                                               "echo",
                                               "exists",
                                               "exit",
                                               "forall",
                                               "get-assertions",
                                               "get-assignment",
                                               "get-info",
                                               "get-model",
                                               "get-option",
                                               "get-proof",
                                               "get-unsat-assumptions",
                                               "get-unsat-core",
                                               "get-value",
                                               "lambda",
                                               "let",
                                               "match",
                                               "par",
                                               "pop",
                                               "push",
                                               "reset",
                                               "reset-assertions",
                                               "set-info",
                                               "set-logic",
                                               "set-option"};
  return std::ranges::binary_search(words, text);
}

bool is_simple_symbol(std::string_view text, LanguagePolicy policy) {
  return symbol_body(text, policy.strict) && !is_reserved_word(text, policy.version);
}

Lexer::Lexer(std::string_view input, LanguagePolicy policy) : input_(input), policy_(policy) {}
Lexer::Lexer(std::istream& input, LanguagePolicy policy) : buffer_(input.rdbuf()), policy_(policy) {
  if (buffer_ == nullptr || !input.good()) throw ParseError("unreadable input stream", 0);
}

void Lexer::set_policy(LanguagePolicy policy) { policy_ = policy; }

Token Lexer::next() {
  skip_space_and_comments();
  const std::size_t start = offset_;
  if (at_end()) return {TokenKind::End, "", start};
  const char current = advance();
  if (current == '(') {
    record_token(TokenKind::LParen, "(");
    return {TokenKind::LParen, "(", start};
  }
  if (current == ')') {
    record_token(TokenKind::RParen, ")");
    return {TokenKind::RParen, ")", start};
  }
  std::string text(1, current);
  if (current == '|' || current == '"') {
    while (!at_end()) {
      const char ch = advance();
      text.push_back(ch);
      if (policy_.strict && (!quoted_byte(ch, policy_.version) || (current == '|' && ch == '\\') ||
                             (current == '"' && policy_.version == SmtLibVersion::V2_0 &&
                              is_smt_space(ch) && ch != ' ')))
        throw ParseError("forbidden byte in quoted token", offset_ - 1);
      if (current == '"' && policy_.version == SmtLibVersion::V2_0 && ch == '\\' && !at_end() &&
          (peek() == '"' || peek() == '\\')) {
        text.push_back(advance());
        continue;
      }
      if (ch != current) continue;
      if (current == '"' && policy_.version != SmtLibVersion::V2_0 && !at_end() && peek() == '"') {
        text.push_back(advance());
        continue;
      }
      // Selected compatibility policy: backslash/control bytes in quoted names
      // are literal; a backslash never escapes a closing pipe.
      if (current == '|') {
        count_parser_metric(&ParserMetrics::copied_bytes, text.size());
        record_token(TokenKind::Symbol, std::string_view(text).substr(1, text.size() - 2));
        return {TokenKind::Symbol, text.substr(1, text.size() - 2), start};
      }
      record_token(TokenKind::String, text);
      return {TokenKind::String, std::move(text), start};
    }
    throw ParseError("unterminated quoted token", start);
  }
  while (!at_end()) {
    const char ch = peek();
    if (is_smt_space(ch) || ch == '(' || ch == ')' || ch == ';' || ch == '|' || ch == '"') break;
    text.push_back(advance());
  }
  const std::string_view view(text);
  TokenKind kind = TokenKind::Symbol;
  if (digit(current)) {
    const auto dot = view.find('.');
    const auto integer = view.substr(0, dot);
    if (!std::ranges::all_of(integer, digit) || (integer.size() > 1 && integer.front() == '0'))
      throw ParseError("invalid numeral (leading zeroes are not allowed)", start);
    kind = TokenKind::Numeral;
    if (dot != std::string_view::npos) {
      const auto fraction = view.substr(dot + 1);
      if (fraction.empty() || !std::ranges::all_of(fraction, digit))
        throw ParseError("invalid decimal", start);
      kind = TokenKind::Decimal;
    }
  } else if (current == '#') {
    if (view.size() < 3 || (view[1] != 'b' && view[1] != 'x'))
      throw ParseError("invalid binary or hexadecimal literal", start);
    const bool binary = view[1] == 'b';
    for (const char ch : view.substr(2)) {
      if (binary ? ch != '0' && ch != '1'
                 : !digit(ch) && !(ch >= 'a' && ch <= 'f') && !(ch >= 'A' && ch <= 'F'))
        throw ParseError("invalid binary or hexadecimal digit", start);
    }
    kind = binary ? TokenKind::Binary : TokenKind::Hexadecimal;
  } else if (current == ':') {
    if (view.size() == 1 || !std::ranges::all_of(view.substr(1), [this](char ch) {
          return symbol_char(ch, policy_.strict);
        }))
      throw ParseError("invalid keyword", start);
    kind = TokenKind::Keyword;
  } else {
    if (!symbol_body(view, policy_.strict)) throw ParseError("invalid symbol character", start);
    if (is_reserved_word(view, policy_.version)) kind = TokenKind::Reserved;
  }
  record_token(kind, text);
  return {kind, std::move(text), start};
}

void Lexer::skip_space_and_comments() {
  while (!at_end()) {
    if (is_smt_space(peek())) {
      advance();
    } else if (peek() == ';') {
      // The pinned 2.0 Section 3.1 limits source to ASCII, including comments.
      if (policy_.strict && policy_.version == SmtLibVersion::V2_0) {
        while (!at_end() && peek() != '\n' && peek() != '\r') {
          if (static_cast<unsigned char>(advance()) >= 128)
            throw ParseError("non-ASCII byte in SMT-LIB 2.0 comment", offset_ - 1);
        }
      } else {
        while (!at_end() && peek() != '\n' && peek() != '\r') advance();
      }
    } else {
      break;
    }
  }
}

bool Lexer::at_end() {
  return buffer_ != nullptr
             ? std::char_traits<char>::eq_int_type(buffer_->sgetc(), std::char_traits<char>::eof())
             : offset_ >= input_.size();
}
char Lexer::peek() {
  return buffer_ != nullptr ? std::char_traits<char>::to_char_type(buffer_->sgetc())
                            : input_[offset_];
}
char Lexer::advance() {
  if (buffer_ == nullptr) return input_[offset_++];
  const char ch = std::char_traits<char>::to_char_type(buffer_->sbumpc());
  ++offset_;
  return ch;
}
}  // namespace primo::smtlib
