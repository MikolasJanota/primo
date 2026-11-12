#!/usr/bin/env python3
"""Insert observation-only boundaries into an isolated, pinned checker worktree.

External implementation is never copied into Primo. Edits only add measurement
calls to existing loop boundaries; public C interfaces supply other observations.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bracket_end(text, start):
    """Locate a brace-balanced loop in the pinned source, ignoring literals/comments."""
    pattern = re.compile(
        r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}]', re.DOTALL
    )
    depth = 0
    for match in pattern.finditer(text, start):
        if match[0] == "{":
            depth += 1
        elif match[0] == "}":
            depth -= 1
            if depth == 0:
                return match.start()
    raise ValueError("unbalanced instrumentation boundary")


def patch_cut_loops(text):
    if "mm_trace_" in text:
        raise ValueError("checker already instrumented")
    additions = []
    for count, phase in (("count", "premise"), ("cut_count", "cut")):
        pattern = rf"for\s*\(size_t i=0;i<c->{count};\+\+i\)\s*\{{"
        matches = list(re.finditer(pattern, text))
        if len(matches) != 1:
            raise ValueError("pinned integer loop changed")
        match = matches[0]
        opening = match.end() - 1
        closing = bracket_end(text, opening)
        additions.extend(
            [
                (opening + 1, f' mm_trace_enter("{phase}",i); '),
                (closing, " mm_trace_leave(); "),
            ]
        )
    for offset, addition in sorted(additions, reverse=True):
        text = text[:offset] + addition + text[offset:]
    return (
        "#include <stddef.h>\nextern void mm_trace_enter(const char *,size_t);\nextern void mm_trace_leave(void);\n"
        + text
    )


def patch_kernel(text):
    if "mm_trace_" in text:
        raise ValueError("checker already instrumented")
    declaration = "bool proof_stream_replay(FILE *f, ThmBody *last) {"
    if text.count(declaration) != 1:
        raise ValueError("pinned replay entry changed")
    start = text.index(declaration)
    end = bracket_end(text, start + len(declaration) - 1)
    body = text[start:end]
    for needle in (
        "  bool have_last = false;",
        "    if (op == PROOF_END)",
        "    if (!ok) return false;",
    ):
        if body.count(needle) != 1:
            raise ValueError("pinned replay loop changed")
    body = body.replace(
        "  bool have_last = false;",
        "  mm_trace_kernel_begin();\n  bool have_last = false;",
    )
    body = body.replace(
        "    if (op == PROOF_END)",
        "    if (op == PROOF_END) mm_trace_kernel_finish();\n    if (op == PROOF_END)",
    )
    # One counter/branch per successful instruction, no per-instruction clock call.
    loop = body.index("for (;;) {") + len("for (;;) ")
    closing = bracket_end(body, loop)
    body = (
        body[:closing]
        + "  if (++mm_trace_position == mm_trace_next) mm_trace_kernel_boundary();\n  "
        + body[closing:]
    )
    header = "#include <stdint.h>\nextern uint64_t mm_trace_position,mm_trace_next;\nextern void mm_trace_kernel_begin(void),mm_trace_kernel_finish(void),mm_trace_kernel_boundary(void);\n"
    return header + text[:start] + body + text[end:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checker", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = {}
    for relative, transform in (
        ("smt/lia-conflicts.c", patch_cut_loops),
        ("proof-stream.c", patch_kernel),
    ):
        path = args.checker / relative
        before = path.read_bytes()
        after = transform(before.decode()).encode()
        path.write_bytes(after)
        report[relative] = {"before_sha256": sha(before), "after_sha256": sha(after)}
    args.report.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
