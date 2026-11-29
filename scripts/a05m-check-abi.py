#!/usr/bin/env python3
"""Read-only symbol version compatibility check against the device ramdisk."""
import argparse
from pathlib import Path

def main():
    p = argparse.ArgumentParser()
    p.add_argument("reference", type=Path)
    p.add_argument("observed", type=Path)
    p.add_argument("--platform-only", action="store_true")
    args = p.parse_args()
    expected = {}
    for line in args.reference.read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        symbol, crc = line.split()
        expected[symbol] = int(crc, 16)
    if args.platform_only:
        names = ["__platform_driver_register", "platform_driver_unregister",
                 "platform_get_irq", "platform_get_resource"]
        expected = {symbol: expected[symbol] for symbol in names}
    observed = {}
    for line in args.observed.read_text().splitlines():
        fields = line.split()
        if args.platform_only:
            if len(fields) != 3 or fields[0] != "#SYMVER":
                continue
            symbol, crc = fields[1:]
        else:
            if len(fields) < 3:
                raise ValueError("Malformed Module.symvers row")
            crc, symbol = fields[:2]
        value = int(crc, 16)
        if symbol in observed and observed[symbol] != value:
            raise ValueError("Conflicting export CRC: " + symbol)
        observed[symbol] = value
    if not expected or not observed:
        raise ValueError("Empty reference or observed symbol table")
    matched = 0
    missing = []
    mismatched = []
    for symbol, crc in expected.items():
        if symbol not in observed:
            missing.append(symbol)
        elif observed[symbol] != crc:
            mismatched.append((symbol, crc, observed[symbol]))
        else:
            matched += 1
    print(f"Matched: {matched}/{len(expected)}, CRC mismatch: {len(mismatched)}, missing: {len(missing)}")
    for symbol, want, got in mismatched:
        print(f"CRC MISMATCH {symbol}: expected 0x{want:08x}, got 0x{got:08x}")
    for symbol in missing:
        print("MISSING " + symbol)
    if missing or mismatched:
        raise SystemExit("ABI check failed; do not treat this kernel as device-compatible.")
    print("Selected GKI symbols match. Device-module and boot-chain checks are still required.")

if __name__ == "__main__":
    main()
