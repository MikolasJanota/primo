#ifdef NDEBUG
#undef NDEBUG
#endif

#include <cassert>
#include <cstddef>
#include <istream>
#include <sstream>
#include <stdexcept>
#include <streambuf>
#include <string>
#include <utility>
#include <vector>

#include "smtlib/ast.hpp"
#include "smtlib/attributes.hpp"
#include "smtlib/commands.hpp"
#include "smtlib/language.hpp"
#include "smtlib/lexer.hpp"
#include "smtlib/parser.hpp"
#include "smtlib/parser_metrics.hpp"

using primo::smtlib::CommandKind;
using primo::smtlib::ParseError;
using primo::smtlib::Parser;
using primo::smtlib::SExpr;

namespace {

void quoted_token_newlines_are_content() {
  using primo::smtlib::ParserOptions;
  using primo::smtlib::SmtLibVersion;
  // SMT-LIB 2.7, section 3.1: layout whitespace is outside quoted tokens.
  for (const auto version :
       {SmtLibVersion::V2_0, SmtLibVersion::V2_5, SmtLibVersion::V2_6, SmtLibVersion::V2_7}) {
    for (const bool strict : {false, true}) {
      const ParserOptions options{version, strict};
      const std::vector<std::string> names{"p\rq", "p\nq", "p\r\nq"};
      std::string source;
      for (const auto& name : names) source += "(declare-fun |" + name + "| () Bool)\r\n";
      for (const bool streaming : {false, true}) {
        std::istringstream input(source);
        const auto commands = streaming ? Parser(input, options).parse_commands()
                                        : Parser(source, options).parse_commands();
        assert(commands.size() == names.size());
        for (std::size_t i = 0; i < names.size(); ++i) assert(commands[i].name == names[i]);
      }
      if (version == SmtLibVersion::V2_0) continue;  // Its string alphabet excludes CR/LF.
      const std::string contents = "p\rq\np\r\nq";
      const std::string literal = "\"" + contents + "\"";
      std::istringstream input(literal);
      primo::smtlib::Lexer memory(literal, {version, strict});
      primo::smtlib::Lexer stream(input, {version, strict});
      assert(memory.next().text == literal);
      assert(stream.next().text == literal);
    }
  }
}

void optional_metrics_are_scoped() {
  using primo::smtlib::Lexer;
  using primo::smtlib::ParserMetrics;
  using primo::smtlib::ParserMetricsScope;
  ParserMetrics outer;
  ParserMetrics inner;
  {
    const ParserMetricsScope outer_scope(outer);
    Lexer before("x");
    before.next();
    {
      const ParserMetricsScope inner_scope(inner);
      Parser parser("(assert (and true false))");
      const auto commands = parser.parse_commands();
      assert(commands.size() == 1);
      const SExpr copied = commands.front().assertion;
      assert(copied.list.size() == 3);
    }
    Lexer after("y");
    after.next();
  }
  Lexer outside("z");
  outside.next();
#if PRIMO_PARSER_METRICS
  assert(outer.tokens == 2);
  assert(inner.tokens == 8);
  assert(inner.max_nesting == 2);
  assert(inner.syntax_copy_nodes > 0);
  assert(inner.copied_bytes >= 24);
#else
  assert(outer.tokens == 0 && inner.tokens == 0);
  assert(inner.syntax_nodes == 0 && inner.max_nesting == 0);
#endif
}

void consumed_command_payloads_outlive_the_parser() {
  const std::string parameter(160, 'a');
  for (const bool streaming : {false, true}) {
    primo::smtlib::ParserMetrics metrics;
    std::vector<primo::smtlib::Command> commands;
    {
      const primo::smtlib::ParserMetricsScope scope(metrics);
      const std::string source =
          "(set-logic QF_UF)(define-fun f ((x Bool) (|" + parameter + "| Bool)) Bool (and x |" +
          parameter + "|))(assert (f true false))(assert true)(define-fun g () Bool false)";
      if (streaming) {
        std::istringstream input(source);
        Parser parser(input);
        commands = parser.parse_commands();
      } else {
        Parser parser(source);
        commands = parser.parse_commands();
      }
    }
    // Both the source and the parser-owned framing/input storage are gone.
    assert(commands.size() == 5);
    assert(commands[1].kind == CommandKind::DefineFun);
    assert(commands[1].parameters.size() == 2);
    assert(commands[1].parameters[1].name == parameter);
    assert(commands[1].body.list.size() == 3);
    assert(commands[1].body.list[2].is_atom(parameter));
    assert(commands[2].assertion.list.size() == 3);
    assert(commands[2].assertion.list[0].is_atom("f"));
    assert(commands[3].assertion.is_atom("true"));
    assert(commands[4].body.is_atom("false"));
#if PRIMO_PARSER_METRICS
    // Command decoding consumes the framing payload instead of duplicating it.
    assert(metrics.syntax_copy_nodes == 0);
#endif
  }
}

void symbol_alphabet_covers_every_byte() {
  using primo::smtlib::Lexer;
  using primo::smtlib::SmtLibVersion;
  using primo::smtlib::TokenKind;
  // The simple-symbol alphabet in Section 3.1 of the pinned specifications.
  const std::string standard =
      "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789~!@$%^&*_-+=<>.?/";
  primo::smtlib::ParserMetrics metrics;
  const primo::smtlib::ParserMetricsScope scope(metrics);
  for (const bool strict : {false, true}) {
    for (const bool streaming : {false, true}) {
      for (unsigned byte = 0; byte < 256; ++byte) {
        const char character = static_cast<char>(byte);
        const bool expected =
            standard.find(character) != std::string::npos || (!strict && character == ',');
        std::string word = "a";
        word.push_back(character);
        word.push_back('z');
        const auto single_symbol = [&](Lexer& lexer) {
          const auto token = lexer.next();
          return token.kind == TokenKind::Symbol && token.text == word &&
                 lexer.next().kind == TokenKind::End;
        };
        bool accepted = false;
        try {
          if (streaming) {
            std::istringstream input(word);
            Lexer lexer(input, {SmtLibVersion::V2_7, strict});
            accepted = single_symbol(lexer);
          } else {
            Lexer lexer(word, {SmtLibVersion::V2_7, strict});
            accepted = single_symbol(lexer);
          }
        } catch (const ParseError&) {
          // Rejected bytes may terminate a token or make that token invalid.
        }
        assert(accepted == expected);
      }
    }
  }
#if PRIMO_PARSER_METRICS
  assert(metrics.symbol_classifications > 0);
#endif
}

void framing_storage_is_reused_between_complete_commands() {
  constexpr std::size_t queries = 1000;
  std::string source = "(set-logic QF_UF)";
  for (std::size_t i = 0; i < queries; ++i) source += "(check-sat)";
  source += "(exit)unread garbage(";
  for (const bool streaming : {false, true}) {
    primo::smtlib::ParserMetrics metrics;
    const primo::smtlib::ParserMetricsScope scope(metrics);
    const auto verify = [&](Parser& parser) {
      const auto commands = parser.parse_commands();
      assert(commands.size() == queries + 2);
      assert(commands.front().kind == CommandKind::SetLogic);
      for (std::size_t i = 1; i <= queries; ++i) assert(commands[i].kind == CommandKind::CheckSat);
      assert(commands.back().kind == CommandKind::Exit);
      assert(!parser.next_command());
    };
    if (streaming) {
      std::istringstream input(source);
      Parser parser(input);
      verify(parser);
    } else {
      Parser parser(source);
      verify(parser);
    }
#if PRIMO_PARSER_METRICS
    assert(metrics.frame_scratch_reuses >= queries);
#else
    assert(metrics.frame_scratch_reuses == 0);
#endif
  }
  Parser malformed("(assert (and true)");
  bool rejected = false;
  try {
    malformed.next_command();
  } catch (const ParseError&) {
    rejected = true;
  }
  assert(rejected && !malformed.next_command());
}

void legacy_comment_alphabet_follows_the_selected_policy() {
  using primo::smtlib::Lexer;
  using primo::smtlib::ParserOptions;
  using primo::smtlib::SmtLibVersion;
  for (const auto version :
       {SmtLibVersion::V2_0, SmtLibVersion::V2_5, SmtLibVersion::V2_6, SmtLibVersion::V2_7}) {
    Lexer compatible("; non-ASCII: é\nx", {version, false});
    assert(compatible.next().text == "x");
    Lexer strict("; non-ASCII: é\nx", {version, true});
    if (version == SmtLibVersion::V2_0) {
      bool rejected = false;
      try {
        strict.next();
      } catch (const ParseError&) {
        rejected = true;
      }
      assert(rejected);
    } else {
      assert(strict.next().text == "x");
    }
  }
  const std::string script = "(set-info :smt-lib-version 2.0); é\n(set-logic QF_UF)";
  Parser memory(script, ParserOptions{{}, true});
  assert(memory.next_command()->kind == CommandKind::SetVersion);
  std::istringstream input(script);
  Parser stream(input, ParserOptions{{}, true});
  assert(stream.next_command()->kind == CommandKind::SetVersion);
  for (Parser* parser : {&memory, &stream}) {
    bool rejected = false;
    try {
      parser->next_command();
    } catch (const ParseError&) {
      rejected = true;
    }
    assert(rejected && !parser->next_command());
  }
}

template <typename Fn>
void expect_parse_error(Fn fn) {
  try {
    fn();
  } catch (const ParseError&) {
    return;
  }
  assert(false && "expected ParseError");
}

// EOF is not available: asking for a byte past this command is a test failure,
// just as it would block a live client waiting for the command's response.
class GuardedBuffer final : public std::streambuf {
 public:
  explicit GuardedBuffer(std::string text) : text_(std::move(text)) {
    setg(text_.data(), text_.data(), text_.data() + text_.size());
  }

