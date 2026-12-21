"""Count Boolean argument and result sorts separately on the QF_UF snapshot."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path

from check_lra_certificate import parse
from validate_qfuf_models_with_dolmen import command_spans


def inspect(text):
    tags = set()
    for start, end, head in command_spans(text):
        if head[0] == "declare-fun":
            _, _, args, result = parse(text[start:end])
            if "Bool" in args:
                tags.add("boolean_argument")
            if args and result == "Bool":
                tags.add("predicate")
    rest, count = re.subn(r"(?m)^\(declare-sort U 0\)\n", "", text)
    if count == 1 and not re.search(r"\bU\b", rest):
        tags.add("unused_U")
    return sorted(tags)


def main():
    task = int(os.environ["SLURM_ARRAY_TASK_ID"])
    count = int(os.environ["SLURM_ARRAY_TASK_COUNT"])
    folder = Path("signatures") / os.environ["SLURM_ARRAY_JOB_ID"]
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{task}.jsonl").open("x") as stream:
        for rel in Path("inputs.txt").read_text().splitlines()[task::count]:
            data = (Path(sys.argv[1]) / rel).read_bytes()
            row = {
                "path": rel,
                "sha256": hashlib.sha256(data).hexdigest(),
                "tags": inspect(data.decode()),
            }
            print(json.dumps(row), file=stream)


if __name__ == "__main__":
    main()
