#ifndef STUNTS_NATIVE_WORD_ARITHMETIC_H
#define STUNTS_NATIVE_WORD_ARITHMETIC_H

#include <stdint.h>
#include <limits.h>

#if CHAR_BIT != 8
#error Stunts serialized octets require 8-bit bytes
#endif

/* Words and doublewords carry the original register bits. */
static inline uint16_t stunts_word(uint32_t bits)
{
    return (uint16_t)bits;
}

static inline uint32_t stunts_zero_extend_word(uint16_t bits)
{
    return bits;
}

static inline int32_t stunts_sign_extend_word(uint16_t bits)
{
    return (int32_t)bits - ((bits & UINT16_C(0x8000)) ? INT32_C(65536) : 0);
}

static inline int32_t stunts_signed_dword(uint32_t bits)
{
    return (int32_t)(bits & UINT32_C(0x7fffffff)) +
        ((bits & UINT32_C(0x80000000)) ? INT32_MIN : 0);
}

static inline uint16_t stunts_word_add(uint16_t left, uint16_t right)
{
    return (uint16_t)((uint32_t)left + right);
}

static inline uint16_t stunts_word_sub(uint16_t left, uint16_t right)
{
    return (uint16_t)((uint32_t)left - right);
}

static inline uint16_t stunts_word_mul(uint16_t left, uint16_t right)
{
    return (uint16_t)((uint32_t)left * right);
}

static inline int stunts_word_compare_unsigned(uint16_t left, uint16_t right)
{
    return (left > right) - (left < right);
}

static inline int stunts_word_compare_signed(uint16_t left, uint16_t right)
{
    return stunts_word_compare_unsigned((uint16_t)(left ^ UINT16_C(0x8000)),
                                        (uint16_t)(right ^ UINT16_C(0x8000)));
}

static inline uint32_t stunts_word_mul_unsigned_wide(uint16_t left, uint16_t right)
{
    return (uint32_t)left * right;
}

static inline uint32_t stunts_word_mul_signed_wide(uint16_t left, uint16_t right)
{
    return (uint32_t)(stunts_sign_extend_word(left) * stunts_sign_extend_word(right));
}

static inline uint32_t stunts_long_mul(uint32_t left, uint32_t right)
{
    return (uint32_t)((uint64_t)left * right);
}

/* Count is the effective distance after any instruction-specific masking. */
static inline uint32_t stunts_arithmetic_shift_right(uint32_t bits, unsigned count)
{
    uint32_t sign_fill = UINT32_C(0) - (bits >> 31);
    if (count >= 32)
        return sign_fill;
    return ((bits ^ sign_fill) >> count) ^ sign_fill;
}

static inline uint32_t stunts_msc_long_shift_right(uint32_t bits, uint16_t count)
{
    return stunts_arithmetic_shift_right(bits, (uint8_t)count);
}

static inline uint16_t stunts_word_shift_right(uint16_t bits, unsigned count)
{
    return stunts_word(stunts_arithmetic_shift_right(
        (uint32_t)stunts_sign_extend_word(bits), count));
}

static inline uint16_t stunts_fixed_mul(uint16_t left, uint16_t right, unsigned shift)
{
    return stunts_word(stunts_arithmetic_shift_right(
        stunts_word_mul_signed_wide(left, right), shift));
}

static inline uint16_t stunts_fixed_mul_wrapped(uint16_t left, uint16_t right, unsigned shift)
{
    return stunts_word_shift_right(stunts_word_mul(left, right), shift);
}

/* lib/gfxres.ASM:_fixedmult: take product bits 14..29, then add bit 13.
   This is floor((signed_product + 8192) / 16384), narrowed to one word.
   Ties round toward positive infinity, including negative products. */
static inline uint16_t stunts_fixed_mul_round14(uint16_t left, uint16_t right)
{
    uint32_t product = stunts_word_mul_signed_wide(left, right);
    return stunts_word_add(stunts_word(stunts_arithmetic_shift_right(product, 14)),
                           (uint16_t)((product >> 13) & 1u));
}

typedef enum stunts_division_status {
    STUNTS_DIVISION_OK,
    STUNTS_DIVISION_BY_ZERO,
    STUNTS_DIVISION_OVERFLOW
} stunts_division_status;

typedef struct stunts_division {
    uint32_t quotient;
    uint32_t remainder;
    stunts_division_status status;
} stunts_division;

static inline stunts_division stunts_long_div_unsigned(uint32_t numerator, uint32_t denominator)
{
    stunts_division result = {0, 0, STUNTS_DIVISION_BY_ZERO};
    if (denominator != 0) {
        result.quotient = numerator / denominator;
        result.remainder = numerator % denominator;
        result.status = STUNTS_DIVISION_OK;
    }
    return result;
}

static inline stunts_division stunts_long_div_signed(uint32_t numerator, uint32_t denominator)
{
    stunts_division result = {0, 0, STUNTS_DIVISION_BY_ZERO};
    if (denominator == 0)
        return result;
    if (numerator == UINT32_C(0x80000000) && denominator == UINT32_MAX) {
        /* The MSC long helper divides magnitudes and returns DX:AX bits. */
        result.quotient = numerator;
        result.status = STUNTS_DIVISION_OK;
        return result;
    }

    int32_t left = stunts_signed_dword(numerator);
    int32_t right = stunts_signed_dword(denominator);
    result.quotient = (uint32_t)(left / right);
    result.remainder = (uint32_t)(left % right);
    result.status = STUNTS_DIVISION_OK;
    return result;
}

static inline stunts_division stunts_word_div_unsigned(uint16_t numerator, uint16_t denominator)
{
    return stunts_long_div_unsigned(numerator, denominator);
}

static inline stunts_division stunts_word_div_signed(uint16_t numerator, uint16_t denominator)
{
    stunts_division result = {0, 0, STUNTS_DIVISION_OVERFLOW};
    if (numerator == UINT16_C(0x8000) && denominator == UINT16_MAX)
        return result;

    result = stunts_long_div_signed((uint32_t)stunts_sign_extend_word(numerator),
                                    (uint32_t)stunts_sign_extend_word(denominator));
    result.quotient = stunts_word(result.quotient);
    result.remainder = stunts_word(result.remainder);
    return result;
}

static inline uint16_t stunts_angle_wrap(uint32_t bits)
{
    return (uint16_t)(bits & UINT32_C(0x03ff));
}

/* The caller must supply a live span of at least two/four bytes. These
   operations permit arbitrary byte alignment and do not create typed aliases.
   They do not make a null or out-of-range resource pointer valid. */
static inline uint16_t stunts_load_le16(const void *source)
{
    const unsigned char *p = (const unsigned char *)source;
    return (uint16_t)((uint32_t)p[0] | ((uint32_t)p[1] << 8));
}

static inline uint32_t stunts_load_le32(const void *source)
{
    const unsigned char *p = (const unsigned char *)source;
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static inline void stunts_store_le16(void *destination, uint16_t bits)
{
    unsigned char *p = (unsigned char *)destination;
    p[0] = (unsigned char)bits;
    p[1] = (unsigned char)(bits >> 8);
}

static inline void stunts_store_le32(void *destination, uint32_t bits)
{
    unsigned char *p = (unsigned char *)destination;
    p[0] = (unsigned char)bits;
    p[1] = (unsigned char)(bits >> 8);
    p[2] = (unsigned char)(bits >> 16);
    p[3] = (unsigned char)(bits >> 24);
}

#endif