 protected:
  int_type underflow() override { throw std::runtime_error("read past command boundary"); }

 private:
  std::string text_;
};

void streams_without_command_lookahead() {
  GuardedBuffer not_ready("");
  std::istream unavailable(&not_ready);
  Parser constructed_without_reading(unavailable);
  for (const std::string text :
       {"(check-sat)", "(assert (not false))", "(declare-const |p(;)| Bool)",
        "(set-info :source \"a \"\"quoted\"\" (;|\")", "(set-info :source \"\")",
        "; preface )\r(assert ; comment (\ntrue)"}) {
    GuardedBuffer buffer(text);
    std::istream input(&buffer);
    Parser parser(input);
    const auto command = parser.next_command();
    assert(command);
    const auto expected = Parser(text).parse_commands();
    assert(expected.size() == 1 && expected[0].kind == command->kind);
    assert(expected[0].name == command->name);
  }
  std::istringstream input("(check-sat)(exit) garbage");
  Parser parser(input);
  assert(parser.next_command()->kind == CommandKind::CheckSat);
  assert(parser.next_command()->kind == CommandKind::Exit);
  assert(input.peek() == ' ');

  std::istringstream empty(" ; final comment");
  Parser eof(empty);
  assert(!eof.next_command());
  assert(!eof.next_command());
  for (const std::string text : {"(", "(assert |x", "(set-info :source \"x", ")"}) {
    std::istringstream broken(text);
    expect_parse_error([&] { Parser(broken).next_command(); });
  }
  std::istringstream offset_input("(check-sat)\n(assert 01)");
  Parser offsets(offset_input);
  assert(offsets.next_command());
  try {
    offsets.next_command();
    assert(false);
  } catch (const ParseError& error) {
    assert(error.offset() == 20);
  }
  std::istream invalid(nullptr);
  expect_parse_error([&] { Parser bad(invalid); });
}

void memory_and_stream_tokens_agree() {
  using primo::smtlib::TokenKind;
  for (int i = 0; i < 100; ++i) {
    const std::string text = "(assert ; ignored (\r(let ((|x" + std::to_string(i) +
                             "| 0.001)) (= x" + std::to_string(i) +
                             " 17))) :key #b001 #x00a \"a\"\"b\" || |a\\b|";
    std::istringstream input(text);
    primo::smtlib::Lexer memory(text);
    primo::smtlib::Lexer stream(input);
    for (;;) {
      const auto lhs = memory.next();
      const auto rhs = stream.next();
      assert(lhs.kind == rhs.kind && lhs.text == rhs.text && lhs.offset == rhs.offset);
      if (lhs.kind == TokenKind::End) break;
    }
  }
  std::string deep = "(assert ";
  for (int level = 0; level < 20000; ++level) deep += "(f ";
  deep += "true" + std::string(20000, ')') + ")";
  GuardedBuffer buffer(deep);
  std::istream input(&buffer);
  assert(Parser(input).next_command()->kind == CommandKind::Assert);
}

void validates_single_command_attributes() {
  for (const std::string command : {"set-info", "set-option"}) {
    for (const std::string value :
         {"", " symbol", " |let|", " |:keyword|", " 0", " 0.25", " #b01", " #x0f", " \"text\"",
          " ()", " (:key let (assert (! true bogus)))"}) {
      const std::string text = "(" + command + " :custom" + value + ")";
      assert(Parser(text).parse_commands().size() == 1);
      GuardedBuffer buffer(text);
      std::istream input(&buffer);
      assert(Parser(input).next_command());
    }
    for (const std::string tail :
         {":custom :other", ":custom let", ":custom _", ":custom 0 1", "|:custom| 0"}) {
      const std::string text = "(" + command + " " + tail + ")";
      expect_parse_error([&] { Parser(text).parse_commands(); });
      std::istringstream input(text);
      expect_parse_error([&] { Parser(input).next_command(); });
    }
  }
  assert(!primo::smtlib::valid_attributes({}));
  // List values are generic S-expressions: no recursion/term validation here.
  const auto deep = Parser("(set-info :custom " + std::string(20000, '(') + ":tag let" +
                           std::string(20000, ')') + ")")
                        .parse_commands();
  assert(deep.size() == 1);
}

void parses_qf_uf_smoke_shape() {
  const std::string input = R"(
    ; comment before commands
    (set-logic QF_UF)
    (declare-sort A 0)
    (declare-fun f (A A) A)
    (declare-fun a () A)
    (assert (= (f a a) a))
    (check-sat)
  )";

