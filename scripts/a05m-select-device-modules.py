#!/usr/bin/env python3
"""Select official base/customer outputs; don't modify module bytes or signature."""
import argparse
import hashlib
from pathlib import Path
import shutil

ROOT = "kernel_device_modules-6.6"
BASE = "mgk_64_k66_kernel_aarch64.user"
CUSTOMER = "mgk_64_k66_customer_modules_install.user"
MIXED = "mgk_64_k66.user"

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def unique(paths, label):
    paths = sorted(p for p in paths if p.is_file() and not p.is_symlink())
    if not paths:
        raise SystemExit("Missing " + label)
    if len({digest(p) for p in paths}) != 1:
        raise SystemExit("Conflicting copies in selected output: " + label)
    return paths[0]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("dist", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("inventory", type=Path)
    a = p.parse_args()
    base = a.dist / ROOT / BASE
    customer = a.dist / ROOT / CUSTOMER
    mixed = a.dist / ROOT / MIXED
    for d in (base, customer, mixed):
        if not d.is_dir():
            raise SystemExit("Missing expected Kleaf target output: " + str(d))
    scripts = a.inventory
    system = set((scripts / "a05m-system_dlkm-modules.txt").read_text().splitlines())
    vendor = set((scripts / "a05m-vendor_dlkm-modules.txt").read_text().splitlines())
    early = set((scripts / "a05m-vendor-boot-modules.txt").read_text().splitlines())
    required = system | vendor | early
    if len(required) != 448 or system & (vendor | early):
        raise SystemExit("Unexpected partition inventories")
    if a.output.exists() and any(a.output.iterdir()):
        raise SystemExit("Selection directory must be empty")
    a.output.mkdir(parents=True, exist_ok=True)
    mods = a.output / "modules"
    mods.mkdir()
    report = []
    for name in sorted(required):
        # System DLKM is from the actual base kernel. Customer outputs are
        # the device modules installed by Kleaf, including MTK replacements
        # zram and zsmalloc. Common vendor dependencies absent from the
        # customer output are the base-kernel counterparts.
        device = sorted(customer.rglob(name))
        origin = base if name in system or not device else customer
        chosen = unique(origin.rglob(name), name + " in " + origin.name)
        shutil.copyfile(chosen, mods / name)
        report.append(f"{digest(chosen)}\t{name}\t{chosen.relative_to(a.dist)}")
    for name in ("Image.gz", "signing_key.x509"):
        # All other copies of the kernel/certificate must still agree.
        chosen = unique(a.dist.rglob(name), name)
        shutil.copyfile(chosen, a.output / name)
    for name in ("vmlinux.symvers", "Module.symvers"):
        for group in (base, customer, mixed):
            found = list(group.rglob(name))
            if found:
                chosen = unique(found, name + " in " + group.name)
                d = a.output / group.name
                d.mkdir(exist_ok=True)
                shutil.copyfile(chosen, d / name)
    if not list(a.output.rglob("vmlinux.symvers")) and not list(a.output.rglob("Module.symvers")):
        raise SystemExit("Missing actual symbol versions")
    (a.output / "selected-modules.tsv").write_text("sha256\tmodule\tkleaf_source\n" + "\n".join(report) + "\n")
    print(f"Selected {len(required)} original module files; no signatures or CRCs changed.")

if __name__ == "__main__":
    main()
