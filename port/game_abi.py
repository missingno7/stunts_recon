"""Port-only adapters for original DOS call and storage conventions."""
import re


def adapt_scene_table_indices(source: str) -> str:
    """Resolve recovered track-object indices across the separate native tables."""
    if __package__:
        from .render.scene_table_adapter import adapt_scene_table_indices as adapt
    else:
        from render.scene_table_adapter import adapt_scene_table_indices as adapt
    return adapt(source)


def adapt_word_sentinels(source: str, unit: str) -> str:
    """Retain equality with the DOS unsigned-int literal 0xffff.

    MSC's 16-bit unsigned literal compares the word bits. A signed short
    instead promotes to signed int32 on the host, where -1 != 65535.
    """
    anchors = {
        "render.c": ("carHeadingData == INTRO_CAR_HEADING_UNSET", 1),
        "trkscene.c": ("g_td01_track_filecpy[prev_path] == 0xffff", 2),
    }
    if unit not in anchors:
        return source
    expression, count = anchors[unit]
    if source.count(expression) != count:
        raise ValueError(f"Expected {count} DOS word sentinel comparisons in {unit}")
    left, right = expression.split(" == ")
    return source.replace(expression, f"(uint16_t){left} == (uint16_t)({right})")


def adapt_renderer_word_arithmetic(source: str) -> str:
    """Keep the renderer's signed comparison after SHL CX,1 at 86103/86126."""
    definition = re.search(r"(?:unsigned|U16) ADD_OBJECT_TO_BUFFER\([^\n]*\)\s*\{", source)
    if definition is None:
        raise ValueError("Could not locate the renderer definition")
    start = definition.start()
    end = source.index("\n}", start) + 2
    body = source[start:end]
    if body.count("ts->unk * 2") != 2:
        raise ValueError("Expected two renderer word-doubling anchors")
    body = body.replace("ts->unk * 2", "port_renderer_double_word(ts->unk)")
    helper = '''/* PORT_BUILD: locked SHL CX,1 before signed culling comparisons. */
static int16_t port_renderer_double_word(int16_t value)
{
    uint16_t bits = (uint16_t)((uint16_t)value * 2u);
    return (int16_t)(bits < 0x8000u ? (int32_t)bits : (int32_t)bits - 0x10000);
}

'''
    return source[:start] + helper + body + source[end:]


def adapt_preview_word_arithmetic(source: str) -> str:
    """Retain the preview's SUB AX / SAR AX coordinate calculations."""
    definition = re.search(r"void drawblimpworld\(void\)\s*\{", source)
    if definition is None:
        raise ValueError("Could not locate the preview definition")
    start = definition.start()
    end = source.index("\n}", start) + 2
    body = source[start:end]
    pattern = (r"\(([^\n;]+?) - (camera_pos_[xyz])\) >> 1"
               r"|\(-camera_pos_y\) >> 1")

    def replace(match):
        coordinate = match.group(1) if match.group(1) else "0"
        camera = match.group(2) if match.group(2) else "camera_pos_y"
        return f"port_preview_coord_half({coordinate}, {camera})"

    body, count = re.subn(pattern, replace, body)
    if count != 9:
        raise ValueError(f"Expected nine preview word-delta anchors, found {count}")
    helper = '''/* PORT_BUILD: locked preview SUB AX followed by SAR AX,1. */
static int16_t port_preview_coord_half(int16_t coordinate, int16_t camera)
{
    uint16_t bits = (uint16_t)((uint16_t)coordinate - (uint16_t)camera);
    int32_t delta = bits < 0x8000u ? (int32_t)bits : (int32_t)bits - 0x10000;
    if (delta >= 0)
        return (int16_t)(delta / 2);
    return (int16_t)(-((-delta + 1) / 2));
}

'''
    return source[:start] + helper + body + source[end:]


