#!/usr/bin/env python3
"""Package matching A05m partition images; never synthesize missing device modules.

Image artifact contract: raw vendor_boot.img, system_dlkm.img, vendor_dlkm.img
and image-build.json from the actual device image build, with:
  device: "a05m"
  kernel_sha256: SHA256 of Image.gz in the matching kernel artifact
  module_symvers_sha256: SHA256 of a05m-Module.symvers
  images: mapping of partition names to SHA256 of raw partition image files
  recovery_ready: true only after the device image build checks its output
  boot_chain_unchanged: true only if the device image producer verifies its
    output is compatible with the currently installed verified-boot metadata
These assertions do not replace the byte-level checks or hardware testing.
This package never writes boot; the matching kernel must already be installed.
It fails on different source partition content or sizes, without resizing.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile
import zipfile

DEVICE = "a05m"
RELEASE = "6.6.163-android15-8-g61a87b69af36-4k"
# The original images supplied for this exact LineageOS installation.
BASE = {
    "vendor_boot": (67108864, "34cff3e053793dd84565b5aa2f430e5d5aa7c782bbd7e0139ac5a19e95b748f5"),
    "system_dlkm": (6729728, "d221ed84b69d83f56abc2e2e7d8a1b166820fe132e7d85156506f93126364b72"),
    "vendor_dlkm": (12120064, "64e8f63b6b30a3f6b2a2cfc6f1a3e9ce290cfa7d22196fdc75e7aa78b5be89e0"),
}

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def cmd(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT).strip()

def magic(path, offset, fmt):
    with path.open("rb") as f:
        f.seek(offset)
        return struct.unpack(fmt, f.read(struct.calcsize(fmt)))

def align(n, a=4):
    return (n+a-1)//a*a

def ramdisk_modules(image, dest):
    data = image.read_bytes()
    require(data[:8] == b"VNDRBOOT", "Missing vendor boot magic")
    version, page = struct.unpack_from("<II", data, 8)
    require(version == 4 and page == 4096, "Unsupported vendor_boot format")
    ramdisk_size = struct.unpack_from("<I", data, 24)[0]
    header_size, dtb_size = struct.unpack_from("<II", data, 2096)
    table_size, count, entry_size = struct.unpack_from("<III", data, 2112)
    start = align(header_size, page)
    table = start + align(ramdisk_size, page) + align(dtb_size, page)
    require(count > 0 and entry_size >= 108 and count * entry_size == table_size, "Invalid ramdisk table")
    require(table + table_size <= len(data), "Truncated vendor boot table")
    result = []
    for j in range(count):
        length, offset = struct.unpack_from("<II", data, table+j*entry_size)
        require(offset+length <= ramdisk_size, "Invalid ramdisk bounds")
        fragment = data[start+offset:start+offset+length]
        require(fragment[:2] == b"\x1f\x8b", "Unexpected vendor ramdisk compression")
        raw = gzip.decompress(fragment)
        pos = 0
        while pos < len(raw):
            if not raw[pos]:
                pos += 1
                continue
            require(raw[pos:pos+6] in (b"070701", b"070702"), "Invalid newc ramdisk")
            require(pos+110 <= len(raw), "Truncated ramdisk header")
            fields = [int(raw[pos+6+i*8:pos+14+i*8], 16) for i in range(13)]
            size, namesize = fields[6], fields[11]
            require(namesize > 0 and pos+110+namesize <= len(raw), "Invalid ramdisk filename")
            name = raw[pos+110:pos+110+namesize-1]
            file_pos = align(pos+110+namesize)
            require(file_pos+size <= len(raw), "Truncated ramdisk file")
            if name.endswith(b".ko"):
                output = dest / str(j) / str(len(result)) / os.fsdecode(name.split(b"/")[-1])
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(raw[file_pos:file_pos+size])
                result.append(output)
            pos = align(file_pos+size)
    require(result, "No vendor_boot modules")
    return result

def dlkm_modules(image, dest):
    require(magic(image, 1024, "<I")[0] == 0xe0f5e1e2, "Expected raw EROFS image")
    dest.mkdir()
    subprocess.run(["fsck.erofs", "--extract="+str(dest), str(image)], check=True)
    mods = sorted(p for p in dest.rglob("*.ko") if p.is_file() and not p.is_symlink())
    require(mods, f"No modules in {image.name}")
    return mods

def symvers(path):
    exports = {}
    for line in path.read_text().splitlines():
        parts = line.split()
        require(len(parts) >= 3, "Invalid Module.symvers row")
        crc, symbol = int(parts[0], 16), parts[1]
        require(symbol not in exports or exports[symbol] == crc, "Conflicting symbol CRC: "+symbol)
        exports[symbol] = crc
    require(exports, "Empty Module.symvers")
    return exports

def module_versions(path):
    out = cmd("modprobe", "--show-modversions", str(path))
    versions = {}
    for line in out.splitlines():
        crc, symbol = line.split()
        versions[symbol] = int(crc, 16)
    require(versions, "Missing version table: "+path.name)
    return versions

def module_exports(path):
    out = cmd("modprobe", "--show-exports", str(path))
    exports = {}
    for line in out.splitlines():
        crc, symbol = line.split()
        exports[symbol] = int(crc,16)
    return exports

def validate_modules(roots, kernel):
    known = symvers(kernel/"a05m-Module.symvers")
    built = {}
    with tarfile.open(kernel/"a05m-gki-modules.tar.gz", "r:gz") as archive:
        for member in archive:
            if member.isfile() and member.name.endswith(".ko"):
                name = Path(member.name).name
                f = archive.extractfile(member)
                h = hashlib.file_digest(f, "sha256").hexdigest()
                require(name not in built or built[name] == h, "Duplicate GKI module name")
                built[name] = h
    require(built, "No rebuilt GKI modules")
    files = []
    for partition, modules in roots.items():
        for module in modules:
            require(cmd("modinfo", "-F", "vermagic", str(module)).split() == (RELEASE+" SMP preempt mod_unload modversions aarch64").split(),
                    "Release mismatch: "+module.name)
            if partition == "system_dlkm" or module.name in built:
                require(built.get(module.name) == digest(module), "Module must match signed GKI build: "+module.name)
                require(cmd("modinfo", "-F", "signer", str(module)), "No GKI signer metadata: "+module.name)
            files.append(module)
            for symbol, crc in module_exports(module).items():
                require(symbol not in known or known[symbol] == crc, "Export CRC mismatch: "+symbol)
                known[symbol] = crc
    for module in files:
        for symbol, crc in module_versions(module).items():
            require(known.get(symbol) == crc, f"ABI mismatch: {module.name}: {symbol}")
    return len(files)

def installer(images, kernel_hash, kernel_size):
    # A recovery ZIP never flashes itself: TWRP runs this only on explicit Install.
    # No boot writes, logical partition resizing, metadata edits, or AVB bypass.
    lines = [
        "#!/sbin/sh", "set -eu", 'OUTFD="$2"', 'ZIP="$3"',
        'ui() { printf "ui_print %s\\nui_print\\n" "$*" > "/proc/self/fd/$OUTFD"; }',
        'die() { ui "$*"; exit 1; }',
        'tmp=$(mktemp -d /tmp/a05m-pkg.XXXXXX) || exit 1',
        "trap 'rm -rf \"$tmp\"' EXIT",
        'case "$(getprop ro.product.device)" in a05m|a05mxx|a05mub) ;; *) die "Wrong device" ;; esac',
        'boot=/dev/block/by-name/boot',
        '[ -b "$boot" ] || die "Boot partition not found"',
        '[ "$(dd if="$boot" bs=1 count=8 2>/dev/null)" = ANDROID! ] || die "Invalid boot header"',
        '[ "$(od -An -tu4 -j40 -N4 "$boot" | tr -d "[:space:]")" = 4 ] || die "Unexpected boot header"',
        f'[ "$(od -An -tu4 -j8 -N4 "$boot" | tr -d "[:space:]")" = {kernel_size} ] || die "Install matching kernel first"',
        # Read in blocks and retain only the exact kernel byte range.
        f'dd if="$boot" bs=4096 skip=1 count={align(kernel_size,4096)//4096} of="$tmp/kernel" 2>/dev/null || die "Cannot read boot"',
        f'[ "$(head -c {kernel_size} "$tmp/kernel" | sha256sum | cut -d " " -f1)" = {kernel_hash} ] || die "Installed kernel does not match this package"',
        'rm -f "$tmp/kernel"',
        'ui "Checking all partitions before writing..."',
        'check() {',
        '  part="$1"; block="$2"; size="$3"; old="$4"; new="$5"',
        '  [ -b "$block" ] || die "$part is not mapped"',
        '  [ "$(blockdev --getsize64 "$block")" = "$size" ] || die "$part size mismatch; resizing is not allowed"',
        '  [ "$(blockdev --getro "$block")" = 0 ] || die "$part is read-only"',
        '  real="$(readlink -f "$block")"',
        '  while read -r src dst rest; do',
        '    [ "$dst" != "/$part" ] || die "$part is mounted"',
        '    [ "$(readlink -f "$src" 2>/dev/null || true)" != "$real" ] || die "$part is mounted"',
        '  done < /proc/mounts',
        '  [ "$(sha256sum "$block" | cut -d " " -f1)" = "$old" ] || die "$part source image mismatch"',
        '  unzip -p "$ZIP" "$part.img" > "$tmp/$part.img" || die "Cannot extract $part"',
        '  [ "$(wc -c < "$tmp/$part.img" | tr -d "[:space:]")" = "$size" ] || die "$part payload size mismatch"',
        '  [ "$(sha256sum "$tmp/$part.img" | cut -d " " -f1)" = "$new" ] || die "$part payload digest mismatch"',
        '}', 'write_image() {',
        '  ui "Installing $1..."',
        '  dd if="$tmp/$1.img" of="$2" bs=4096 2>/dev/null || die "Write failed: $1"',
        '  sync',
        '  [ "$(sha256sum "$2" | cut -d " " -f1)" = "$3" ] || die "Verification failed: $1"',
        '}',
    ]
    blocks = {"vendor_boot": "/dev/block/by-name/vendor_boot",
              "system_dlkm": "/dev/block/mapper/system_dlkm",
              "vendor_dlkm": "/dev/block/mapper/vendor_dlkm"}
    for part in BASE:
        size, old = BASE[part]
        lines.append(f"check {part} {blocks[part]} {size} {old} {digest(images[part])}")
    lines.append('ui "All preflight checks passed"')
    for part in BASE:
        lines.append(f"write_image {part} {blocks[part]} {digest(images[part])}")
    lines.append('ui "Installation completed; boot unchanged"')
    return "\n".join(lines)+"\n"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kernel-dir", type=Path, required=True)
    p.add_argument("--image-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--avbtool", type=Path, required=True)
    a = p.parse_args()
    k, d = a.kernel_dir, a.image_dir
    require((k/"a05m-kernel.release").read_text().strip() == RELEASE, "Kernel release mismatch")
    kernel = k/"Image.gz"
    kernel_hash = digest(kernel)
    with gzip.open(kernel, "rb") as f:
        require(f.read(64)[56:60] == b"ARM\x64", "Not an arm64 kernel image")
        while f.read(1024*1024):
            pass
    manifest = json.loads((d/"image-build.json").read_text())
    require(manifest["device"] == DEVICE and manifest["kernel_sha256"] == kernel_hash, "Image bundle is not from this kernel")
    require(manifest["module_symvers_sha256"] == digest(k/"a05m-Module.symvers"), "ABI metadata mismatch")
    images = {name: d/(name+".img") for name in BASE}
    for name, image in images.items():
        require(image.is_file() and not image.is_symlink() and image.stat().st_size == BASE[name][0], "Missing or incorrectly sized image: "+name)
        require(manifest["images"][name] == digest(image), "Partition hash mismatch: "+name)
        require(magic(image, image.stat().st_size-64, ">4s")[0] == b"AVBf", "Missing AVB footer: "+name)
        subprocess.run(["python3", str(a.avbtool), "verify_image", "--image", str(image)], check=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        roots = {name: (ramdisk_modules(image,work/name) if name=="vendor_boot" else dlkm_modules(image,work/name)) for name,image in images.items()}
        count = validate_modules(roots,k)
    # Fail closed: module and file checks do not establish AVB trust or device boot success.
    # Image producer must supply a recovery-ready set without changing verification settings.
    require(manifest.get("recovery_ready") is True, "Image producer did not certify recovery-ready images")
    require(manifest.get("boot_chain_unchanged") is True, "Image producer did not verify unchanged boot chain compatibility")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = a.output.with_suffix(".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name,image in images.items():
                z.write(image,name+".img")
            entry=zipfile.ZipInfo("META-INF/com/google/android/update-binary")
            entry.create_system=3
            entry.external_attr=0o100755 << 16
            z.writestr(entry,installer(images,kernel_hash,kernel.stat().st_size))
            z.writestr("META-INF/com/google/android/updater-script","# Shell installer; boot is not modified.\n")
            z.write(d/"image-build.json","image-build.json")
        with zipfile.ZipFile(tmp) as z:
            require(z.testzip() is None, "ZIP CRC verification failed")
        tmp.replace(a.output)
    finally:
        tmp.unlink(missing_ok=True)
    print(f"Packaged {count} ABI-checked modules in {a.output}")

if __name__ == "__main__":
    main()
