// SPDX-License-Identifier: GPL-2.0
//! Rust translation of Linux's integer power helper from `lib/math/int_pow.c`.
//!
//! Standalone source-level port for review. Not yet wired into the kernel API.

/// Compute `base` raised to `exp`, with wrapping u64 arithmetic.
///
/// Wrapping multiplication preserves the modulo-2^64 behavior of C `u64`.
pub fn int_pow(mut base: u64, mut exp: u32) -> u64 {
    let mut result = 1u64;

    while exp != 0 {
        if exp & 1 != 0 {
            result = result.wrapping_mul(base);
        }
        exp >>= 1;
        base = base.wrapping_mul(base);
    }

    result
}

#[cfg(test)]
mod tests {
    use super::int_pow;

    #[test]
    fn computes_integer_powers() {
        assert_eq!(int_pow(2, 10), 1024);
        assert_eq!(int_pow(3, 5), 243);
    }

    #[test]
    fn zero_exponent_is_one() {
        assert_eq!(int_pow(0, 0), 1);
        assert_eq!(int_pow(99, 0), 1);
    }

    #[test]
    fn preserves_unsigned_overflow_semantics() {
        assert_eq!(int_pow(u64::MAX, 2), 1);
    }
}
