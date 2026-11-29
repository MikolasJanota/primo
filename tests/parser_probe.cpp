// Original diagnostic/measurement driver; see docs/papers/blazing-smtlib.md.
// It retains normal session journals and definition bodies, and never solves.
#include <sys/resource.h>

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <exception>
#include <fstream>
#include <iostream>
#include <istream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>

#if defined(PRIMO_PARSER_METRICS) && PRIMO_PARSER_METRICS
#include <stdlib.h>

#include <algorithm>
#include <cstdlib>
#include <new>
#endif

#include "generated/primo_git_revision.hpp"
#include "smt/check_sat.hpp"
#include "smt/smt_session.hpp"
#include "smtlib/commands.hpp"
#include "smtlib/lexer.hpp"
#ifndef PRIMO_PROBE_LEGACY_API
#include "smtlib/tree_handler.hpp"
#endif
#include "smtlib/parser.hpp"
#include "smtlib/parser_metrics.hpp"
#ifndef PRIMO_PROBE_LEGACY_API
#include "smtlib/language.hpp"
#endif

namespace {
struct Allocations {
  std::size_t calls = 0;
  std::size_t bytes = 0;
};
#if PRIMO_PARSER_METRICS
thread_local Allocations* active_allocations = nullptr;
void* allocate(std::size_t size, std::align_val_t alignment = std::align_val_t{}) {
  const std::size_t actual_size = size == 0 ? 1 : size;
  const auto boundary = static_cast<std::size_t>(alignment);
  void* memory = nullptr;
  if (boundary == 0) {
    memory = std::malloc(actual_size);
  } else if (posix_memalign(&memory, std::max(boundary, alignof(void*)), actual_size) != 0) {
    memory = nullptr;
  }
  if (memory == nullptr) throw std::bad_alloc();
  if (active_allocations != nullptr) {
    ++active_allocations->calls;
    active_allocations->bytes += size;
  }
  return memory;
}
#endif
}  // namespace

// Replacements exist only in the opt-in diagnostic executable. They count C++
// new requests, including aligned requests; GMP/malloc internals are excluded.
#if PRIMO_PARSER_METRICS
void* operator new(std::size_t size) { return allocate(size); }
void* operator new[](std::size_t size) { return allocate(size); }
void* operator new(std::size_t size, std::align_val_t alignment) {
  return allocate(size, alignment);
}
void* operator new[](std::size_t size, std::align_val_t alignment) {
  return allocate(size, alignment);
}
void operator delete(void* pointer) noexcept { std::free(pointer); }
void operator delete[](void* pointer) noexcept { std::free(pointer); }
void operator delete(void* pointer, std::size_t) noexcept { std::free(pointer); }
void operator delete[](void* pointer, std::size_t) noexcept { std::free(pointer); }
void operator delete(void* pointer, std::align_val_t) noexcept { std::free(pointer); }
void operator delete[](void* pointer, std::align_val_t) noexcept { std::free(pointer); }
void operator delete(void* pointer, std::size_t, std::align_val_t) noexcept { std::free(pointer); }
void operator delete[](void* pointer, std::size_t, std::align_val_t) noexcept {
  std::free(pointer);
}
#endif

