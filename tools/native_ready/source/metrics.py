"""Lexical census of historical source. Individual counts are audit leads."""

import argparse
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from rename import ASM_TOKEN, C_TOKEN

IDENT = r"[A-Za-z_]\w*"
ASM_IDENT = r"[A-Za-z_$@?][\w$@?]*"
DIRECTIVE = re.compile(r"(?m)^[ \t]*#(?:[^\n]*\\\n)*[^\n]*")
CAST = re.compile(
    r"\(\s*(?:(?:(?:const|volatile|signed|unsigned|short|long|int|char|void|"
    r"float|double|I8S?|U8S?|I16S?|U16S?|I32|U32|size_t)\b\s*)+"
    r"|(?:struct|union|enum)\s+" + IDENT + r")\s*"
    r"(?:(?:far|near|huge|FAR|NEAR|HUGE)\b\s*)?(?:\*\s*)*\)"
)
TEMP = re.compile(r"(?:temps?\d*|tmp_?\d*|t\d+|var_\w+)$", re.I)
OFFSET = re.compile(
    r"_?(?:(?:field|sub|byte|word|dword|qword|loc|off|seg|unk|unknown)_[0-9a-f]+"
    r"|(?:unk|unknown)(?:_\w+|\d+)?|(?:byte|word|dword)[0-9a-f]{4,})$", re.I,
)
C_NUMBER = re.compile(r"(0[xX][0-9a-fA-F]+|0[0-7]*|[1-9]\d*)[uUlL]*$")
ASM_NUMBER = re.compile(r"(?<![\w$@?])(?:\d[0-9a-f]*h|[01]+b|[0-7]+[oq]|\d+d?)(?![\w$@?])", re.I)
MARKER = re.compile(
    r"\bLocal view:|\b(?:match(?:ing)?|steer(?:ing)?|keep|order(?:ing)?|OMF|"
    r"COMDEF|EXTDEF|MSC(?:\s+[56](?:\.\d+)?)?|register allocation|branch layout|"
    r"optimization budget|compiler workaround)\b", re.I,
)
KINDS = (
    "gotos", "labels", "local_views", "block_externs", "casts", "temporary_names",
    "offset_names", "magic_numbers", "matching_comment_markers", "register_declarations",
)


@dataclass(frozen=True)
class Finding:
    kind: str
    line: int
    function: str | None
    start: int
    end: int
    text: str


def blank(text):
    return re.sub(r"[^\n]", " ", text)


def mask(text, *, asm=False):
    """Blank comments and quoted literals while retaining source coordinates."""
    comments = []
    if asm:
        # The MASM lexer handles line comments. Mask COMMENT-delimited blocks first.
        def block(match):
            comments.append((match.start(), match[0]))
            return blank(match[0])

        text = re.sub(r"(?ims)^[ \t]*COMMENT[ \t]+(\S).*?\1", block, text)
    parts = []
    for token in (ASM_TOKEN if asm else C_TOKEN).finditer(text):
        value = token[0]
        if value.startswith((";",) if asm else ("/*", "//")):
            comments.append((token.start(), value))
            parts.append(blank(value))
        else:
            parts.append(blank(value) if value.startswith(('"', "'")) or value.lstrip().startswith("#include") else value)
    return "".join(parts), comments


def functions(code):
    """Yield the ordinary C definition form used in reconstructed units."""
    beginning, depth, active = 0, 0, None
    for token in re.finditer(r"[;{}]", code):
        if token[0] == "{":
            if depth == 0:
                prefix = code[beginning:token.start()]
                signature = re.search(r"\b(" + IDENT + r")\s*\([^;{}]*\)\s*$", prefix)
                if signature and "=" not in prefix:
                    active = (signature[1], token.end())
            depth += 1
        elif token[0] == "}":
            depth -= 1
            if depth == 0 and active is not None:
                yield (*active, token.start())
                active, beginning = None, token.end()
        elif depth == 0:
            beginning = token.end()


