"""Generate and screen small, conservative C edits against complete pinned OBJs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from textwrap import indent

from .metrics import DIRECTIVE, IDENT, ROOT, TEMP, blank, functions, mask, source_paths
from bounded_process import bounded_run
from slotorder import bucket

SCALAR = r"(?:I8S?|U8S?|I16S?|U16S?|I32|U32|u8|u16|u32|char|short|int|long|unsigned)"
REVIEWED_RENAMES = {
    ("lib/heapsort.c", "shellsort"): ("temp", ("swap_word", "swap_value", "saved_value")),
}
RULES = ("cast", "unused-label", "adjacent-goto", "tail-loop", "unused-local", "inline-return", "rename", "register")


@dataclass(frozen=True)
class Edit:
    rule: str
    function: str
    line: int
    start: int
    end: int
    replacement: str


def propose(path, text):
    code, _ = mask(text)
    code = DIRECTIVE.sub(lambda match: blank(match[0]), code)
    for name, start, end in functions(code):
        body = code[start:end]

        def edit(rule, first, last, replacement):
            absolute = start + first
            return Edit(rule, name, text.count("\n", 0, absolute) + 1, absolute, start + last, replacement)

        # The return conversion is already to this exact scalar type.
        signature_start = code[max(0, start - 500):start]
        signature = re.search(r"\b(" + SCALAR + r")\s+(?:(?:far|FAR)\s+)?" + re.escape(name) + r"\s*\(", signature_start)
        if signature:
            for match in re.finditer(r"\breturn[ \t]+(\([ \t]*" + signature[1] + r"[ \t]*\))", body):
                operand = body[match.end():].lstrip()
                # Without operand parentheses only an identifier followed by ; is safe.
                scalar_return = re.match(IDENT + r"[ \t]*;", operand)
                grouped_return = re.match(r"\((?:[^()]|\([^()]*\))*\)[ \t]*;", operand)
                if scalar_return or grouped_return:
                    yield edit("cast", *match.span(1), "")

        # Restrict syntax-changing label edits to immediately visible control flow.
        if not re.search(r"\b(?:asm|_asm|__asm)\b", body):
            for label in re.finditer(r"(?m)^[ \t]*(" + IDENT + r"):[ \t]*\n", body):
                if label[1] in ("case", "default"):
                    continue
                target = re.compile(r"\bgoto[ \t]+" + label[1] + r"[ \t]*;")
                jumps = list(target.finditer(body))
                if not jumps:
                    first = label.start()
                    previous = re.search(
                        r"(?m)^[ \t]*/\* MSC 5\.10: (?:deleting|removing) this unreferenced loop label changes the object\. \*/\n$"
                        r"|^[ \t]*/\* MSC 5\.10: removing this unused label changes the complete object\. \*/\n$",
                        text[start:start + first],
                    )
                    if previous:
                        first = previous.start()
                    yield edit("unused-label", first, label.end(), "")
                    continue
                prefix = body[:label.start()]
                adjacent = re.search(r"(?m)^([ \t]*)" + target.pattern + r"[ \t]*\n$", prefix)
                if adjacent:
                    # An empty statement preserves the control of a preceding unbraced if.
                    yield edit("adjacent-goto", *adjacent.span(), adjacent[1] + ";\n")
                if len(jumps) != 1 or jumps[0].start() < label.end():
                    continue
                tail = re.search(r"(?m)^([ \t]*)if[ \t]*\(([^{}\n]+)\)[ \t]+" + target.pattern, body[label.end():])
                if not tail:
                    continue
                middle = body[label.end():label.end() + tail.start()]
                if not middle.strip() or re.search(r"[{}:]|\b(?:if|for|while|do|switch|break|continue|goto|return)\b", middle):
                    continue
                if len(jumps) != len(target.findall(tail[0])):
                    continue
                original_middle = text[start + label.end():start + label.end() + tail.start()]
                indentation = "\t" if tail[1].startswith("\t") else "    "
                replacement = tail[1] + "do {\n" + indent(original_middle, indentation)
                replacement += tail[1] + "} while (" + tail[2] + ");"
                yield edit("tail-loop", label.start(), label.end() + tail.end(), replacement)

        declaration = r"(?m)^[ \t]*(?:register[ \t]+)?(" + SCALAR + r")[ \t]+(" + IDENT + r")"
        for local in re.finditer(declaration + r"[ \t]*;[ \t]*\n", body):
            type_name, variable = local.groups()
            if not TEMP.fullmatch(variable):
                continue
            references = list(re.finditer(r"\b" + variable + r"\b", body))
            if len(references) == 1:
                yield edit("unused-local", *local.span(), "")
            if len(references) == 3 and signature and signature[1] == type_name:
                pattern = r"(?m)^([ \t]*)" + variable + r"[ \t]*=[ \t]*(" + IDENT + r"|\d+)[ \t]*;\n"
                pattern += r"[ \t]*return[ \t]+" + variable + r"[ \t]*;"
                assignments = list(re.finditer(pattern, body[local.end():]))
                if len(assignments) == 1:
                    assignment = assignments[0]
                    first = local.end() + assignment.start()
                    last = local.end() + assignment.end()
                    inlined_body = text[start + local.end():start + first] + assignment[1] + "return " + assignment[2] + ";"
                    yield edit("inline-return", local.start(), last, inlined_body)

        reviewed = REVIEWED_RENAMES.get((path, name))
        if reviewed:
            before, alternatives = reviewed
            for after in alternatives:
                if bucket(before) != bucket(after) or re.search(r"\b" + after + r"\b", code):
                    continue
                occurrences = list(re.finditer(r"\b" + before + r"\b", body))
                if occurrences:
                    first, last = occurrences[0].start(), occurrences[-1].end()
                    part = text[start + first:start + last]
                    yield edit("rename", first, last, re.sub(r"\b" + before + r"\b", after, part))
                    break

        for match in re.finditer(r"\bregister[ \t]+", body):
            yield edit("register", *match.span(), "")


def patch(text, edits):
    """Apply edits with baseline offsets and reject overlapping combinations."""
    boundary = len(text)
    for edit in sorted(edits, key=lambda change: change.start, reverse=True):
        if not 0 <= edit.start < edit.end <= boundary:
            raise ValueError(f"Overlapping or invalid edit at {edit.function}:{edit.line}")
        text = text[:edit.start] + edit.replacement + text[edit.end:]
        boundary = edit.start
    return text


def decode(raw):
    return raw.decode("ascii").replace("\r\n", "\n")


def encode(text, baseline):
    if b"\r\n" in baseline:
        if baseline.count(b"\r\n") != baseline.count(b"\n"):
            raise ValueError("Mixed line endings need individual review")
        text = text.replace("\n", "\r\n")
    return text.encode("ascii")


def verify(output, row):
    command = [sys.executable, "tools/promote.py", "--cosmetic", row["source"],
               row["candidate"], "--verify-only"]
    log = output / (row["id"] + ".log")
    for _ in range(3):
        try:
            code = bounded_run(command, cwd=ROOT, env=dict(os.environ), log=log, timeout=75)
        except subprocess.TimeoutExpired:
            code = None
        content = log.read_text(encoding="utf-8", errors="replace")
        if "transaction.SnapshotChanged" not in content:
            break
    accepted = code == 0 and "COSMETIC_VERIFIED_ONLY" in content
    detail = next((line.strip() for line in reversed(content.splitlines()) if line.strip()), "")
    return {**row, "accepted": accepted, "returncode": code, "result": detail, "log": str(log)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rule", choices=RULES, action="append")
    parser.add_argument("--path", action="append", help="Limit to a named canonical C path")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    for path in source_paths(ROOT):
        relative = path.relative_to(ROOT).as_posix()
        if path.suffix != ".c" or (args.path and relative not in args.path):
            continue
        baseline = path.read_bytes()
        text = decode(baseline)
        for edit in propose(relative, text):
            if args.rule and edit.rule not in args.rule:
                continue
            ident = f"{path.stem}-{edit.line:04d}-{edit.start}-{edit.rule}"
            candidate = output / (ident + ".c")
            candidate.write_bytes(encode(patch(text, [edit]), baseline))
            entries.append({"id": ident, "source": relative, "candidate": str(candidate),
                            "baseline_sha256": sha256(baseline).hexdigest(),
                            "edit": asdict(edit)})
    (output / "candidates.json").write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(entries)} candidates", flush=True)
    if args.verify:
        with ThreadPoolExecutor(max_workers=args.jobs) as executor:
            with (output / "results.jsonl").open("w", encoding="utf-8") as results:
                for row in executor.map(lambda row: verify(output, row), entries):
                    results.write(json.dumps(row) + "\n")
                    results.flush()
                    print(row["id"], row["result"], flush=True)


if __name__ == "__main__":
    main()

