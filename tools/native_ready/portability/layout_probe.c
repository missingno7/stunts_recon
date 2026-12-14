#include <limits.h>
#include <stddef.h>

#include "stunts_structs_target.h"
#include "gamerec.h"
#include "resource.h"

_Static_assert(CHAR_BIT == 8, "one byte per wire octet");

_Static_assert(sizeof(stunts_GAMEINFO) == 0x1a, "replay header size");
_Static_assert(offsetof(stunts_GAMEINFO, game_trackname) == 0x0d, "replay track name");
_Static_assert(offsetof(stunts_GAMEINFO, game_framespersec) == 0x16, "replay frame rate");
_Static_assert(offsetof(stunts_GAMEINFO, game_recordedframes) == 0x18, "replay frame count");
_Static_assert(sizeof(struct GAMEINFO) == 0x1a, "accepted replay header size");
_Static_assert(offsetof(struct GAMEINFO, game_recordedframes) == 0x18, "accepted frame count");
_Static_assert(REPLAY_FILE_PREFIX_BYTES == sizeof(stunts_GAMEINFO) + 2 * (30 * 30 + 1),
               "replay input starts after both track planes");

_Static_assert(sizeof(struct HighScoreRecord) == 0x34, "high-score record stride");
_Static_assert(offsetof(struct HighScoreRecord, marker) == 0x32, "high-score marker");
_Static_assert(HIG_TABLE_BYTES == 7 * sizeof(struct HighScoreRecord), "high-score table size");

_Static_assert(sizeof(stunts_SIMD) == 776, "SIMD resource extent");
_Static_assert(offsetof(stunts_SIMD, aerorestable) == 772, "SIMD runtime pointer slot");
_Static_assert(sizeof(st_target_far_dataptr16_t) == 4, "far pointer token on disk");

_Static_assert(sizeof(stunts_SHAPE2D_16) == 16, "2D shape pixel header");
_Static_assert(offsetof(stunts_SHAPE2D_16, s2d_plane_color0) == 12, "first plane descriptor");
_Static_assert(sizeof(stunts_SHAPE3DHEADER) == 4, "3D shape table header");
_Static_assert(offsetof(stunts_SHAPE3DHEADER, header_numpaints) == 2, "3D paint count");
_Static_assert(sizeof(stunts_VECTOR) == 6, "3D vertex stride");
_Static_assert(offsetof(stunts_VECTOR, z) == 4, "3D vertex z word");
