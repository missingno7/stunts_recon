#include "port_runtime.h"
#include "boundary_record.h"
#include "determinism.h"
#include <stdio.h>
#include <string.h>

enum { REPLAY_PREFIX = 1828, REPLAY_LIMIT = 12000 };
enum { DIRECT = 1, RACE_LOOP, STAGING };
typedef enum RestoreSet { CORE, CHECKPOINT_SEED, LIVE_SEED, GATE_PHASE_ONLY, GATE_ANGLE_ONLY, RACE } RestoreSet;

extern char *td13_replay_hdr;
extern uint16_t tmr2, elaptm1;
extern uint8_t sigframe, g_rpl_init;
extern int16_t rate_frame, g_sgateopn, g_penaltytm;
extern int8_t pen_flag_count, cammd, inrepflg;
extern char gm_playmode;
extern void port_determinism_staging_offset(void);
extern void initsim(int16_t);
extern void movesim(void);

enum { ELAPSED, SIGNAL, GATE_PHASE, GATE_OPEN, PENALTY_COUNT, PENALTY_TIME, EXTRA_COUNT };
static const char *s_trace_path, *s_save_path, *s_load_path;
static FILE *s_trace;
static int s_mode, s_active, s_camera = -1;
static unsigned s_draw_every = 1, s_present_every = 1, s_repeat = 1;
static unsigned s_steps, s_save_frame, s_draw_count, s_elapsed;
static RestoreSet s_restore = RACE;
static uint8_t s_seed[6] = {1, 2, 3, 4, 5, 6};

