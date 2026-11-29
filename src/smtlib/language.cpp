#include "smtlib/language.hpp"

#include <optional>
#include <stdexcept>
#include <string_view>

namespace primo::smtlib {

std::optional<SmtLibVersion> parse_version(std::string_view text) {
  if (text == "2.0") return SmtLibVersion::V2_0;
  if (text == "2.5") return SmtLibVersion::V2_5;
  if (text == "2.6") return SmtLibVersion::V2_6;
  if (text == "2.7") return SmtLibVersion::V2_7;
  return std::nullopt;
}

std::string_view version_text(SmtLibVersion version) {
  switch (version) {
    case SmtLibVersion::V2_0:
      return "2.0";
    case SmtLibVersion::V2_5:
      return "2.5";
    case SmtLibVersion::V2_6:
      return "2.6";
    case SmtLibVersion::V2_7:
      return "2.7";
  }
  throw std::invalid_argument("invalid SMT-LIB version");
}

bool default_print_success(SmtLibVersion version) {
  return version == SmtLibVersion::V2_0 || version == SmtLibVersion::V2_5;
}

InputLanguage::InputLanguage(ParserOptions options)
    : options_(options), version_(options.version.value_or(SmtLibVersion::V2_7)) {}

LanguagePolicy InputLanguage::policy() const { return {version_, options_.strict}; }

void InputLanguage::consume_command(std::optional<SmtLibVersion> declaration) {
  if (declaration) {
    if (consumed_) throw std::invalid_argument("SMT-LIB version declaration must be first");
    if (options_.version && options_.version != declaration)
      throw std::invalid_argument("SMT-LIB version declaration conflicts with pinned version");
    version_ = *declaration;
  }
  consumed_ = true;
}

}  // namespace primo::smtlib
