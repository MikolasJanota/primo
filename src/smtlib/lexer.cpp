#include "smtlib/lexer.hpp"

#include <algorithm>
#include <cstddef>
#include <istream>
#include <string>
#include <string_view>
#include <utility>

#include "smtlib/parser.hpp"
#include "smtlib/parser_metrics.hpp"

namespace primo::smtlib {
namespace {
void record_token(TokenKind kind, std::string_view text, bool batching) {
  if (kind != TokenKind::End) {
    count_parser_metric(&ParserMetrics::tokens);
    count_parser_metric(&ParserMetrics::copied_bytes, text.size());
    if (!batching) count_parser_metric(&ParserMetrics::batches);
    count_parser_metric(&ParserMetrics::fallback_tokens);
  }
}
bool digit(char ch) { return ch >= '0' && ch <= '9'; }
bool letter(char ch) { return (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z'); }
bool symbol_char(char ch, bool strict) {
  return letter(ch) || digit(ch) ||
         std::string_view("~!@$%^&*_-+=<>.?/").find(ch) != std::string_view::npos ||
         (!strict && ch == ',');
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
TokenKind classify(std::string_view view, LanguagePolicy policy, std::size_t start) {
  TokenKind kind = TokenKind::Symbol;
  if (digit(view.front())) {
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
  } else if (view.front() == '#') {
    if (view.size() < 3 || (view[1] != 'b' && view[1] != 'x'))
      throw ParseError("invalid binary or hexadecimal literal", start);
    const bool binary = view[1] == 'b';
    for (const char ch : view.substr(2)) {
      if (binary ? ch != '0' && ch != '1'
                 : !digit(ch) && !(ch >= 'a' && ch <= 'f') && !(ch >= 'A' && ch <= 'F'))
        throw ParseError("invalid binary or hexadecimal digit", start);
    }
    kind = binary ? TokenKind::Binary : TokenKind::Hexadecimal;
  } else if (view.front() == ':') {
    if (view.size() == 1 || !std::ranges::all_of(view.substr(1), [policy](char ch) {
          return symbol_char(ch, policy.strict);
        }))
      throw ParseError("invalid keyword", start);
    kind = TokenKind::Keyword;
  } else {
    if (!symbol_body(view, policy.strict)) throw ParseError("invalid symbol character", start);
    if (is_reserved_word(view, policy.version)) kind = TokenKind::Reserved;
  }
  return kind;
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
    record_token(TokenKind::LParen, "(", batching_);
    return {TokenKind::LParen, "(", start};
  }
  if (current == ')') {
    record_token(TokenKind::RParen, ")", batching_);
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
        record_token(TokenKind::Symbol, std::string_view(text).substr(1, text.size() - 2),
                     batching_);
        return {TokenKind::Symbol, text.substr(1, text.size() - 2), start};
      }
      record_token(TokenKind::String, text, batching_);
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
  const TokenKind kind = classify(view, policy_, start);
  record_token(kind, text, batching_);
  return {kind, std::move(text), start};
}

TokenView::TokenView(TokenKind category, std::string_view payload, std::size_t start)
    : kind(category), offset(start), payload_(payload) {}
TokenView::TokenView(Token token)
    : kind(token.kind), offset(token.offset), payload_(std::move(token.text)) {}
std::string_view TokenView::text() const {
  if (const auto* owned = std::get_if<std::string>(&payload_)) return *owned;
  return std::get<std::string_view>(payload_);
}
bool TokenView::borrowed() const { return std::holds_alternative<std::string_view>(payload_); }
std::string TokenView::into_text() && {
  if (auto* owned = std::get_if<std::string>(&payload_)) return std::move(*owned);
  const auto view = std::get<std::string_view>(payload_);
  count_parser_metric(&ParserMetrics::copied_bytes, view.size());
  return std::string(view);
}

bool Lexer::contiguous() const { return buffer_ == nullptr; }

TokenView Lexer::next_view() {
  skip_space_and_comments();
  const std::size_t start = offset_;
  if (at_end()) return {TokenKind::End, std::string_view{}, start};
  // Strings always use the established owned escape/version path. Stream
  // callers also use that path without reading ahead or filling a buffer.
  if (!contiguous() || peek() == '"') return TokenView(next());
  const char current = advance();
  TokenKind kind = TokenKind::Symbol;
  std::string_view view;
  if (current == '(' || current == ')') {
    kind = current == '(' ? TokenKind::LParen : TokenKind::RParen;
    view = input_.substr(start, 1);
  } else if (current == '|') {
    bool closed = false;
    while (!at_end()) {
      const char ch = advance();
      if (policy_.strict && (!quoted_byte(ch, policy_.version) || ch == '\\'))
        throw ParseError("forbidden byte in quoted token", offset_ - 1);
      if (ch == '|') {
        closed = true;
        break;
      }
    }
    if (!closed) throw ParseError("unterminated quoted token", start);
    view = input_.substr(start + 1, offset_ - start - 2);
  } else {
    while (!at_end()) {
      const char ch = peek();
      if (is_smt_space(ch) || ch == '(' || ch == ')' || ch == ';' || ch == '|' || ch == '"') break;
      advance();
    }
    view = input_.substr(start, offset_ - start);
    kind = classify(view, policy_, start);
  }
  count_parser_metric(&ParserMetrics::tokens);
  count_parser_metric(&ParserMetrics::borrowed_tokens);
  return {kind, view, start};
}

std::span<TokenView> Lexer::next_batch(std::size_t depth, bool command_boundary) {
  batch_.clear();
  batching_ = true;
  try {
    const std::size_t limit = contiguous() ? 64 : 1;
    bool nonempty = false;
    for (std::size_t i = 0; i < limit; ++i) {
      auto token = next_view();
      const TokenKind kind = token.kind;
      batch_.push_back(std::move(token));
      if (kind == TokenKind::End) break;
      nonempty = true;
      if (kind == TokenKind::LParen) ++depth;
      if (kind == TokenKind::RParen && depth > 0) --depth;
      if (command_boundary && depth == 0) break;
    }
    if (nonempty) count_parser_metric(&ParserMetrics::batches);
    batching_ = false;
    return batch_;
  } catch (...) {
    batching_ = false;
    batch_.clear();
    throw;
  }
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
