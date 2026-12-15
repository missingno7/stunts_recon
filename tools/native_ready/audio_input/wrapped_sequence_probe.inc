/* Compile the host mapper and generated event window with synthetic storage. */
#define FAR
#define far
#define HUGE
#define _loadds
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
typedef int16_t I16;
typedef char I8;
typedef uint8_t U8;
typedef uint16_t U16;
typedef uint32_t U32;

/* GENERATED TYPES AND CONSTANTS */

static U8 audio_resource_buffer[260];
static struct AudioEvent audio_event_read_buffer, audioevent;
static struct AudioChunk audiochunktable[24];
static U8 g_audchnkvalue[24];
static U8 audio_driver_mode, g_musicvolumesetting;
static U16 mus_samplelimit, snd_sample_rate_phase;
static U8 audio_update_lock, audio_timer_reentry_lock, audio_song_ready;
static U8 audioflag2, audio_pause_in_progress, block_audio_num, g_audiodrvvoices_count;
static U8 audioblock[24];
static struct AudioVoice snd_voices_tbl[16];
static U8 *audiodriverbinary = (U8 *)1;


static U8 song[384];
static size_t base_offset;
int port_memory_span(const void *p, size_t *prefix, size_t *remaining)
{
    if (p != song)
        return 0;
    *prefix = base_offset;
    *remaining = sizeof song;
    return 1;
}

#define cap toupper
static void unexpected(void) { fputs("Unexpected driver or event call\n", stderr); abort(); }
void audio_driver_func1E(I16 a, I16 b) { if (a != 16 || b != 16) unexpected(); }
void audio_init_chunk(I16 a, ...) { (void)a; unexpected(); }
I8 *find_audio_chunk_data(U8 p, struct AudioChunk *c) { (void)p; (void)c; unexpected(); return NULL; }
void audio_set_chunk_volume(I16 a, U8 b) { (void)a; (void)b; unexpected(); }
void apply_audio_voice_event(I16 a, U8 b, I16 c) { (void)a; (void)b; (void)c; unexpected(); }
void set_audio_voice_parameter(I16 a, I16 b) { (void)a; (void)b; unexpected(); }
I16 process_audio_event(struct AudioEvent *a, I16 b) { (void)a; (void)b; unexpected(); return 0; }

void port_audio_driver_39(I16 a, U8 *b) { (void)a; (void)b; unexpected(); }
void port_audio_driver_12(I16 a, void *b, I16 c) { (void)a; (void)b; (void)c; unexpected(); }
void port_audio_driver_21(I16 a, void *b, void *c, void *d) { (void)a; (void)b; (void)c; (void)d; unexpected(); }

void port_audio_driver_0c(I16 a, void *b) { (void)a; (void)b; unexpected(); }
void port_audio_driver_0f(I16 a, void *b) { (void)a; (void)b; unexpected(); }
void port_audio_driver_27(U16 a, void *b, void *c, void *d)
{
    (void)a; (void)b; (void)c; (void)d;
    unexpected();
}
static int poll_cursor;
void port_audio_driver_30(void *voices)
{
    if (voices != snd_voices_tbl)
        unexpected();
    poll_cursor = (int)((U8 *)audiochunktable[16].pos - song);
}

/* GENERATED WINDOWS */

static int pointer(const U8 *at, const U8 *expected, const char *literal)
{
    U8 *value;
    memcpy(&value, at, sizeof value);
    if (value == expected)
        return 1;
    return memcmp(at, literal, 4) == 0 ? 0 : -1;
}

int main(int argc, char **argv)
{
    FILE *fixture;
    struct AudioChunk *chunk = &audiochunktable[16];
    unsigned i;
    if (argc != 3 || !(fixture = fopen(argv[1], "rb")))
        return 2;
    if (fread(song, 1, sizeof song, fixture) != sizeof song)
        return 3;
    fclose(fixture);
    base_offset = strtoul(argv[2], NULL, 0);
    audio_map_song_tracks(song);
    printf("%d %d\n", pointer(song + 126, song + 144, "SUB1"),
           pointer(song + 216, song + 30, "ROOT"));
    if (base_offset >= 0x7ff0)
        return 0;
    chunk->pos = (I8 *)song + 34;
    for (i = 0; i < 4; ++i) {
        poll_cursor = -1;
        audiodriver_timer();
        printf("%d %d %u %lu %u\n", poll_cursor, chunk->pos ? (int)((U8 *)chunk->pos - song) : -1,
               chunk->depth, (unsigned long)(uint32_t)chunk->delay, g_audchnkvalue[16]);
    }
    return 0;
}