def census(text, *, asm=False):
    code, comments = mask(text, asm=asm)
    syntax = code if asm else DIRECTIVE.sub(lambda m: blank(m[0]), code)
    if asm:
        spans = [
            (m[1], m.end(1), m.end())
            for m in re.finditer(r"(?ims)^[ \t]*(" + ASM_IDENT + r")[ \t]+PROC\b.*?^[ \t]*\1[ \t]+ENDP\b", code)
        ]
    else:
        spans = list(functions(syntax))
    line_starts = [0, *(m.end() for m in re.finditer("\n", text))]
    function_starts = [s[1] for s in spans]

    def hit(kind, start, end):
        index = bisect_right(function_starts, start) - 1
        function = spans[index][0] if index >= 0 and start < spans[index][2] else None
        return Finding(kind, bisect_right(line_starts, start), function, start, end, text[start:end])

    for offset, comment in comments:
        for marker in MARKER.finditer(comment):
            yield hit("matching_comment_markers", offset + marker.start(), offset + marker.end())
            if marker[0].lower() == "local view:":
                yield hit("local_views", offset + marker.start(), offset + marker.end())

    if asm:
        for match in re.finditer(r"(?im)^[ \t]*(" + ASM_IDENT + r")\s*(?::|\bLABEL\b)", code):
            yield hit("labels", *match.span(1))
        for match in ASM_NUMBER.finditer(code):
            literal = match[0].lower()
            radix = {"h": 16, "b": 2, "o": 8, "q": 8, "d": 10}.get(literal[-1])
            value = int(literal[:-1], radix) if radix else int(literal)
            if value > 1:
                yield hit("magic_numbers", *match.span())
    else:
        labels = r"(?m)(?:^|(?<=[;{}]))[ \t]*(" + IDENT + r")[ \t]*:(?!:)"
        for match in re.finditer(labels, syntax):
            label = hit("labels", *match.span(1))
            if label.function and match[1] not in ("case", "default"):
                yield label
        for match in re.finditer(r"\b(?:goto|extern|register)\b", syntax):
            kind = {"goto": "gotos", "extern": "block_externs", "register": "register_declarations"}[match[0]]
            finding = hit(kind, *match.span())
            if kind != "block_externs" or finding.function is not None:
                yield finding
        for match in CAST.finditer(syntax):
            finding = hit("casts", *match.span())
            before = syntax[max(0, match.start() - 128):match.start()]
            if finding.function and not re.search(r"\bsizeof\s*$", before):
                yield finding
        for match in C_TOKEN.finditer(code):
            number = C_NUMBER.fullmatch(match[0])
            if number and (number[1].lower().lstrip("0") or "0") not in ("0", "1", "x0", "x1"):
                yield hit("magic_numbers", *match.span())

    for match in re.finditer(r"(?<![\w$@?])" + (ASM_IDENT if asm else IDENT), code):
        if TEMP.fullmatch(match[0]):
            yield hit("temporary_names", *match.span())
        if OFFSET.fullmatch(match[0]):
            yield hit("offset_names", *match.span())


def source_paths(root):
    paths = (path for directory in ("game", "lib", "include") for path in (root / directory).iterdir())
    return sorted(path for path in paths if path.is_file() and path.suffix.lower() in {".c", ".h", ".asm", ".inc"})


def measure(root):
    files = {}
    totals = Counter()
    for path in source_paths(root):
        raw = path.read_bytes()
        text = raw.decode("latin-1").replace("\r\n", "\n")
        hits = census(text, asm=path.suffix.lower() in {".asm", ".inc"})
        counts = Counter(hit.kind for hit in hits)
        totals.update(counts)
        files[path.relative_to(root).as_posix()] = {
            "sha256": sha256(raw).hexdigest(),
            "lines": len(text.splitlines()),
            **{kind: counts[kind] for kind in KINDS},
        }
    return {"schema": 1, "totals": {kind: totals[kind] for kind in KINDS}, "files": files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(measure(args.root), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

