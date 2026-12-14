"""Index FM Towns symbols and reviewed correspondences to MCGA load addresses."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from porting import state_model as prior

CAMPAIGNS = ("d61f3f3", "f95063f")
# Towns flat instruction site paired with the named MCGA routine. The flat
# operand is checked against the symbol table before emitting a mapping.
OPERANDS = {
    "replaybuff": ("g_tdreplay16buf", "movesim", 0xB1C3),
    "rpfxrate": ("g_cvxintvl", "movesim", 0xB1E1),
    "cvx": ("cvxs_a", "movesim", 0xB20B),
    "cv": ("core", "movesim", 0xB212),
    "gabort": ("sigframe", "movesim", 0xB25F),
    "drawmode": ("gm_playmode", "movesim", 0xB288),
    "move_explode": ("update_crash_debris", "movesim", 0xB2C1),
    "staging": ("g_rpl_init", "movesim", 0xB2E2),
    "truckdoor": ("g_sgateopn", "movesim", 0xB2F0),
    "startblockz": ("tagtrk", "movesim", 0xB321),
    "tzsh": ("row_ctr_zs", "movesim", 0xB331),
    "startblockhdg": ("st_hdg", "movesim", 0xB33D),
    "startblockx": ("idxtrk", "movesim", 0xB353),
    "txsh": ("trackctrpos2", "movesim", 0xB363),
    "zerotime": ("elaptm1", "gotosim", 0xB10A),
    "scriptindex": ("tmr2", "gotosim", 0xB1A3),
    "cari": ("simdp7", "getsimdata", 0xE183),
    "winddrag1": ("track04_plyraero", "getsimdata", 0xE191),
    "carname": ("textstr", "getsimdata", 0xE1D7),
    "cari2": ("ophys_7", "getsimdata", 0xE1EF),
    "winddrag2": ("trackdata_05_opp_aerotbl", "getsimdata", 0xE1FD),
    "scarname": ("g_gsnashape_data", "getsimdata", 0xE247),
    "cmps": ("rate_frame", "doengine", 0xBD85),
    "steerval": ("table_lookup", "initsim", 0xAC6D),
    "between": ("frmcs_time", "initsim", 0xAC9E),
    "startblocky": ("g_hillf", "initsim", 0xAD7E),
    "tzs": ("r_zp", "initsim", 0xADBB),
    "penaltytime": ("pen_flag_count", "moveplayer", 0xB3DD),
    "penalty": ("g_penaltytm", "moveplayer", 0xB600),
    "mcx": ("centerpos", "movecar", 0x8F08),
    "mcy": ("veh_position", "movecar", 0x8F13),
    "mcz": ("veh_z", "movecar", 0x8F1E),
    "mcr": ("anglerotate_car", "movecar", 0x8F2A),
    "mcp": ("yrotrotveh", "movecar", 0x8F3C),
    "mch": ("rotxvehicle", "movecar", 0x8F4E),
    "dcar_matrix": ("matrix_transform_view", "movecar", 0x8FCF),
    "pnum": ("pl_i", "getpinfo", 0x1C4A1),
    "wall": ("road_num", "getpinfo", 0x1C4AC),
    "wallhgtt": ("wall_wallelement", "getpinfo", 0x1C4B9),
    "wallhgtb": ("element_min_wall", "getpinfo", 0x1C4C2),
    "grip": ("g_cursurfacekindvalue", "getpinfo", 0x1C4D2),
    "solid": ("test_pln", "getpinfo", 0x1C4DB),
    "pobjy": ("hgthgt", "getpinfo", 0x1C4F3),
    "pobjx": ("x_course_part", "getpinfo", 0x1C546),
    "tfzsh": ("z_ctr_pos", "getpinfo", 0x1C553),
    "pobjz": ("road_elem_ctrz", "getpinfo", 0x1C55B),
    "tzline": ("lnoffsets", "getpinfo", 0x1C564),
    "terrain": ("td15p_9", "getpinfo", 0x1C56F),
    "rtzline": ("gterrtrk", "getpinfo", 0x1C618),
    "trackmatrix": ("td14tb", "getpinfo", 0x1C623),
    "tfzs": ("postable", "getpinfo", 0x1C682),
    "txs": ("xcols", "getpinfo", 0x1C6D7),
    "objtypes": ("trklst", "getpinfo", 0x1C7D1),
    "planes": ("g_planlist", "getpinfo", 0x1E0FB),
    "curplane": ("plncurrptr", "getpinfo", 0x1E101),
    "walls": ("wallrecrecord", "getpinfo", 0x1E14B),
    "wallh": ("wall_facingang", "getpinfo", 0x1E169),
    "wallx": ("wallanchor_x", "getpinfo", 0x1E189),
    "wallz": ("wallanchor_z", "getpinfo", 0x1E18F),
    "oppspeeds": ("opponent_spd_tbl", "doengine", 0xC16E),
    "numtrkcameras": ("trk_sample_count", "movehelicopters", 0x657B),
    "trkcamera": ("trkptrpath", "movehelicopters", 0x6593),
    "numroadblocks": ("g_trackpiecescounter", "findcar", 0xBB90),
    "roadlistp1": ("g_td01_track_filecpy", "findcar", 0xBBB3),
    "roadlistz": ("tdfrompathrow22", "findcar", 0xBC4C),
    "roadlistx": ("g_column_of_trkdata21_pth", "findcar", 0xBC86),
    "roadlistp2": ("trackdata_penalty_related", "findcar", 0xBCC0),
    "roadlistc": ("road_trk", "gettlistpoint", 0xD0E9),
    "roadlistld": ("td_18_ref", "gettlistpoint", 0xD0F9),
    "gs": ("race_stats", "finishgame", 0xDC03),
    "opponentlist": ("td3", "moveopponent", 0x8960),
    "blocklistsign": ("trksign", "movecar", 0xA7F3),
    "rpause": ("inrepflg", "movecar", 0xA34C),
    "car1handle": ("g_player_sound_id", "movecar", 0xA364),
    "car2handle": ("op_eng_sound_id", "movecar", 0xA35B),
    "sfxstat": ("sndpendingstate", "finishgame", 0xDA9F),
    "passed": ("pass_check_flag", "moveeverything", 0x605C),
    "watch": ("popupact", "moveeverything", 0x6261),
    "askfull": ("g_rplbfask", "moveeverything", 0x6271),
    "rndseed": ("randomseeds", "myrandom", 0x24AB4),
}


def at_revision(rev):
    raw = subprocess.check_output(["git", "show", f"{rev}:layout/names-registry.json"], cwd=ROOT, timeout=20)
    return json.loads(raw)["names"]


def source_tokens():
    tokens = set()
    for folder in ("game", "lib", "include"):
        for path in (ROOT / folder).iterdir():
            if path.suffix.lower() not in (".c", ".h", ".asm", ".inc"):
                continue
            body = path.read_text(encoding="ascii")
            if path.suffix.lower() in (".asm", ".inc"):
                body = re.sub(r";[^\n]*", "", body)
            else:
                body = prior.mask_noncode(body)
            tokens.update(re.findall(r"\b[A-Za-z_]\w*\b", body))
    return tokens


def verify_operands(exports, image):
    sys.path.insert(0, str(ROOT / "build/python"))
    import capstone

    decoder = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    decoder.detail = True
    for original, (_, _, site) in OPERANDS.items():
        ins = next(decoder.disasm(image[0x200 + site:0x200 + site + 16], site, 1))
        values = {op.imm if op.type == capstone.x86.X86_OP_IMM else op.mem.disp
                  for op in ins.operands if op.type in (capstone.x86.X86_OP_IMM, capstone.x86.X86_OP_MEM)}
        if exports[original] not in values and (original != "rndseed" or exports[original] + 5 not in values):
            raise ValueError(f"Towns operand at {site:#x} no longer grounds {original}")


def build(towns_path, image_path, proof_path=None):
    rows = json.loads(towns_path.read_bytes())["symbols"]
    exports = {name: address for address, name, _ in rows}
    image = image_path.read_bytes()
    verify_operands(exports, image)
    registry = json.loads((ROOT / "layout/names-registry.json").read_bytes())["names"]
    lookup = {row["name"]: (int(address), row) for address, row in registry.items()}
    for value, row in list(lookup.values()):
        if row.get("source_identifier"):
            lookup.setdefault(row["source_identifier"], (value, row))
    campaign_sites = {}
    for revision in CAMPAIGNS:
        previous, after = at_revision(revision + "^"), at_revision(revision)
        for address, target in after.items():
            name = target["name"]
            if name in exports and previous.get(address, {}).get("name") != name:
                campaign_sites[name] = (revision, int(address))
    proof = {}
    if proof_path is not None:
        proof = {r["new"]: r for r in json.loads(proof_path.read_bytes())["results"]}
    tokens = source_tokens()
    entries = []
    for address, name, segment_tag in rows:
        renamed = OPERANDS.get(name)
        entry = {"original": name, "fmtowns_flat_address": address, "fmtowns_table_tag": segment_tag,
                 "identifier": None, "mcga_load_address": None, "kind": None,
                 "applied_in_source": None, "evidence_class": "UNKNOWN",
                 "status": "unresolved_correspondence"}
        current = renamed[0] if renamed else name
        register = lookup.get(current) or lookup.get(name)
        if register:
            pc_address, metadata = register
            identifier = metadata.get("source_identifier", metadata["name"])
            present = identifier in tokens or "_" + identifier in tokens
            entry.update(identifier=identifier, mcga_load_address=pc_address, kind=metadata["kind"],
                         applied_in_source=present and (identifier == name or identifier == "_" + name) if renamed or present else None)
            if renamed:
                _, routine, town_site = renamed
                entry.update(evidence_class="INFERRED", status="reviewed_operand_correspondence",
                             evidence={"fmtowns_site": town_site, "paired_routine": routine,
                                       "mcga_routine_entry": lookup[routine][0]})
            elif name in campaign_sites and campaign_sites[name][1] == pc_address:
                entry.update(evidence_class="VERIFIED_SOURCE", status="applied_campaign_mapping",
                             evidence={"rename_commit": campaign_sites[name][0]})
            else:
                entry.update(evidence_class="INFERRED", status="exact_spelling_join")
            if renamed and name not in proof:
                entry["matching_trial"] = {"status": "untried"}
            if name in proof:
                record = proof[name]
                entry["matching_trial"] = {key: record[key] for key in ("status", "reason", "failures", "with_names") if key in record}
        entries.append(entry)
    return {"schema": "native-ready-original-names-v1",
            "source": "build/fmtowns/4DDFMT.symbols.json",
            "source_sha256": hashlib.sha256(towns_path.read_bytes()).hexdigest(),
            "exp_sha256": hashlib.sha256(image).hexdigest(),
            "address_convention": "Towns flat addresses and MCGA linear load-image addresses. Towns export rows have the same raw table tag, so unmapped row kinds are unknown.",
            "authority": "A verified campaign mapping has a tracked MCGA rename commit at the same address. An operand correspondence has a checked Towns effective address and a reviewed MCGA use. Exact spelling joins are leads. Other exports remain unpaired.",
            "counts": dict(Counter(e["status"] for e in entries)), "symbols": entries}


def candidate_plan(document):
    return [dict(old=row["identifier"], new=row["original"],
                 kind="global" if row["kind"] == "data" else "function",
                 address=row["mcga_load_address"],
                 **({"owner": "carsim"} if row["kind"] == "code" else {}))
            for row in document["symbols"]
            if row["status"] == "reviewed_operand_correspondence" and not row["applied_in_source"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--towns", type=Path, default=ROOT / "build/fmtowns/4DDFMT.symbols.json")
    parser.add_argument("--exp", type=Path, default=ROOT / "build/fmtowns/4DDFMT.EXP")
    parser.add_argument("--proof", type=Path)
    parser.add_argument("--plan", type=Path, help="write a scratch plan and record preflight failures")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    document = build(args.towns, args.exp, args.proof)
    if args.plan:
        plan = candidate_plan(document)
        args.plan.parent.mkdir(parents=True, exist_ok=True)
        args.plan.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
        import rename
        _, refused = rename.preflight(plan, rename.canonical_files(ROOT))
        reasons = {r["new"]: r["reason"] for r in refused}
        for row in document["symbols"]:
            if row["original"] in reasons:
                row["preflight_reason"] = reasons[row["original"]]
    all_symbols = document.pop("symbols")
    document["unpaired_export_columns"] = ["original", "fmtowns_flat_address", "fmtowns_table_tag"]
    document["unpaired_export_defaults"] = {"identifier": None, "mcga_load_address": None,
                                            "kind": None, "applied_in_source": None}
    mapped = [r for r in all_symbols if r["status"] != "unresolved_correspondence"]
    unpaired = [[r[key] for key in document["unpaired_export_columns"]]
                for r in all_symbols if r["status"] == "unresolved_correspondence"]
    with args.out.open("w", encoding="utf-8", newline="\n") as result:
        result.write(json.dumps(document, indent=2)[:-2] + ',\n  "symbols": [\n')
        result.write(",\n".join("    " + json.dumps(row) for row in mapped))
        result.write('\n  ],\n  "unpaired_exports": [\n')
        result.write(",\n".join("    " + json.dumps(row) for row in unpaired))
        result.write("\n  ]\n}\n")


if __name__ == "__main__":
    main()
