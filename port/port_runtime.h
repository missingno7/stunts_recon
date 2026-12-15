#ifndef STUNTS_PORT_RUNTIME_H
#define STUNTS_PORT_RUNTIME_H

#include <stddef.h>
#include <stdint.h>

#define PORT_SCREEN_WIDTH 320
#define PORT_SCREEN_HEIGHT 200
#define PORT_FRAMEBUFFER_BYTES (PORT_SCREEN_WIDTH * PORT_SCREEN_HEIGHT)
#define PORT_VIDEO_MEMORY_BYTES 0x10000u
#define PORT_DOS_ADDRESS_BYTES 0x100000u
#define PORT_GAMESTATE_BYTES 0x460u
#define PORT_TIMER_PERIOD_NS 10000154ull

typedef enum PortFarSpace {
    PORT_FAR_REAL = 0,
    PORT_FAR_HANDLE = 1
} PortFarSpace;

/* A logical far address. Never cast this value directly to a host pointer. */
typedef struct PortFarPtr {
    uint16_t segment;
    uint16_t offset;
    uint8_t space;
} PortFarPtr;

typedef struct PortMemoryStats {
    uint32_t allocations;
    uint32_t live_bytes;
    uint32_t high_water_bytes;
} PortMemoryStats;

typedef struct PortShape2D {
    uint16_t width;
    uint16_t height;
    uint16_t s2d_hotspot_x;
    uint16_t s2d_hotspot_y;
    uint16_t pos_x;
    uint16_t pos_y;
    uint8_t attributes[4];
} PortShape2D;

/* Match the recovered game's -fpack-struct=2 layout. Pointer-bearing fields
   stay host pointers; legacy segment offsets are kept in lineofs[]. */
#pragma pack(push, 2)
typedef struct PortSprite {
    PortShape2D *sprite_bitmapptr;
    uint16_t words[3];
    uint16_t *lineofs;
    uint16_t words2[9];
} PortSprite;
#pragma pack(pop)
#if UINTPTR_MAX == UINT32_MAX
_Static_assert(sizeof(PortSprite) == 32u,
               "PortSprite must match the game's two-byte-packed record");
_Static_assert(offsetof(PortSprite, lineofs) == 10u &&
               offsetof(PortSprite, words2) == 14u,
               "PortSprite field offsets must match the game ABI");
#endif

extern uint8_t port_framebuffer[PORT_VIDEO_MEMORY_BYTES];

struct SDL_Renderer;
typedef struct SDL_Renderer SDL_Renderer;

void port_trace_startup(uint64_t,const char *,int,int,int);
void port_trace_open(const char *path, const char *asset_root);
void port_trace_close(void);
void port_trace_timer_tick(uint64_t tick_id, uint64_t scheduled_ns,
                           uint64_t observed_ns);
uint64_t port_trace_sim_step(const uint8_t *game_state, size_t state_size);
void port_trace_input_keyboard(uint64_t sequence, uint64_t scheduled_ns,
                               uint64_t actual_ns, const uint8_t *codes,
                               size_t code_count);
void port_trace_key_consumed(uint16_t bios_word);
void port_trace_indexed_hashes(const uint8_t *indices, const uint8_t *palette6);
void port_trace_input_mouse(uint64_t sequence, uint64_t scheduled_ns,
                            uint64_t actual_ns, double u, double v,
                            uint16_t buttons);
void port_trace_video_publication(const char *reason);
void port_trace_host_present(uint64_t frame_id);
void port_trace_debug_capture(uint64_t frame_id, const char *directory);
void port_trace_audio_sink(void);
void port_trace_audio_publication(uint32_t frame_count);
void port_trace_host_stop(const char *reason);

void port_diagnostics_init(int debug, const char *root_override);
const char *port_diagnostics_trace_path(void);
const char *port_diagnostics_directory(void);
const char *port_diagnostics_build_id(void);
void port_diagnostics_note(const char *label, const char *value);
void port_diagnostics_close(int status, const char *reason);
int port_config_load(const char *path);
int port_config_frame_rate(void);
int port_config_detail_level(void);
int port_config_dirty_rects(void);
int port_config_startup_override(const char *,const char *,const char *);
int port_startup_seed_init(const char *seed);
void port_startup_trace(void);
int16_t port_startup_random_wait_count(void);
int port_test_random_wait_iterations(void);
int port_config_manual_word_check(void);
const char *port_config_renderer(void);

