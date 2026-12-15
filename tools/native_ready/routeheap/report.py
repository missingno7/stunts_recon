"""Verify original histories, derive costs and compare the faithful state stream."""
import argparse
import hashlib
import json
import struct

if __package__:
    from .capture import ROOT, WORK, Track, cases, compile_route, prior, region, rows, tape
    from .machine import Machine, guard, search
else:
    from capture import ROOT, WORK, Track, cases, compile_route, prior, region, rows, tape
    from machine import Machine, guard, search
from tools.porting.format_reference import decompress, parse_archive


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def word(data, at=0):
    return struct.unpack_from("<h", data, at)[0]


def modules(init):
    # Only the low, live prefix is relevant. Terminate before the free list.
    for raw, size, segment, status in struct.iter_unpack("<12sHHH", region(init, "modules")):
        if status != 2:
            break
        yield raw.split(b"\0")[0], size, segment


def costs(cycle):
    """Reconstruct the validated OPP3 profiles using only original files and race history."""
    packed = (ROOT / "assets/OPP3.PRE").read_bytes()
    decoded = decompress(packed)[0]
    speed = next(e["start"] for e in parse_archive(decoded)["entries"] if e["name"] == "sped")
    def rounded(n):
        return (n + 15) & ~15
    start = rounded(len(decoded)) + 64 - rounded(len(packed))
    end = start + len(packed)
    length = speed + 256 - end
    source = None
    if cycle in (1, 3):
        model = decompress((ROOT / "assets" / ("ST" + prior(cycle)[:4].decode() + ".P3S")).read_bytes())[0]
        player = decompress((ROOT / "assets/STPMIN.P3S").read_bytes())[0]
        # init_3dcars: one rounded model, then resmem(modsize(model)) with one extra paragraph.
        source = 2 * rounded(len(player)) + 16 + end - rounded(len(model))
        require(0 <= source <= len(model) - length, "tail outside prior copy")
        tail = model[source:source + length]
    elif cycle in (0, 2):
        tail = bytes([9 if cycle == 0 else 0]) * length
    else:
        raise ValueError("unmeasured history")
    return packed, decoded, start, speed, source, decoded[speed:] + packed[len(decoded)-start:] + tail


def branches(table):
    nodes = compile_route(Track.from_bytes(tape("branch")[26:1828])).nodes
    require(len(nodes) == 128 and nodes[9].secondary == 59, "DEFAULT graph")
    paths = []
    for edge in (nodes[9].following, nodes[9].secondary):
        path = list(range(10))
        while edge != 0:
            require(edge is not None and edge not in path, "open route")
            path.append(edge)
            edge = nodes[edge].following
        paths.append(path)
    sums = [sum(table[nodes[i].code] + 1 for i in path) for path in paths]
    return sums, paths[int(sums[1] < sums[0])] + [0, 0, 1]