def route_audio_vectors(source: str) -> str:
    """Replace entire casted far-call expressions with typed host entries.

    A DOS driver asset is data on the host. Parse balanced parentheses so
    multi-line function-pointer signatures cannot leave a raw executable call.
    """
    code = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|/\*.*?\*/|//[^\n]*',
                  lambda m: re.sub(r'[^\n]', ' ', m[0]), source, flags=re.S)
    offsets = {m[1]: int(m[2], 0) for m in re.finditer(
        r'(?m)^\s*#define\s+((?:AUDIO_DRIVER_ENTRY_|AUD_DRV_ENTRY_)\w+)\s+(0[xX][0-9a-fA-F]+|[0-9]+)\b', code)}
    stack = []
    pairs = {}
    for pos, ch in enumerate(code):
        if ch == "(":
            stack.append(pos)
        elif ch == ")" and stack:
            pairs[pos] = stack.pop()
    edits = []
    for match in re.finditer(r"\baudiodriverbinary\b", code):
        for close, start in pairs.items():
            if not start < match.start() < close:
                continue
            end = close + 1
            while end < len(code) and code[end].isspace():
                end += 1
            if end == len(code) or code[end] != "(" or not code[start:close].startswith("(("):
                continue
            tail = re.fullmatch(r"\s*(?:\+\s*(0[xX][0-9a-fA-F]+|[0-9]+|[A-Za-z_]\w*))?\s*\)*\s*",
                                code[match.end():close])
            if tail is None:
                raise ValueError("Unresolved DOS audio vector expression")
            token = tail[1]
            if token is None:
                offset = 0
            elif token in offsets:
                offset = offsets[token]
            else:
                try:
                    offset = int(token, 0)
                except ValueError:
                    raise ValueError(f"Unresolved DOS audio vector {token}") from None
            if offset not in {0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36, 39, 48, 57, 63, 66}:
                raise ValueError(f"Unresolved DOS audio vector {offset:#x}")
            edits.append((start, end, f"port_audio_driver_{offset:02x}"))
            break
    for start, end, replacement in reversed(edits):
        source = source[:start] + replacement + source[end:]
    return source


def adapt_aggregate_views(source: str) -> str:
    """Make packed audio records agree while retaining native host pointers."""
    def adapt(match):
        body = match.group(2)
        name = match.group(1)
        if name == "AUDIOVOICE":
            body = body.replace("I32 sample_data;", "I8 FAR *sample_data;")
            body = body.replace("I16 owner_chunk;", "struct AUDIOCHUNK *owner_chunk;")
        elif name == "AUDIOCHUNK":
            body = body.replace("I32 sample_data;", "I8 FAR *sample_data;")
            body = body.replace("I32 end_callback;", "void (FAR *end_callback)(I16);")
        return "#pragma pack(push, 1)\nstruct " + name + " {" + body + "};\n#pragma pack(pop)"
    source = re.sub(r"#pragma pack\(push, [12]\)\s*struct (AUDIOCHUNK|AUDIOVOICE|AudioChunk|AudioVoice) \{(.*?)\};\s*#pragma pack\(pop\)", adapt, source, flags=re.S)
    # scene2/scene3 use this producer view but the renderer consumes them as
    # TRACKOBJECT. Its first word is the near info pointer (zero in these
    # tables), so widening the consumer alone changes array stride and reads
    # the middle of a neighbouring shape pointer.
    source = source.replace("unsigned short opaque_first_word;", "void *opaque_first_word;")
    source = re.sub(r"(?m)(?<!#pragma pack\(push, 2\)\n)^struct scene_shape \{(.*?)\};",
                    r"#pragma pack(push, 2)\nstruct scene_shape {\1};\n#pragma pack(pop)",
                    source, flags=re.S)
    # The track-info link overlays two opponent bytes with a DOS near offset.
    # Widening that union member shifts this consumer past the producer's
    # 16-byte native records. Resolve the near offset at its use boundary.
    source = source.replace(
        "union { I16S *dataPointer; struct TRKOBJINFO_LINK_BYTES opponentFlags; } link;",
        "union { U16S dataPointer; struct TRKOBJINFO_LINK_BYTES opponentFlags; } link;")
    return source


def adapt_polygon_storage(source: str) -> str:
    """Preserve the DOS list-head word following its 400 link words."""
    old = "static I16 poly_link_list[POLYINFO_CAPACITY];"
    marker = "static I16 polyinfo_reset_marker;"
    if source.count(old) != 1 or source.count(marker) != 1:
        raise ValueError("Could not locate polygon list sentinel storage")
    return source.replace(old, "static I16 poly_link_list[POLYINFO_CAPACITY + 1];").replace(
        marker, "#define polyinfo_reset_marker poly_link_list[POLYINFO_CAPACITY]")


