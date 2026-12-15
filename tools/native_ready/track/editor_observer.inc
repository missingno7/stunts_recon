// Extension of the Stunts DOSBox-X observer. GPL-2.0-or-later.
// Sites and BP slots are from the locked trackedit member (load_1a2bc).
static unsigned editor_step = 0;
static bool editor_started = false, editor_dispatch = false;

static uint32_t EditorLocal(int offset) {
    return SegPhys(ss) + uint16_t(reg_bp + offset);
}

static uint32_t EditorPlane(unsigned binding) {
    auto address = stunts_base + binding;
    return physical(stunts->r16(address + 2), stunts->r16(address));
}

static void EditorHex(uint32_t address, unsigned length) {
    const char* digits = "0123456789abcdef";
    stunts->out << '"';
    for (unsigned i = 0; i < length; ++i) {
        auto value = stunts->r8(address + i);
        stunts->out << digits[value >> 4] << digits[value & 15];
    }
    stunts->out << '"';
}

static void EditorRecord(const char* stage, int result = -1) {
    if (!editor_started) return;
    auto local = [](int offset) { return unsigned(stunts->r8(EditorLocal(offset))); };
    stunts->begin("editor");
    stunts->out << ",\"stage\":\"" << stage << "\",\"step\":" << editor_step
        << ",\"result\":" << result << ",\"dirty\":" << local(-0xd4)
        << ",\"redraw\":" << local(-0x32) << ",\"pending\":" << local(-0x30)
        << ",\"syntax\":" << local(-0x12) << ",\"selected\":" << local(-0x190)
        << ",\"focus\":" << local(-0x34) << ",\"x\":" << local(-0x18e)
        << ",\"row\":" << local(-0x180) << ",\"last_x\":" << local(-0xda);
    if (local(-0xda) != 255)
        stunts->out << ",\"last_row\":" << local(-0xc0) << ",\"old\":" << local(-0x192);
    stunts->out << ",\"busy\":" << unsigned(stunts->r8(stunts_base + 178427))
        << ",\"score_entry\":" << unsigned(stunts->r8(stunts_base + 215502))
        << ",\"score_order\":";
    EditorHex(stunts_base + EDITOR_SCORE_ORDER, EDITOR_SCORE_ORDER_BYTES);
    stunts->out << ",\"name\":";
    EditorHex(stunts_base + 215460 + 13, 9);
    stunts->out << ",\"path\":";
    auto path = stunts_base + 216424;
    unsigned length = 0;
    while (length < 80 && stunts->r8(path + length)) ++length;
    EditorHex(path, length);
    stunts->out << ",\"element\":";
    EditorHex(EditorPlane(216386), 901);
    stunts->out << ",\"terrain\":";
    EditorHex(EditorPlane(218300), 901);
    stunts->out << "}\n";
}

static void EditorInstruction(uint32_t relative) {
    switch (relative) {
    case 0x1a8ff:  // before the editor's near call to checktracksyntax
        if (!editor_started) {
            FILE* file = fopen(getenv("STUNTS_EDITOR_FIXTURE"), "rb");
            if (!file) abort();
            for (auto binding : {216386u, 218300u}) {
                auto address = EditorPlane(binding);
                for (unsigned i = 0; i < 901; ++i) {
                    int value = fgetc(file);
                    if (value == EOF) abort();
                    mem_writeb(address + i, value);
                }
            }
            if (fgetc(file) != EOF) abort();
            fclose(file);
            editor_started = true;
        }
        EditorRecord("before-syntax");
        break;
    case 0x1a902:
        EditorRecord("after-syntax", reg_al);
        break;
    case 0x1b49a: {
        // Enter came from the real keyboard. Supply the selected map inputs
        // here to exercise placement independently of viewport clamping.
        struct Selection { int x, row, code, group; };
        constexpr Selection edits[] = {
            {29, 6, 11, 1}, {9, 6, 11, 1}, {9, 6, -1, 1},
            {12, 6, 4, 1}, {13, 6, 5, 1}, {14, 6, 4, 1},
            {15, 6, 6, 0}, {15, 6, -1, 0}, {16, 6, 4, 1},
        };
        editor_dispatch = true;
        if (editor_step < sizeof(edits) / sizeof(*edits)) {
            const auto& edit = edits[editor_step];
            mem_writeb(EditorLocal(-0x34), 0);
            mem_writeb(EditorLocal(-0x18e), edit.x);
            mem_writeb(EditorLocal(-0x180), edit.row);
            mem_writeb(EditorLocal(-0xc6), edit.group);
            if (edit.code >= 0) mem_writeb(EditorLocal(-0x190), edit.code);
        } else {
            // Save at palette row 9, column 0. File entry and I/O still run.
            mem_writeb(EditorLocal(-0x34), 1);
            mem_writeb(EditorLocal(-0x18d), 0);
            mem_writeb(EditorLocal(-0x17f), 9);
        }
        ++editor_step;
        EditorRecord("before-enter");
        break;
    }
    case 0x1b491:
        if (editor_dispatch) {
            EditorRecord("after-enter");
            editor_dispatch = false;
        }
        break;
    case 0x1b3ef: EditorRecord("route-check", reg_al); break;
    case 0x1b819: EditorRecord("before-write"); break;
    case 0x1b830: EditorRecord("track-write", reg_ax); break;
    case 0x1b842: EditorRecord("score-write", reg_al); break;
    case 0x1b8a0: EditorRecord("after-save"); break;
    }
}
