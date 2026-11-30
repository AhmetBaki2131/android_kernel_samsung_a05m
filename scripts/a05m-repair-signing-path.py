#!/usr/bin/env python3
"""Keep module signing enabled when Kbuild's configured key is source-relative."""
import argparse
from pathlib import Path
import subprocess
import shutil
import struct
import tempfile

OLD = 'sig-key := $(if $(wildcard $(CONFIG_MODULE_SIG_KEY)),,$(objtree)/)$(CONFIG_MODULE_SIG_KEY)'
NEW = ('sig-key := $(or $(wildcard $(CONFIG_MODULE_SIG_KEY)),'
       '$(wildcard $(objtree)/$(CONFIG_MODULE_SIG_KEY)),'
       '$(wildcard $(srctree)/$(CONFIG_MODULE_SIG_KEY)),'
       '$(objtree)/$(CONFIG_MODULE_SIG_KEY))')

CERT_OLD = 'quiet_cmd_sign = SIGN    $@'
# The configured MTK PEM contains both the private key and its X.509
# certificate. External Kleaf actions do not always export KBUILD_MIXED_TREE.
# Read the certificate from that very same PEM instead of assuming an OUT_DIR file.
CERT_NEW = ('sig-cert := $(if $(filter mtk_signing_key.pem,$(notdir $(sig-key))),'
            '$(sig-key),$(if $(KBUILD_MIXED_TREE),'
            '$(KBUILD_MIXED_TREE)/signing_key.x509,certs/signing_key.x509))\n'
            + CERT_OLD)
SIGN_OLD = '"$(sig-key)" certs/signing_key.x509 $@'
SIGN_NEW = '"$(sig-key)" "$(sig-cert)" $@'
OUT_OLD = 'outs = DEFAULT_GKI_OUTS,'
OUT_NEW = 'outs = DEFAULT_GKI_OUTS + ["certs/signing_key.x509"],'
STRIP_OLD = "strip_modules = False,"
STRIP_NEW = "strip_modules = True,"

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

def signing_test(source):
    """Verify both normal and mixed signing with the pinned sign-file implementation."""
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        src = root / "source"
        out = root / "output"
        mixed = root / "mixed"
        for p in (src, out, mixed, out / "certs", out / "scripts"):
            p.mkdir()
        key = src / "mtk_signing_key.pem"
        cert = out / "certs/signing_key.x509"
        pem = root / "fixture-cert.pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                        "-nodes", "-days", "1", "-subj", "/CN=CI fixture",
                        "-keyout", str(key), "-out", str(pem)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        key.write_bytes(key.read_bytes() + pem.read_bytes())
        subprocess.run(["openssl", "x509", "-in", str(pem), "-outform", "DER", "-out", str(cert)],
                       check=True)
        subprocess.run(["cc", str(source / "scripts/sign-file.c"), "-lcrypto",
                        "-o", str(out / "scripts/sign-file")], check=True)
        payload = b"test module bytes, not a real kernel module"
        module = out / "fixture.ko"
        for layout in ("normal", "mixed", "external"):
            if layout == "mixed":
                shutil.move(cert, mixed / cert.name)
            elif layout == "external":
                # The external action has neither certificate file nor mixed-tree env.
                (mixed / cert.name).unlink()
            module.write_bytes(payload)
            # Use the exact Kbuild path expressions and actual signer.
            makefile = (
                f"srctree := {src}\nobjtree := .\nCONFIG_MODULE_SIG_KEY := mtk_signing_key.pem\n"
                + (f"KBUILD_MIXED_TREE := {mixed}\n" if layout == "mixed" else "")
                + NEW + "\n" + CERT_NEW + "\n"
                + "all: fixture.ko\n.PHONY: FORCE\n"
                + "fixture.ko: FORCE\n\t@scripts/sign-file sha256 "
                + SIGN_NEW + "\n"
            )
            subprocess.run(["make", "-s", "-f", "-"], input=makefile, text=True,
                           cwd=out, check=True)
            data = module.read_bytes()
            magic = b"~Module signature appended~\n"
            if not data.endswith(magic):
                raise SystemExit("Module signature was not appended")
            length = struct.unpack(">I", data[-len(magic)-4:-len(magic)])[0]
            end = len(data) - len(magic) - 12
            if data[:end-length] != payload:
                raise SystemExit("Unexpected signed module content")
            (root / "signature.der").write_bytes(data[end-length:end])
            (root / "payload").write_bytes(payload)
            subprocess.run(["openssl", "cms", "-verify", "-binary", "-inform", "DER",
                            "-in", str(root / "signature.der"), "-content", str(root / "payload"),
                            "-certfile", str(pem), "-CAfile", str(pem), "-purpose", "any",
                            "-out", str(root / "verified")], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("Verified actual module signatures in normal, mixed and external output layouts.")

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
    if text.count(CERT_OLD) != 1 or text.count(SIGN_OLD) != 1:
        raise SystemExit("Unexpected module signing certificate command")
    mgk = root / "kernel/build/bazel_mgk_rules/mgk.bzl"
    mgk_text = mgk.read_text()
    if mgk_text.count(OUT_OLD) != 1:
        raise SystemExit("Unexpected base kernel output declaration")
    # The pinned mixed-kernel rule also controls external modules_install.
    # Kbuild must strip debug sections BEFORE appending the private signature.
    if mgk_text.count(STRIP_OLD) != 1 or STRIP_NEW in mgk_text:
        raise SystemExit("Unexpected mixed-kernel module strip setting")
    if text.count("$(call cmd,strip)\n\t$(call cmd,sign)") != 1:
        raise SystemExit("Unexpected Kbuild strip/sign order")
    signing_test(source)
    ignore_external_signing_errors = "$(if $(KBUILD_EXTMOD),|| true)"
    if text.count(ignore_external_signing_errors) != 1:
        raise SystemExit("Unexpected external module signing error handling")
    path.write_text(text.replace(OLD, NEW).replace(CERT_OLD, CERT_NEW)
                    .replace(SIGN_OLD, SIGN_NEW)
                    .replace(ignore_external_signing_errors, ""))
    # Kleaf copies base kernel outs into KBUILD_MIXED_TREE by basename.
    # Carry the exact public certificate embedded in the base kernel.
    mgk.write_text(mgk_text.replace(OUT_OLD, OUT_NEW).replace(STRIP_OLD, STRIP_NEW))
    print('Signing path corrected; original key, certificate and enforcement retained. Debug sections will be stripped before signing.')

if __name__ == '__main__':
    main()
