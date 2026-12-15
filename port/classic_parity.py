"""Explicit native representations of state recovered at DOS object boundaries."""
import re

from sound_adapter import _function


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"Classic compatibility anchor changed: {old}")
    return text.replace(old, new)


def wheel_scratch(unit, text):
    """Project the observed race callers onto the two movecar angle arrays."""
    if unit == "game/carsim.c":
        text = replace(text, "I16 wheelAngle[4];",
                       "uint16_t *wheelAngle = isOpponent ? port_classic_wheel.opponent : port_classic_wheel.player;")
        text = replace(text, "frwhl_angadjusted = wheelAngle[w];",
                       "frwhl_angadjusted = port_game_s16_from_u16(wheelAngle[w]);", count=3)
        text = replace(text, "if (arg != -3) {\n\t\tinitworld();",
                       "port_classic_wheel = (PortClassicWheel){0};\n"
                       "\tif (arg != -3) {\n\t\tinitworld();")
        text = replace(text, "prev->lz = curWhl->lz;", """\
prev->lz = curWhl->lz;
        /* Opponent oldWhls at BP-176h overlaps the player's four words
           at +22h. Capture the original positions before movement. */
        if (isOpponent && w == 3) {
            uint16_t *words = port_classic_wheel.player;
            words[0] = (uint16_t)((uint32_t)oldWhls[2].lz >> 16);
            words[1] = (uint16_t)prev->lx;
            words[2] = (uint16_t)((uint32_t)prev->lx >> 16);
            words[3] = (uint16_t)prev->ly;
        }""")
        for store in ("localPlane = plane->plane_rotation;",
                      "xformy(&localPlane, -wall_facingang - ANGLE_QUARTER_TURN);"):
            text = replace(text, store, store + """
            port_classic_plane(isOpponent, localPlane.vals);""")
    elif unit == "game/render.c":
        text = replace(text, "\ndraw_done:", """
draw_done:
    port_classic_begin_world(PLATFORM_SCREEN_WIDTH_PIXELS, bank, cam_elev, view_rot_x);""")
        text = replace(text, "\n\tDRAW_OBJECTS();",
                       "\n\tDRAW_OBJECTS();\n    port_classic_wheel.world_width = 0;")
        text = replace(text, "rc.top = tparr[5].top;", """rc.top = tparr[5].top;
                /* drawhorizon stores rc.top at CA60 (0C7AD). */
                if (port_classic_wheel.world_width)
                    port_classic_wheel.opponent[3] = (uint16_t)rc.top;""")
        text = _function(text, "crack", lambda body: replace(
            body, "    return &game_rect_txt_in;", """    if (statemgmtcpy && total_lines > 0) {
        /* getres normalizes the payload's far offset to its low nibble. */
        port_classic_crack_record(&port_classic_wheel, start_point.x, start_point.y + top,
                                  crack_end.x, crack_end.y + top, total_lines - 1,
                                  ((uintptr_t)crak_shape - (uintptr_t)gamerptrs) & 15u);
    }
    return &game_rect_txt_in;"""))
    elif unit == "game/polygon.c":
        anchor = "switch (material_patlistptr_copy[materialIndex]) {"
        text = replace(text, anchor, """\
port_classic_polygon((uint16_t)((uintptr_t)info - (uintptr_t)polyinfoptr +
                                 POLYINFO_RECORD_PREFIX_BYTES + 4u * pointCount),
                                 material_patlistptr_copy[materialIndex],
                                 matpatlistcopypointer2, materialIndex);
            """ + anchor)
    else:
        return text
    return "#include <classic_wheel.h>\n" + text


