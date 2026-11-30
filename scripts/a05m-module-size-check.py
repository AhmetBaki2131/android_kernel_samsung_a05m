#!/usr/bin/env python3
"""Report the exact selected module sizes and reject retained DWARF debug data."""
import argparse
from pathlib import Path
from a05m_module_elf import ModuleELF

def main():
    p = argparse.ArgumentParser()
    p.add_argument("selected", type=Path)
    p.add_argument("inventories", type=Path)
    args = p.parse_args()
    paths = {}
    for path in args.selected.rglob("*.ko"):
        if path.name in paths:
            raise SystemExit("Duplicate selected module: " + path.name)
        paths[path.name] = path
    debug_modules = set()
    for partition in ("vendor-boot", "system_dlkm", "vendor_dlkm"):
        names = set((args.inventories / f"a05m-{partition}-modules.txt").read_text().split())
        total = debug = 0
        for name in sorted(names):
            if name not in paths:
                raise SystemExit("Missing selected module: " + name)
            module = ModuleELF(paths[name])
            total += len(module.data)
            size = sum(module.sections[i][5] for section, i in module.by_name.items()
                       if section.startswith((".debug", ".zdebug", ".rel.debug", ".rela.debug"))
                       and module.sections[i][1] != 8)
            debug += size
            if size:
                debug_modules.add(name)
        print(f"{partition}: {len(names)} modules, {total} installed bytes, {debug} DWARF bytes")
    if debug_modules:
        first = ", ".join(sorted(debug_modules)[:10])
        raise SystemExit(f"Debug sections remain in {len(debug_modules)} selected modules ({first}); do not strip signed artifacts.")
    print("No DWARF found. Actual partition image fit still requires verification.")

if __name__ == "__main__":
    main()