  Parser parser(input);
  const auto commands = parser.parse_commands();
  assert(commands.size() == 6);

  assert(commands[0].kind == CommandKind::SetLogic);
  assert(commands[0].logic == "QF_UF");

  assert(commands[1].kind == CommandKind::DeclareSort);
  assert(commands[1].name == "A");

  assert(commands[2].kind == CommandKind::DeclareFun);
  assert(commands[2].name == "f");
  assert(commands[2].arg_sorts.size() == 2);
  assert(commands[2].result_sort == "A");

  assert(commands[3].kind == CommandKind::DeclareFun);
  assert(commands[3].arg_sorts.empty());

  assert(commands[4].kind == CommandKind::Assert);
  assert(commands[4].assertion.kind == SExpr::Kind::List);
  assert(commands[4].assertion.list[0].is_atom("="));

  assert(commands[5].kind == CommandKind::CheckSat);
}

void parses_nested_boolean_assertion() {
  Parser parser("(assert (and true (not false) (=> true true)))");
  const auto commands = parser.parse_commands();
  assert(commands.size() == 1);
  const auto& assertion = commands[0].assertion;
  assert(assertion.kind == SExpr::Kind::List);
  assert(assertion.list.size() == 4);
  assert(assertion.list[0].is_atom("and"));
}