def adapt_wheel_update_inputs(source: str) -> str:
    """Replace reads spanning separate DOS globals with explicit native input.

    wheel_update consumes 24 VECTORs and six origin words. The DOS caller
    passes the first of four adjacent six-VECTOR globals and the first of
    two adjacent VECTOR origins. Native global allocation has no such order
    or adjacency contract (and the current GCC adds padding to both groups).
    """
    signature = ("void settires(struct VECTOR far *out, I16 angle,\n"
                 "              I16S *base, I16S *last_angle_and_y,\n"
                 "              struct VECTOR *source, I16S *origin)\n{")
    if source.count(signature) != 1:
        raise ValueError("Could not locate the wheel-update input boundary")
    division = "y = base[j] / WORLD_COORDINATE_SCALE_I16;"
    if source.count(division) != 1:
        raise ValueError("Could not locate the wheel-height word division")
    source = source.replace(division, "y = port_wheel_height_div64(base[j]);", 1)
    helper = '''/* Locked 67226..67238: CWD/XOR/SUB/SAR/XOR/SUB. MSC's word
   absolute value wraps for -32768, so that input yields +512, not -512. */
static I16S port_wheel_height_div64(I16S value)
{
    U16 sign = value < 0 ? 0xffffu : 0u;
    U16 magnitude = (U16)(((U16)value ^ sign) - sign);
    U16 shifted = (U16)((magnitude >> 6) |
                         ((magnitude & 0x8000u) ? 0xfc00u : 0u));
    return (I16S)((shifted ^ sign) - sign);
}

'''
    staged = '''
    /* PORT_BUILD: locked source spans pts_set..car_dvecs / veco..veh_od;
       origin spans pos_pt..ancv2 / ctrmesh..g_op_carvector2. */
    struct VECTOR port_wheel_source[24];
    I16S port_wheel_origin[6];
    if (source == pts_set || source == veco) {
        struct VECTOR *groups[4];
        int player = source == pts_set;
        groups[0] = source;
        groups[1] = player ? secondveccar : secondoveh;
        groups[2] = player ? veccar : opponent_pointc;
        groups[3] = player ? car_dvecs : veh_od;
        for (int group = 0; group < 4; ++group)
            for (int vertex = 0; vertex < 6; ++vertex)
                port_wheel_source[group * 6 + vertex] = groups[group][vertex];
        source = port_wheel_source;
    }
    if (origin == (I16S *)&pos_pt || origin == (I16S *)&ctrmesh) {
        int player = origin == (I16S *)&pos_pt;
        struct VECTOR first = player ? pos_pt : ctrmesh;
        struct VECTOR second = player ? ancv2 : g_op_carvector2;
        port_wheel_origin[0] = first.x;
        port_wheel_origin[1] = first.y;
        port_wheel_origin[2] = first.z;
        port_wheel_origin[3] = second.x;
        port_wheel_origin[4] = second.y;
        port_wheel_origin[5] = second.z;
        origin = port_wheel_origin;
    }
'''
    return source.replace(signature, helper + signature + staged, 1)


def adapt_result_track_comparison(text):
    """Locked evaluation +398d compares bytes, without signed-char promotion."""
    old='trackFile[i] != td14tb[i]'
    if text.count(old)!=1:raise ValueError('missing result track-byte comparison')
    return ('/* PORT_BUILD: locked load 399d CMP ES:[BX+DI],AL. */\n'
            'static int port_track_byte_equal(char left, uint8_t right) {\n'
            '    return (uint8_t)left == right;\n}\n' +
            text.replace(old,'!port_track_byte_equal(trackFile[i], td14tb[i])'))


def adapt_highscore_dialog_alias(text):
    """addhighs passes one two-word marker result at SS:BP-3Ch/-3Ah."""
    try:from .sound_adapter import _function
    except ImportError:from sound_adapter import _function
    def edit(body):
        declaration='    I16 dialogX;\n    I16 dialogY;'
        if body.count(declaration)!=1:raise ValueError('missing highscore marker locals')
        body=body.replace(declaration,'    I16 port_dialog_xy[2];')
        body=re.sub(r'\bdialogY\b','port_dialog_xy[0]',body)
        return re.sub(r'\bdialogX\b','port_dialog_xy[1]',body)
    return _function(text,'addhighs',edit)


