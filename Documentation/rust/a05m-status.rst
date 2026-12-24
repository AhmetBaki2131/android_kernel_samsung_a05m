.. SPDX-License-Identifier: GPL-2.0

A05M Rust Enablement Status
===========================

This document records the Rust porting assessment for the Samsung Galaxy A05
(a05m) kernel tree based on Linux 6.6.162.

Current Rust support in this tree
---------------------------------

The source tree contains the upstream Linux Rust build infrastructure,
Rust core abstractions, and Rust documentation. The only Rust driver found
in the complete repository tree is:

* drivers/net/phy/ax88796b_rust.rs

That file is an Asix AX88796B/AX88772 Ethernet PHY driver. It is not a
MediaTek MT6768 or Samsung Galaxy A05 component. The corresponding
CONFIG_AX88796B_RUST_PHY option depends on the unrelated Asix PHY and must
not be enabled to represent A05 Rust support.

The Rust kernel crate in this tree exports a limited set of APIs. In
particular, there is no rust/kernel/platform.rs or
rust/kernel/miscdevice.rs abstraction in this 6.6 source snapshot. Therefore
the normal platform-driver interface used by many A05/MediaTek devices
cannot simply be rewritten in Rust using an existing safe Rust wrapper.

A05 configuration constraints
-----------------------------

The current a05m-stock_defconfig enables options that conflict with the
Linux 6.6 RUST Kconfig dependencies:

* CONFIG_MODVERSIONS=y, while CONFIG_RUST depends on !MODVERSIONS.
* CONFIG_SHADOW_CALL_STACK=y, while CONFIG_RUST depends on
  !SHADOW_CALL_STACK.
* CONFIG_DEBUG_INFO_BTF=y. Rust support requires compatible pahole language
  exclusion support when BTF is enabled and LTO is disabled.

The defconfig also uses CONFIG_LTO_NONE=y and CONFIG_RANDSTRUCT_NONE=y.
Do not disable module versioning, shadow call stack, BTF, LTO, or compiler
hardening merely to force Rust on. Any such change needs a separate ABI,
security, GKI, and boot-validation review.

Build-tool requirements
-----------------------

Before enabling CONFIG_RUST, verify the exact toolchain required by this
kernel tree:

* LLVM/Clang and libclang compatible with the kernel build.
* The rustc version reported by scripts/min-tool-version.sh.
* The matching rust-src component.
* A compatible bindgen.
* A compatible pahole when BTF is enabled.

Run the kernel's own availability check from the source tree:

    make LLVM=1 rustavailable

Then inspect the Kconfig result with the actual A05 defconfig. A successful
toolchain check alone does not override the Kconfig dependency conflicts
listed above.

Porting policy and audit result
-------------------------------

Two standalone Rust source files now contain six small math-helper ports:

* `rust/compat/rational.rs` translates
  `rational_best_approximation()` from `lib/math/rational.c`.
* `rust/compat/integer_math.rs` contains ports of
  `int_pow()` from `lib/math/int_pow.c`, the binary `gcd()` algorithm
  from `lib/math/gcd.c`, and `lcm()` / `lcm_not_zero()` from
  `lib/math/lcm.c`, plus `int_sqrt()` from `lib/math/int_sqrt.c`.

The AArch64 `unsigned long` helpers use u64, and explicit wrapping
multiplication preserves C unsigned overflow behavior where required.
Basic unit tests are included in the Rust source files.

These are source-level helper ports only. They are not wired into the kernel
build, do not replace their C originals, and have not been compiled with the
kernel Rust toolchain or tested on A05 hardware. No hardware driver has been
converted yet. The translations were written as Rust ports; C2Rust has not
been run on this repository.

Keep the existing C implementation for hardware-critical paths unless a Rust
abstraction exists for the exact subsystem and the replacement can be tested
on the A05. Do not rewrite CPU frequency, scheduler, memory management,
MediaTek clock/reset, Mali GPU, storage, display, modem, or Samsung-specific
drivers as a first Rust port. These subsystems rely on interfaces that are
not exposed through a suitable Rust wrapper in this source snapshot.

A future A05 Rust driver should be selected only after confirming:

1. The hardware block and its device-tree binding on the A05.
2. The relevant Rust kernel abstraction exists in this exact kernel tree.
3. The C driver's behavior and error paths are understood.
4. The module can be built, loaded, and tested without changing the stock
   hardware ABI or weakening security configuration.

Until those conditions are met, adding a no-op Rust module or enabling an
unrelated reference driver would not constitute a real port.