void parses_benchmark_metadata_and_quoted_symbols() {
  Parser parser(R"(
    (set-info :smt-lib-version 2.6)
    (set-info :source |
      generated benchmark
    |)
    (set-info :category "crafted")
    (set-option :print-success false)
    (set-logic QF_UF)
    (declare-sort U 0)
    (declare-const |+i| U)
    (declare-fun |<=i| (U U) Bool)
    (assert (let ((?x |+i|)) (|<=i| ?x ?x)))
    (check-sat)
    (exit)
  )");
  const auto commands = parser.parse_commands();
  assert(commands.size() == 11);
  assert(commands[0].kind == CommandKind::SetVersion);
  assert(commands[1].kind == CommandKind::Ignored);
  assert(commands[2].kind == CommandKind::Ignored);
  assert(commands[3].kind == CommandKind::SetOption);
  assert(commands[3].option == ":print-success");
  assert(commands[3].value == "false");
  assert(commands[6].kind == CommandKind::DeclareFun);
  assert(commands[6].name == "+i");
  assert(commands[8].kind == CommandKind::Assert);
  assert(commands[8].assertion.list[0].is_atom("let"));
  assert(commands[10].kind == CommandKind::Exit);
}

void parses_define_fun_macros() {
  Parser parser(R"(
    (define-fun same ((x A) (y A)) Bool (= x y))
    (define-fun c () A a)
  )");
  const auto commands = parser.parse_commands();
  assert(commands.size() == 2);
  assert(commands[0].kind == CommandKind::DefineFun);
  assert(commands[0].name == "same");
  assert(commands[0].parameters.size() == 2);
  assert(commands[0].parameters[0].name == "x");
  assert(commands[0].parameters[0].sort == "A");
  assert(commands[0].parameters[1].name == "y");
  assert(commands[0].parameters[1].sort == "A");
  assert(commands[0].result_sort == "Bool");
  assert(commands[0].body.kind == SExpr::Kind::List);
  assert(commands[0].body.list[0].is_atom("="));

  assert(commands[1].kind == CommandKind::DefineFun);
  assert(commands[1].name == "c");
  assert(commands[1].parameters.empty());
  assert(commands[1].result_sort == "A");
}

