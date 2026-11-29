#!/usr/bin/env python3
"""Resolve an audited additive-only merge conflict, never replace base lines."""
import argparse
from pathlib import Path
import subprocess
import tempfile

def merge_additions(base, current, incoming):
    with tempfile.TemporaryDirectory() as folder:
        d = Path(folder)
        for name, data in (("base", base), ("current", current), ("incoming", incoming)):
            (d/name).write_bytes(data)
        args = [str(d/"current"), str(d/"base"), str(d/"incoming")]
        check = subprocess.run(["git", "merge-file", "--diff3", "-p", *args],
                               capture_output=True)
        if check.returncode != 1:
            raise ValueError("Expected exactly one audited merge conflict")
        lines = check.stdout.splitlines(keepends=True)
        starts = [i for i, line in enumerate(lines) if line.startswith(b"<<<<<<< ")]
        if len(starts) != 1:
            raise ValueError("Unexpected number of conflict regions")
        start = starts[0]
        base_start = next(i for i in range(start+1,len(lines)) if lines[i].startswith(b"||||||| "))
        sep = next(i for i in range(base_start+1,len(lines)) if lines[i].rstrip() == b"=======")
        end = next(i for i in range(sep+1,len(lines)) if lines[i].startswith(b">>>>>>> "))
        if any(line.strip() for line in lines[base_start+1:sep]):
            raise ValueError("Conflict changes existing base content; manual review required")
        left, right = lines[start+1:base_start], lines[sep+1:end]
        if not any(x.strip() for x in left) or not any(x.strip() for x in right):
            raise ValueError("Expected additions on both sides")
        # Keep the exact additions from both revisions, with no changes to either.
        merged = b"".join(lines[:start] + left + right + lines[end+1:])
        if any(line.startswith((b"<<<<<<< ", b"||||||| ", b">>>>>>> ")) for line in merged.splitlines()):
            raise ValueError("Unresolved conflict remains")
        return merged

def main():
    p = argparse.ArgumentParser()
    p.add_argument("file")
    args = p.parse_args()
    rows = subprocess.check_output(["git", "ls-files", "-u"], text=True).splitlines()
    entries = {}
    for row in rows:
        meta, path = row.split("\t", 1)
        mode, sha, stage = meta.split()
        if path != args.file:
            raise SystemExit("Unexpected conflicting file: " + path)
        entries[int(stage)] = (mode, sha)
    if sorted(entries) != [1,2,3] or len({m for m,_ in entries.values()}) != 1:
        raise SystemExit("Unexpected conflict stages or file mode")
    base, current, incoming = (subprocess.check_output(["git", "cat-file", "blob", entries[i][1]]) for i in [1,2,3])
    merged = merge_additions(base, current, incoming)
    Path(args.file).write_bytes(merged)
    subprocess.run(["git", "add", "--", args.file], check=True)
    if subprocess.check_output(["git", "ls-files", "-u"]):
        raise SystemExit("Unresolved entries remain")
    print("Audited additive-only merge resolved; both revisions preserved.")

if __name__ == "__main__":
    main()
