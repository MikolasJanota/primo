#pragma once

#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <string_view>

#include "smt/check_sat.hpp"
#include "smtlib/commands.hpp"

namespace primo::smtlib {
class Parser;
}

namespace primo::smt {

enum class ParserBackend { Tree, Events };

enum class ResponseKind { Success, CheckSat, Model, Error, Unsupported, Exit };

struct CommandResponse {
  ResponseKind kind = ResponseKind::Success;
  bool print_success = false;
  std::string message;
  std::shared_ptr<const CheckSatOutcome> outcome;
  smtlib::LanguagePolicy language = {};
};

// Move-only owned syntax and opaque generation-bound preparation. Destruction
// never touches a frontend/manager, including after the owning session dies.
class PreparedCommand {
 public:
  ~PreparedCommand();
  PreparedCommand(PreparedCommand&&) noexcept;
  PreparedCommand& operator=(PreparedCommand&&) noexcept;
  smtlib::CommandKind kind() const;

 private:
  friend class SmtSession;
  struct Implementation;
  explicit PreparedCommand(std::unique_ptr<Implementation> implementation);
  std::unique_ptr<Implementation> implementation_;
};

// Scoped command interpreter. The journal, not a transformed Goal, is the
// authoritative context. See docs/incremental-smt.md for replay/lifetime rules.
class SmtSession {
 public:
  explicit SmtSession(CheckSatOptions options = {}, smtlib::ParserOptions parser_options = {},
                      ParserBackend backend = ParserBackend::Tree);
  ~SmtSession();
  SmtSession(const SmtSession&) = delete;
  SmtSession& operator=(const SmtSession&) = delete;

  CommandResponse execute(std::string_view command);
  // Consume parsed syntax without serializing/reparsing it. Parsing duration
  // is supplied by the caller; a live stream's wall time includes input waits.
  CommandResponse execute(smtlib::Command command, std::uint64_t parse_microseconds = 0);
  std::optional<PreparedCommand> prepare_next(smtlib::Parser& parser);
  // Zero uses the measured complete preparation time. A nonzero override must
  // cover the whole prepare_next call, including semantic construction/replay.
  CommandResponse execute(PreparedCommand command, std::uint64_t preparation_microseconds = 0);
  bool terminated() const;
  smtlib::LanguagePolicy language_policy() const;

 private:
  struct Implementation;
  std::unique_ptr<Implementation> implementation_;
};

}  // namespace primo::smt
