"""Run eight-second contact trials and verify repeated observation hashes."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from . import impact, landing
from .fixtures import BOX, CASES, LANDING, ORIGIN, RATES, SECONDS, SEED, WHEELS


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False)


def stream(rows):
    return ''.join(encode(r)+'\n' for r in rows).encode('ascii')


def check_window(rows, hz):
    if len(rows) != hz*SECONDS or any(r['step'] != i for i, r in enumerate(rows, 1)):
        raise ValueError('incomplete or unordered trial')


def errors(rows, hz, ref):
    check_window(rows, hz)
    check_window(ref, 20)
    common = min(20, hz)
    a = rows[hz//common-1::hz//common]
    b = ref[20//common-1::20//common]
    # Compare during the same fixed interval even if one model lands early.
    pairs = list(zip(a[common:2*common], b[common:2*common], strict=True))
    def metric(deltas):
        return [round(sqrt(sum(v*v for v in deltas)/len(deltas)), 3), max(map(abs, deltas))]
    return dict(y=metric([x['position'][1]-y['position'][1] for x, y in pairs]),
                pitch=metric([x['angles'][1]-y['angles'][1] for x, y in pairs]),
                roll=metric([x['angles'][2]-y['angles'][2] for x, y in pairs]),
                offset=metric([a-b for x, y in pairs for a, b in zip(x['offset'], y['offset'])]))


def spread(rows):
    return [max(values)-min(values) for values in zip(*(r['position'] for r in rows))]


def summarize(case, hz, policy, rows, ref):
    check_window(rows, hz)
    tail = rows[-2*hz:]
    final = rows[-1]
    result = dict(case=case.name, hz=hz, policy=policy,
                  sha256=sha256(stream(rows)).hexdigest(),
                  iterations=[sum(r['iterations'] for r in rows), max(r['iterations'] for r in rows)],
                  draws=sum(r['draws'] for r in rows), end=final['position'], tail_span=spread(tail))
    if case == LANDING:
        def first(key, predicate):
            return [next(r['step'] for r in rows if predicate(r[key][i])) for i in range(4)]
        support = first('heights', lambda h: h <= 0)
        surfaces = first('surface', bool)
        first_hit = rows[min(support)-1]
        strikes = []
        for i, step in enumerate(support):
            hit = rows[step-1]
            v = next(e[2] for e in hit['events'] if e[:2] == ['support', i])
            strikes.append([v, hit['heights'][i], hit['response'][i], hit['offset'][i]])
        peak = max(abs(v) for r in tail for v in r['offset'])
        result.update(surface=surfaces, support=support, strikes=strikes,
                      first_surface_ms=round(min(surfaces)*1000/hz, 4),
                      first_ms=round(min(support)*1000/hz, 4),
                      sound_steps=[r['step'] for r in rows if r['audio'] & 32],
                      first_pose=[first_hit['position'][1], *first_hit['angles'][1:]],
                      first_lifts=first_hit['response'], end_angles=final['angles'],
                      end_offsets=final['offset'], end_fall=final['fall'], tail_peak_offset=peak,
                      tail_entries=sum(h <= 0 < old for a, b in zip(rows[-2*hz-1:], tail)
                                       for old, h in zip(a['heights'], b['heights'])),
                      errors=errors(rows, hz, ref))
    else:
        hit = next(r for r in rows if r['draws'])
        t, d = hit.get('event_time') or [hit['step'], hz]
        other = final['other']['crash'] if 'other' in final else final['other_crash']
        result.update(first_ms=round(t*1000/d, 4), first_step=hit['step'],
                      contacts=[e[0] for r in rows for e in r['events'] if e[0] in ('wall', 'pair')],
                      hit_position=hit['position'], hit_speed=hit['speed'], end_speed=final['speed'],
                      crashes=[final['crash'], other],
                      seed=final['seed'])
    if policy == 'original':
        result['stationary_angle_reads'] = sum(len(r['angle_reads']) for r in rows if not r['speed'])
        if case.parked:
            result['other_iterations'] = sum(r['other']['iterations'] for r in rows)
            result['draws'] += sum(r['other']['draws'] for r in rows)
            result['seed'] = final['other']['seed']
    return result


def keyframes(case, hz, rows):
    """Keep transient original wheel data. Full histories stay in local JSONL."""
    if case == LANDING:
        start = next(r['step'] for r in rows if any(r['surface']))
        end = max(next(r['step'] for r in rows if r['heights'][i] <= 0) for i in range(4))
        window = rows[start-1:end+1]
    else:
        window = rows[:2]
    fields = ('passes', 'heights', 'wheel_y', 'response', 'fall', 'offset', 'surface',
              'position', 'proposed', 'angles', 'events', 'speed', 'latch', 'crash',
              'audio', 'draws', 'seed', 'slip')
    for row in window:
        for actor, record in enumerate([row, row['other']] if case.parked else [row]):
            yield dict(case=case.name, hz=hz, step=row['step'], actor=actor,
                       **{k: record[k] for k in fields})


def rerun(out, label, first, second):
    data = stream(first)
    if data != stream(second):
        raise AssertionError(f'nonrepeatable trace {label}')
    (out/(label+'.jsonl')).write_bytes(data)


def trial(out):
    from .machine import Observer, original
    machine = original()
    originals, candidates, frames = [], [], []
    for case in CASES:
        traces = {}
        for hz in (10, 20):
            rows = list(Observer(machine, case, hz).run())
            rerun(out, f'{case.name}-{hz}-original', rows,
                  list(Observer(machine, case, hz).run()))
            traces[hz] = rows
            frames.extend(keyframes(case, hz, rows))
        for hz, rows in traces.items():
            originals.append(summarize(case, hz, 'original', rows, traces[20]))
        for policy in (landing if case == LANDING else impact).POLICIES:
            for hz in RATES:
                if case == LANDING:
                    rows = list(landing.run(hz, policy))
                    replay = list(landing.run(hz, policy))
                else:
                    rows = list(impact.run(case, hz, policy))
                    replay = list(impact.run(case, hz, policy, reverse=True))
                rerun(out, f'{case.name}-{hz}-{policy}', rows, replay)
                candidates.append(summarize(case, hz, policy, rows, traces[20]))
    return dict(schema='stunts-coupled-contacts-v1',
                evidence=dict(original_keyframes='VERIFIED_MACHINE',
                              original='DERIVED from VERIFIED_MACHINE',
                              candidates='DERIVED from HYPOTHESIS models'),
                original_image_sha256=sha256(machine.oracle.load_image).hexdigest(),
                game_pre_sha256=sha256((machine.oracle.asset_dir/'GAME.PRE').read_bytes()).hexdigest(),
                seconds=SECONDS, control_hz=20, repetitions=2, seed=SEED, center_w=ORIGIN,
                wheels_w=WHEELS, box_w=BOX, inputs=[asdict(c) for c in CASES],
                units=dict(position='P, local XZ', speed='Q8 mph', angles='1024/turn',
                           heights='W', response='P', iterations='player total, peak',
                           first_pose='Y P, pitch, roll at first support',
                           strikes='per wheel at first support: incident fall P/tick, h W, return P, offset P',
                           support='one-based first h<=0 step per wheel',
                           surface='one-based first nonzero surface step per wheel',
                           first_ms='first support or impact since start in ms',
                           end='position P after 8 s', draws='total calls to myrandom',
                           errors='RMS, max absolute vs 20 Hz on (1,2] s',
                           passes='wheel, plane, base W, pre-fall height W, wall, optional shock height W',
                           tail_span='axis ranges P over (6,8] s'),
                original=originals, original_keyframes=frames, candidates=candidates)


def write_summary(path, data):
    lines = []
    for key, value in data.items():
        if isinstance(value, list):
            rendered = '[\n    ' + ',\n    '.join(map(encode, value)) + '\n  ]'
        else:
            rendered = encode(value)
        lines.append(f'  "{key}": {rendered}')
    path.write_text('{\n'+',\n'.join(lines)+'\n}\n', encoding='ascii', newline='\n')


def benchmark():
    """Local Python wall clock, including trace projection and excluding I/O."""
    for hz in RATES:
        for case in CASES[:2]:
            times = []
            for _ in range(5):
                start = perf_counter_ns()
                trial_rows = landing.run(hz, 'clocked') if case == LANDING else impact.run(case, hz, 'batch')
                count = sum(1 for _ in trial_rows)
                times.append((perf_counter_ns()-start)/1e6)
                if count != hz*SECONDS:
                    raise AssertionError('short trial')
            print(case.name, hz, round(median(times), 3), 'ms per trial')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--out', type=Path, help='local directory for summary and complete JSONL traces')
    group.add_argument('--benchmark', action='store_true', help='time candidate loops only')
    args = parser.parse_args()
    if args.benchmark:
        benchmark()
        return
    args.out.mkdir(exist_ok=True, parents=True)
    data = trial(args.out)
    write_summary(args.out/'enhanced-contacts.json', data)
    print(len(data['original']), 'original and', len(data['candidates']),
          'candidate trials reproduced twice')


if __name__ == '__main__':
    main()
