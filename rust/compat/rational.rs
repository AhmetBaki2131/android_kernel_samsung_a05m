// SPDX-License-Identifier: GPL-2.0
//! Rust port of Linux's `rational_best_approximation()` helper.
//!
//! Source reference: `lib/math/rational.c`.
//! This is a standalone port for review; it is not wired into the kernel build
//! or exported as a kernel API yet. The target is AArch64, where C
//! `unsigned long` is 64 bits.

/// Find the best bounded rational approximation of numerator / denominator.
///
/// The output is written to `best_numerator` and `best_denominator`.
/// Arithmetic uses wrapping operations where C unsigned arithmetic wraps.
pub fn rational_best_approximation(
    given_numerator: u64,
    given_denominator: u64,
    max_numerator: u64,
    max_denominator: u64,
) -> (u64, u64) {
    let (mut n, mut d) = (given_numerator, given_denominator);
    let (mut n0, mut d1) = (0u64, 0u64);
    let (mut n1, mut d0) = (1u64, 1u64);

    loop {
        if d == 0 {
            break;
        }

        let dp = d;
        let a = n / d;
        d = n % d;
        n = dp;

        let n2 = n0.wrapping_add(a.wrapping_mul(n1));
        let d2 = d0.wrapping_add(a.wrapping_mul(d1));

        if n2 > max_numerator || d2 > max_denominator {
            let mut t = u64::MAX;

            if d1 != 0 {
                t = (max_denominator - d0) / d1;
            }
            if n1 != 0 {
                t = t.min((max_numerator - n0) / n1);
            }

            let twice_t = t.wrapping_mul(2);
            if d1 == 0
                || twice_t > a
                || (twice_t == a && d0.wrapping_mul(dp) > d1.wrapping_mul(d))
            {
                n1 = n0.wrapping_add(t.wrapping_mul(n1));
                d1 = d0.wrapping_add(t.wrapping_mul(d1));
            }
            break;
        }

        n0 = n1;
        n1 = n2;
        d0 = d1;
        d1 = d2;
    }

    (n1, d1)
}

#[cfg(test)]
mod tests {
    use super::rational_best_approximation;

    #[test]
    fn approximates_pi_with_bounded_registers() {
        assert_eq!(rational_best_approximation(31_415, 10_000, 255, 31), (22, 7));
    }

    #[test]
    fn exact_fraction_is_preserved_when_within_bounds() {
        assert_eq!(rational_best_approximation(3, 4, 10, 10), (3, 4));
    }

    #[test]
    fn zero_denominator_returns_zero_over_one() {
        assert_eq!(rational_best_approximation(7, 0, 10, 10), (1, 0));
    }
}
