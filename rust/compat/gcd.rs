// SPDX-License-Identifier: GPL-2.0
//! Rust translation of Linux's binary GCD helper from `lib/math/gcd.c`.
//!
//! Standalone source-level port for review. Not yet wired into the kernel API.

/// Return the greatest common divisor of two 64-bit unsigned integers.
pub fn gcd(mut a: u64, mut b: u64) -> u64 {
    if a == 0 {
        return b;
    }
    if b == 0 {
        return a;
    }

    let common_shift = (a | b).trailing_zeros();
    a >>= a.trailing_zeros();

    loop {
        b >>= b.trailing_zeros();

        if a > b {
            core::mem::swap(&mut a, &mut b);
        }

        b -= a;
        if b == 0 {
            return a << common_shift;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::gcd;

    #[test]
    fn handles_zero_inputs() {
        assert_eq!(gcd(0, 0), 0);
        assert_eq!(gcd(0, 42), 42);
        assert_eq!(gcd(42, 0), 42);
    }

    #[test]
    fn computes_common_divisors() {
        assert_eq!(gcd(48, 18), 6);
        assert_eq!(gcd(270, 192), 6);
        assert_eq!(gcd(1, u64::MAX), 1);
    }

    #[test]
    fn handles_large_power_of_two_factors() {
        assert_eq!(gcd(1u64 << 63, 1u64 << 62), 1u64 << 62);
    }
}
