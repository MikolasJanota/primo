#include "cli/checked_alethe.hpp"

#include <fcntl.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <fstream>
#include <functional>
#include <ios>
#include <istream>
#include <ostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <system_error>
#include <thread>
#include <utility>
#include <vector>

#include "sat/incremental_rup.hpp"
#include "smt/alethe_lrat.hpp"
#include "smt/alethe_problem.hpp"
#include "smt/alethe_replay.hpp"
#include "smt/alethe_symmetry.hpp"
#include "smt/check_sat.hpp"
#include "smt/cnf_export.hpp"
#include "smt/solver_error.hpp"

namespace primo::cli {
namespace {
namespace fs = std::filesystem;
using namespace std::chrono_literals;

[[noreturn]] void system_error(const char* message) {
  throw std::system_error(errno, std::generic_category(), message);
}

class Directory {
 public:
  explicit Directory(const fs::path& parent) {
    auto pattern = (parent / ".primo-alethe-XXXXXX").string();
    if (!::mkdtemp(pattern.data())) system_error("create private proof directory");
    path = std::move(pattern);
  }
  ~Directory() {
    std::error_code error;
    fs::remove_all(path, error);
  }
  Directory(const Directory&) = delete;
  Directory& operator=(const Directory&) = delete;
  fs::path path;
};

void die_with_parent(pid_t parent) {
  if (::prctl(PR_SET_PDEATHSIG, SIGKILL) != 0 || ::getppid() != parent) _exit(125);
}

int run_tool(std::vector<std::string> args, const fs::path& output, unsigned seconds) {
  std::vector<char*> command;
  command.reserve(args.size() + 1);
  for (auto& arg : args) command.push_back(arg.data());
  command.push_back(nullptr);
  const auto parent = ::getpid();
  const auto pid = ::fork();
  if (pid < 0) system_error("fork external proof tool");
  if (pid == 0) {
    die_with_parent(parent);
    const int fd = ::open(output.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (fd < 0 || ::dup2(fd, STDOUT_FILENO) < 0) _exit(125);
    if (fd != STDOUT_FILENO) ::close(fd);
    ::execvp(command[0], command.data());
    _exit(127);
  }
  const auto until = std::chrono::steady_clock::now() + std::chrono::seconds(seconds);
  int status = 0;
  for (;;) {
    const auto result = ::waitpid(pid, &status, WNOHANG);
    if (result == pid) break;
    if (result < 0 && errno != EINTR) system_error("wait for external proof tool");
    if (std::chrono::steady_clock::now() >= until) {
      ::kill(pid, SIGKILL);
      while (::waitpid(pid, &status, 0) < 0 && errno == EINTR) {
      }
      throw std::runtime_error(args.front() + " timed out");
    }
    std::this_thread::sleep_for(2ms);
  }
  if (!WIFEXITED(status)) throw std::runtime_error(args.front() + " terminated by signal");
  return WEXITSTATUS(status);
}

std::string executable(const char* variable, const char* fallback) {
  if (const auto* value = std::getenv(variable)) return value;
  return fallback;
}

bool checked(const fs::path& work, const fs::path& candidate, const fs::path& original) {
  const auto log = work / "checker.out";
  const auto status = run_tool(
      {executable("CARCARA", "carcara"), "check", "--allow-int-real-subtyping",
       "--expand-let-bindings", "--apply-function-defs", candidate.string(), original.string()},
      log, 30);
  std::ifstream in(log);
  std::string line;
  unsigned verdicts = 0;
  bool valid = false;
  while (std::getline(in, line)) {
    const auto first = line.find_first_not_of(" \t\r");
    if (first == std::string::npos) continue;
    line = line.substr(first, line.find_last_not_of(" \t\r") - first + 1);
    if (line == "valid" || line == "invalid" || line == "holey") {
      ++verdicts;
      valid = line == "valid";
    }
  }
  return status == 0 && in.eof() && !in.bad() && verdicts == 1 && valid;
}

int construct(const fs::path& work, const fs::path& original, const fs::path& candidate,
              bool symmetry) {
  ::signal(SIGALRM, SIG_DFL);
  ::alarm(90);
  std::ifstream stream(original, std::ios::binary);
  std::ostringstream data;
  data << stream.rdbuf();
  if (stream.bad()) throw std::runtime_error("cannot read Alethe input snapshot");
  smt::CheckSatOptions options;
  options.export_source_prefix = true;
  options.export_cnf_reduction = smt::ExportCnfReduction::Core;
  const char* mode = std::getenv("PRIMO_ALETHE_INCREMENTAL");
  const bool incremental = mode ? std::string_view(mode) == "1" : sat::IncrementalRup::available();
  smt::AletheReplayCounts counts;
  std::string common_body;
  const smt::AletheSolve solve = [&](const std::vector<std::vector<int>>& clauses,
                                     std::size_t variables, std::size_t common) {
    const auto cnf = work / "query.cnf", trace_path = work / "query.lrat";
    fs::remove(trace_path);
    std::ofstream output(cnf);
    output.exceptions(std::ios::failbit | std::ios::badbit);
    output << "p cnf " << variables << " " << clauses.size() << '\n';
    const auto write_clause = [](std::ostream& out, const std::vector<int>& clause) {
      for (int lit : clause) out << lit << ' ';
      out << "0\n";
    };
    if (common == 0) common_body.clear();
    if (common && common_body.empty()) {
      std::ostringstream body;
      for (std::size_t i = 0; i < common; ++i) write_clause(body, clauses.at(i));
      common_body = std::move(body).str();
    }
    output << common_body;
    for (std::size_t i = common; i < clauses.size(); ++i) write_clause(output, clauses[i]);
    output.close();
    const int status = run_tool({executable("CADICAL", "cadical"), "-q", "-n", "--lrat",
                                 "--no-binary", "--no-factor", cnf.string(), trace_path.string()},
                                work / "sat.out", 20);
    if (status == 10) throw smt::UnsupportedInput("candidate clauses are propositionally SAT");
    if (status != 20) throw std::runtime_error("CaDiCaL failed during Alethe reconstruction");
    std::ifstream trace(trace_path);
    return smt::read_alethe_lrat(trace, clauses, variables);
  };
  if (symmetry) {
    const auto proof = smt::construct_symmetry_alethe(data.view(), solve);
    std::ofstream output(candidate, std::ios::binary);
    output.exceptions(std::ios::failbit | std::ios::badbit);
    output << proof;
    output.close();
    ::alarm(0);
    if (!checked(work, candidate, original))
      throw std::runtime_error("Carcara rejected the symmetry proof");
    return 20;
  }
  const auto result = smt::export_cnf_once(
      data.view(), options, [&](const smt::AletheProblem& p, const core::TermManager& m) {
        ::alarm(0);
        const bool first = p.prefer_prepared();
        for (bool prepared : {first, !first}) {
          std::string proof;
          try {
            proof = smt::construct_alethe(p, m, solve, prepared, &counts, incremental);
          } catch (const smt::UnsupportedInput&) {
            if (prepared != first) throw;
            continue;
          }
          std::ofstream output(candidate, std::ios::binary);
          output.exceptions(std::ios::failbit | std::ios::badbit);
          output << proof;
          output.close();
          if (checked(work, candidate, original)) return;
        }
        throw std::runtime_error("Carcara rejected the reconstructed proof");
      });
  if (counts.local_sessions && std::getenv("PRIMO_ALETHE_PROFILE"))
    std::fprintf(stderr, "incremental sessions=%zu base=%zu queries=%zu\n", counts.local_sessions,
                 counts.loaded_clauses, counts.local_queries);
  if (result.result == smt::CheckSatResult::Sat) return 10;
  if (result.result == smt::CheckSatResult::Unsat) return 20;
  throw std::runtime_error(result.message.empty() ? "Alethe reconstruction failed"
                                                  : result.message);
}
}  // namespace

bool export_checked_alethe(std::istream& input, const fs::path& destination,
                           const std::function<bool()>& cancelled, bool symmetry) {
  if (fs::exists(fs::symlink_status(destination)))
    throw std::runtime_error("proof destination already exists");
  Directory work(fs::temp_directory_path()), publication(destination.parent_path());
  const auto original = work.path / "original.smt2", candidate = publication.path / "candidate";
  {
    std::ofstream snapshot(original, std::ios::binary);
    snapshot.exceptions(std::ios::badbit | std::ios::failbit);
    snapshot << input.rdbuf();
    snapshot.close();
    if (input.bad()) throw std::runtime_error("cannot snapshot Alethe input");
  }
  const auto parent = ::getpid();
  const auto worker = ::fork();
  if (worker < 0) system_error("fork proof construction");
  if (worker == 0) {
    die_with_parent(parent);
    if (::setpgid(0, 0) != 0) _exit(125);
    ::signal(SIGTERM, SIG_DFL);
    ::signal(SIGINT, SIG_DFL);
    try {
      _exit(construct(work.path, original, candidate, symmetry));
    } catch (const std::exception& e) {
      std::fprintf(stderr, "error: Alethe export: %s\n", e.what());
      _exit(2);
    }
  }
  static_cast<void>(::setpgid(worker, worker));
  int status = 0;
  for (;;) {
    const auto waited = ::waitpid(worker, &status, WNOHANG);
    if (waited == worker) break;
    if (waited < 0 && errno != EINTR) system_error("wait for proof construction");
    if (cancelled()) {
      ::kill(-worker, SIGKILL);
      while (::waitpid(worker, &status, 0) < 0 && errno == EINTR) {
      }
      throw std::runtime_error("Alethe export cancelled");
    }
    std::this_thread::sleep_for(2ms);
  }
  if (cancelled()) throw std::runtime_error("Alethe export cancelled");
  if (WIFSIGNALED(status) && WTERMSIG(status) == SIGALRM)
    throw std::runtime_error("native query exceeded the 90-second export limit");
  if (!WIFEXITED(status)) throw std::runtime_error("proof construction terminated by signal");
  if (WEXITSTATUS(status) == 10) return false;
  if (WEXITSTATUS(status) != 20) throw std::runtime_error("checked proof unavailable");
  fs::create_hard_link(candidate, destination);
  return true;
}
}  // namespace primo::cli
