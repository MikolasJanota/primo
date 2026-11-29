#pragma once

#include <cstddef>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "smtlib/language.hpp"

namespace primo::core {
class TermManager;
}

namespace primo::smtlib {
struct Command;
struct SExpr;
}  // namespace primo::smtlib

namespace primo::smt {

class TermBuilder;
class SmtSession;

// Owns one SMT-LIB-to-core translation session. No syntax node escapes this
// boundary: clients receive only TermIds owned by terms().
class Frontend {
 public:
  explicit Frontend(bool validate_parameterized_definitions = false,
                    smtlib::LanguagePolicy language = {});
  ~Frontend();

  Frontend(const Frontend&) = delete;
  Frontend& operator=(const Frontend&) = delete;

  // Evaluation-only builder. Its synchronous owner must keep this frontend
  // alive. Prepared IDs require the session generation check before commit.
  class DirectBuilder {
   public:
    explicit DirectBuilder(Frontend& frontend);
    ~DirectBuilder();
    DirectBuilder(const DirectBuilder&) = delete;
    DirectBuilder& operator=(const DirectBuilder&) = delete;
    bool direct_application(const smtlib::SExpr& head) const;
    core::TermId atom_or_fallback(const smtlib::SExpr& syntax);
    core::TermId application(const smtlib::SExpr& syntax, std::vector<core::TermId> operands);
    void start_let(const std::vector<std::pair<std::string, core::TermId>>& bindings);
    void end_let();
    std::vector<core::TermId> finish();

   private:
    Frontend& frontend_;
    std::size_t scope_base_;
  };

  void process_command(const smtlib::Command& command, std::vector<core::TermId>& assertions);
  const std::optional<std::string>& logic() const;
  bool saw_check_sat() const;
  bool requested_model() const;
  bool produce_models() const;
  bool has_declared_real_constants() const;
  bool has_declared_int_constants() const;
  std::vector<core::TermId> declared_real_constant_terms();
  std::vector<core::TermId> declared_int_constant_terms();
  const core::TermManager& terms() const;
  core::TermManager& terms();
  std::size_t nullary_definition_direct_uses() const;
  std::size_t nullary_definition_eager_compiles() const;
  std::size_t nullary_definition_side_assertions() const;
  core::TermId fresh_internal_constant(core::SortId sort, std::string_view prefix);
  void push_scope();
  void pop_scope();

 private:
  friend class TermBuilder;
  friend class SmtSession;
  void process_pretranslated_assertion(const smtlib::Command& command, core::TermId root,
                                       std::vector<core::TermId> side_assertions,
                                       std::vector<core::TermId>& assertions);
  struct Implementation;
  std::unique_ptr<Implementation> implementation_;
};

}  // namespace primo::smt
