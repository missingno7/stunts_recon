"""Run independent original/native replay comparisons with bounded DOSBox workers."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from tools.porting import replay_corpus as replay
from tools.porting.original_tick_oracle import capture
from tools.native_ready.coverage.measure import measure


def run_one(path: Path, output: Path, dosbox: Path, port: Path, timeout: float) -> dict:
    info = replay.metadata(path)
    frames = 2 * info['frames']
    ticks = max(10000, frames * 12 + 10000)
    output.mkdir(parents=True, exist_ok=True)
    original = output / 'original'
    native = output / 'port'
    script = output / 'input.json'
    if not script.exists():
        replay.replay_script(script)
    if not original.exists():
        capture(argparse.Namespace(
            output=original, script=script, dosbox=dosbox, ticks=ticks,
            audio='ad15', cycles=30000, timeout=timeout, frames=0, steps=frames,
            boundaries=True, graphics=False, replay=path, no_rasters=True,
            simulation_boundaries=True, allow_partial=True,
        ))
    if not (original / 'reference.json.gz').exists():
        replay.pack(original, info)
    if not native.exists():
        replay.run_port(native, script, path, frames, ticks, timeout, executable=port)
    timing = json.loads((native / 'timing.json').read_text(encoding='utf-8'))
    if timing['executable_sha256'] != replay.sha(port):
        raise ValueError('existing native capture is from a different executable')
    result = replay.compare_reference(original, native)
    (output / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    coverage = measure(path, original, native)
    (output / 'coverage.json').write_text(json.dumps(coverage, indent=2) + '\n', encoding='utf-8')
    replay.pack_port(native)
    summary = {k: result[k] for k in ('complete', 'state_agrees', 'original_steps', 'port_steps',
                                       'agreeing_steps', 'sound_agrees', 'first_difference',
                                       'first_sound_target_difference')}
    return {'replay': info, **summary}


def validate_choices(paths: list[Path]) -> None:
    stems = set()
    hashes = set()
    for path in paths:
        identity = replay.sha(path)
        stem = path.stem.casefold()
        if stem in stems or identity in hashes:
            raise ValueError(f'duplicate output name or replay bytes: {path}')
        stems.add(stem)
        hashes.add(identity)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('replays', type=Path, nargs='+')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--dosbox', type=Path, required=True)
    parser.add_argument('--port-exe', type=Path, required=True)
    parser.add_argument('--jobs', type=int, choices=range(1, 4), default=1)
    parser.add_argument('--timeout', type=float, default=900)
    args = parser.parse_args()
    if not 0 < args.timeout <= 900:
        parser.error('--timeout must be in (0, 900] seconds')
    paths = [path.resolve() for path in args.replays]
    try:
        validate_choices(paths)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if (root / 'summary.json').exists():
        parser.error('summary exists. Use a fresh output directory for another sweep.')
    dosbox = args.dosbox.resolve()
    port = args.port_exe.resolve()
    for required in (dosbox, dosbox.with_name('observer-build.json'), port, replay.ROOT / 'assets/MCGA.HDR'):
        if not required.is_file():
            parser.error(f'missing local prerequisite: {required}')

    def run(path):
        try:
            result = run_one(path, root / path.stem, dosbox, port, args.timeout)
        except Exception as error:
            result = {'name': path.name, 'error': f'{type(error).__name__}: {error}'}
        brief = {key: value for key, value in result.items()
                 if key not in ('first_difference', 'first_sound_target_difference')}
        first = result.get('first_difference')
        if first is not None:
            brief['first_difference'] = {key: first[key] for key in ('step', 'original', 'port')}
        print(json.dumps(brief), flush=True)
        return result

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(run, paths))
    (root / 'summary.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    return int(any(not row.get('state_agrees') or not row.get('sound_agrees') for row in results))


if __name__ == '__main__':
    raise SystemExit(main())