/* Generated port-only readers over the accepted GAMESTATE declaration. */
size_t port_game_state_copy(void *output, size_t capacity);
uint16_t port_game_frame_snapshot(void);
uint8_t port_game_mode_snapshot(void);
uint8_t port_game_inputmode_snapshot(void);
uint8_t port_game_replaymode_snapshot(void);
uint16_t port_game_rate_snapshot(void);
void port_guest_set_step_limit(uint64_t limit);
void port_guest_note_sim_step(uint64_t step_id);
void port_guest_stop_after_publication(void);
void port_guest_request_stop(const char *reason);
void port_guest_check_stop(void);
void port_timer_pump(void);
void port_guest_yield(void);
void port_guest_wait_until_ns(uint64_t deadline);
void port_timer_guest_begin(void);
void port_timer_guest_finish(void);
void port_timer_cancel(void);
int port_timer_host_wait(void);
int port_timer_host_grant(void);
uint64_t port_timer_raw_tick(void);
void port_input_set_queue_tick(uint64_t tick);
void port_input_queue_event(int type, int code, int value);
void port_input_apply_queued(uint64_t tick);
#ifdef PORT_TICK_HANDSHAKE
#define port_host_input_event port_input_queue_event
#else
#define port_host_input_event port_input_handle_event
#endif

uint32_t port_guest_activity_snapshot(void);
void port_guest_notify_activity(void);
void port_guest_wait_for_activity(uint32_t observed);
void port_guest_exit(int status);
void port_guest_set_exit_status(int status);

void port_runtime_set_asset_root(const char *root);
int port_runtime_set_save_root(const char *root);
const char *port_runtime_asset_root(void);
void port_stub_fail(const char *symbol);
void port_guest_unwind(const char *symbol);

void port_memory_init(void);
void *port_memory_alloc(size_t size, const char *owner, PortFarPtr *address_out);
void port_memory_free(void *pointer);
PortFarPtr port_far_normalize(PortFarPtr pointer);
PortFarPtr port_far_add(PortFarPtr pointer, uint32_t amount);
void *port_far_resolve(PortFarPtr pointer, size_t extent);
int port_far_from_host(const void *pointer, PortFarPtr *address_out,
                       size_t *remaining_out);
int port_memory_span(const void *pointer, size_t *offset, size_t *remaining);
PortMemoryStats port_memory_stats(void);
uint16_t unlockedmemory(void);
int port_memory_extent(const void *pointer, size_t *remaining_out);
int port_memory_resize(void *pointer, size_t size);
void *reservememory(const char *name, uint16_t paragraphs);
void *mmgr_alloc_farmem(uint32_t bytes);
void freememory(void *pointer);
void purgememory(void *pointer);

int port_fs_open_read(const char *path);
int32_t port_fs_read(int handle, void *buffer, uint32_t bytes);
int32_t port_fs_seek(int handle, int32_t offset, int origin);
void port_fs_close(int handle);
void *port_fs_load(const char *path, size_t *length_out,
                   PortFarPtr *address_out);
int port_fs_exists(const char *path);
int port_fs_find(const char *pattern, char *found, size_t capacity);
void *loadfileat(const char *filename, void *destination);
void file_load_shape2d_expand(uint8_t *archive, int8_t *output);
void file_load_shape2d_palmap_apply(uint8_t *archive,
                                    const uint8_t *palette_map);
void abortmessage(const char *format, ...);

int port_resource_decompress(const uint8_t *source, size_t source_size,
                             uint8_t **output, size_t *output_size);

uint8_t *port_video_pixels(void);
int port_video_init(SDL_Renderer *renderer);
void port_video_set_palette(uint16_t first, uint16_t count,
                            const uint8_t *rgb6);