void parses_model_commands() {
  Parser parser(R"(
    (set-option :produce-models true)
    (get-model)
  )");
  const auto commands = parser.parse_commands();
  assert(commands.size() == 2);
  assert(commands[0].kind == CommandKind::SetOption);
  assert(commands[0].option == ":produce-models");
  assert(commands[0].value == "true");
  assert(commands[1].kind == CommandKind::GetModel);
}

// SExpr parsing, copying, and destruction are all iterative (explicit
// stack), not recursive descent -- see ast.cpp/parser.cpp's class/function
// comments. Deeply nested input like this used to stack-overflow (found
// via fuzzing, since fuzzers routinely generate deep `let`/arithmetic
// chains); this is a regression guard well beyond any depth a native
// recursive implementation could tolerate.
void parses_and_copies_pathologically_deep_nesting() {
  constexpr int kDepth = 200000;
  std::string input = "(assert ";
  for (int level = 0; level < kDepth; ++level) input += "(f ";
  input += "a";
  input.append(kDepth, ')');
  input += ")";

  Parser parser(input);
  const auto commands = parser.parse_commands();
  assert(commands.size() == 1);

  // Force a real copy (not just a move) of the deeply nested tree, to
  // exercise SExpr's iterative copy constructor specifically.
  const SExpr copy = commands.front().assertion;
  assert(copy.kind == SExpr::Kind::List);

  // Both the original Command and this copy go out of scope at the end of
  // this function, exercising the iterative destructor on two separate
  // deep trees.
}

// SMT-LIB 2.6: (set-option <option>), <option> ::= <attribute>, and
// <attribute> ::= <keyword> | <keyword> <attribute_value>, where
// <attribute_value> ::= <spec_constant> | <symbol> | ( <s_expr>* ).
// So a bare keyword is legal and the value may be a list. Parsing set-option
// as strictly "keyword plus atom" rejected conforming scripts such as
// (set-option :verbosity (- 1)), which z3 accepts. Only :produce-models is
// acted on; the rest are ignored, so a list value is recorded as empty.
void parses_standard_set_option_forms() {
  Parser parser(R"(
    (set-option :some-flag)
    (set-option :verbosity (- 1))
    (set-option :opts (a (b c) d))
    (set-option :random-seed 5)
  )");
  const auto commands = parser.parse_commands();
  assert(commands.size() == 4);
  for (const auto& command : commands) {
    assert(command.kind == CommandKind::SetOption);
  }
  assert(commands[0].option == ":some-flag");
  assert(commands[0].value.empty());
  assert(commands[1].option == ":verbosity");
  assert(commands[1].value.empty());  // list value, not acted on
  assert(commands[2].option == ":opts");
  assert(commands[3].option == ":random-seed");
  assert(commands[3].value == "5");
}

void rejects_malformed_or_unsupported_input() {
  // Two options in one command is not legal SMT-LIB -- <option> is a single
  // <attribute>. z3 tolerates it; being stricter here is the standard.
  expect_parse_error([] { Parser("(set-option :a 1 :b 2)").parse_commands(); });
  expect_parse_error([] { Parser("(set-option)").parse_commands(); });
  expect_parse_error([] { Parser("(check-sat extra)").parse_commands(); });
  expect_parse_error([] { Parser("(get-model extra)").parse_commands(); });
  assert(!Parser("(declare-sort A 1)").next_command()->supported_syntax);
  expect_parse_error([] { Parser("(define-fun f (x A) Bool true)").parse_commands(); });
  expect_parse_error([] { Parser("(push -1)").parse_commands(); });
  expect_parse_error([] { Parser("(assert (= a b)").parse_commands(); });
  expect_parse_error([] { Parser("(set-info :source |unterminated)").parse_commands(); });
  expect_parse_error([] { Parser("(set-info :source \"unterminated)").parse_commands(); });
}

