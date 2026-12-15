"""Read paired sound captures and emit ordered producer and driver witnesses."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path


def load(folder, leaf):
    path = folder / leaf
    if not path.is_file():
        with gzip.open(str(path) + ".gz", "rt", encoding="utf-8") as source:
            return [json.loads(line) for line in source]
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source]


def clock(row):
    return [row["raw_tick"], row["sequence"]]


def driver(row):
    return {key: row.get(key) for key in
            ("entry", "game_frame", "raw_tick", "sequence", "entered_tick", "source",
             "callback_slot", "voice", "chunk", "resource", "arguments_u16", "stack_u16")}


def targets(rows):
    callbacks = Counter(row["raw_tick"] for row in rows
                        if row["kind"] == "callback" and row["ss"] == row["ds"])
    engine_ticks = Counter(row["raw_tick"] for row in rows if row["kind"] == "engine_tick")
    previous = None
    output = []
    for row in rows:
        if row["kind"] != "engine_target":
            continue
        tick = row["raw_tick"]
        if previous != tick:
            start = previous + 1 if previous is not None else 0
            callback_count = sum(callbacks[t] for t in range(start, tick + 1)) if callbacks else None
            engine_ticks_count = sum(engine_ticks[t] for t in range(start, tick + 1))
            previous = tick
        words = row.get("values_u16", row.get("values_u32"))
        output.append(dict(clock=clock(row), frame=row["game_frame"], words=words,
                           callback_count=callback_count, engine_timer_count=engine_ticks_count))
    return output


def selected_driver(rows, bank=None, offset=None):
    for row in rows:
        if row["kind"] != "driver" or row["game_inputmode"] != 1:
            continue
        resource = row["resource"] or {}
        if bank is None or (resource.get("name"), resource.get("offset")) == (bank, offset):
            yield row


def opponent(rows):
    engine = list(selected_driver(rows, "ADENG1.VCE", 270))
    first = next(r for r in rows if r["kind"] == "engine_target")
    starts = [r for r in engine if r["entry"] == 9]
    return dict(targets=targets(rows),
                initialization=[clock(r) for r in rows if r["kind"] == "engine_init"],
                first_race_callback=next((clock(r) for r in rows if r["kind"] == "callback"), None),
                engine_start=[clock(r) for r in rows if r["kind"] == "engine_start"],
                initial_slots=[driver(r) for r in engine
                               if r["raw_tick"] <= first["raw_tick"] + 1],
                starts=[driver(r) for r in starts],
                frame_one_driver_counts=dict(Counter(f"{r['entry']:02x}" for r in selected_driver(rows)
                                                      if r["game_frame"] == 1 and r["scope"] == 2)),
                sequencer_events_in_frame_one=[r for r in rows if r["kind"] == "chunk_event"
                                               and r["game_frame"] == 1])


def crash(rows):
    requests = list(selected_driver(rows, "PCENG1.VCE", 458))
    bind, start = [next(r for r in requests if r["entry"] == entry) for entry in (0x21, 0x09)]
    polls = [r for r in requests if r["entry"] == 0x27]
    release, clear = [next(r for r in requests if r["entry"] == entry) for entry in (0x0C, 0x0F)]
    stream = [r for r in rows if r["kind"] in {"chunk_init", "chunk_event", "chunk_complete"}
              and r["chunk"] == start["chunk"] and r["raw_tick"] in
              {start["raw_tick"] - 1, start["raw_tick"], release["raw_tick"]}]
    target_rows = targets(rows)
    return dict(first_targets=target_rows[:5],
                near_crash_targets=[r for r in target_rows if 352 <= r["frame"] <= 355],
                bind=driver(bind), start=driver(start), first_poll=driver(polls[0]),
                poll_count=len(polls), release=driver(release), clear=driver(clear),
                elapsed_to_release=release["raw_tick"] - start["raw_tick"], stream=stream)


def paired(folder, inspect):
    original = load(folder / "original", "original.jsonl")
    native = load(folder / "port", "sound.jsonl")
    return {"original": inspect(original), "port": inspect(native)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("opponent", type=Path)
    parser.add_argument("crash", type=Path)
    args = parser.parse_args()
    print(json.dumps({"opponent": paired(args.opponent, opponent),
                      "crash": paired(args.crash, crash)}, indent=2))


if __name__ == "__main__":
    main()
