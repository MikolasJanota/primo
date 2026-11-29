#pragma once

#include <cstddef>
#include <istream>
#include <span>
#include <streambuf>
#include <string>
#include <string_view>
#include <variant>
#include <vector>

#include "smtlib/language.hpp"

namespace primo::smtlib {

enum class TokenKind {
  LParen,
  RParen,
  Symbol,
  Reserved,
  Numeral,
  Decimal,
  Binary,
  Hexadecimal,
  String,
  Keyword,
  End,
};

// Pinned SMT-LIB Section 3.1, with comma-in-symbol compatibility when not strict.
bool is_smt_space(char ch);
bool is_reserved_word(std::string_view text, SmtLibVersion version = SmtLibVersion::V2_7);
bool is_simple_symbol(std::string_view text, LanguagePolicy policy = {});

struct Token {
  TokenKind kind = TokenKind::End;
  std::string text;
  std::size_t offset = 0;
};

// Original contiguous-batch design in docs/papers/blazing-smtlib.md. Borrowed
// payloads refer to the immutable input; owned payloads survive moves (also SSO).
class TokenView {
 public:
  TokenView(TokenKind category, std::string_view payload, std::size_t start);
  explicit TokenView(Token token);
  std::string_view text() const;
  bool borrowed() const;
  std::string into_text() &&;

  TokenKind kind;
  std::size_t offset;

 private:
  std::variant<std::string_view, std::string> payload_;
};

class Lexer {
 public:
  explicit Lexer(std::string_view input, LanguagePolicy policy = {});
  // The stream and its buffer must outlive the lexer. Construction performs no I/O.
  explicit Lexer(std::istream& input, LanguagePolicy policy = {});

  void set_policy(LanguagePolicy policy);

  Token next();
  bool contiguous() const;
  // Views of this batch expire on the next call. Borrowed text additionally
  // requires the original immutable input to remain alive. Command framing
  // must stop at depth zero, before lexing bytes under a subsequent policy.
  std::span<TokenView> next_batch(std::size_t depth, bool command_boundary);

 private:
  TokenView next_view();
  void skip_space_and_comments();
  bool at_end();
  char peek();
  char advance();

  std::string_view input_;
  std::streambuf* buffer_ = nullptr;
  std::size_t offset_ = 0;
  LanguagePolicy policy_;
  std::vector<TokenView> batch_;
  bool batching_ = false;
};

}  // namespace primo::smtlib
