#include "port_runtime.h"
#include "boundary_record.h"
#include "determinism.h"
#include "sound_record.h"
#include "audio_backend.h"
extern void port_timer_observation(uint64_t *, int *);
extern void port_sound_record_guest_tables(void);
#include "render/renderer.h"

#include <SDL3/SDL.h>
#include <errno.h>
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern int16_t stunts_game_main(int16_t argc, char *argv[]);
extern char audiodriverstring[];

static SDL_Thread *s_guest_thread;
static SDL_ThreadID s_guest_thread_id;
static SDL_AtomicInt s_guest_exit_status;
static jmp_buf s_guest_escape;
static int s_guest_escape_ready;
static char s_guest_stop_reason[256];
static char s_guest_requested_stop_reason[256];
static uint64_t s_guest_step_limit;
static SDL_AtomicInt s_guest_stop_pending;

typedef struct GuestArgs {
    char program_name[16];
    char *argv[2];
} GuestArgs;

static int guest_thread_main(void *unused)
{
    GuestArgs args;
    (void)unused;
    memset(&args, 0, sizeof(args));
    strcpy(args.program_name, "STUNTS");
    args.argv[0] = args.program_name;
    s_guest_thread_id = SDL_GetCurrentThreadID();
    s_guest_escape_ready = 1;
    port_timer_guest_begin();
    if (setjmp(s_guest_escape) == 0) {
        int16_t result = stunts_game_main(1, args.argv);
        SDL_SetAtomicInt(&s_guest_exit_status, result);
        snprintf(s_guest_stop_reason, sizeof(s_guest_stop_reason),
                 "game entry returned %d", (int)result);
        fprintf(stderr, "PORT startup stopped: %s\n", s_guest_stop_reason);
        port_trace_host_stop(s_guest_stop_reason);
    } else {
        fprintf(stderr, "PORT guest stopped: %s\n",
                s_guest_stop_reason);
    }
    s_guest_escape_ready = 0;
    port_timer_guest_finish();
    return 0;
}

void port_guest_set_exit_status(int status)
{
    SDL_SetAtomicInt(&s_guest_exit_status, status);
}

void port_guest_unwind(const char *symbol)
{
    port_guest_set_exit_status(1);
    snprintf(s_guest_stop_reason, sizeof(s_guest_stop_reason),
             "unresolved host service: %s", symbol != NULL ? symbol : "unknown");
    port_trace_host_stop(s_guest_stop_reason);
    if (s_guest_escape_ready &&
        SDL_GetCurrentThreadID() == s_guest_thread_id)
        longjmp(s_guest_escape, 1);
    fprintf(stderr, "PORT fatal stub outside guest thread: %s\n", s_guest_stop_reason);
    abort();
}

void port_stub_fail(const char *symbol)
{
    port_guest_unwind(symbol);
}

void port_guest_set_step_limit(uint64_t limit)
{
    s_guest_step_limit = limit;
    s_guest_requested_stop_reason[0] = '\0';
    SDL_SetAtomicInt(&s_guest_stop_pending, 0);
}

void port_guest_request_stop(const char *reason)
{
    if (SDL_CompareAndSwapAtomicInt(&s_guest_stop_pending, 0, -1)) {
        snprintf(s_guest_requested_stop_reason,
                 sizeof(s_guest_requested_stop_reason), "%s",
                 reason != NULL ? reason : "host requested shutdown");
        port_trace_host_stop(s_guest_requested_stop_reason);
        SDL_SetAtomicInt(&s_guest_stop_pending, 1);
        port_guest_notify_activity();
        port_timer_cancel();
    }
}

void port_guest_note_sim_step(uint64_t step_id)
{
    if (s_guest_step_limit != 0 && step_id >= s_guest_step_limit)
        port_guest_request_stop("requested simulation-step capture boundary reached");
}