def adapt_classic_limits(unit, text):
    text = wheel_scratch(unit, text)
    if unit == "game/carsim.c":
        # moveopponent load 19406..19444: the speed and both wrapped
        # thresholds are unsigned words, including when AH has bit 7 set.
        text = replace(text, "I16 spdLimit;", "uint16_t spdLimit;")
        text = replace(text, "core.game_opponent_speed_limit << Q8_FRACTION_BITS",
                       "(uint16_t)((uint8_t)core.game_opponent_speed_limit << Q8_FRACTION_BITS)")
        text = replace(text, "spdLimit - CAR_SPEED_Q8_ONE_MPH > core.opponentstate.car_speed",
                       "(uint16_t)(spdLimit - CAR_SPEED_Q8_ONE_MPH) > (uint16_t)core.opponentstate.car_speed")
        text = replace(text, "spdLimit + CAR_SPEED_Q8_THREE_MPH < core.opponentstate.car_speed",
                       "(uint16_t)(spdLimit + CAR_SPEED_Q8_THREE_MPH) < (uint16_t)core.opponentstate.car_speed")
        # On the fifth wall pass (load 0x5145), movecar can use heights
        # never reached at 0x56f9. The airborne path leaves calcrpm's first
        # three arguments (0x7f54..0x7f5d) and dohandling's saved SI (0x7fdd).
        # Preserve these as transient call data, overwritten for each car.
        text = "static int16_t classic_rpm_arg;\n" + text
        text = replace(text, "carState->car_currpm = calcrpm(",
                       "classic_rpm_arg = port_game_s16_from_u16(carState->car_currpm);\n"
                       "    carState->car_currpm = calcrpm(")
        text = replace(text, "I16 whlHgts[4];", """\
I16 whlHgts[4] = {0, 0, 0, UI_FILENAME_BACKUP_BYTES};
    /* Normal race loop inherits SI from main's filename copy. A checkpoint
       step replaces SI with its slot (0x703b). */
    if (g_cvxintvl > 0 && (core.game_frame - 1) % g_cvxintvl == 0)
        whlHgts[3] = (core.game_frame - 1) / g_cvxintvl;
    if (activeCarState->car_sumSurfAllWheels == 0) {
        whlHgts[0] = classic_rpm_arg;
        whlHgts[1] = port_game_s16_from_u16(activeCarState->car_speed);
        whlHgts[2] = port_game_s16_from_u16(activeCarState->car_gearratio);
    } else {
        /* Ordinary ground contact pushes twice grip at 0x809f. */
        whlHgts[1] = port_game_s16_from_u16((uint16_t)(activeCarSetup->grip * 2));
    }""")
        # doshock triples in AX, then shifts the signed low word (0x8771).
        text = replace(text, "(value * 3) >> 2", "port_game_mul_sar16(value, 3, 2)")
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
        # findcar: mark[-1] aliases the high byte of BP-5a4. Initially
        # zero for a valid column (0x7832), set on visit or pop (0x78e9).
        # If the search advances from node -1, FAR word indexing wraps
        # within the original trakdata segment to offset fffe.
        # No predecessor bytes are defined for a primary table alone.
        text = replace(text, "U8  mark[901];", """\
U8 mark[901];
    U8 missing_route_context = !trackdata_penalty_related || !g_column_of_trkdata21_pth ||
                               !g_tdreplay16buf || !coursedataappend_address;
    U8 end_seen = missing_route_context;""")
        text = replace(text, "cur < g_trackpiecescounter; cur++)\n            mark[cur]",
                       "cur < g_trackpiecescounter && cur < 901; cur++)\n            mark[cur]")
        text = replace(text, "mapIdx = g_td01_track_filecpy[cur];", """\
if (cur == -1 && !missing_route_context)
                mapIdx = port_classic_route_wrap;
            else if (g_td01_track_filecpy && cur >= 0 && cur < g_trackpiecescounter && cur < 901)
                mapIdx = g_td01_track_filecpy[cur];
            else
                mapIdx = -2;""")
        text = replace(text, "if (mark[mapIdx] != 0) {",
                       "if (mapIdx == -1 ? end_seen : "
                       "(mapIdx < 0 || mapIdx >= g_trackpiecescounter || mapIdx >= 901 || mark[mapIdx] != 0)) {")
        text = replace(text, "searchDepth--;", "end_seen = 1;\n                    searchDepth--;")
        text = replace(text, "mark[mapIdx] = 1;",
                       "if (mapIdx == -1) end_seen = 1; else mark[mapIdx] = 1;")
        # The -1 entries below are in-bounds tails of adjacent trakdata
        # spans, in game/frontend.c:main allocation order.
        text = replace(text, "tdfrompathrow22[mapIdx]",
                       "(mapIdx == -1 ? g_column_of_trkdata21_pth[900] : tdfrompathrow22[mapIdx])")
        text = replace(text, "road_trk[mapIdx]",
                       "(mapIdx == -1 ? g_tdreplay16buf[11999] : road_trk[mapIdx])")
        text = replace(text, "g_column_of_trkdata21_pth[mapIdx]",
                       "(mapIdx == -1 ? coursedataappend_address[0x7ab] : g_column_of_trkdata21_pth[mapIdx])")
        text = replace(text, "trackdata_penalty_related[cur]",
                       "(cur == -1 ? g_td01_track_filecpy[900] : trackdata_penalty_related[cur])", count=2)
        text = replace(text, "if (nextPiece != -1) {\n                previousDistance",
                       "if (nextPiece != -1 && searchDepth < 128) {\n                previousDistance")
        # A matched pseudo-node can be returned by findcar. The player
        # controller has no bounded route or waypoint entry for that index.
        text = replace(text, "height = findcar(&tile_index, &penalty_ctr);", """\
height = findcar(&tile_index, &penalty_ctr);
    if (height != 0 && tile_index == -1) {
        tile_index = core.game_player_route_anchor;
        penalty_ctr = -2;
    }""")
        text = replace(text, "steerAngle = intatan(waypoint.x, waypoint.z);",
                       "steerAngle = port_intatan_after_matrix(waypoint.x, waypoint.z, tmat, diff.z);")
        text = "#include <classic_route.h>\n" + text

    if unit == "game/race.c":
        text = replace(text, "I16 loadgamefiles(void) {\n\tvoid far* carresptr;\n\tI32 mem_limit;",
                       "I16 loadgamefiles(void) {\n\tvoid far* carresptr;\n\tI32 mem_limit;\n"
                       "\tport_classic_route_wrap = 0;")
        init_cars = "init_3dcars(globalgamesettings.game_playercarid, globalgamesettings.game_opponentcarid);"
        text = replace(text, init_cars, init_cars + """
    port_classic_route_models_loaded(cvxs_a, pl_carres_3d, carcopyresourceptr,
        globalgamesettings.game_opponenttype, globalgamesettings.game_playercarid,
        globalgamesettings.game_opponentcarid);""")
        sim_archive = "carresptr = openresource(aCarcoun);"
        text = replace(text, sim_archive, sim_archive + "\n        port_classic_route_car_data(carresptr);", count=2)
        text = replace(text, "remove_3dcars();",
                       "port_classic_route_save_copy(carcopyresourceptr);\n    remove_3dcars();")
        text = replace(text, "    opponentcompile();\n                            }",
                       "    port_classic_route_in_place();\n                                opponentcompile();\n                            }")
        text = replace(text, "removegamefiles();\n                            loadgamefiles();",
                       "port_classic_route_begin_reload();\n                            removegamefiles();\n"
                       "                            loadgamefiles();\n                            port_classic_route_end_reload();")
        text = "#include <classic_route.h>\n" + replace(text,
            "stdbres = myload(2, aStdbxxxx);", """\
stdbres = myload(2, aStdbxxxx);
        /* Original low-arena order, independent of host heap placement. */
        const PortClassicRouteResource route_resources[] = {
            {g_td01_track_filecpy, 0}, {cvxs_a, 0},
            {pl_carres_3d, 0}, {carcopyresourceptr, 0},
            {eng1resourceptr, 1}, {engdata, 1}, {fntled_res, 1},
            {stdares, 0}, {stdbres, 0}
        };
        port_classic_route_setup(route_resources,
                                 sizeof(route_resources) / sizeof(route_resources[0]));""")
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
        text = replace(_function(text, "audio_map_song_tracks", lambda _: ""),
                       "void FAR audio_map_song_tracks(U8 FAR *song)\n{}",
                       '#include <classic_song_tracks.inc>')
        text = "extern uint16_t port_classic_chht_offset;\n" + replace(
            text, "audio_map_song_instruments(titleres, voice);",
            "audio_map_song_instruments(titleres, voice);\n"
            "        port_classic_chht_offset = chhtsample ? (uint16_t)((uintptr_t)chhtsample - (uintptr_t)voice) : 0;")
    if unit == "game/trkscene.c":
        text = ("#include <classic_route.h>\n"
                "extern uint16_t port_classic_chht_offset;\n" + text)
        text = replace(text, "purgememory(carcopyresourceptr);",
                       "port_classic_route_finish_copy(carcopyresourceptr);\n        purgememory(carcopyresourceptr);")
        text = replace(text, "centerRow = r_zp[row + 1];",
                       "centerRow = row == 29 ? (int16_t)port_classic_chht_offset : r_zp[row + 1];", count=2)
        text = replace(text, '    tbl = (U8  far *)getres(res, "sped");',
                       '    uint8_t route_costs[256];\n'
                       '    tbl = (U8  far *)getres(res, "sped");\n'
                       '    port_classic_opponent_costs(res, tbl, route_costs);')
        text, count = re.subn(r"sum \+= tbl\[(?:\(U8 \))?road_trk\[i\]\] \+ 1;",
                              "sum += route_costs[(U8)road_trk[i]] + 1;", text)
        if count != 1:
            raise ValueError("Classic compatibility anchor changed: opponent route cost")
    return text
