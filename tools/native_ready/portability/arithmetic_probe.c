#include "word_arithmetic.h"

#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

static int compare(int64_t left, int64_t right)
{
    return (left > right) - (left < right);
}

static int64_t floor_shift(int64_t value, unsigned count)
{
    int64_t divisor = INT64_C(1) << count;
    return value >= 0 ? value / divisor : -((-value + divisor - 1) / divisor);
}

static void test_words(void)
{
    static const uint16_t edges[] = {0, 1, 0x3ff, 0x400, 0x7fff, 0x8000, 0xfffe, 0xffff};
    for (uint32_t i = 0; i <= UINT16_MAX; ++i) {
        uint16_t word = (uint16_t)i;
        int64_t signed_word = i < 32768 ? (int64_t)i : (int64_t)i - 65536;
        assert(stunts_word(i + UINT32_C(0xef010000)) == word);
        assert(stunts_zero_extend_word(word) == i);
        assert(stunts_sign_extend_word(word) == signed_word);
        assert(stunts_angle_wrap(i) == i % 1024);
        assert(stunts_angle_wrap(i + UINT32_C(0xffff0000)) == i % 1024);
        /* Deliberately offset bytes; check against independent byte values. */
        unsigned char bytes[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        stunts_store_le16(bytes + 1, word);
        assert(bytes[0] == 0 && bytes[3] == 0);
        assert(bytes[1] == i % 256 && bytes[2] == i / 256);
        assert(stunts_load_le16(bytes + 1) == i);
        uint32_t dword = (i << 16) | (UINT32_C(65535) - i);
        stunts_store_le32(bytes + 3, dword);
        for (unsigned byte_index = 0; byte_index < 4; ++byte_index)
            assert(bytes[3 + byte_index] == ((dword >> (8 * byte_index)) & 255));
        assert(bytes[7] == 0);
        assert(stunts_load_le32(bytes + 3) == dword);
        assert(stunts_signed_dword(dword) == (dword < UINT32_C(0x80000000)
            ? (int64_t)dword : (int64_t)dword - INT64_C(4294967296)));
        for (unsigned shift = 0; shift <= 17; ++shift)
            assert(stunts_word_shift_right(word, shift) == (uint16_t)floor_shift(signed_word, shift));

        for (size_t j = 0; j < sizeof(edges) / sizeof(edges[0]); ++j) {
            uint16_t edge = edges[j];
            int64_t signed_edge = edge < 32768 ? (int64_t)edge : (int64_t)edge - 65536;
            int64_t signed_product = signed_word * signed_edge;
            uint16_t low_product = (uint16_t)signed_product;
            int64_t signed_low = low_product < 32768
                ? (int64_t)low_product : (int64_t)low_product - 65536;

            assert(stunts_word_add(word, edge) == (uint16_t)((int64_t)i + edge));
            assert(stunts_word_sub(word, edge) == (uint16_t)((int64_t)i - edge));
            assert(stunts_word_mul(word, edge) == (uint16_t)((uint64_t)i * edge));
            assert(stunts_word_compare_signed(word, edge) == compare(signed_word, signed_edge));
            assert(stunts_word_compare_unsigned(word, edge) == compare(i, edge));
            assert(stunts_word_mul_signed_wide(word, edge) == (uint32_t)signed_product);
            assert(stunts_word_mul_unsigned_wide(word, edge) == (uint64_t)i * edge);
            assert(stunts_fixed_mul(word, edge, 14) == (uint16_t)floor_shift(signed_product, 14));
            assert(stunts_fixed_mul_wrapped(word, edge, 8) == (uint16_t)floor_shift(signed_low, 8));
            assert(stunts_fixed_mul_round14(word, edge) ==
                   (uint16_t)floor_shift(signed_product + 8192, 14));

            stunts_division u = stunts_word_div_unsigned(word, edge);
            stunts_division s = stunts_word_div_signed(word, edge);
            if (edge == 0) {
                assert(u.status == STUNTS_DIVISION_BY_ZERO);
                assert(s.status == STUNTS_DIVISION_BY_ZERO);
            } else {
                assert(u.status == STUNTS_DIVISION_OK);
                assert(u.quotient == i / edge && u.remainder == i % edge);
                if (signed_word == -32768 && signed_edge == -1) {
                    assert(s.status == STUNTS_DIVISION_OVERFLOW);
                } else {
                    assert(s.status == STUNTS_DIVISION_OK);
                    assert(s.quotient == (uint16_t)(signed_word / signed_edge));
                    assert(s.remainder == (uint16_t)(signed_word % signed_edge));
                }
            }
        }
    }

    assert(stunts_arithmetic_shift_right(UINT32_C(0x80000000), 0) == UINT32_C(0x80000000));
    assert(stunts_arithmetic_shift_right(UINT32_C(0x80000000), 31) == UINT32_MAX);
    assert(stunts_arithmetic_shift_right(UINT32_C(0x80000000), 32) == UINT32_MAX);
    assert(stunts_arithmetic_shift_right(UINT32_C(0x7fffffff), 33) == 0);
    assert(stunts_long_div_unsigned(1, 0).status == STUNTS_DIVISION_BY_ZERO);
    assert(stunts_long_div_signed(UINT32_MAX, 0).status == STUNTS_DIVISION_BY_ZERO);
}

static void print_division(stunts_division value)
{
    printf("%u %08" PRIx32 " %08" PRIx32 "\n", (unsigned)value.status,
           value.quotient, value.remainder);
}

static int machine_rows(void)
{
    char operation;
    uint32_t left;
    uint32_t right;
    while (scanf(" %c %" SCNx32 " %" SCNx32, &operation, &left, &right) == 3) {
        switch (operation) {
        case 'm':
            printf("%08" PRIx32 "\n", stunts_long_mul(left, right));
            break;
        case 'a':
            printf("%08" PRIx32 "\n", stunts_msc_long_shift_right(left, (uint16_t)right));
            break;
        case 'f':
            printf("%08" PRIx32 "\n", (uint32_t)stunts_fixed_mul_round14(
                (uint16_t)left, (uint16_t)right));
            break;
        case 'p':
            /* Numeric FAR token only: original audio bound doubles the offset
               while retaining the segment. Never form a host pointer here. */
            printf("%08" PRIx32 "\n", (left & UINT32_C(0xffff0000)) |
                   (uint32_t)stunts_word_add((uint16_t)left, (uint16_t)left));
            break;
        case 's':
            print_division(stunts_long_div_signed(left, right));
            break;
        case 'u':
            print_division(stunts_long_div_unsigned(left, right));
            break;
        case 'e': {
            uint32_t numerator = stunts_word_mul_signed_wide((uint16_t)left, 25);
            stunts_division output = stunts_long_div_unsigned(numerator, (uint16_t)right);
            assert(output.status == STUNTS_DIVISION_OK);
            printf("%08" PRIx32 "\n", (uint32_t)stunts_word_shift_right(
                stunts_word(output.quotient), 1));
            break;
        }
        case 'w': {
            uint16_t scaled = stunts_fixed_mul_wrapped(70, (uint16_t)left, 8);
            uint16_t threshold = stunts_word_mul(stunts_word_sub(100, scaled), 256);
            printf("%04x %d\n", (unsigned)threshold,
                   stunts_word_compare_unsigned((uint16_t)right, threshold) > 0);
            break;
        }
        default:
            return 1;
        }
    }
    return feof(stdin) ? 0 : 1;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "machine") == 0)
        return machine_rows();
    test_words();
    return 0;
}
