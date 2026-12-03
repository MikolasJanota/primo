#pragma once

#include <cstddef>
#include <istream>
#include <streambuf>
#include <string>
#include <string_view>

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

class Lexer {
 public:
  explicit Lexer(std::string_view input, LanguagePolicy policy = {});
  // The stream and its buffer must outlive the lexer. Construction performs no I/O.
  explicit Lexer(std::istream& input, LanguagePolicy policy = {});

  void set_policy(LanguagePolicy policy);

  Token next();

 private:
  void skip_space_and_comments();
  bool at_end();
  char peek();
  char advance();

  std::string_view input_;
  std::streambuf* buffer_ = nullptr;
  std::size_t offset_ = 0;
  LanguagePolicy policy_;
};

}  // namespace primo::smtlib
