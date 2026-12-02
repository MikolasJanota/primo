#include "cli/response_printer.hpp"

#include <ostream>

#include "smt/check_sat.hpp"
#include "smt/smt_session.hpp"
#include "smtlib/language.hpp"

namespace primo::cli {

void print_response(std::ostream& output, const smt::CommandResponse& response) {
  switch (response.kind) {
    case smt::ResponseKind::Success:
    case smt::ResponseKind::Exit:
      if (response.print_success) output << "success\n";
      break;
    case smt::ResponseKind::Unsupported:
      output << "unsupported\n";
      break;
    case smt::ResponseKind::Error: {
      const bool legacy = response.language.version == smtlib::SmtLibVersion::V2_0;
      output << "(error \"";
      for (const char c : response.message) {
        const auto byte = static_cast<unsigned char>(c);
        // Diagnostics can contain a legal quoted name's line break, which a
        // 2.0 string cannot represent. Render forbidden bytes as printable text;
        // the backslash in that text itself needs legacy escaping.
        if ((byte < 32 && (legacy || (c != '\t' && c != '\n' && c != '\r'))) || byte == 127 ||
            (legacy && byte >= 128)) {
          static constexpr char digits[] = "0123456789abcdef";
          output << (legacy ? "\\\\x" : "\\x") << digits[byte >> 4] << digits[byte & 15];
          continue;
        }
        if (legacy) {
          if (c == '"' || c == '\\') output << '\\';
        } else if (c == '"') {
          output << '"';
        }
        output << c;
      }
      output << "\")\n";
      break;
    }
    case smt::ResponseKind::CheckSat:
      output << smt::to_string(response.outcome->result) << '\n';
      break;
    case smt::ResponseKind::Model:
      output << response.outcome->model << '\n';
      break;
  }
}

}  // namespace primo::cli
