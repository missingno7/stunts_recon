#ifndef STUNTS_PORT_CLASSIC_WHEEL_H
#define STUNTS_PORT_CLASSIC_WHEEL_H

#include <stdint.h>

/* Original race stack, SS:CA46 and SS:CA5A. A nonzero integer step
   replaces all four words. Between calls other owners can replace
   individual words. These are numeric inputs, never host addresses. */
typedef struct PortClassicWheel {
    uint16_t player[4];
    uint16_t opponent[4];
    int world_width;
} PortClassicWheel;

extern PortClassicWheel port_classic_wheel;

/* movecar BP differs by 20 bytes. The player's localPlane starts at
   BP-134h. Its fifth through eighth coefficients overlap the opponent. */
static inline void port_classic_plane(int opponent, const int16_t matrix[9])
{
    if (!opponent) {
        uint16_t *words = port_classic_wheel.opponent;
        for (int i = 0; i < 4; ++i)
            words[i] = (uint16_t)matrix[4 + i];
    }
}

/* INIT_OBJECTS_BUFFER's second makematrix (14E5C) has BP=CA70.
   With at least two active axes it calls transmult. SI contains the
   Z/X/Y presence bits and the far return uses the stock load segment. */
static inline void port_classic_begin_world(int width, int bank, int elevation, int heading)
{
    unsigned axes = (bank ? 4u : 0u) | (elevation ? 2u : 0u) | (heading ? 1u : 0u);
    port_classic_wheel.world_width = width;
    if ((axes & (axes - 1u)) != 0) {
        uint16_t *words = port_classic_wheel.opponent;
        words[0] = (uint16_t)axes; /* transmult saves SI at 229F5 */
        words[1] = 0xca70;
        words[2] = (axes == 7 ? 0x1635a : 0x162ca) - 0x14d60;
        words[3] = 0x0824 + 0x14d6;
    }
}

/* DRAW_OBJECTS has BP=CA9A on the race path. The source cursor at
   BP-3Eh is relative to the polygon pool. Its segment is the measured
   stock AD15 allocation. The pattern temporary at BP-40h can survive
   later solid faces. */
static inline void port_classic_polygon(uint16_t end_offset, int kind,
                                        const int16_t *patterns, uint16_t material)
{
    if (!port_classic_wheel.world_width) return;
    uint16_t *words = port_classic_wheel.opponent;
    words[1] = end_offset;
    words[2] = 0x42ec;
    if (kind == 1) words[0] = (uint16_t)patterns[material]; /* 1608F */
    if (kind == 2) words[0] = 2u * material;    /* 1611D */
    if (kind == 0) {
        /* drawpolypt BP=CA4A. polycmn saves the inclusive clip limits.
           The two words above them are saved BP and the return IP. */
        words = port_classic_wheel.player;
        words[0] = (uint16_t)(port_classic_wheel.world_width - 1);
        words[1] = 0;
        words[2] = 0xca9a;
        words[3] = 0x1607f - 0x14d60;
    }
}

void port_classic_crack_record(PortClassicWheel *wheel, int16_t x1, int16_t y1,
                               int16_t x2, int16_t y2, int16_t index, uint16_t offset);

#endif
