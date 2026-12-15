"""Exercise the displaced copy bounds without proprietary assets."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build/workers/nr-routefix"

PROBE = r"""
#include "port/resource.c"
#include <assert.h>

static unsigned allocation_count;
static uint8_t prior_model[7456], prior_copy[7472];
static uint8_t next_model[3932], next_copy[3952], checkpoints[16];
static uint8_t car_data[1610], opponent[1462], input[993];
static size_t car_extent, prior_extent;

int port_memory_extent(const void *p, size_t *left)
{
    const struct { const uint8_t *base; size_t bytes; } spans[] = {
        { prior_model, prior_extent }, { prior_copy, prior_extent + 16 },
        { next_model, sizeof(next_model) }, { next_copy, sizeof(next_copy) },
        { car_data, car_extent }, { opponent, sizeof(opponent) }
    };
    for (size_t i = 0; i < sizeof(spans) / sizeof(spans[0]); ++i) {
        uintptr_t at = (uintptr_t)p - (uintptr_t)spans[i].base;
        if (at < spans[i].bytes) {
            *left = spans[i].bytes - at;
            return 1;
        }
    }
    return 0;
}

PortMemoryStats port_memory_stats(void)
{
    return (PortMemoryStats){.allocations = allocation_count};
}

static void check(size_t old_size, size_t car_size, unsigned extra_allocations,
                  int opponent_type, int keep)
{
    uint8_t costs[256];
    memset(&s_route_reload, 0, sizeof(s_route_reload));
    allocation_count = 0;
    prior_extent = old_size;
    car_extent = car_size;
    s_classic_packed_archive = prior_model;
    s_classic_packed_bounded = 1;
    port_classic_route_models_loaded(checkpoints, prior_model, prior_copy, 3,
                                     "JAGU", "JAGU");

    memset(prior_copy, 33, sizeof(prior_copy));
    port_classic_route_begin_reload();
    port_classic_route_save_copy(prior_copy);
    prior_copy[1953] = 34;
    port_classic_route_finish_copy(prior_copy);
    memset(prior_copy, 0, sizeof(prior_copy));

    allocation_count += 3;
    s_classic_packed_archive = next_model;
    port_classic_route_models_loaded(checkpoints, next_model, next_copy, opponent_type,
                                     "PMIN", "PMIN");
    s_classic_packed_archive = NULL;
    allocation_count += 1 + extra_allocations;
    port_classic_route_car_data(car_data);
    ++allocation_count;
    port_classic_route_car_data(car_data);

    allocation_count += 2;
    memset(opponent, 11, sizeof(opponent));
    memset(input, 22, sizeof(input));
    input[0] = 2;
    remember_classic_packed_tail(sizeof(opponent), input, sizeof(input));
    s_classic_packed_archive = opponent;
    port_classic_opponent_costs(opponent, opponent + 1422, costs);
    for (unsigned i = 0; i < 40; ++i)
        assert(costs[i] == 11);
    for (unsigned i = 40; i < 99; ++i)
        assert(costs[i] == 22);
    assert(costs[99] == (keep ? 34 : 9));
    for (unsigned i = 100; i < 256; ++i)
        assert(costs[i] == (keep ? 33 : 9));
    port_classic_opponent_costs(opponent, opponent + 1422, costs);
    assert(costs[99] == 9);
    port_classic_route_end_reload();
}

int main(void)
{
    check(sizeof(prior_model), 958, 0, 3, 1);
    check(sizeof(prior_model), 1610, 0, 3, 0);
    check(sizeof(prior_model), 958, 1, 3, 0);
    check(sizeof(prior_model), 958, 0, 0, 0);
    check(256, 958, 0, 3, 0);
    return 0;
}
"""


class RouteHeapOwnership(unittest.TestCase):
    def test_only_a_complete_unwritten_copy_supplies_residual_costs(self):
        mingw = Path("C:/msys64/mingw32/bin/gcc.exe")
        compiler = str(mingw) if mingw.is_file() else shutil.which("gcc")
        if not compiler:
            self.skipTest("requires GCC")
        environment = dict(os.environ)
        environment["PATH"] = os.pathsep.join((str(Path(compiler).resolve().parent),
                                               environment.get("PATH", "")))
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            source = Path(tmp) / "probe.c"
            executable = source.with_suffix(".exe")
            source.write_text(PROBE, newline="\n")
            compile_probe = subprocess.run(
                [compiler, "-O2", "-ffunction-sections", "-fdata-sections", "-fwhole-program",
                 "-DPORT_BUILD", "-I.", "-Iport", str(source), "-Wl,--gc-sections",
                 "-o", str(executable)], cwd=ROOT, env=environment,
                capture_output=True, text=True, timeout=30)
            self.assertEqual(compile_probe.returncode, 0, compile_probe.stdout + compile_probe.stderr)
            subprocess.run([executable], cwd=ROOT, env=environment, check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