def host_view_contracts(source: str) -> str:
    """Compile the established i686 shared-layout contracts in their owners.

    These sizes describe translated native pointers, not DOS packed records.
    Consumers and producers must agree before any gameplay code can link.
    """
    unit = source.rsplit("/", 1)[-1]
    views = []
    if unit in {"frontend.c", "carsim.c", "render.c",
                "trkscene.c", "race.c", "polygon.c", "trackedt.c"}:
        vertex_field = "verts" if unit in {"polygon.c", "trkscene.c"} else "shape3d_verts"
        views.append(("SHAPE3D", 22, {vertex_field: 2}))
    if unit in {"frontend.c", "carsim.c", "render.c", "polygon.c"}:
        views.extend((("MATRIX", 18, {}),
                      ("TRANSFORMEDSHAPE3D", 24,
                       {"shapeptr": 6, "rectptr": 10, "rotvec": 14,
                        "ts_flags": 22, "material": 23})))
    if unit == "whlhelp2.c":
        views.append(("WheelRect", 16, {"left": 0, "top": 2, "section_p1_x": 4, "section_p2_x": 8}))
    if unit == "matrot.c":
        views.append(("MATRIX", 18, {"m._21": 2, "m._12": 6, "m._13": 12}))
    if unit in {"frontend.c", "carsim.c", "render.c",
                "trkscene.c", "trackedt.c"}:
        shape_field = "ss_shapePtr"
        views.append(("TRACKOBJECT", 20, {shape_field: 6}))
    if unit == "trkconst.c":
        views.extend((("SHAPE3D", 22, {}),
                      ("scene_shape", 20, {"shape": 6}),
                      ("track_object", 20, {"shape": 6, "info": 0, "ss_trkObjInfoPtr": 0,
                                             "rotation_y": 4, "ss_rotY": 4}),
                      ("track_object_info", 16, {"camera_data": 8, "opponent1": 12})))
    if unit == "carsim.c":
        views.append(("TRKOBJINFO", 16, {"si_cameraDataOffset": 8, "link": 12}))
    if unit == "trkscene.c":
        views.append(("VECTOR", 6, {"x": 0, "y": 2, "z": 4}))
    if unit == "audiores.c":
        views.extend((("AUDIOCHUNK", 76, {"sample_data": 30, "end_callback": 72}),
                      ("AUDIOVOICE", 48, {"sample_data": 16, "owner_chunk": 42, "channel_number": 46})))
    if unit == "audioply.c":
        views.extend((("AudioChunk", 76, {"data": 30, "callback": 72}),
                      ("AudioVoice", 48, {"data": 16, "resource": 42, "channelNumber": 46})))
    if unit == "lineedit.c":
        views.append(("SCREEN_RECT", 20, {"foreground": 0, "background": 2, "line_height": 18}))
    if unit == "audioeng.c":
        views.extend((("AudioPayload", 48, {"shape": 8}),
                      ("AudioTimer", 76, {"payload": 28})))
    if unit in {"frontend.c", "carsim.c", "render.c", "race.c"}:
        views.extend((("GAMESTATE", 1120, {"game_frame": 320, "game_inputmode": 1013}),
                      ("CARSTATE", 208, {}), ("SIMD", 776, {}), ("GAMEINFO", 26, {})))
    lines = ["\n/* PORT_BUILD: independently grounded scalar and shared-view contracts. */",
             "#include <stddef.h>",
             '_Static_assert(sizeof(void *) == 4, "SDL host requires i686 pointers");',
             '_Static_assert(sizeof(I16) == 2 && sizeof(U16) == 2, "DOS word width");',
             '_Static_assert(sizeof(I32) == 4 && sizeof(U32) == 4, "DOS dword width");']
    for name, size, fields in views:
        lines.append(f'_Static_assert(sizeof(struct {name}) == {size}, "{name} native stride");')
        for field, offset in fields.items():
            lines.append(f'_Static_assert(offsetof(struct {name}, {field}) == {offset}, '
                         f'"{name}.{field} native offset");')
    return "\n".join(lines) + "\n"