void lexical_categories_and_policy() {
  using primo::smtlib::TokenKind;
  const auto commands = Parser(R"((declare-const || |Bool|)
    (assert (let ((|x| |17|)) (= x 17)))
    (assert (|let| |:x|)) (assert (= 0.001 17.00)))")
                            .parse_commands();
  assert(commands[0].name.empty());
  assert(commands[0].result_sort == "Bool");
  const SExpr copy = commands[1].assertion;
  assert(copy.list[0].atom_kind == TokenKind::Reserved);
  assert(copy.list[1].list[0].list[1].is_symbol());
  assert(copy.list[1].list[0].list[1].atom == "17");
  assert(copy.list[2].list[2].atom_kind == TokenKind::Numeral);
  assert(commands[2].assertion.list[0].is_symbol());
  assert(commands[3].assertion.list[1].atom_kind == TokenKind::Decimal);
  for (const std::string input : {"(declare-const 17 Bool)",
                                  "(declare-const \"x\" Bool)",
                                  "(declare-const :x Bool)",
                                  "(declare-const let Bool)",
                                  "(declare-sort X |0|)",
                                  "(push |1|)",
                                  "(|check-sat|)",
                                  "(set-option produce-models true)",
                                  "(set-info source x)",
                                  "(assert (= 017 17))",
                                  "(assert (= 00 0))",
                                  "(assert (= 00.1 0.1))",
                                  "(assert (= 0. 0))",
                                  "(assert (= 1e2 100))",
                                  "(assert #b012)",
                                  "(assert #x0g)",
                                  "(declare-const x' Bool)",
                                  "(declare-const žlutý Bool)",
                                  "(assert\ffalse)",
                                  "(assert\vfalse)",
                                  "(assert |)",
                                  "(assert \" )"}) {
    expect_parse_error([&] { Parser(input).parse_commands(); });
  }
  const auto cr = Parser("(assert ; discarded ) (\rfalse)").parse_commands();
  assert(cr[0].assertion.is_atom("false"));
  const auto extensions = Parser(
                              "(declare-const gate,part Bool)"
                              "(declare-const |gate\\part| Bool)"
                              "(declare-const |gate\001part| Bool)")
                              .parse_commands();
  assert(extensions[0].name == "gate,part");
  assert(extensions[1].name == "gate\\part");
  assert(extensions[2].name == "gate\001part");
  primo::smtlib::Lexer literals("0 17 0.017 17.00 #b001 #x0017 \"a\"\"b\"");
  for (const auto kind :
       {TokenKind::Numeral, TokenKind::Numeral, TokenKind::Decimal, TokenKind::Decimal,
        TokenKind::Binary, TokenKind::Hexadecimal, TokenKind::String, TokenKind::End})
    assert(literals.next().kind == kind);
}

