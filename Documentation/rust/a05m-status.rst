.. SPDX-License-Identifier: GPL-2.0

A05M Rust Enablement Status
===========================

This document records the initial Rust porting assessment for the Samsung
Galaxy A05 (a05m) kernel tree based on Linux 6.6.162.

Current tree
------------

The kernel source already contains the upstream Linux Rust infrastructure:

* Rust Kconfig detection through RUST_IS_AVAILABLE.
* The kernel Rust build system and Rust core abstractions.
* Rust documentation under Documentation/rust/.
* A Rust PHY reference driver at drivers/net/phy/ax88796b_rust.rs.

The AX88796B Rust PHY driver is a reference implementation for a PHY device.
It is not an A05 platform driver and must not be enabled merely to claim that
the A05 uses Rust.

A05 configuration constraints
-----------------------------

The current a05m-stock_defconfig enables configuration options that conflict
with the Linux 6.6 RUST Kconfig dependencies:

* CONFIG_MODVERSIONS=y, while CONFIG_RUST depends on !MODVERSIONS.
* CONFIG_SHADOW_CALL_STACK=y, while CONFIG_RUST depends on
  !SHADOW_CALL_STACK.
* CONFIG_DEBUG_INFO_BTF=y. Rust support requires compatible pahole language
  exclusion support when BTF is enabled.

These options are part of the device/GKI build configuration. Do not disable
them just to force Rust on. In particular, do not change module versioning,
shadow call stack, BTF, LTO, or compiler hardening without a separate ABI,
security, and boot-validation review.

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

Porting policy
--------------

Keep the existing C implementation for hardware-critical paths unless a
Rust abstraction exists for the exact subsystem and the replacement can be
tested on the A05.

Good candidates are self-contained new components with narrow interfaces and
well-defined ownership. Do not rewrite CPU frequency, scheduler, memory
management, MediaTek clock/reset, Mali GPU, storage, display, modem, or
Samsung-specific drivers as a first Rust port. Linux 6.6 Rust abstractions
do not provide a drop-in replacement for those platform interfaces.

The first actual A05 Rust driver should be selected only after confirming:

1. The hardware block and its device-tree binding on the A05.
2. The relevant Rust kernel abstraction exists in this 6.6 tree.
3. The C driver's behavior and error paths are understood.
4. The module can be built, loaded, and tested without changing the stock
   hardware ABI or weakening security configuration.

No production driver is switched from C to Rust by this initial assessment.