void port_video_set_capture_dir(const char *path);
void port_video_set_render_capture_dir(const char *path);
void port_video_set_debug_capture_dir(const char *path);
int port_video_debug_capture_enabled(void);
void port_video_debug_capture(void);
void port_video_publish(const char *reason);
void port_video_present(void);
void port_video_mouse_to_logical(int window_w, int window_h, int output_w,
    int output_h, float x, float y, int *logical_x, int *logical_y);
void port_video_request_redraw(int reupload);
uint8_t port_video_read_status_1(void);
int port_test_startup_seed_load(const char *path);
void port_test_random_wait_begin(void);
int port_test_random_wait_status(uint8_t *status_out);
void port_test_random_wait_end(void);
uint32_t port_test_random_wait_read_count(void);
void port_video_shutdown(void);
void port_sprite_init(void);

PortSprite *sprite_make_window(uint16_t width, uint16_t height, uint16_t color);
void removewindow(void *window);
void sprite_setup1_from_arg_pointer(const PortSprite *sprite);
void sprite_set_1_from_argptr(const PortSprite *sprite);
void displaywindow(void);
void sprite_copy_2_to_1_2(void);
void restorewindow(const PortSprite *sprites);
void savewindow(PortSprite *sprites);
void clearwindow(uint8_t color);
void readf(PortShape2D *shape);
void drawrectc(int16_t x, int16_t y, int16_t width,
                      int16_t height, int16_t color);
void xorrectc(int16_t x, int16_t y, int16_t width,
                      int16_t height, int16_t color);
void clippix(int16_t left, int16_t right, int16_t top, int16_t bottom);
void movfxya(const PortShape2D *shape, int16_t x, int16_t y);
void movf(const PortShape2D *shape);
void movpackf(const PortShape2D *shape);
void movpackfxya(const PortShape2D *shape, int16_t x, int16_t y);
int16_t port_parse_shape2d_helper3(const uint8_t *source, uint16_t max_pixels);
void movpackcfxya(const PortShape2D *shape, int16_t x, int16_t y);
void movpackcf(const PortShape2D *shape);
void readfxya(PortShape2D *shape, int16_t x, int16_t y);
void andcfxya(const PortShape2D *shape, int16_t x, int16_t y);
void movcfxya(const PortShape2D *shape, int16_t x, int16_t y);
void andcfxy(const PortShape2D *shape, int16_t x, int16_t y);
void orcfxya(const PortShape2D *shape, int16_t x, int16_t y);
void orcfxy(const PortShape2D *shape, int16_t x, int16_t y);
void movcf(const PortShape2D *shape);
void sprite_blit_dither_phase(const PortShape2D *shape, int16_t phase);
void sprite_blit_to_video(PortSprite *window, uint16_t mode);
void port_sprite_plot_active(int16_t x, int16_t y, uint8_t color);
void port_sprite_plot_font(int16_t x, int16_t y, uint8_t color);
void writepixelc(int16_t x, int16_t y, int16_t color);
void preRender_line(int16_t x1, int16_t y1, int16_t x2, int16_t y2,
                    int16_t color);
void drawpolypt(int16_t color, int16_t point_count,
                       const int16_t *points);
void drawpolyp(int16_t color, int16_t point_count,
                           const int16_t *points);
void preRender_wheel_helper4(int16_t color, int16_t point_count, ...);

void setfont(const void *font_data);
void port_line_input_select_font(const void *font_data);
void textcolor(uint16_t foreground, uint16_t background);
void fortextxy(const char *text, int16_t x, int16_t y);
void movtxy(const char *text, int16_t x, int16_t y);
int16_t textnpixels(const char *text, uint16_t count);
int16_t textpixels(const char *text);
int16_t intsin(uint16_t angle);
int16_t intcos(uint16_t angle);
int16_t fixedmult(int16_t left, int16_t right);
int16_t intatan(int16_t z, int16_t x);
uint16_t inthypot(int16_t z, int16_t y);
int polarRadius2D(int z, int y);
void projectp(const int16_t *vector, int16_t *point);
void zclipline(int16_t *first, int16_t *second, int16_t *output,
                   int16_t target_depth);