void version_selection_and_strict_syntax() {
  using primo::smtlib::ParserOptions;
  using primo::smtlib::SmtLibVersion;
  using primo::smtlib::TokenKind;
  for (const auto version :
       {SmtLibVersion::V2_0, SmtLibVersion::V2_5, SmtLibVersion::V2_6, SmtLibVersion::V2_7}) {
    for (const bool strict : {false, true}) {
      const ParserOptions options{version, strict};
      const std::string declaration =
          "(set-info :smt-lib-version " + std::string(primo::smtlib::version_text(version)) + ")";
      const std::string script = "; header\n" + declaration + "(assert true)(exit)\001(";
      const auto commands = Parser(script, options).parse_commands();
      assert(commands.size() == 3 && commands[0].kind == CommandKind::SetVersion);
      assert(commands[0].version == version);
      std::istringstream stream(script);
      Parser parser(stream, options);
      assert(parser.next_command()->version == version);
      assert(parser.policy().version == version);
      assert(parser.next_command()->kind == CommandKind::Assert);
      assert(parser.next_command()->kind == CommandKind::Exit);
      assert(!parser.next_command());
      GuardedBuffer boundary(declaration);
      std::istream interactive(&boundary);
      assert(Parser(interactive, options).next_command()->version == version);
      assert(Parser("(set-info :56 valid)", options).next_command());
      for (const std::string extension :
           {"(declare-fun x,y () Bool)", "(declare-fun |x\\y| () Bool)",
            "(declare-fun |x\001y| () Bool)", "(declare-fun |@x| () Bool)", "(declare-sort .S 0)",
            "(assert (let ((x true) (|x| false)) x))"}) {
        if (strict) {
          expect_parse_error([&] { Parser(extension, options).parse_commands(); });
        } else {
          assert(Parser(extension, options).parse_commands().size() == 1);
        }
      }
      assert(Parser("(assert (let ((x true)) (let ((x false)) x)))", options).next_command());
      assert(Parser("(assert (forall ((x Bool) (x Bool)) x))", options).next_command());
      const auto token = [&](const std::string& name) {
        return primo::smtlib::Lexer(name, {version, strict}).next().kind;
      };
      assert((token("match") == TokenKind::Reserved) == (version >= SmtLibVersion::V2_6));
      assert((token("lambda") == TokenKind::Reserved) == (version >= SmtLibVersion::V2_7));
      assert((token("BINARY") == TokenKind::Reserved) == (version >= SmtLibVersion::V2_5));
      const std::string metadata = "(set-info :custom ((let assert)))";
      if (version < SmtLibVersion::V2_6) {
        expect_parse_error([&] { Parser(metadata, options).parse_commands(); });
      } else {
        assert(Parser(metadata, options).next_command());
      }
    }
  }
  for (const std::string script :
       {"(set-info :smt-lib-version)", "(set-info :smt-lib-version 2.8)",
        "(set-info :smt-lib-version 2.60)", "(set-info :smt-lib-version \"2.6\")",
        "(set-info :smt-lib-version |2.6|)", "(set-info :smt-lib-version (2.6))",
        "(set-info :smt-lib-version 2.6)(set-info :smt-lib-version 2.6)",
        "(set-info :custom x)(set-info :smt-lib-version 2.6)",
        "(reset)(set-info :smt-lib-version 2.6)"}) {
    expect_parse_error([&] { Parser(script).parse_commands(); });
  }
  expect_parse_error([] {
    Parser("(set-info :smt-lib-version 2.6)", ParserOptions{SmtLibVersion::V2_7, false})
        .parse_commands();
  });
  const auto legacy = Parser(R"((set-info :smt-lib-version 2.0)
    (set-info :source "quote: \" slash: \\ literal: \n")(exit)garbage)")
                          .parse_commands();
  assert(legacy.size() == 3);
  assert(Parser(R"((set-info :smt-lib-version 2.5)(set-info :source "a""b\c"))")
             .parse_commands()
             .size() == 2);
  assert(Parser("(set-info :smt-lib-version 2.6)(declare-const lambda Bool)")
             .parse_commands()
             .back()
             .name == "lambda");
  for (const std::string invalid : {"(assert ())", "(assert (let () true))",
                                    "(assert (! true bogus))", "(assert (forall () true))"})
    expect_parse_error([&] { Parser(invalid, ParserOptions{{}, true}).parse_commands(); });
}

}  // namespace

int main() {
  quoted_token_newlines_are_content();
  optional_metrics_are_scoped();
  framing_storage_is_reused_between_complete_commands();
  symbol_alphabet_covers_every_byte();
  consumed_command_payloads_outlive_the_parser();
  legacy_comment_alphabet_follows_the_selected_policy();
  version_selection_and_strict_syntax();
  validates_single_command_attributes();
  streams_without_command_lookahead();
  memory_and_stream_tokens_agree();
  lexical_categories_and_policy();
  parses_qf_uf_smoke_shape();
  parses_nested_boolean_assertion();
  parses_benchmark_metadata_and_quoted_symbols();
  parses_define_fun_macros();
  parses_and_copies_pathologically_deep_nesting();
  parses_model_commands();
  parses_standard_set_option_forms();
  rejects_malformed_or_unsupported_input();
  return 0;
}