void port_guest_check_stop(void)
{
    if (!s_guest_escape_ready || SDL_GetCurrentThreadID() != s_guest_thread_id)
        return;
    if (SDL_GetAtomicInt(&s_guest_stop_pending) != 1) {
        port_timer_pump();
        return;
    }
    snprintf(s_guest_stop_reason, sizeof(s_guest_stop_reason), "%s",
             s_guest_requested_stop_reason[0] != '\0'
                 ? s_guest_requested_stop_reason
                 : "host requested shutdown");
    longjmp(s_guest_escape, 1);
}

void port_guest_stop_after_publication(void)
{
    port_guest_check_stop();
}

static int parse_run_ms(const char *argument)
{
    const char *value = NULL;
    if (strncmp(argument, "--run-ms=", 9) == 0)
        value = argument + 9;
    if (value == NULL)
        return -1;
    return atoi(value);
}

int main(int argc, char **argv)
{
    const char *trace_path = "";
    const char *sound_requests_path = "";
    const char *boundary_path = "";
    unsigned boundary_frames=0;
    int graphics_boundaries=0;
    int simulation_boundaries=0;
    const char *asset_root = NULL;
    char default_asset_root[1024];
    char default_save_root[1024];
    int use_game_folder = 0;
    const char *capture_dir = "";
    const char *input_script = NULL;
    const char *test_startup_seed = NULL;
    const char *audio_driver = "ad15";
    const char *audio_output="device";
    unsigned audio_buffer=1024;
    const char *startup_rate=NULL, *startup_detail=NULL, *startup_drawing=NULL, *startup_seed=NULL;
    const char *diagnostics_root = NULL;
    const char *config_path = NULL;
    const char *renderer_name = NULL;
    const char *render_capture_dir = "";
    char default_config_path[1024];
    int debug = 0;
    int run_ms = -1;
    int manual_clock = 0;
    uint64_t run_ticks = 0;
    int have_run_ticks = 0;
    int test_auto_protection = 0;
    uint64_t stop_after_sim_steps = 0;
    int i;
    uint64_t start_ns;
    uint64_t next_present_ns;
    int should_quit = 0;
    for (i = 1; i < argc; ++i) {
        int option = port_determinism_option(argv[i]);
        if (option < 0) {
            fprintf(stderr, "Invalid determinism option: %s\n", argv[i]);
            return 2;
        }
        if (option > 0) continue;
        if (strncmp(argv[i], "--trace=", 8) == 0)
            trace_path = argv[i] + 8;
        else if (strcmp(argv[i], "--graphics-boundaries") == 0) graphics_boundaries=1;
        else if (strcmp(argv[i], "--simulation-boundaries") == 0) simulation_boundaries=1;
        else if (strncmp(argv[i], "--boundary-trace=", 17) == 0)
            boundary_path = argv[i] + 17;
        else if (strncmp(argv[i], "--boundary-frames=", 18) == 0) {
            char *end;unsigned long frame=strtoul(argv[i]+18,&end,10);
            if(*end || end==argv[i]+18 || frame<1 || frame>12000)return 2;
            boundary_frames=(unsigned)frame;
        }
        else if (strcmp(argv[i], "--clock=manual") == 0) manual_clock = 1;
        else if (strcmp(argv[i], "--clock=interactive") == 0) manual_clock = 0;
        else if (strncmp(argv[i], "--clock=", 8) == 0) {
            fprintf(stderr, "Invalid --clock (use interactive or manual)\n");
            return 2;
        }
        else if (strncmp(argv[i], "--run-ticks=", 12) == 0) {
            char *end;
            errno = 0;
            run_ticks = strtoull(argv[i] + 12, &end, 10);
            if (errno || end == argv[i] + 12 || *end || argv[i][12] == '-') {
                fprintf(stderr, "Invalid --run-ticks value\n");
                return 2;
            }
            have_run_ticks = 1;
        }
        else if (strncmp(argv[i], "--sound-requests=", 17) == 0)
            sound_requests_path = argv[i] + 17;
        else if (strncmp(argv[i], "--assets=", 9) == 0)
            asset_root = argv[i] + 9;
        else if (strncmp(argv[i], "--capture-dir=", 14) == 0)
            capture_dir = argv[i] + 14;
        else if (strncmp(argv[i], "--input-script=", 15) == 0)
            input_script = argv[i] + 15;
        else if (strncmp(argv[i], "--frame-rate=", 13) == 0) startup_rate=argv[i]+13;
        else if (strncmp(argv[i], "--detail-level=", 15) == 0) startup_detail=argv[i]+15;
        else if (strncmp(argv[i], "--drawing-path=", 15) == 0) startup_drawing=argv[i]+15;
        else if (strncmp(argv[i], "--seed=", 7) == 0) startup_seed=argv[i]+7;
        else if (strncmp(argv[i], "--audio-output=", 15) == 0) audio_output=argv[i]+15;
        else if (strncmp(argv[i], "--audio-buffer-frames=", 22) == 0) {
            char *end; unsigned long frames=strtoul(argv[i]+22,&end,10);
            if(end==argv[i]+22 || *end || frames>4096) return 2;
            audio_buffer=(unsigned)frames;
        }
        else if (strncmp(argv[i], "--audio=", 8) == 0)
            audio_driver = argv[i] + 8;
        else if (strcmp(argv[i], "--debug") == 0)
            debug = 1;
        else if (strncmp(argv[i], "--diagnostics-dir=", 18) == 0)
            diagnostics_root = argv[i] + 18;
        else if (strncmp(argv[i], "--config=", 9) == 0)
            config_path = argv[i] + 9;
        else if (strncmp(argv[i], "--renderer=", 11) == 0)
            renderer_name = argv[i] + 11;
        else if (strncmp(argv[i], "--render-capture-dir=", 21) == 0)
            render_capture_dir = argv[i] + 21;
        else if (strncmp(argv[i], "--window=", 9) == 0) {
            int width,height; char trailing;
            if (sscanf(argv[i]+9,"%dx%d%c",&width,&height,&trailing)!=2 ||
                width<320 || height<200 || width>16384 || height>16384) {
                fprintf(stderr,"Invalid --window size\n");return 2;
            }
            port_sdl_initial_size(width,height);
        }
        else if (strcmp(argv[i], "--hidden") == 0)
            port_sdl_hidden_window();
        else if (strncmp(argv[i], "--test-startup-seed=", 20) == 0)
            test_startup_seed = argv[i] + 20;
        else if (strcmp(argv[i], "--test-auto-protection") == 0)
            test_auto_protection = 1;
        else if (strncmp(argv[i], "--stop-after-sim-steps=", 23) == 0) {
            char *end = NULL;
            unsigned long long parsed = strtoull(argv[i] + 23, &end, 10);
            if (end == argv[i] + 23 || *end != '\0' || parsed == 0) {
                fprintf(stderr, "Invalid --stop-after-sim-steps value: %s\n",
                        argv[i] + 23);
                return 2;
            }
            stop_after_sim_steps = (uint64_t)parsed;
        }
        else if (parse_run_ms(argv[i]) >= 0)
            run_ms = parse_run_ms(argv[i]);
    }
    if (strcmp(audio_driver, "ad15") != 0 &&
        strcmp(audio_driver, "pc15") != 0 &&
        strcmp(audio_driver, "none") != 0) {
        fprintf(stderr, "Invalid --audio value: %s (use ad15, pc15 or none)\n",
                audio_driver);
        return 2;
    }
    /* Keep the driver's two-letter bank prefix and its implementation in
       agreement. The historical startup string has room for four characters. */
    memcpy(audiodriverstring, audio_driver, 5);
    if (asset_root == NULL)
        asset_root = getenv("STUNTS_ASSET_ROOT");
    if (asset_root == NULL || asset_root[0] == '\0') {
        const char *base_path = SDL_GetBasePath();
        SDL_PathInfo info;
        int length = base_path == NULL ? -1 :
            snprintf(default_asset_root, sizeof(default_asset_root),
                     "%sFONTDEF.FNT", base_path);
        if (length < 0 || (size_t)length >= sizeof(default_asset_root)) {
            fprintf(stderr, "Could not locate runtime assets: %s\n", SDL_GetError());
            return 1;
        }
        use_game_folder = SDL_GetPathInfo(default_asset_root, &info) &&
                          info.type == SDL_PATHTYPE_FILE;
        length = snprintf(default_asset_root, sizeof(default_asset_root),
                          "%s%s", base_path,
                          use_game_folder ? "" : "runtime/assets");
        if (length < 0 || (size_t)length >= sizeof(default_asset_root)) {
            fprintf(stderr, "Asset directory path is too long\n");
            return 1;
        }
        asset_root = default_asset_root;
    }
    port_diagnostics_init(debug, diagnostics_root);
    if (config_path == NULL) {
        const char *base = SDL_GetBasePath();
        int length = base == NULL ? -1 : snprintf(default_config_path,
            sizeof(default_config_path), "%sconfig.json", base);
        if (length < 0 || (size_t)length >= sizeof(default_config_path)) {
            port_diagnostics_close(2, "config path unavailable");
            return 2;
        }
        config_path = default_config_path;
    }
    port_config_load(config_path);
    if (!port_config_startup_override(startup_rate,startup_detail,startup_drawing) ||
        !port_startup_seed_init(startup_seed ? startup_seed : test_startup_seed ? "1" : NULL)) {
        fprintf(stderr,"Invalid startup settings/seed or OS entropy unavailable\n");
        port_diagnostics_close(2,"startup settings unavailable"); return 2;
    }
    if (!port_render_set_mode(renderer_name ? renderer_name : port_config_renderer())) {
        fprintf(stderr,"Invalid renderer (use faithful, modern or projected)\n");
        port_diagnostics_close(2,"invalid renderer"); return 2;
    }
    port_diagnostics_note("renderer",renderer_name ? renderer_name : port_config_renderer());
    port_diagnostics_note("config_path", config_path);
    port_diagnostics_note("manual_word_check",
        port_config_manual_word_check() ? "true" : "false");
    if (debug && trace_path[0] == '\0')
        trace_path = port_diagnostics_trace_path();
    port_diagnostics_note("asset_root", asset_root);
    port_diagnostics_note("audio_driver", audio_driver);
    port_diagnostics_note("trace_path", trace_path);
    port_diagnostics_note("input_script", input_script);
    port_diagnostics_note("startup_seed", test_startup_seed);
    if (!port_test_startup_seed_load(test_startup_seed)) {
        port_diagnostics_close(2, "invalid test startup seed");
        return 2;
    }
    port_runtime_set_asset_root(asset_root);
    if (use_game_folder) {
        int length = snprintf(default_save_root, sizeof(default_save_root),
                              "%ssaves", asset_root);
        if (length < 0 || (size_t)length >= sizeof(default_save_root) ||
            !port_runtime_set_save_root(default_save_root)) {
            fprintf(stderr, "Could not locate game-folder saves\n");
            port_diagnostics_close(1, "could not locate game-folder saves");
            return 1;
        }
    }
    if(!port_audio_sdl_configure(audio_output,audio_buffer)) {
        port_diagnostics_close(2,"invalid audio output/buffer setting"); return 2;
    }
    if (!port_determinism_open(manual_clock)) {
        fprintf(stderr, "Invalid determinism configuration or trace path\n");
        port_diagnostics_close(2, "invalid determinism configuration");
        return 2;
    }
    if (port_determinism_direct()) port_sdl_init_headless();
    else port_sdl_init("Stunts 1.1 - SDL3 faithful port");
    port_video_set_capture_dir(capture_dir);
    port_video_set_render_capture_dir(render_capture_dir);
    port_trace_open(trace_path, port_runtime_asset_root());
    port_startup_trace();
    port_video_set_debug_capture_dir(debug ? port_diagnostics_directory() : "");
    port_memory_init();
    port_input_enable_test_auto_protection(test_auto_protection);
    if (!port_input_script_load(input_script)) {
        port_determinism_close();
        port_trace_host_stop("invalid input script");
        port_trace_close();
        port_sdl_shutdown();
        port_diagnostics_close(1, "invalid input script");
        return 1;
    }
    port_guest_set_step_limit(stop_after_sim_steps);
    if (!port_sound_record_open(sound_requests_path, port_timer_observation)) {
        port_determinism_close();
        fprintf(stderr, "Could not open sound request recording\n");
        port_trace_close();
        port_sdl_shutdown();
        port_diagnostics_close(2, "sound request recording unavailable");
        return 2;
    }
    port_sound_record_guest_tables();
    if (!port_boundary_open(boundary_path)) {
        port_determinism_close();
        fprintf(stderr,"Cannot open boundary recording\n");
        port_sound_record_close();port_trace_close();port_sdl_shutdown();return 2;
    }
    port_boundary_frame_limit((uint16_t)boundary_frames);
    port_boundary_simulation_only(simulation_boundaries);
    port_boundary_graphics_enable(graphics_boundaries);
    port_timer_start();
    s_guest_thread = SDL_CreateThread(guest_thread_main, "stunts-game", NULL);
    if (s_guest_thread == NULL) {
        fprintf(stderr, "Could not create guest thread: %s\n", SDL_GetError());
        port_trace_host_stop("guest thread creation failed");
        port_guest_set_exit_status(1);
        should_quit = 1;
    }
    start_ns = SDL_GetTicksNS();
    next_present_ns = start_ns;
    while (!should_quit && port_timer_host_wait()) {
        uint64_t tick = port_timer_raw_tick();
        /* Live input observed during catch-up belongs to its observation tick,
           never to an older grant. Manual tests use the next explicit tick. */
        uint64_t input_tick = tick + 1;
        if (!manual_clock) {
            uint64_t elapsed = SDL_GetTicksNS() - start_ns;
            uint64_t observed = elapsed / PORT_TIMER_PERIOD_NS + 1;
            if (observed > input_tick) input_tick = observed;
        }
        port_input_set_queue_tick(input_tick);
        if (port_sdl_poll()) {
            port_guest_request_stop("SDL quit event");
            break;
        }
        /* All snapshots and trace state below belong to an acknowledged tick. */
        if (manual_clock || SDL_GetTicksNS() >= next_present_ns) {
            port_determinism_present(tick);
            next_present_ns += 16666667u;
        }
        /* Presentation diagnostics only: preserve startup stalls separately
           from a tick-bounded steady race window, without resetting counters. */
        if (tick % 100 == 0) port_trace_audio_sink();
        if (have_run_ticks && tick >= run_ticks) {
            port_guest_request_stop("requested tick boundary reached");
            break;
        }
        if (run_ms >= 0 && tick * PORT_TIMER_PERIOD_NS >= (uint64_t)run_ms * 1000000u) {
            port_guest_request_stop("requested run duration reached");
            break;
        }
        if (!manual_clock) port_sdl_sleep_until(start_ns + (tick + 1) * PORT_TIMER_PERIOD_NS);
        if (!port_timer_host_grant()) break;
    }
    if (s_guest_thread != NULL) {
        /* Wait for a cooperative guest boundary before SDL teardown. */
        SDL_WaitThread(s_guest_thread, NULL);
        s_guest_thread = NULL;
    }
    port_timer_stop();
    port_audio_shutdown();
    port_trace_audio_sink();
    if (!port_sound_record_close()) port_guest_set_exit_status(2);
    port_boundary_close();
    port_determinism_close();
    port_trace_close();
    port_sdl_shutdown();
    port_diagnostics_close(SDL_GetAtomicInt(&s_guest_exit_status), s_guest_stop_reason);
    return SDL_GetAtomicInt(&s_guest_exit_status);
}