void transmult(const int16_t *right_matrix, const int16_t *left_matrix,
                  int16_t *output_matrix);
void mat_invert(int16_t *input_matrix, int16_t *output_matrix);
void setprojectp(int16_t x_angle, int16_t y_angle,
                    int16_t width, int16_t height);
int16_t thicknessxp(int16_t factor, int16_t divisor);
void mat_vec(const int16_t *input, const int16_t *matrix,
             int16_t *output);
uint16_t calcrpm(uint16_t current_rpm, uint16_t speed,
                               uint16_t gear_ratio, int16_t changing_gear,
                               uint16_t idle_rpm);

void port_timer_start(void);
void port_timer_stop(void);
uint64_t port_timer_tick_count(void);
uint64_t port_timer_machine_time_ns(void);
int port_timer_game_enabled(void);
void port_timer_mark_game_enabled(int enabled);
void timer_setup_interrupt(void);
void addtimer(void (*callback)(void));
void deltimer(void (*callback)(void));
uint32_t elapsedticks(void);
uint32_t gettick(void);
void port_timer_test_seed_counter(uint32_t counter);
void timedwait(uint32_t ticks);
void port_timer_copy_counter_words(uint16_t ticks_low, uint16_t ticks_high);
int16_t testticks(void);
void setbiosticks(int32_t ticks);
int16_t testbiosticks(void);
void waitbios(int32_t ticks);

void port_input_init(void);
void port_input_shutdown(void);
int port_sprite_active_view(uint8_t **pixels, size_t *extent, PortSprite **sprite);
void port_input_handle_event(int event_type, int scancode, int pressed);
uint8_t port_input_key_state(uint16_t dos_scan);
int port_input_dos_scan(int sdl_scancode);
void port_input_mouse_get(int16_t *x, int16_t *y, uint16_t *buttons);
void port_input_mouse_set(int16_t x, int16_t y);
void port_input_mouse_set_buttons(uint16_t buttons);
void port_input_apply_dos_scancode(uint8_t code);
int port_input_script_load(const char *path);
void port_input_script_pump(uint64_t now_ns);
void port_input_script_phase(unsigned phase);
void port_input_script_poll(void);
void port_input_script_key_consumed(void);
void port_input_script_step(uint16_t frame);
void port_input_reset_mouse(void);
void port_input_enable_test_auto_protection(int enabled);
int port_input_test_auto_protection_enabled(void);
int port_input_type_test_text(const char *text);
void port_random_test_set_state(uint32_t state);
int16_t port_random_test_rand(void);
void mysetseeds(const uint8_t *seed);
void mygetseeds(uint8_t *seed_out);
int16_t myrandom(void);
void port_input_mouse_set_x_bounds(int16_t min_x, int16_t max_x);
void port_input_mouse_set_y_bounds(int16_t min_y, int16_t max_y);
void kb_init_interrupt(void);
void kb_shift_checking2(void);
int16_t testkey(void);
void interpretsub(uint16_t key, void (*callback)(void));
int16_t normkeyi(void);
int16_t normkey(void);
int16_t purgekey(void);
int16_t keystate(int16_t scan_code);
int16_t joystate(void);

int port_audio_silent_load(const char *driver_name);
int port_audio_is_silent(void);
void port_audio_shutdown(void);

void port_sdl_init(const char *title);
void port_sdl_init_headless(void);
void port_sdl_initial_size(int width, int height);
void port_sdl_hidden_window(void);
int port_sdl_poll(void);
void port_sdl_shutdown(void);
void port_sdl_sleep_until(uint64_t deadline_ns);

void clear_rect(int16_t, int16_t, int16_t, int16_t, int16_t);
void drawrect(int16_t, int16_t, int16_t, int16_t, int16_t);
void orfxya(const PortShape2D *, int16_t, int16_t);
void andfxya(const PortShape2D *, int16_t, int16_t);
void orpackf(const PortShape2D *);
void andpackf(const PortShape2D *);

void mcgatranslation(const uint8_t *source);
void mcgatransrange(uint16_t start, uint16_t count, const uint8_t *source);

#endif
