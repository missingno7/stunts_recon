"""Source coverage check. Explicit references only. Review implicit changes by hand."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
TOKENS = re.compile(
    r'\b_?(?:rate_frame|game_framespersec|frm_rate2|frmcs_time|game_frame|g_cvxintvl|'
    r'g_clocks|myrandom|rand|mysetseeds|mygetseeds|game_recordedframes|tmr2|elaptm1)\b',
    re.I,
)
DECLARATION = re.compile(r'^\s*(?:extern )?(?:unsigned short|unsigned|short|U16S|I16S)\s+\w+[,;]')


def audit():
    rows = json.loads((ROOT / 'docs/native-ready/data/timestep-inventory.json').read_text())
    coverage = {}
    for row in rows:
        path, span = row['location'].split(':')
        first, _, last = span.partition('-')
        coverage.setdefault(path, set()).update(range(int(first), int(last or first) + 1))
    gaps = []
    count = files = 0
    for folder in ('game', 'lib'):
        for source in sorted((ROOT / folder).rglob('*')):
            if source.suffix.lower() not in ('.asm', '.c'):
                continue
            files += 1
            path = source.relative_to(ROOT).as_posix()
            for i, line in enumerate(source.read_text(encoding='utf-8').splitlines(), 1):
                line = line.split(';' if source.suffix.lower() == '.asm' else '//')[0]
                if source.suffix.lower() == '.asm' and line.strip().lower().startswith('public '):
                    continue
                if TOKENS.search(line) and not DECLARATION.match(line):
                    count += 1
                    if i not in coverage.get(path, set()):
                        gaps.append(f'{path}:{i} {line.strip()}')
    return files, count, gaps


if __name__ == '__main__':
    files, count, gaps = audit()
    print(f'{files} C/ASM files, {count} matching lines, {len(gaps)} outside cited spans')
    for gap in gaps:
        print(gap)
    raise SystemExit(bool(gaps))
