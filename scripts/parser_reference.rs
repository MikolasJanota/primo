use blazing_smtlib::lexer::SmtLexer;
use blazing_smtlib::token::{SmtConsume, SmtConsumeFrom, SmtCursor, SmtToken};
use blazing_smtlib::{
    SmtReader, SmtSyntaxChecker, SmtVersion, SmtVersionPostureBuilder, SmtWriteStyle, SmtWriter,
    SmtWriterConfig,
};
use std::ops::ControlFlow;
use std::{
    env, fs,
    io::{self, Write},
    process::ExitCode,
};

// Original diagnostic adapter using the published 0.1.0 token consumer API.
#[derive(Default)]
struct Events {
    output: Vec<u8>,
}
impl SmtConsume for Events {
    type Result = ();
    type Error = String;
    const IS_CONCRETE: bool = false;
}
impl<Z: SmtCursor> SmtConsumeFrom<Z> for Events {
    fn consume(&mut self, cursor: &mut Z) -> Result<ControlFlow<()>, String> {
        while let Some(item) = cursor.next() {
            let token = cursor.syntax(&item);
            let tag = match token {
                SmtToken::ParenOpen => "open",
                SmtToken::ParenClose => "close",
                SmtToken::Numeral(_) => "numeral",
                SmtToken::Decimal(_) => "decimal",
                SmtToken::Hexadecimal(_) => "hex",
                SmtToken::Binary(_) => "binary",
                SmtToken::String(_) => "string",
                SmtToken::Keyword(_) => "keyword",
                SmtToken::Symbol(_) => "symbol",
                SmtToken::Reserved(_) => "reserved",
                SmtToken::EndOfFile => return Ok(ControlFlow::Break(())),
                _ => return Err("unexpected concrete token".into()),
            };
            let mut text = Vec::new();
            token
                .write_smt(&mut text, cursor.version())
                .map_err(|e| format!("{e:?}"))?;
            write!(self.output, "{tag} ").map_err(|e| e.to_string())?;
            for byte in text {
                write!(self.output, "{byte:02x}").map_err(|e| e.to_string())?;
            }
            self.output.push(b'\n');
        }
        Ok(ControlFlow::Continue(()))
    }
}

fn run() -> Result<(), String> {
    let arguments: Vec<String> = env::args().skip(1).collect();
    if arguments.as_slice() == ["--version"] {
        println!("primo-blazing-reference 0.1.0; blazing-smtlib 0.1.0");
        return Ok(());
    }
    if arguments.len() != 3 {
        return Err("expected MODE VERSION INPUT; MODE is syntax, lex or events".into());
    }
    let version = match arguments[1].as_str() {
        "2.0" => SmtVersion::V2_0,
        "2.5" => SmtVersion::V2_5,
        "2.6" => SmtVersion::V2_6,
        "2.7" => SmtVersion::V2_7,
        _ => return Err("unsupported version selector".into()),
    };
    let bytes = fs::read(&arguments[2]).map_err(|error| error.to_string())?;
    match arguments[0].as_str() {
        "syntax" => {
            let posture = SmtVersionPostureBuilder::new()
                .add_allowed(SmtVersion::V2_0)
                .build();
            let mut checker = SmtSyntaxChecker;
            let mut reader = SmtReader::script(&mut checker, posture, version);
            reader
                .read_all(&bytes)
                .map_err(|error| format!("{error:?}"))?;
            println!("valid");
        }
        "events" => {
            let mut lexer = SmtLexer::new(Events::default(), version);
            lexer
                .lex_all(&bytes)
                .map_err(|error| format!("{error:?}"))?;
            io::stdout()
                .write_all(&lexer.consumer().output)
                .map_err(|error| error.to_string())?;
        }
        "lex" => {
            let options = SmtWriterConfig::new(version).with_style(SmtWriteStyle::Line);
            let mut lexer = SmtLexer::new(SmtWriter::new(Vec::new(), options), version);
            lexer
                .lex_all(&bytes)
                .map_err(|error| format!("{error:?}"))?;
            io::stdout()
                .write_all(lexer.consumer().get_ref())
                .map_err(|error| error.to_string())?;
        }
        _ => return Err("unknown mode".into()),
    }
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::from(2)
        }
    }
}
