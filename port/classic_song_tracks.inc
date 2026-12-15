/* Host substitute for lib/audiores.c:audio_map_song_tracks. */
extern int port_memory_span(const void *, size_t *, size_t *);

static uint32_t song_track_offset(const U8 *offsets, size_t index)
{
    const U8 *p = offsets + index * RESOURCE_OFFSET_BYTES;
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void relocate_song_track(U8 *reference, I16 count, U8 *names,
                                const U8 *offsets, U8 *data, size_t data_size)
{
    U8 name[5] = {reference[0], reference[1], reference[2], reference[3], 0};
    I16 index = audioresource_get_chunk_index(0, count, name, (I8 *)names);
    if (index >= 0) {
        uint32_t offset = song_track_offset(offsets, (size_t)index);
        if (offset < data_size) {
            U8 *target = data + offset;
            audioresource_copy_4_bytes(reference, (U8 *)&target);
        }
    }
}

void FAR audio_map_song_tracks(U8 FAR *song)
{
    size_t song_offset, size, data_start, count, i;
    U8 *names, *offsets;

    if (!port_memory_span(song, &song_offset, &size) ||
        song_offset > UINT16_MAX)
        return;
    /* Audio resources start at offset zero in their allocated segment.
       Subresources keep that segment and advance the offset word. */
    if (size > 0x10000u - song_offset)
        size = 0x10000u - song_offset;
    if (size < RESOURCE_DIRECTORY_HEADER_BYTES)
        return;
    count = song[RESOURCE_COUNT_OFFSET] |
            ((size_t)song[RESOURCE_COUNT_OFFSET + 1] << 8);
    if (count > INT16_MAX ||
        count > (size - RESOURCE_DIRECTORY_HEADER_BYTES) / (4 + RESOURCE_OFFSET_BYTES))
        return;
    names = song + RESOURCE_DIRECTORY_HEADER_BYTES;
    offsets = names + count * 4;
    data_start = RESOURCE_DIRECTORY_HEADER_BYTES + count * (4 + RESOURCE_OFFSET_BYTES);

    for (i = 0; i < count; ++i) {
        uint32_t relative = song_track_offset(offsets, i);
        size_t start, cur, end;
        uint16_t far_end;

        if (relative >= size - data_start)
            continue;
        start = data_start + relative;
        if (size - start < AUDIO_TRACK_SPAN_BYTES)
            continue;
        cur = start + AUDIO_TRACK_SPAN_BYTES;
        if (audioresource_compare_chunknames(0, names + i * 4, (U8 *)"hdr1", 4)) {
            size_t instruments, tracks;
            if (size - cur <= AUDIO_HDR1_POST_SPAN_PREFIX_BYTES)
                continue;
            cur += AUDIO_HDR1_POST_SPAN_PREFIX_BYTES;
            instruments = song[cur++];
            if (instruments * AUDIO_HDR1_INSTRUMENT_POINTER_BYTES >= size - cur)
                continue;
            cur += instruments * AUDIO_HDR1_INSTRUMENT_POINTER_BYTES;
            tracks = song[cur++];
            while (tracks-- != 0 && size - cur >= AUDIO_HDR1_TRACK_ENTRY_BYTES) {
                relocate_song_track(song + cur, (I16)count, names, offsets,
                                    song + data_start, size - data_start);
                cur += AUDIO_HDR1_TRACK_ENTRY_BYTES;
            }
            continue;
        }

        /* Locked load 164857..164881 adds the offset word to itself,
           preserving the segment. This bound is computed from &cur. */
        far_end = (uint16_t)(2u * (song_offset + start));
        if (far_end <= song_offset)
            continue;
        end = far_end - song_offset;
        if (end > size)
            end = size;
        while (cur < end) {
            size_t advance;
            /* The original tests the FAR bound before starting an event.
               A started event can finish wherever its allocation permits. */
            while (cur < size && (song[cur++] & AUDIO_EVENT_BASE128_CONTINUATION))
                ;
            if (cur == size)
                break;
            switch (song[cur] - AUDIO_EVENT_CONTROL_FIRST) {
            case AUDIO_EVENT_CASE_CALL:
                advance = AUDIO_CALL_EVENT_PREFIX_BYTES + AUDIO_SUBTRACK_NAME_BYTES;
                if (advance > size - cur)
                    goto next_track;
                relocate_song_track(song + cur + AUDIO_CALL_EVENT_PREFIX_BYTES,
                                    (I16)count, names, offsets,
                                    song + data_start, size - data_start);
                break;
            case AUDIO_EVENT_CASE_SELECT_RESOURCE: case AUDIO_EVENT_CASE_TEMPO:
            case AUDIO_EVENT_CASE_PROGRAM_VALUE: case AUDIO_EVENT_CASE_MAX_VOICES:
            case AUDIO_EVENT_CASE_NOTE_PRIORITY: case AUDIO_EVENT_CASE_LOOP_BEGIN:
            case AUDIO_EVENT_CASE_VELOCITY: case AUDIO_EVENT_CASE_CHANNEL:
            case AUDIO_EVENT_CASE_CHUNK_VALUE:
                advance = AUDIO_ONE_PARAM_EVENT_BYTES;
                break;
            case AUDIO_EVENT_CASE_CONTROLLER: case AUDIO_EVENT_CASE_WORD_PARAMETER:
                advance = AUDIO_TWO_PARAM_EVENT_BYTES;
                break;
            case AUDIO_EVENT_CASE_META: case AUDIO_EVENT_CASE_RAW_BYTES:
                if (size - cur < 2)
                    goto next_track;
                advance = 2u + song[cur + 1];
                break;
            case AUDIO_EVENT_CASE_RETURN: case AUDIO_EVENT_CASE_STOP:
            case AUDIO_EVENT_CASE_RESTART: case AUDIO_EVENT_CASE_LOOP_END:
                advance = 1;
                break;
            default:
                if (song[cur] >= AUDIO_RELOC_NOTE_PARAM_BOUNDARY)
                    ++cur;
                if (cur == size)
                    goto next_track;
                ++cur;
                while (cur < size && (song[cur++] & AUDIO_EVENT_BASE128_CONTINUATION))
                    ;
                continue;
            }
            if (advance > size - cur)
                break;
            cur += advance;
        }
    next_track:
        ;
    }
}
