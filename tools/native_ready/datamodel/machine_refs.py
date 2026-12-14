"""Report absolute DS operand candidates in selected original simulation routines."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
ROUTINES = (
    "movesim", "gotosim", "movecar", "moveplayer", "moveopponent", "initsim",
    "initcar", "doengine", "dohandling", "dosteering", "doshock", "getpinfo",
    "move_on_plane", "findcar", "finishgame", "movehelicopters",
    "update_crash_debris", "move_explode", "init_explode", "gettlistpoint", "getsimdata",
    "mysetseeds", "mygetseeds", "myrandom",
)


def build(image):
    sys.path[:0] = [str(ROOT / "build/python")]
    import capstone

    if capstone.__version__ != "5.0.3":
        raise ValueError("The machine census requires Capstone 5.0.3")
    decoder = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
    decoder.detail = True
    registry = json.loads((ROOT / "layout/names-registry.json").read_bytes())["names"]
    bindings = json.loads((ROOT / "layout/data-symbols.json").read_bytes())
    frame = bindings["frame_load_address"]
    data = {int(a): v["name"] for a, v in registry.items() if v["kind"] == "data"}
    inventory = json.loads((ROOT / "evidence/functions.json").read_bytes())
    if hashlib.sha256(image).hexdigest() != inventory["load_sha256"]:
        raise ValueError("MCGA load image hash differs from the function inventory")
    sys.path.insert(0, str(ROOT / "tools"))
    from function_evidence import apply_reviewed
    apply_reviewed(inventory, image)
    functions = {f["start"]: f for f in inventory["functions"]
                 if f.get("sha256") and f.get("end") is not None}
    reports = []
    for address, entry in sorted(registry.items(), key=lambda row: int(row[0])):
        address = int(address)
        name = entry["name"]
        if entry["kind"] != "code" or name not in ROUTINES:
            continue
        if address not in functions:
            reports.append({"name": name, "address": address, "status": "no_hashed_extent"})
            continue
        function = functions[address]
        chunk = image[address:function["end"]]
        if hashlib.sha256(chunk).hexdigest() != function["sha256"]:
            raise ValueError(f"Unverified original bytes at {address:#x}")
        refs = defaultdict(list)
        unresolved = []
        calls = []
        for instruction in decoder.disasm(chunk, address):
            if instruction.mnemonic in {"call", "lcall"}:
                calls.append([instruction.address, instruction.mnemonic, instruction.op_str])
            if instruction.mnemonic == "lea":
                continue
            for operand in instruction.operands:
                if operand.type != capstone.x86.X86_OP_MEM:
                    continue
                mem = operand.mem
                if mem.base or mem.index or instruction.reg_name(mem.segment) not in (None, "ds"):
                    continue
                target = frame + (mem.disp & 0xFFFF)
                site = [instruction.address, target, operand.size, operand.access]
                if target in data:
                    refs[data[target]].append(site)
                else:
                    unresolved.append(site)
        reports.append({"name": name, "address": address, "status": "decoded",
                        "registered_absolute_references": refs, "other_absolute_operands": unresolved,
                        "call_sites": calls})
    return {"schema": "native-ready-machine-references-v1",
            "access_flags": {"1": "read", "2": "write", "3": "both", "0": "unspecified"},
            "limitations": "Absolute default-DS operands only, before segment dataflow. No indexed accesses, pointer values, or dynamic target resolution. Linear decode does not establish reachability. Some direct operands name a member rather than its enclosing global.",
            "routines": reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, default=ROOT / "build/oracle/load-image.bin")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(build(args.image.read_bytes()), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
