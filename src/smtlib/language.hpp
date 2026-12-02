#pragma once

#include <optional>
#include <string_view>

namespace primo::smtlib {

// Pinned revisions and the supported-fragment contract: docs/papers/blazing-smtlib.md.
enum class SmtLibVersion { V2_0, V2_5, V2_6, V2_7 };

struct ParserOptions {
  // No pin means auto selection, initially using 2.7.
  std::optional<SmtLibVersion> version;
  bool strict = false;
};

struct LanguagePolicy {
  SmtLibVersion version = SmtLibVersion::V2_7;
  bool strict = false;
};

std::optional<SmtLibVersion> parse_version(std::string_view text);
std::string_view version_text(SmtLibVersion version);
bool default_print_success(SmtLibVersion version);

// Input state is independent of assertion scopes and solver resets. Copies are
// snapshots for parsing one more command in an existing string-based session.
class InputLanguage {
 public:
  explicit InputLanguage(ParserOptions options = {});
  LanguagePolicy policy() const;
  void consume_command(std::optional<SmtLibVersion> declaration = std::nullopt);

 private:
  ParserOptions options_;
  SmtLibVersion version_;
  bool consumed_ = false;
};

}  // namespace primo::smtlib