namespace {
using primo::smtlib::CommandKind;
using primo::smtlib::Lexer;
using primo::smtlib::Parser;
using primo::smtlib::ParserMetrics;
using primo::smtlib::Token;
using primo::smtlib::TokenKind;

class AllocationScope {
 public:
  explicit AllocationScope(Allocations& allocations) {
#if PRIMO_PARSER_METRICS
    active_allocations = &allocations;
#else
    (void)allocations;
#endif
  }
  ~AllocationScope() {
#if PRIMO_PARSER_METRICS
    active_allocations = nullptr;
#endif
  }
  AllocationScope(const AllocationScope&) = delete;
  AllocationScope& operator=(const AllocationScope&) = delete;
};

struct Result {
  std::size_t units = 0;
  std::size_t skipped_queries = 0;
  std::uint64_t checksum = 0;
};
constexpr std::uint64_t kChecksumMultiplier = 1099511628211;

std::string_view token_name(TokenKind kind) {
  switch (kind) {
    case TokenKind::LParen:
      return "open";
    case TokenKind::RParen:
      return "close";
    case TokenKind::Symbol:
      return "symbol";
    case TokenKind::Reserved:
      return "reserved";
    case TokenKind::Numeral:
      return "numeral";
    case TokenKind::Decimal:
      return "decimal";
    case TokenKind::Binary:
      return "binary";
    case TokenKind::Hexadecimal:
      return "hex";
    case TokenKind::String:
      return "string";
    case TokenKind::Keyword:
      return "keyword";
    case TokenKind::End:
      return "end";
  }
  throw std::invalid_argument("invalid token kind");
}

void print_event(const Token& token) {
  static constexpr char digits[] = "0123456789abcdef";
  std::cout << token_name(token.kind) << ' ';
  for (char ch : token.text) {
    const auto byte = static_cast<unsigned char>(ch);
    std::cout << digits[byte >> 4] << digits[byte & 15];
  }
  std::cout << '\n';
}

Result lex(Lexer& lexer, bool events) {
  Result result;
  for (;;) {
    const Token token = lexer.next();
    if (token.kind == TokenKind::End) break;
    ++result.units;
    // A cheap work check; full payload/category comparisons use events mode.
    result.checksum = result.checksum * kChecksumMultiplier +
                      static_cast<std::uint64_t>(token.kind) + token.text.size();
    if (events) print_event(token);
  }
  return result;
}

#ifndef PRIMO_PROBE_LEGACY_API
using Options = primo::smtlib::ParserOptions;
#else
struct Options {};
#endif

std::unique_ptr<Parser> parser_for(std::istream& stream, const std::string& input, bool preload,
                                   Options options) {
#ifndef PRIMO_PROBE_LEGACY_API
  if (preload) return std::make_unique<Parser>(std::string_view(input), options);
  return std::make_unique<Parser>(stream, options);
#else
  (void)options;
  if (preload) return std::make_unique<Parser>(std::string_view(input));
  return std::make_unique<Parser>(stream);
#endif
}

Result commands(Parser& parser, bool typed, Options options, bool direct) {
  Result result;
  std::unique_ptr<primo::smt::SmtSession> session;
  if (typed) {
#ifndef PRIMO_PROBE_LEGACY_API
    session = std::make_unique<primo::smt::SmtSession>(primo::smt::CheckSatOptions{}, options);
#else
    (void)options;
    session = std::make_unique<primo::smt::SmtSession>();
#endif
  }
  const auto consume = [&](auto command) {
    const CommandKind kind = [&] {
      if constexpr (requires { command.kind(); })
        return command.kind();
      else
        return command.kind;
    }();
    ++result.units;
    auto category = static_cast<std::uint64_t>(kind);
#ifndef PRIMO_PROBE_LEGACY_API
    // Normalize the historical metadata/enum work check, as in the tree probe.
    if (kind == CommandKind::SetVersion)
      category = 0;
    else if (kind != CommandKind::Ignored)
      --category;
#endif
    result.checksum = result.checksum * kChecksumMultiplier + category;
    if (kind == CommandKind::CheckSat || kind == CommandKind::GetModel) {
      ++result.skipped_queries;
    } else if (typed) {
      const auto response = session->execute(std::move(command));
      if (response.kind == primo::smt::ResponseKind::Error ||
          response.kind == primo::smt::ResponseKind::Unsupported)
        throw std::runtime_error(response.message);
    }
    return kind != CommandKind::Exit;
  };
#ifndef PRIMO_PROBE_LEGACY_API
  if (direct && typed) {
    while (auto command = session->prepare_next(parser))
      if (!consume(std::move(*command))) break;
    return result;
  }
  if (direct) {
    primo::smtlib::SyntaxTreeHandler handler;
    while (auto command = parser.next_command(handler))
      if (!consume(std::move(*command))) break;
    return result;
  }
#else
  if (direct) throw std::invalid_argument("historical probe has no event backend");
#endif
  while (auto command = parser.next_command())
    if (!consume(std::move(*command))) break;
  return result;
}

int run(int argc, char** argv) {
  if (argc == 2 && std::string_view(argv[1]) == "--allocation-check") {
#if PRIMO_PARSER_METRICS
    Allocations allocations;
    {
      const AllocationScope scope(allocations);
      // Exercise zero-size and fundamental/extended alignment requests without
      // new-expression allocation elision hiding a replacement-operator call.
      for (const std::size_t size : {0U, 64U}) {
        for (const std::size_t alignment : {1U, 64U}) {
          const auto tag = static_cast<std::align_val_t>(alignment);
          void* pointer = ::operator new(size, tag);
          void* aligned = pointer;
          std::size_t space = std::max(size, std::size_t{1});
          const bool valid = std::align(alignment, space, aligned, space) == pointer;
          ::operator delete(pointer, tag);
          if (!valid) throw std::runtime_error("misaligned diagnostic allocation");
        }
      }
    }
    if (allocations.calls != 4 || allocations.bytes != 128)
      throw std::runtime_error("diagnostic allocation count mismatch");
    return 0;
#else
    throw std::invalid_argument("allocation checks require parser metrics");
#endif
  }
  if (argc == 2 && std::string_view(argv[1]) == "--version") {
    std::cout << "primo-parser-probe git: " << PRIMO_GIT_REVISION
              << "; metrics: " << PRIMO_PARSER_METRICS << '\n';
    return 0;
  }
  if (argc != 6 && argc != 7)
    throw std::invalid_argument(
        "expected MODE preload|stream VERSION compat|strict FILE [tree|events]");
  const std::string_view backend = argc == 7 ? argv[6] : "tree";
  if (backend != "tree" && backend != "events")
    throw std::invalid_argument("invalid parser backend");
  const bool direct = backend == "events";
  const std::string_view mode = argv[1];
  const std::string_view transport = argv[2];
  if (transport != "preload" && transport != "stream")
    throw std::invalid_argument("invalid input transport");
  const bool preload = transport == "preload";
  const bool events = mode == "events";
  if (mode != "lexer" && mode != "commands" && mode != "typed" && !events)
    throw std::invalid_argument("invalid probe mode");
  const std::string_view policy = argv[4];
  if (policy != "compat" && policy != "strict") throw std::invalid_argument("invalid policy");
  Options options;
#ifndef PRIMO_PROBE_LEGACY_API
  if (std::string_view(argv[3]) != "auto") {
    options.version = primo::smtlib::parse_version(argv[3]);
    if (!options.version) throw std::invalid_argument("invalid language version");
  }
  options.strict = policy == "strict";
#else
  if ((std::string_view(argv[3]) != "2.7" && std::string_view(argv[3]) != "auto") ||
      policy != "compat")
    throw std::invalid_argument("historical probe supports only the compatibility baseline");
#endif
  std::ifstream stream(argv[5], std::ios::binary);
  if (!stream) throw std::runtime_error("cannot open input");
  std::string input;
  if (preload) input.assign(std::istreambuf_iterator<char>(stream), {});
  if (stream.bad()) throw std::runtime_error("input read failed");
  ParserMetrics metrics;
  Allocations allocations;
  Result result;
  std::string_view status = "ok";
  const auto begin = std::chrono::steady_clock::now();
  {
    const primo::smtlib::ParserMetricsScope scope(metrics);
    const AllocationScope allocation_scope(allocations);
    try {
      if (mode == "lexer" || events) {
#ifndef PRIMO_PROBE_LEGACY_API
        const primo::smtlib::LanguagePolicy language{
            options.version.value_or(primo::smtlib::SmtLibVersion::V2_7), options.strict};
        if (preload) {
          Lexer lexer(input, language);
          result = lex(lexer, events);
        } else {
          Lexer lexer(stream, language);
          result = lex(lexer, events);
        }
#else
        if (preload) {
          Lexer lexer(input);
          result = lex(lexer, events);
        } else {
          Lexer lexer(stream);
          result = lex(lexer, events);
        }
#endif
      } else {
        auto parser = parser_for(stream, input, preload, options);
        result = commands(*parser, mode == "typed", options, direct);
      }
      if (stream.bad()) throw std::runtime_error("input read failed");
    } catch (const std::exception& error) {
      std::cerr << error.what() << '\n';
      status = "error";
    }
  }
  const double seconds =
      std::chrono::duration<double>(std::chrono::steady_clock::now() - begin).count();
  if (events) return status == "ok" ? 0 : 2;
  rusage usage{};
  if (getrusage(RUSAGE_SELF, &usage) != 0) throw std::runtime_error("getrusage failed");
  std::cout << "{\"status\":\"" << status << "\",\"git\":\"" << PRIMO_GIT_REVISION
            << "\",\"parser_backend\":\"" << backend
            << "\",\"metrics_enabled\":" << PRIMO_PARSER_METRICS << ",\"seconds\":" << seconds
            << ",\"rss_kib\":" << usage.ru_maxrss << ",\"units\":" << result.units
            << ",\"checksum\":" << result.checksum
            << ",\"skipped_queries\":" << result.skipped_queries << ",\"tokens\":" << metrics.tokens
            << ",\"symbol_classifications\":" << metrics.symbol_classifications
            << ",\"copied_bytes\":" << metrics.copied_bytes
            << ",\"syntax_nodes\":" << metrics.syntax_nodes
            << ",\"syntax_copy_nodes\":" << metrics.syntax_copy_nodes
            << ",\"batches\":" << metrics.batches
            << ",\"borrowed_tokens\":" << metrics.borrowed_tokens
            << ",\"fallback_tokens\":" << metrics.fallback_tokens
            << ",\"max_nesting\":" << metrics.max_nesting << ",\"new_calls\":" << allocations.calls
            << ",\"new_bytes\":" << allocations.bytes
#ifndef PRIMO_PROBE_LEGACY_API
            << ",\"handler_atoms\":" << metrics.handler_atoms
            << ",\"handler_omitted_id_slots\":" << metrics.handler_omitted_id_slots
            << ",\"direct_applications\":" << metrics.direct_applications
            << ",\"parallel_let_scopes\":" << metrics.parallel_let_scopes
            << ",\"opaque_terms\":" << metrics.opaque_terms
            << ",\"prepared_root_commits\":" << metrics.prepared_root_commits
            << ",\"stale_prepared_rejections\":" << metrics.stale_prepared_rejections
#endif
            << "}\n";
  return status == "ok" ? 0 : 2;
}
}  // namespace

int main(int argc, char** argv) {
  try {
    return run(argc, argv);
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 2;
  }
}
