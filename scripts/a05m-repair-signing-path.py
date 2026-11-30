#!/usr/bin/env python3
"""Keep module signing enabled when Kbuild's configured key is source-relative."""
import argparse
from pathlib import Path
import subprocess
import tempfile

OLD = 'sig-key := $(if $(wildcard $(CONFIG_MODULE_SIG_KEY)),,$(objtree)/)$(CONFIG_MODULE_SIG_KEY)'
NEW = ('sig-key := $(or $(wildcard $(CONFIG_MODULE_SIG_KEY)),'
       '$(wildcard $(objtree)/$(CONFIG_MODULE_SIG_KEY)),'
       '$(wildcard $(srctree)/$(CONFIG_MODULE_SIG_KEY)),'
       '$(objtree)/$(CONFIG_MODULE_SIG_KEY))')

def self_test():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        src = root / 'kernel-6.6'
        obj = root / 'output'
        key = root / 'kernel/kernel_device_modules-6.6/certs/mtk_signing_key.pem'
        src.mkdir()
        obj.mkdir()
        key.parent.mkdir(parents=True)
        # Dummy file tests only path resolution; never generate or export a real signing key.
        key.write_text('fixture')
        relative = '../kernel/kernel_device_modules-6.6/certs/mtk_signing_key.pem'
        # Ensure source and output do not share a parent, as with Bazel.
        nested = obj / 'staging'
        nested.mkdir()
        makefile = f"srctree := {src}\nobjtree := .\nCONFIG_MODULE_SIG_KEY := {relative}\n{NEW}\nall:\n\t@printf '%s\\n' '$(sig-key)'\n"
        found = subprocess.check_output(['make', '-s', '-f', '-'], input=makefile,
                                        cwd=nested, text=True).strip()
        if Path(found).resolve() != key.resolve():
            raise SystemExit('Source-relative signing path test failed')
        # The existing object-tree key still takes priority.
        object_key = obj / 'certs/signing_key.pem'
        object_key.parent.mkdir()
        object_key.write_text('fixture')
        found = subprocess.check_output(
            ['make', '-s', '-f', '-'], input=makefile.replace(relative, 'certs/signing_key.pem'),
            cwd=obj, text=True).strip()
        if (obj / found).resolve() != object_key.resolve():
            raise SystemExit('Object-tree signing path test failed')

def main():
    p = argparse.ArgumentParser()
    p.add_argument('workspace', type=Path, nargs='?')
    p.add_argument('--self-test', action='store_true')
    args = p.parse_args()
    self_test()
    if args.self_test:
        print('Signing-path tests passed.')
        return
    if args.workspace is None:
        p.error('workspace is required')
    root = args.workspace.resolve()
    source = root / 'kernel-6.6'
    key = root / 'kernel/kernel_device_modules-6.6/certs/mtk_signing_key.pem'
    if not key.is_file() or key.stat().st_size == 0:
        raise SystemExit('Pinned device signing key missing; refusing to disable signing')
    path = source / 'scripts/Makefile.modinst'
    text = path.read_text()
    if text.count(OLD) != 1 or NEW in text:
        raise SystemExit('Unexpected kernel module-install source')
    path.write_text(text.replace(OLD, NEW))
    print('Signing path corrected; original key, certificate and enforcement retained.')

if __name__ == '__main__':
    main()