def branch(records, cycle, native):
    close = [x for x in records if x["name"] == "closeresource"][-1]
    require(close["args"][0] == 0, "archive base")
    segment = close["args"][1]
    packed, decoded, start, speed, source, expected = costs(cycle)
    vle = [x for x in records if x["name"] == "file_decomp_vle"
           and x["args"] == [0, segment + start//16, 0, segment]][-1]
    before = region(vle, "archive")
    after = region(vle, "archive", "after")
    closed = region(close, "archive")
    require(before[start:start+len(packed)] == packed, "packed input")
    require(after[:len(decoded)] == decoded, "decoded output")
    stop = speed + 256
    require(before[len(decoded):stop] == after[len(decoded):stop], "tail changed by decode")
    require(after[:stop] == closed[:stop] and closed[speed:stop] == expected, "cost window")
    inits = [x for x in records if x["name"] == "initsim"]
    if source is not None:
        size, base = next((size, seg) for name, size, seg in modules(inits[-2]) if name == b"car2")
        require((segment-base)*16 + start + len(packed) == source and source+157 <= size*16,
                "previous allocation provenance")
    sums, path = branches(expected)
    td3 = region(inits[-1], "td3")
    require(list(struct.unpack_from(f"<{len(path)}h", td3)) == path, "wrong DOS lap")
    result = dict(archive_segment=segment, previous_model_offset=source, costs_sha256=sha(expected),
                  sums=sums, td3_node10=path[10], lap_nodes=len(path)-3,
                  td3_live_sha256=sha(td3[:len(path)*2]))
    if native:
        table = (native / "costs.bin").read_bytes()
        require(len(table) == 256, "short GDB capture")
        _, selected = branches(table)
        actual = (native / "td3.bin").read_bytes()
        require(list(struct.unpack_from(f"<{len(selected)}h", actual)) == selected, "native lap")
        result.update(native_changed_costs=sum(a != b for a,b in zip(table, expected)),
                      native_td3_node10=selected[10])
    return result


def states(path, native=False):
    key = '"event_type":"state_snapshot"' if native else '"kind":"state"'
    with path.open() as stream:
        return [bytes.fromhex(json.loads(line)["bytes_hex"]) for line in stream if key in line]


def check_graph(init, raw):
    nodes = compile_route(Track.from_bytes(raw[26:1828])).nodes
    require(word(region(init, "g_trackpiecescounter")) == len(nodes), "node count")
    primary, alt, road, cols, rows_ = [region(init, name) for name in ("primary","alt","road","cols","rows")]
    for j, node in enumerate(nodes):
        expected = (node.following if node.following is not None else -1,
                    node.secondary if node.secondary is not None else -1, node.code, *node.cell)
        observed = (word(primary, 2*j), word(alt, 2*j), road[j+1], cols[j+1], rows_[j+1])
        require(expected == observed, f"node {j} differs from DOS")
    return len(nodes)


def measure(folder, native, machine, kind, audio, cycle):
    dos = folder / "dos"
    receipt = json.loads((dos/"receipt.json").read_text())
    for name, key in (("original.jsonl","capture_sha256"), ("boundaries.jsonl","boundary_capture_sha256"),
                      ("input-script.json","script_sha256"), ("assets/CORPUS.RPL","replay_sha256")):
        require(sha((dos/name).read_bytes()) == receipt[key], "changed capture " + name)
    require(receipt["audio"] == audio and receipt["returncode"] == 0 and
            receipt["oracle_lock_sha256"] == sha((ROOT/"layout/oracle.lock.json").read_bytes()),
            "unexpected original receipt")
    records = rows(dos)
    init = [r for r in records if r["name"] == "initsim"]
    track = 0x4577 if audio == "ad15" else 0x4523
    for name, pos in (("g_td01_track_filecpy", 0), ("road_trk", 0x527e),
                      ("g_column_of_trkdata21_pth", 0x64b9), ("tdfrompathrow22", 0x683e)):
        require(region(init[-1], name) == struct.pack("<HH", pos, track), "misbound "+name)
    require((dos / "assets/CORPUS.RPL").read_bytes() == tape(kind), "target tape")
    nodes = check_graph(init[-1], tape(kind))
    start = 8 if cycle else 0
    if cycle:
        check_graph(init[-2], prior(cycle))
        require((dos / "assets/APRIOR.RPL").read_bytes() == prior(cycle) and
                region(init[-2], "globalgamesettings")[:11] == prior(cycle)[:11], "prior tape")
    ss = states(dos / "original.jsonl")
    count = dict(dead=155, row=170, branch=50, drive=650)[kind]
    require(len(ss) == start + count and all(len(x) == 1120 and word(x,320) == j
            for j,x in enumerate(ss[start:],1)), "incomplete DOS epoch")
    ns = states(native / "trace.jsonl", True) if native else None
    dashboard = next(seg for name, size, seg in modules(init[-1]) if name == b"stdaPMIN"
                     and seg <= track+4095 < seg+size)
    data = dict(nodes=nodes, wrap=word(region(init[-1], "wrap")), dashboard_offset=(track-dashboard)*16+65534,
                chht=[word(region(i, "chhtsample")) for i in init], target_steps=count)
    target = [x for x in records if x["order"] > init[-1]["order"]]
    if kind == "dead":
        early = next(x for x in target if x["name"] == "findcar" and x["frame"] == 113)
        data["first_search"] = search(machine, init[-1], early)
        data["mark247_after_first"] = region(early, "mark247", "after")[0]
        if audio == "pc15":
            main = next(seg for name, size, seg in modules(init[-1]) if name == b"main.res")
            at = 0x8240 + 0x2b770 + 0xc5ea + 6428 - main*16
            require(at == 502 and (ROOT/"assets/MAIN.RES").read_bytes()[at] == region(early,"mark6428")[0],
                    "PC15 marker source")
        else:
            require(all(word(region(init[-1], k), 494) == -1 for k in ("primary","alt")) and
                    all(region(init[-1], k)[248] == 0 for k in ("road","cols","rows")), "node 247")
        call = [x for x in target if x["name"] == "findcar" and x["frame"] == 154][-1]
        for name, key in (("roadTail","road"), ("colTail","cols"), ("rowTail","rows")):
            require(region(call,name) == region(init[-1],key)[:1], name)
        require(region(call,"altTail") == region(init[-1],"primary")[-2:] and
                region(call,"wrap") == region(init[-1],"wrap"), "pseudo successor changed")
        data.update(tails=[region(call,k)[0] for k in ("roadTail","colTail","rowTail")] +
                    [word(region(call,"altTail"))], search=search(machine, init[-1], call),
                    zero_distance=search(machine, init[-1], call, True)["distance"],
                    penalty=[word(x,330) for x in ss[-2:]])
    elif kind == "row":
        calls = [x for x in target if x["name"] == "getwpinfo" and x["args"][:2] == [7,29]]
        points = region(calls[0],"points","after")
        require(all(x["result"] == 2 and region(x,"points","after") == points and
                    word(region(x,"chhtsample")) == 0 for x in calls), "changing auxiliary points")
        finish = next(x for x in target if x["name"] == "finishgame")
        data.update(child_first=calls[0]["frame"], child_calls=len(calls),
                    points=list(struct.unpack("<6h", points)), finish=[finish["frame"], *finish["args"]])
    else:
        data.update(branch(records, cycle, native if ns and len(ns) > start else None))
    if native:
        for path in ("assets/CORPUS.RPL", "assets/APRIOR.RPL", "input.json"):
            require((native/path).read_bytes() == (folder/path if path == "input.json" else dos/path).read_bytes(),
                    "different native inputs")
        require(ss[:start] == ns[:start], "different prior epoch")
        if len(ns) == start and cycle == 1:
            data["native_target"] = "prior only"
            if kind == "branch":
                checks = [line.split()[1:] for line in (native/"run.log").read_text().splitlines()
                          if line.startswith("window ")]
                required, free = map(int, checks[-1])
                require(required >= free, "unexplained dialog failure")
                data["window_required_free"] = [required, free]
        else:
            require(len(ss) == len(ns), "short native epoch")
            first = next((i for i in range(start,len(ss)) if ss[i] != ns[i]), len(ss))
            data["native_exact_prefix"] = first-start
            if first < len(ss):
                data["first_difference"] = [
                    dict(frame=word(x,320), opponent_index=word(x,620), steer=word(x,578),
                         position=list(struct.unpack_from("<3i", x,546))) for x in (ss[first],ns[first])]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", default="evidence")
    parser.add_argument("--native", default="native-evidence")
    parser.add_argument("--original-only", action="store_true")
    parser.add_argument("--control", help="include private experiment directory under the worker")
    args = parser.parse_args()
    machine = Machine(ROOT / "assets")
    machine.auxiliary_probe()
    results = {}
    for name, kind, audio, cycle in cases():
        native = None if args.original_only else WORK / args.native / name
        results[name] = measure(WORK / args.captures / name, native, machine, kind, audio, cycle)
    if args.control and not args.original_only:
        name = "drive-ad15-3"
        measured = measure(WORK/args.captures/name, WORK/args.control/name, machine, "drive", "ad15", 3)
        results[name]["private_control"] = {k:v for k,v in measured.items() if k.startswith("native_")}
    packed, decoded, start, speed, _, _ = costs(0)
    print(json.dumps(dict(schema=1, oracle_sha256=sha((ROOT/"layout/oracle.lock.json").read_bytes()),
        observer_sha256=json.loads((WORK/args.captures/"branch-ad15-0/dos/receipt.json").read_text())["dosbox_sha256"],
        opp3=dict(packed_sha256=sha(packed), decoded_sha256=sha(decoded), packed_start=start,
                  packed_end=start+len(packed), decoded_end=len(decoded), sped=speed),
        guards=[guard(machine,n) for n in range(898,901)], cases=results), indent=2))


if __name__ == "__main__":
    main()
