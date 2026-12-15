"""Causal control for two consecutive same-model pairs. Private build only."""
import argparse
import shutil
import subprocess
import sys

from capture import ROOT, WORK
import native
from report import measure, Machine

# This control applies only to reloads where each race has a matching pair.
# The low-arena origin (immediately after cvx) cancels between races.
PROBE = """
static uint8_t prior_copy[65536];
static size_t prior_start, prior_bytes, opp_start;
void observe_models(const void *player, const void *other, int releasing)
{
    size_t a, b;
    if (!port_memory_extent(player, &a) || !port_memory_extent(other, &b)
        || b > sizeof(prior_copy)) abort();
    a = (a + 15u) & ~15u;
    if (releasing) {
        prior_start = a;
        prior_bytes = b;
        memcpy(prior_copy, other, b);
    } else {
        opp_start = a + ((b + 15u) & ~15u);
    }
}
"""

PROJECT = """
        size_t used = bytes + tail;
        size_t pos = opp_start + (size_t)(speeds - (const uint8_t *)archive) + used;
        if (pos >= prior_start && pos - prior_start < prior_bytes &&
            256u - used <= prior_bytes - (pos - prior_start)) {
            memcpy(costs + used, prior_copy + pos - prior_start, 256u - used);
            fprintf(stderr, "prior copy offset %zu, length %zu\\n", pos - prior_start, 256u - used);
        }
"""


def prepare(dest):
    port = dest / "port"
    shutil.copytree(ROOT/"port", port, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("build.py", "boundary_adapter.py", "dependencies.py"):
        file = port / name
        source = file.read_text(encoding="utf-8").replace("Path(__file__).resolve().parents[1]",
                                                          f"Path({str(ROOT)!r})")
        if name == "build.py":
            source = source.replace('ROOT / "port"', 'Path(__file__).resolve().parent')
        file.write_text(source, encoding="utf-8")
    file = port / "resource.c"
    source = file.read_text(encoding="utf-8")
    start = "void port_classic_opponent_costs("
    end = "memcpy(costs + bytes, s_classic_packed_tail, tail);"
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError("port cost producer changed")
    file.write_text(source.replace(start, PROBE + start).replace(end, end + PROJECT), encoding="utf-8")
    file = port / "classic_parity.py"
    source = file.read_text(encoding="utf-8")
    anchor = '    if unit == "game/race.c":'
    extra = '''
        text = "extern void observe_models(const void *, const void *, int);\\n" + text
        init = "init_3dcars(globalgamesettings.game_playercarid, globalgamesettings.game_opponentcarid);"
        text = replace(text, init, init + "\\n    observe_models(pl_carres_3d, carcopyresourceptr, 0);")
        text = replace(text, "remove_3dcars();",
                       "observe_models(pl_carres_3d, carcopyresourceptr, 1);\\n    remove_3dcars();")
'''
    if source.count(anchor) != 1:
        raise ValueError("race adapter changed")
    file.write_text(source.replace(anchor, anchor + extra), encoding="utf-8")
    subprocess.run([sys.executable, "-B", port/"build.py", "build", "--build-dir", dest/"sdl3"],
                   cwd=ROOT, timeout=300, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="control")
    parser.add_argument("--captures", default="evidence")
    args = parser.parse_args()
    dest = (WORK / args.out).resolve()
    if WORK not in dest.parents:
        parser.error("choose a new directory inside the worker")
    prepare(dest)
    name = "drive-ad15-3"
    native.run(dest/name, "drive", "ad15", 3, True, build=dest/"sdl3")
    result = measure(WORK/args.captures/name, dest/name, Machine(ROOT/"assets"), "drive", "ad15", 3)
    print(result)
    if result["native_changed_costs"] or result["native_exact_prefix"] != 650:
        raise AssertionError("control does not reproduce original drive")
