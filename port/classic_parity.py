"""Explicit native representations of state recovered at DOS object boundaries."""
import re


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"Classic compatibility anchor changed: {old}")
    return text.replace(old, new)


def adapt_classic_limits(unit, text):
    if unit == "game/carsim.c":
        # DS:0688/0689 complete the final steering row in the locked image.
        text, changes = re.subn(
            r"(steerWhlRespTable_10fps\[\]\s*=\s*\{[^}]*)(\n\};)",
            lambda m: m[1].rstrip() + ", -1, 0" + m[2], text, count=1)
        if changes != 1:
            raise ValueError("Missing classic 10 Hz steering table")
        text = replace(text, "void dohandling(struct CARSTATE *car", """\
_Static_assert(offsetof(struct SIMD, simd_unk3) == 0xbeu, "classic water coefficient");
static int16_t classic_slide(const struct SIMD *simd, unsigned surface)
{
    if (surface < 5u) return simd->sliding[surface];
    if (surface == 5u) {
        uint16_t bits = (uint8_t)simd->simd_unk3[0] |
                        ((uint16_t)(uint8_t)simd->simd_unk3[1] << 8);
        return (int16_t)(bits < 0x8000u ? (int32_t)bits : (int32_t)bits - 65536);
    }
    return 0;
}

void dohandling(struct CARSTATE *car""")
        text, changes = re.subn(r"simd->sliding\[car->car_surfaceWhl\[(\d)\]\]",
                                r"classic_slide(simd, (uint8_t)car->car_surfaceWhl[\1])", text)
        if changes != 4:
            raise ValueError("Missing classic wheel sliding coefficients")

        # Keep the original arena allocation and put the extra 10 Hz slots
        # in native-owned storage so they cannot clobber adjacent resources.
        text = replace(text, "void initsim(I16S arg)", """\
extern void port_guest_unwind(const char *);
enum { CLASSIC_SLOTS = 20, NATIVE_SLOTS = 40 };
static struct GAMESTATE extra_checkpoints[NATIVE_SLOTS - CLASSIC_SLOTS];
struct GAMESTATE *port_classic_checkpoint(unsigned index)
{
    if (index >= NATIVE_SLOTS) {
        port_guest_unwind("replay checkpoint index outside storage");
        return 0;
    }
    if (index < CLASSIC_SLOTS) return &cvxs_a[index];
    return &extra_checkpoints[index - CLASSIC_SLOTS];
}

void initsim(I16S arg)""")
        text = replace(text, "i < 20; ++i) {\n\t\t\tcvxs_a[i].game_checkpoint_valid",
                       "i < NATIVE_SLOTS; ++i) {\n\t\t\tport_classic_checkpoint(i)->game_checkpoint_valid")
        text = replace(text, "if (curframe == 20) {\n        --curframe;",
                       "if (curframe >= 12000 / g_cvxintvl) {\n        curframe = 12000 / g_cvxintvl - 1;")
        text = replace(text, "cvxs_a[curframe].game_checkpoint_valid",
                       "port_classic_checkpoint(curframe)->game_checkpoint_valid")
        text = replace(text, "core = cvxs_a[curframe];", "core = *port_classic_checkpoint(curframe);")
        text = replace(text, "cvxs_a[tmp] = core;", "*port_classic_checkpoint(tmp) = core;")
        text = replace(text, "if (mark[mapIdx] != 0) {",
                       "if (mapIdx < 0 || mapIdx >= g_trackpiecescounter || mark[mapIdx] != 0) {")
        text = replace(text, "steerAngle = intatan(waypoint.x, waypoint.z);",
                       "steerAngle = port_intatan_after_matrix(waypoint.x, waypoint.z, tmat, diff.z);")

    if unit == "game/race.c":
        text = ("struct GAMESTATE;\nextern struct GAMESTATE *port_classic_checkpoint(unsigned);\n" +
                replace(text, """\
            cvxs_a[i + 1].game_frame -= 30 * rate_frame;
            cvxs_a[i] = cvxs_a[i + 1];""", """\
            struct GAMESTATE *next = port_classic_checkpoint(i + 1);
            next->game_frame -= 30 * rate_frame;
            *port_classic_checkpoint(i) = *next;"""))
    if unit == "game/render.c":
        text = replace(text, "si = intatan(rot_ofs.x, rot_ofs.z);",
                       "si = port_intatan_after_matrix(rot_ofs.x, rot_ofs.z, car_matrix, offset_v.z);")
    if unit == "game/polygon.c":
        text = replace(text, "return intatan(vec2.x, vec2.z) & ANGLE_TURN_MASK;",
                       "return port_intatan_after_matrix(vec2.x, vec2.z, matptr, vec.z) & ANGLE_TURN_MASK;")
    if unit in ("game/carsim.c", "game/render.c", "game/polygon.c"):
        text = "extern int16_t port_intatan_after_matrix(int16_t, int16_t, const void *, int16_t);\n" + text
    if unit == "lib/audiores.c":
        text = "extern uint16_t port_classic_chht_offset;\n" + replace(
            text, "audio_map_song_instruments(titleres, voice);",
            "audio_map_song_instruments(titleres, voice);\n"
            "        port_classic_chht_offset = chhtsample ? (uint16_t)((uintptr_t)chhtsample - (uintptr_t)voice) : 0;")
    if unit == "game/trkscene.c":
        text = ("extern void port_classic_opponent_costs(const void *, const uint8_t *, uint8_t *);\n"
                "extern uint16_t port_classic_chht_offset;\n" + text)
        text = replace(text, "centerRow = r_zp[row + 1];",
                       "centerRow = row == 29 ? (int16_t)port_classic_chht_offset : r_zp[row + 1];", count=2)
        text = replace(text, '    tbl = (U8  far *)getres(res, "sped");',
                       '    uint8_t route_costs[256];\n'
                       '    tbl = (U8  far *)getres(res, "sped");\n'
                       '    port_classic_opponent_costs(res, tbl, route_costs);')
        text = replace(text, "sum += tbl[(U8 )road_trk[i]] + 1;",
                       "sum += route_costs[(U8)road_trk[i]] + 1;")
    return text
