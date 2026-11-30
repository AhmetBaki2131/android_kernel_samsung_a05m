"""Read ARM64 Linux 6.6 module version/export tables directly, without loading."""
import struct

class ModuleELF:
    def __init__(self, path):
        self.path = path
        self.data = path.read_bytes()
        d = self.data
        if len(d) < 64 or d[:6] != b"\x7fELF\x02\x01":
            self.fail("Expected little-endian ELF64")
        header = struct.unpack_from("<HHIQQQIHHHHHH", d, 16)
        if header[0:2] != (1, 183):
            self.fail("Expected ARM64 ET_REL module")
        offset, entsize, count, stridx = header[5], header[10], header[11], header[12]
        if entsize != 64 or not count or stridx >= count or offset + count * 64 > len(d):
            self.fail("Invalid section table")
        self.sections = [struct.unpack_from("<IIQQQQIIQQ", d, offset + i * 64)
                         for i in range(count)]
        names = self.section_data(stridx)
        self.by_name = {}
        for i, h in enumerate(self.sections):
            name = self.string(names, h[0])
            if name:
                if name in self.by_name:
                    self.fail("Duplicate section: " + name)
                self.by_name[name] = i

    def fail(self, msg):
        raise ValueError(f"{self.path.name}: {msg}")

    def section_data(self, i):
        if i >= len(self.sections):
            self.fail("Invalid section index")
        h = self.sections[i]
        off, size = h[4], h[5]
        if h[1] == 8 or off + size > len(self.data):
            self.fail("Invalid file-backed section")
        return self.data[off:off+size]

    def string(self, data, off):
        if off >= len(data):
            self.fail("Invalid string offset")
        end = data.find(b"\x00", off)
        if end < 0:
            self.fail("Unterminated ELF string")
        return data[off:end].decode("ascii")

    def symbols(self):
        i = self.by_name.get(".symtab")
        if i is None:
            self.fail("Missing ELF symbol table")
        h = self.sections[i]
        if h[9] != 24:
            self.fail("Unexpected ELF symbol table entry size")
        data = self.section_data(i)
        strings = self.section_data(h[6])
        if len(data) % 24:
            self.fail("Truncated symbol table")
        for n, _, _, sec, val, _ in struct.iter_unpack("<IBBHQQ", data):
            yield self.string(strings, n), sec, val

    def versions(self):
        if "__versions" not in self.by_name:
            self.fail("Missing module version table")
        data = self.section_data(self.by_name["__versions"])
        if not data or len(data) % 64:
            self.fail("Invalid version table length")
        result = {}
        for off in range(0, len(data), 64):
            crc = struct.unpack_from("<Q", data, off)[0]
            name = self.string(data[off+8:off+64], 0)
            if not name or crc > 0xffffffff or name in result:
                self.fail("Invalid or duplicate module version entry")
            result[name] = crc
        return result

    def exports(self):
        symbols = list(self.symbols())
        result = {}
        for suffix in ("", "_gpl"):
            kt = self.by_name.get("__ksymtab" + suffix)
            ct = self.by_name.get("__kcrctab" + suffix)
            if kt is None and ct is None:
                continue
            if kt is None or ct is None:
                self.fail("Export/CRC section missing")
            tab, crcs = self.section_data(kt), self.section_data(ct)
            if len(tab) % 12 or len(crcs) * 3 != len(tab):
                self.fail("Export and CRC section size mismatch")
            if not tab:
                continue
            labels = {}
            for label, sec, val in symbols:
                if sec == kt and label.startswith("__ksymtab_"):
                    if val % 12 or not 0 <= val < len(tab) or val in labels:
                        self.fail("Invalid export table symbol offset")
                    labels[val] = label[len("__ksymtab_"):]
            if len(labels) != len(tab) // 12:
                self.fail("Cannot resolve all exported symbol names")
            for val, name in sorted(labels.items()):
                crc = struct.unpack_from("<I", crcs, val // 3)[0]
                if not name or name in result:
                    self.fail("Duplicate export: " + name)
                result[name] = crc
            # When the assembler's CRC labels remain, verify their values too.
            for label, sec, val in symbols:
                if sec == ct and label.startswith("__crc_"):
                    name = label[len("__crc_"):]
                    if val % 4 or not 0 <= val < len(crcs) or result.get(name) != struct.unpack_from("<I", crcs, val)[0]:
                        self.fail("Export CRC label mismatch: " + name)
        return result

def module_versions(path):
    return ModuleELF(path).versions()

def module_exports(path):
    return ModuleELF(path).exports()
