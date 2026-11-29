#!/usr/bin/env python3
"""Audit rebuilt device modules without loading or changing any module."""
import argparse
import gzip
import hashlib
from pathlib import Path
import re
import subprocess

def main():
    p = argparse.ArgumentParser()
    p.add_argument("dist", type=Path)
    p.add_argument("kernel", type=Path)
    p.add_argument("required", type=Path)
    args = p.parse_args()
    raw = gzip.decompress(args.kernel.read_bytes())
    m = re.search(rb"Linux version ([^\x00\s]+) \(", raw)
    if not m:
        raise SystemExit("Kernel release marker not found")
    release = m.group(1).decode()
    print("Kernel release:", release)
    if not release.startswith("6.6.163-"):
        raise SystemExit("Wrong kernel release")
    required = set(args.required.read_text().splitlines())
    for partition in ('system_dlkm', 'vendor_dlkm'):
        inventory = args.required.with_name(f'a05m-{partition}-modules.txt')
        if not inventory.is_file():
            raise SystemExit('Missing partition module inventory: ' + partition)
        required.update(inventory.read_text().splitlines())
    if len(required) != 448:
        raise SystemExit('Unexpected complete partition module inventory')
    files = {}
    for path in sorted(args.dist.rglob("*.ko")):
        if path.name in required:
            with path.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            if path.name in files and files[path.name][1] != digest:
                raise SystemExit("Ambiguous duplicate module: " + path.name)
            files[path.name] = path, digest
    missing = required - files.keys()
    if missing:
        raise SystemExit("Missing required modules: " + ", ".join(sorted(missing)))
    known = {}
    for table in sorted(set(args.dist.rglob("Module.symvers")) | set(args.dist.rglob("vmlinux.symvers"))):
        for line in table.read_text().splitlines():
            crc, symbol, *_ = line.split()
            value = int(crc, 16)
            if symbol in known and known[symbol] != value:
                raise SystemExit("Conflicting symbol CRC in output: " + symbol)
            known[symbol] = value
    if not known:
        raise SystemExit("Missing exported symbol CRC data")
    def query(*argv):
        return subprocess.check_output(argv, text=True).strip()
    # Device-module exports also participate in dependency resolution.
    for path, _ in files.values():
        for line in query("modprobe", "--show-exports", str(path)).splitlines():
            crc, symbol = line.split()
            value = int(crc, 16)
            if symbol in known and known[symbol] != value:
                raise SystemExit("Inconsistent exported CRC: " + symbol)
            known[symbol] = value
    for name, (path, _) in sorted(files.items()):
        vermagic = query("modinfo", "-F", "vermagic", str(path)).split()
        if not vermagic or vermagic[0] != release or "modversions" not in vermagic:
            raise SystemExit("Vermagic mismatch: " + name)
        versions = query("modprobe", "--show-modversions", str(path)).splitlines()
        if not versions:
            raise SystemExit("Missing CRC metadata: " + name)
        for line in versions:
            crc, symbol = line.split()
            if known.get(symbol) != int(crc, 16):
                raise SystemExit(f"Unresolved or incompatible symbol: {name}: {symbol}")
    print(f"Verified {len(files)} required module names across vendor_boot, system_dlkm and vendor_dlkm, releases and CRC dependencies.")
    print("This is a static check, not a device boot or image-signature verification.")

if __name__ == "__main__":
    main()