static int hex_digit(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int number(const char *arg, unsigned *out, unsigned max)
{
    unsigned value = 0;
    if (!*arg) return 0;
    for (; *arg; ++arg) {
        if (*arg < '0' || *arg > '9') return 0;
        value = value * 10 + (unsigned)(*arg - '0');
        if (value > max) return 0;
    }
    *out = value;
    return 1;
}

/* 1 handled, 0 unrelated, -1 invalid. */
int port_determinism_option(const char *arg)
{
    unsigned value;
    if (strncmp(arg, "--determinism-", 14) != 0) return 0;
    arg += 14;
    if (strcmp(arg, "mode=direct") == 0) s_mode = DIRECT;
    else if (strcmp(arg, "mode=race") == 0) s_mode = RACE_LOOP;
    else if (strcmp(arg, "mode=stage") == 0) s_mode = STAGING;
    else if (strncmp(arg, "elapsed=", 8) == 0 && number(arg + 8, &s_elapsed, 30000)) {}
    else if (strncmp(arg, "trace=", 6) == 0 && arg[6]) s_trace_path = arg + 6;
    else if (strncmp(arg, "save=", 5) == 0 && arg[5]) s_save_path = arg + 5;
    else if (strncmp(arg, "load=", 5) == 0 && arg[5]) s_load_path = arg + 5;
    else if (strcmp(arg, "restore=core") == 0) s_restore = CORE;
    else if (strcmp(arg, "restore=checkpoint") == 0) s_restore = CHECKPOINT_SEED;
    else if (strcmp(arg, "restore=rng") == 0) s_restore = LIVE_SEED;
    else if (strcmp(arg, "restore=phase") == 0) s_restore = GATE_PHASE_ONLY;
    else if (strcmp(arg, "restore=angle") == 0) s_restore = GATE_ANGLE_ONLY;
    else if (strcmp(arg, "restore=race") == 0) s_restore = RACE;
    else if (strncmp(arg, "steps=", 6) == 0 && number(arg + 6, &s_steps, REPLAY_LIMIT)) {}
    else if (strncmp(arg, "save-frame=", 11) == 0 &&
             number(arg + 11, &s_save_frame, REPLAY_LIMIT - 1)) {}
    else if (strncmp(arg, "draw-every=", 11) == 0 && number(arg + 11, &s_draw_every, 100)) {}
    else if (strncmp(arg, "present-every=", 14) == 0 &&
             number(arg + 14, &s_present_every, 100)) {}
    else if (strncmp(arg, "repeat=", 7) == 0 && number(arg + 7, &s_repeat, 10) && s_repeat) {}
    else if (strncmp(arg, "camera=", 7) == 0 && number(arg + 7, &value, 3))
        s_camera = (int)value;
    else if (strncmp(arg, "kevin=", 6) == 0 && strlen(arg + 6) == 12) {
        for (unsigned i = 0; i < sizeof(s_seed); ++i) {
            int hi = hex_digit(arg[6 + i * 2]), lo = hex_digit(arg[7 + i * 2]);
            if (hi < 0 || lo < 0) return -1;
            s_seed[i] = (uint8_t)(hi * 16 + lo);
        }
    } else return -1;
    return 1;
}

int port_determinism_open(int manual_clock)
{
    if (!s_mode) return !s_trace_path && !s_steps && !s_load_path && !s_save_path;
    if (!manual_clock || !s_trace_path || !s_steps ||
        (s_mode == RACE_LOOP && (s_load_path || s_save_path || s_elapsed)) ||
        (s_save_path && s_save_frame >= s_steps)) return 0;
    s_trace = fopen(s_trace_path, "w");
    return s_trace != NULL;
}

void port_determinism_close(void)
{
    if (s_trace && fclose(s_trace) != 0) port_guest_set_exit_status(2);
}

int port_determinism_direct(void) { return s_mode == DIRECT || s_mode == STAGING; }
int port_determinism_observing(void) { return s_active; }

int port_determinism_draw(uint16_t frame)
{
    if (!s_active) return 1;
    if (!s_draw_every || frame % s_draw_every != 0) return 0;
    ++s_draw_count;
    return 1;
}

void port_determinism_present(uint64_t tick)
{
    if (port_determinism_direct() || !s_present_every || tick % s_present_every) return;
    for (unsigned i = 0; i < s_repeat; ++i) {
        if (i) port_video_request_redraw(0);
        port_video_present();
    }
}

static void capture_extra(uint16_t *extra)
{
    extra[ELAPSED] = elaptm1;
    extra[SIGNAL] = sigframe;
    extra[GATE_PHASE] = g_rpl_init;
    extra[GATE_OPEN] = (uint16_t)g_sgateopn;
    extra[PENALTY_COUNT] = (uint8_t)pen_flag_count;
    extra[PENALTY_TIME] = (uint16_t)g_penaltytm;
}

static unsigned read_word(const uint8_t *word) { return word[0] | (unsigned)word[1] << 8; }

/* x86 probe image, with replay configuration and tape checked on restore. */
typedef struct Snapshot {
    uint8_t core[PORT_GAMESTATE_BYTES];
    uint8_t kevin[6];
    uint16_t extra[EXTRA_COUNT];
} Snapshot;
_Static_assert(sizeof(Snapshot) == PORT_GAMESTATE_BYTES + 18, "probe snapshot layout");
static const char snapshot_magic[] = "stunts-step-snapshot-v2";

static int save_snapshot(unsigned replay_bytes)
{
    Snapshot snapshot;
    FILE *stream = fopen(s_save_path, "wb");
    if (!stream) return 0;
    port_game_state_copy(snapshot.core, sizeof(snapshot.core));
    mygetseeds(snapshot.kevin);
    capture_extra(snapshot.extra);
    int ok = fwrite(snapshot_magic, sizeof(snapshot_magic), 1, stream) == 1 &&
             fputc(s_mode, stream) != EOF &&
             fwrite(&snapshot, sizeof(snapshot), 1, stream) == 1 &&
             fwrite(td13_replay_hdr, replay_bytes, 1, stream) == 1;
    return fclose(stream) == 0 && ok;
}

static int load_snapshot(unsigned replay_bytes)
{
    char magic[sizeof(snapshot_magic)];
    Snapshot snapshot;
    uint8_t tape[REPLAY_PREFIX + REPLAY_LIMIT];
    FILE *stream = fopen(s_load_path, "rb");
    if (!stream) return 0;
    int ok = fread(magic, sizeof(magic), 1, stream) == 1 &&
             memcmp(magic, snapshot_magic, sizeof(magic)) == 0 &&
             fgetc(stream) == s_mode &&
             fread(&snapshot, sizeof(snapshot), 1, stream) == 1 &&
             fread(tape, replay_bytes, 1, stream) == 1 &&
             memcmp(tape, td13_replay_hdr, replay_bytes) == 0 &&
             fgetc(stream) == EOF && !ferror(stream);
    fclose(stream);
    if (!ok || read_word(snapshot.core + 0x140) >= s_steps) return 0;
    port_determinism_restore_core(snapshot.core);
    if (s_restore == CHECKPOINT_SEED) mysetseeds(snapshot.core + 0x3ee);
    if (s_restore >= LIVE_SEED) mysetseeds(snapshot.kevin);
    if (s_restore == GATE_PHASE_ONLY || s_restore == RACE)
        g_rpl_init = (uint8_t)snapshot.extra[GATE_PHASE];
    if (s_restore == GATE_ANGLE_ONLY || s_restore == RACE)
        g_sgateopn = (int16_t)snapshot.extra[GATE_OPEN];
    if (s_restore == RACE) {
        elaptm1 = snapshot.extra[ELAPSED];
        sigframe = (uint8_t)snapshot.extra[SIGNAL];
        pen_flag_count = (int8_t)snapshot.extra[PENALTY_COUNT];
        g_penaltytm = (int16_t)snapshot.extra[PENALTY_TIME];
    }
    return 1;
}

/* Called after the real replay loader and resource setup. The race probe
   enters the ordinary outer loop at frame zero with playback engaged. */
int port_determinism_replay(void)
{
    if (!s_mode) return 0;
    const uint8_t *header = (const uint8_t *)td13_replay_hdr;
    unsigned recorded = read_word(header + 24);
    if (recorded > REPLAY_LIMIT || s_steps > recorded ||
        (rate_frame != 10 && rate_frame != 20))
        port_guest_unwind("invalid determinism replay extent or rate");
    initsim(-1);
    elaptm1 = (uint16_t)s_elapsed;
    if (s_mode == STAGING) {
        gm_playmode = 1;
        g_rpl_init = 1;
        port_determinism_staging_offset();
    }
    mysetseeds(s_seed);
    sigframe = 0;
    inrepflg = 0;
    if (s_camera >= 0) cammd = (int8_t)s_camera;
    s_active = 1;
    if (!port_determinism_direct()) return 1;

    unsigned replay_bytes = REPLAY_PREFIX + recorded;
    if (s_load_path && !load_snapshot(replay_bytes))
        port_guest_unwind("invalid determinism snapshot for this tape and target");
    tmr2 = port_game_frame_snapshot();
    while (tmr2 < s_steps) {
        if (s_save_path && tmr2 == s_save_frame && !save_snapshot(replay_bytes))
            port_guest_unwind("could not save determinism snapshot");
        ++tmr2;
        movesim();
    }
    port_guest_check_stop();
    return 1;
}

static void hex(FILE *stream, const uint8_t *bytes, size_t count)
{
    static const char digits[] = "0123456789abcdef";
    for (size_t i = 0; i < count; ++i) {
        fputc(digits[bytes[i] >> 4], stream);
        fputc(digits[bytes[i] & 15], stream);
    }
}

void port_determinism_step(uint16_t before, uint8_t input, const uint8_t *state)
{
    uint8_t seed[6];
    uint16_t extra[EXTRA_COUNT];
    mygetseeds(seed);
    capture_extra(extra);
    fprintf(s_trace, "{\"step\":%u,\"input\":%u,\"draws\":%u,\"tick\":%llu,\"core\":\"",
            (unsigned)before + 1, (unsigned)input, s_draw_count,
            (unsigned long long)port_timer_raw_tick());
    hex(s_trace, state, PORT_GAMESTATE_BYTES);
    fputs("\",\"kevin\":\"", s_trace);
    hex(s_trace, seed, sizeof(seed));
    fprintf(s_trace, "\",\"race\":[%u,%u,%u,%u,%u,%u]}\n",
            (unsigned)extra[0], (unsigned)extra[1], (unsigned)extra[2],
            (unsigned)extra[3], (unsigned)extra[4], (unsigned)extra[5]);
    if (ferror(s_trace)) port_guest_unwind("could not write determinism trace");
    if ((unsigned)before + 1 >= s_steps)
        port_guest_request_stop("determinism target step reached");
}


/* carsim.c is renamed by the generated PORT_BUILD overlay so
   this wrapper traces only after the real update commits. */
extern void stunts_update_gamestate(void);

void movesim(void)
{
    uint8_t state[PORT_GAMESTATE_BYTES];
    size_t state_size;
    uint64_t step_id;
    uint16_t before = port_game_frame_snapshot();
    int observing = port_determinism_observing();
    uint8_t input = observing ? port_determinism_input(before) : 0;
    port_boundary_sim_begin(before);
    stunts_update_gamestate();
    port_boundary_sim_end();
    state_size = port_game_state_copy(state, sizeof(state));
    step_id = port_trace_sim_step(state, state_size);
    port_guest_note_sim_step(step_id);
    if (observing) port_determinism_step(before, input, state);
}
