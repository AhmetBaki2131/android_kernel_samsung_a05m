// SPDX-License-Identifier: GPL-2.0
//! Source-level Rust ports of small, architecture-independent Linux math helpers.
//!
//! These functions intentionally remain separate from the kernel build until
//! their ABI, configuration, and test integration are reviewed.

/// Port of Linux lib/math/int_pow.c::int_pow.
///
/// Uses wrapping multiplication to preserve C u64 overflow semantics.
pub fn int_pow(mut base: u64, mut exp: u32) -> u64 {
    let mut result = 1_u64;

    while exp != 0 {
        if (exp & 1) != 0 {
            result = result.wrapping_mul(base);
        }
        exp >>= 1;
        base = base.wrapping_mul(base);
    }

    result
}

/// Port of Linux lib/math/gcd.c::gcd for AArch64's 64-bit unsigned long.
pub fn gcd(mut a: u64, mut b: u64) -> u64 {
    if a == 0 {
        return b;
    }
    if b == 0 {
        return a;
    }

    let common_shift = (a | b).trailing_zeros();
    a >>= a.trailing_zeros();
    b >>= b.trailing_zeros();

    loop {
        if a > b {
            core::mem::swap(&mut a, &mut b);
        }

        b -= a;
        if b == 0 {
            return a << common_shift;
        }
        b >>= b.trailing_zeros();
    }
}

/// Port of Linux lib/math/lcm.c::lcm with C unsigned wrapping semantics.
pub fn lcm(a: u64, b: u64) -> u64 {
    if a == 0 || b == 0 {
        0
    } else {
        (a / gcd(a, b)).wrapping_mul(b)
    }
}


/// Port of Linux lib/math/int_sqrt.c::int_sqrt for AArch64 unsigned long.
pub fn int_sqrt(mut x: u64) -> u64 {
    if x <= 1 {
        return x;
    }

    let highest_bit = 63 - x.leading_zeros();
    let mut m = 1_u64 << (highest_bit & !1);
    let mut y = 0_u64;

    while m != 0 {
        let b = y + m;
        y >>= 1;

        if x >= b {
            x -= b;
            y += m;
        }
        m >>= 2;
    }

    y
}

/// Port of Linux lib/math/lcm.c::lcm_not_zero.
pub fn lcm_not_zero(a: u64, b: u64) -> u64 {
    let value = lcm(a, b);
    if value != 0 {
        value
    } else if b != 0 {
        b
    } else {
        a
    }
}

#[cfg(test)]
mod tests {
    use super::{gcd, int_pow, int_sqrt, lcm, lcm_not_zero};

    #[test]
    fn integer_power_cases() {
        assert_eq!(int_pow(2, 10), 1024);
        assert_eq!(int_pow(7, 0), 1);
        assert_eq!(int_pow(u64::MAX, 2), 1);
    }

    #[test]
    fn gcd_cases() {
        assert_eq!(gcd(48, 18), 6);
        assert_eq!(gcd(0, 15), 15);
        assert_eq!(gcd(15, 0), 15);
        assert_eq!(gcd(0, 0), 0);
        assert_eq!(gcd(1_u64 << 40, 3_u64 << 40), 1_u64 << 40);
    }

    #[test]
    fn integer_square_root_cases() {
        assert_eq!(int_sqrt(0), 0);
        assert_eq!(int_sqrt(1), 1);
        assert_eq!(int_sqrt(2), 1);
        assert_eq!(int_sqrt(15), 3);
        assert_eq!(int_sqrt(16), 4);
        assert_eq!(int_sqrt(u64::MAX), u32::MAX as u64);
    }

    #[test]
    fn lcm_cases() {
        assert_eq!(lcm(12, 18), 36);
        assert_eq!(lcm(0, 18), 0);
        assert_eq!(lcm(0, 0), 0);
        assert_eq!(lcm_not_zero(0, 18), 18);
        assert_eq!(lcm_not_zero(12, 0), 12);
    }
}
