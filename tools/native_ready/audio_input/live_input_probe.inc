/* Harness for the three generated race windows and the SDL input adapter. */
#include <SDL3/SDL.h>
#include "port_runtime.h"
#include <stdio.h>
#include <stdlib.h>

#define far
typedef int16_t I16, I16S;
typedef int8_t I8;
struct CARSTATE { int16_t car_steeringAngle; uint16_t car_speed2; };
struct GAMESTATE {
    uint16_t game_frame, game_end_delay_elapsed, game_end_delay_limit;
    uint8_t game_3F6autoLoadEvalFlag;
    struct CARSTATE playerstate;
} core;
struct { uint16_t game_recordedframes; } globalgamesettings;
struct AUDIO_CAR_FRAME;
enum { AUDIO_FRAME_BYTES = 34, AUDIO_FRAME_CAPACITY = 40 };
static char audio_frmarr[AUDIO_FRAME_BYTES * AUDIO_FRAME_CAPACITY];
static I16 g_audio_frms_ix, sndposrecord, snd_tick_clock, frmcs_time = 5, gm_playmode;
static uint16_t tmr2, elaptm1, g_clocks;
static uint8_t mousedrive, sigframe, g_rplbfask, inrepflg, timeraud, slomodiv8;
static uint8_t g_rplmodui, call_proc_flag, g_rpl_init, popupact;
static signed char array_rpl[64], replay_control;
static unsigned char replay_steer_flag[64];
void moveeverything(I16 mode);
extern int16_t joystate(void);
extern int8_t replay_axis_value(void);
extern int16_t keystate(int16_t);
extern void reset_joystick_selection(void);
static struct GAMESTATE *port_classic_checkpoint(int index) { (void)index; abort(); }
char *g_tdreplay16buf, *table_lookup;
char pass_check_flag = 1;
extern uint8_t joystick_enabled;
I16 flagsdown, msecoordx, pos_y_ms, rate_frame = 20;
static char tape[12000];

void far finishgame(I16 a, I16 b) { (void)a; (void)b; abort(); }
void myupdatesfx(void) { abort(); }
void myupdatesfx1(char *r, I16S t) { (void)r; (void)t; abort(); }
I16 sseqds(void) { return 1; }
void far getmousepos(I16 *buttons, I16 *x, I16 *y) {
    uint16_t flags;
    port_input_mouse_get(x, y, &flags);
    *buttons = (I16)flags;
}
void port_guest_notify_activity(void) {}
void port_guest_check_stop(void) {}
void port_guest_unwind(const char *text) { (void)text; abort(); }
void port_input_script_step(uint16_t frame) { (void)frame; }
uint64_t port_timer_machine_time_ns(void) { return 0; }
void port_trace_input_keyboard(uint64_t a, uint64_t b, uint64_t c, const uint8_t *d, size_t n) {
    (void)a; (void)b; (void)c; (void)d; (void)n;
}
void port_trace_input_mouse(uint64_t a, uint64_t b, uint64_t c, double x, double y, uint16_t d) {
    (void)a; (void)b; (void)c; (void)x; (void)y; (void)d;
}

/* GENERATED WINDOWS */

static void sample(int device, int x, int buttons, int keys) {
    static const unsigned scans[] = {0x48, 0x50, 0x4b, 0x4d, 0x1e, 0x2c};
    unsigned i;
    mousedrive = device == 1;
    joystick_enabled = device == 2;
    if (joystick_enabled)
        reset_joystick_selection();
    if (mousedrive) {
        port_input_mouse_set((int16_t)x, 100);
        port_input_mouse_set_buttons((uint16_t)buttons);
    }
    for (i = 0; i < sizeof(scans) / sizeof(*scans); ++i) {
        unsigned code = scans[i] | ((keys & (1 << i)) ? 0 : 0x80);
        port_input_apply_dos_scancode((uint8_t)code);
    }
    moveeverything(0);
}

int main(void) {
    /* Only the zero-speed response is used by this controlled script. */
    static char response[64] = {0, 8};
    int frame, op, a, b, c, d;
    unsigned i;
    uint16_t mouse_buttons;
    int16_t mouse_x;
    memset(tape, 0xff, sizeof tape);
    g_tdreplay16buf = tape;
    table_lookup = response;
    if (scanf("%hu", &tmr2) != 1)
        return 2;
    globalgamesettings.game_recordedframes = tmr2;
    if (!SDL_Init(SDL_INIT_EVENTS))
        return 3;
    port_input_init();
    port_input_mouse_set_x_bounds(15, 305);
    while (scanf("%d%d%d%d%d%d", &op, &frame, &a, &b, &c, &d) == 6) {
        switch (op) {
        case 0:
            sample(a, b, c, d);
            break;
        case 1:
            core.game_frame = (I16)frame;
            core.playerstate.car_steeringAngle = (I16)a;
            core.playerstate.car_speed2 = (I16)b;
            mousesteer();
            break;
        case 2:
            gm_playmode = 2;
            inrepflg = 1;
            timeraud = 1;
            gameint();
            gm_playmode = 0;
            inrepflg = 0;
            break;
        case 3:
            port_input_handle_event(SDL_EVENT_WINDOW_FOCUS_LOST, 0, 0);
            break;
        case 4:
            port_input_handle_event(SDL_EVENT_WINDOW_FOCUS_GAINED, 0, 0);
            break;
        default:
            return 4;
        }
        port_input_mouse_get(&mouse_x, NULL, &mouse_buttons);
        printf("%u %u %u %d %u", (unsigned)(unsigned char)tape[frame],
               (unsigned)tmr2, (unsigned)port_input_key_state(0x1e), mouse_x, mouse_buttons);
        for (i = 0; i < 64; ++i)
            if (replay_steer_flag[i])
                printf(" %u", i);
        puts("");
    }
    SDL_Quit();
    return 0;
}




