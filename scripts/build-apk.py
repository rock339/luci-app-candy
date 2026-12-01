#!/usr/bin/env python3
"""Build OpenWrt 25.12 (apk v3) packages for luci-app-candy 0.2.1.

The script implements the ADB container used by apk-tools 3.x directly, so it
works on machines without an OpenWrt SDK or the apk-tools `mkpkg` applet:

  * compiles po/zh_Hans/candy.po into LuCI .lmo catalogs
  * stages the LuCI app and the candy-go daemon payloads
  * writes unsigned v3 packages (install with `apk add --allow-untrusted`)

Usage:
  python3 scripts/build-apk.py --candy-go-bin /path/to/candy-go [--out dist]
"""

import argparse
import hashlib
import os
import struct
import sys
import time
import zlib

ADB_FORMAT_MAGIC = 0x2E424441  # "ADB."
ADB_SCHEMA_PACKAGE = 0x676B6370  # "pckg"

ADB_TYPE_INT = 0x10000000
ADB_TYPE_INT_32 = 0x20000000
ADB_TYPE_INT_64 = 0x30000000
ADB_TYPE_BLOB_8 = 0x80000000
ADB_TYPE_BLOB_16 = 0x90000000
ADB_TYPE_BLOB_32 = 0xA0000000
ADB_TYPE_ARRAY = 0xD0000000
ADB_TYPE_OBJECT = 0xE0000000
ADB_VALUE_MASK = 0x0FFFFFFF

ADB_BLOCK_ADB = 0
ADB_BLOCK_DATA = 2

VERSION = "0.2.1"
RELEASE = "1"
PKG_VERSION = "%s-r%s" % (VERSION, RELEASE)


class Adb:
    """Minimal ADB writer (header + value/blob area)."""

    def __init__(self):
        # struct adb_hdr: compat_ver, ver, reserved, root
        self.buf = bytearray(b"\0" * 8)

    def raw(self, data, align):
        pad = (-len(self.buf)) % align
        if pad:
            self.buf += b"\0" * pad
        offset = len(self.buf)
        self.buf += data
        return offset

    def blob(self, data):
        if isinstance(data, str):
            data = data.encode()
        size = len(data)
        if size == 0:
            return 0
        if size <= 0xFF:
            prefix, align, kind = struct.pack("<B", size), 1, ADB_TYPE_BLOB_8
        elif size <= 0xFFFF:
            prefix, align, kind = struct.pack("<H", size), 2, ADB_TYPE_BLOB_16
        else:
            prefix, align, kind = struct.pack("<I", size), 4, ADB_TYPE_BLOB_32
        return kind | self.raw(prefix + data, align)

    def integer(self, value):
        if value >= 0x100000000:
            return ADB_TYPE_INT_64 | self.raw(struct.pack("<Q", value), 4)
        if value >= 0x10000000:
            return ADB_TYPE_INT_32 | self.raw(struct.pack("<I", value), 4)
        return ADB_TYPE_INT | value

    def _container(self, values, kind):
        num = len(values)
        while num > 1 and values[num - 1] == 0:
            num -= 1
        if num <= 1:
            return 0
        payload = b"".join(struct.pack("<I", v) for v in [num] + values[1:num])
        return kind | self.raw(payload, 4)

    def obj(self, values):
        return self._container(values, ADB_TYPE_OBJECT)

    def arr(self, values):
        return self._container(values, ADB_TYPE_ARRAY)

    def set_root(self, value):
        struct.pack_into("<I", self.buf, 4, value)


def block(kind, payload):
    raw_size = 4 + len(payload)
    if raw_size >= 0x3FFFFFFF:
        raise ValueError("block too large")
    header = struct.pack("<I", (kind << 30) + raw_size)
    padding = (-raw_size) % 8
    return header + payload + b"\0" * padding


def po_unescape(text):
    out = []
    i = 0
    mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
    while i < len(text):
        char = text[i]
        if char == "\\" and i + 1 < len(text):
            out.append(mapping.get(text[i + 1], text[i + 1]))
            i += 2
        else:
            out.append(char)
            i += 1
    return "".join(out)


def parse_po(path):
    plural = "nplurals=1; plural=0;"
    entries = []
    current = {}
    field = None

    def flush():
        msgid = current.get("msgid")
        msgstr = current.get("msgstr")
        if msgid == "":
            for line in (msgstr or "").splitlines():
                if line.lower().startswith("plural-forms:"):
                    value = line.split(":", 1)[1].strip()
                    if value:
                        plural_value = value
                    else:
                        plural_value = plural
                    return plural_value
            return None
        if msgid and msgstr and "fuzzy" not in current.get("flags", ""):
            entries.append((msgid, msgstr))
        return None

    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()

    plural_value = plural
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            if line.startswith("#,") and "fuzzy" in line:
                current["flags"] = "fuzzy"
            continue
        if line.startswith('msgid "'):
            if "msgid" in current:
                result = flush()
                if result:
                    plural_value = result
                current = {}
            current["msgid"] = po_unescape(line[7:-1])
            field = "msgid"
        elif line.startswith('msgstr "'):
            current["msgstr"] = po_unescape(line[8:-1])
            field = "msgstr"
        elif line.startswith('msgid_plural "'):
            field = "msgid_plural"
        elif line.startswith('msgstr['):
            field = "msgstr_plural"
        elif line.startswith('"'):
            current[field] = current.get(field, "") + po_unescape(line[1:-1])
        else:
            raise ValueError("unsupported po line: %r" % raw)

    result = flush()
    if result:
        plural_value = result
    return plural_value, entries


def sfh_hash(data):
    """Paul Hsieh's super fast hash, as used by LuCI's lmo index."""
    length = len(data)
    if length == 0:
        return 0

    def get16(pos):
        return data[pos] | (data[pos + 1] << 8)

    value = length
    rem = length & 3
    blocks = length >> 2
    pos = 0

    for _ in range(blocks):
        value = (value + get16(pos)) & 0xFFFFFFFF
        tmp = ((get16(pos + 2) << 11) ^ value) & 0xFFFFFFFF
        value = ((value << 16) ^ tmp) & 0xFFFFFFFF
        pos += 4
        value = (value + (value >> 11)) & 0xFFFFFFFF

    if rem == 3:
        value = (value + get16(pos)) & 0xFFFFFFFF
        value ^= (value << 16) & 0xFFFFFFFF
        byte = data[pos + 2]
        signed = byte - 256 if byte >= 128 else byte
        value ^= (signed << 18) & 0xFFFFFFFF
        value = (value + (value >> 11)) & 0xFFFFFFFF
    elif rem == 2:
        value = (value + get16(pos)) & 0xFFFFFFFF
        value ^= (value << 11) & 0xFFFFFFFF
        value = (value + (value >> 17)) & 0xFFFFFFFF
    elif rem == 1:
        byte = data[pos]
        signed = byte - 256 if byte >= 128 else byte
        value = (value + signed) & 0xFFFFFFFF
        value ^= (value << 10) & 0xFFFFFFFF
        value = (value + (value >> 1)) & 0xFFFFFFFF

    value ^= (value << 3) & 0xFFFFFFFF
    value = (value + (value >> 5)) & 0xFFFFFFFF
    value ^= (value << 4) & 0xFFFFFFFF
    value = (value + (value >> 17)) & 0xFFFFFFFF
    value ^= (value << 25) & 0xFFFFFFFF
    value = (value + (value >> 6)) & 0xFFFFFFFF
    return value


def lmo_canon(text):
    """Whitespace-normalise a msgid like lmo_canon_hash()."""
    out = []
    previous_space = True
    for char in text:
        if char.isspace():
            if not previous_space:
                out.append(" ")
            previous_space = True
        else:
            out.append(char)
            previous_space = False
    while out and out[-1] == " ":
        out.pop()
    return "".join(out).encode()


def write_lmo(po_path, lmo_path):
    plural, entries = parse_po(po_path)
    strings = bytearray()
    index = []

    def add(value):
        offset = len(strings)
        strings.extend(value)
        strings.extend(b"\0" * ((-len(strings)) % 4))
        return offset, len(value)

    offset, length = add(plural.encode())
    index.append((0, 0, offset, length))

    written = 0
    for msgid, msgstr in entries:
        key = lmo_canon(msgid)
        value = msgstr.encode()
        key_id = sfh_hash(key)
        val_id = sfh_hash(value)
        if key_id == val_id:
            continue
        offset, length = add(value)
        index.append((key_id, 1, offset, length))
        written += 1

    index.sort(key=lambda item: item[0])
    index_offset = len(strings)
    data = bytearray(strings)
    for key_id, val_id, offset, length in index:
        data += struct.pack(">IIII", key_id, val_id, offset, length)
    data += struct.pack(">I", index_offset)

    os.makedirs(os.path.dirname(lmo_path), exist_ok=True)
    with open(lmo_path, "wb") as handle:
        handle.write(data)
    return written


class PackageFile:
    def __init__(self, mode, data=None, target=None, mtime=None):
        self.mode = mode & 0o7777
        self.data = data
        self.target = target
        self.mtime = mtime or int(time.time())


def stage_dirs(files):
    dirs = {"": []}
    for path, entry in files.items():
        rel = path.lstrip("/")
        dirname, _, name = rel.rpartition("/")
        chain = []
        current = ""
        for part in dirname.split("/") if dirname else []:
            current = part if not current else current + "/" + part
            chain.append(current)
        for item in chain:
            dirs.setdefault(item, [])
        dirs.setdefault(dirname, []).append((name, entry))
    return dirs


def build_db(meta, files):
    db = Adb()
    dirs = stage_dirs(files)

    dir_values = []
    dir_names = sorted(dirs)

    for dirname in dir_names:
        entries = sorted(dirs[dirname], key=lambda item: item[0].encode())
        file_values = []
        for name, entry in entries:
            acl = db.obj([0, db.integer(entry.mode), db.blob("root"), db.blob("root")])
            values = [0, db.blob(name), acl]
            if entry.target is not None:
                values.append(0)  # size
                values.append(db.integer(entry.mtime))
                values.append(0)  # hash
                values.append(db.blob(struct.pack("<H", 0o120000) + entry.target))
            else:
                data = entry.data or b""
                values.append(db.integer(len(data)))
                values.append(db.integer(entry.mtime))
                values.append(db.blob(hashlib.sha256(data).digest()) if data else 0)
            file_values.append(db.obj(values))
        dir_acl = db.obj([0, db.integer(0o755), db.blob("root"), db.blob("root")])
        dir_values.append(db.obj([0, db.blob(dirname), dir_acl, db.arr([0] + file_values)]))

    paths = db.arr([0] + dir_values)

    hashes = db.blob(b"\0" * 20)
    hashes_offset = (hashes & ADB_VALUE_MASK) + 1

    dep_values = []
    for dep in sorted(meta.get("depends", [])):
        dep_values.append(db.obj([0, db.blob(dep)]))
    depends = db.arr([0] + dep_values) if dep_values else 0

    info = db.obj([
        0,
        db.blob(meta["name"]),
        db.blob(meta["version"]),
        hashes,
        db.blob(meta.get("description", "")),
        db.blob(meta.get("arch", "noarch")),
        db.blob(meta.get("license", "")),
        db.blob(meta.get("origin", "")),
        db.blob(meta.get("maintainer", "")),
        db.blob(meta.get("url", "")),
        0,  # repo-commit
        db.integer(meta.get("build_time", int(time.time()))),
        db.integer(meta.get("installed_size", 1)),
        0,  # file-size
        0,  # provider-priority
        depends,
    ])

    scripts = 0
    script_fields = {
        "pre-install": 2,
        "post-install": 3,
        "pre-deinstall": 4,
        "post-deinstall": 5,
        "pre-upgrade": 6,
        "post-upgrade": 7,
    }
    if meta.get("scripts"):
        values = [0] * 8
        for name, content in meta["scripts"].items():
            values[script_fields[name]] = db.blob(content)
        scripts = db.obj(values)

    pkg = db.obj([0, info, paths, scripts])
    db.set_root(pkg)

    digest = hashlib.sha256(bytes(db.buf)).digest()
    db.buf[hashes_offset:hashes_offset + 20] = digest[:20]

    return db, dir_names, {d: sorted([n for n, _ in dirs[d]], key=lambda x: x.encode()) for d in dir_names}


def build_apk(meta, files, out_path):
    db, dir_names, dir_files = build_db(meta, files)
    dirs = stage_dirs(files)

    payload = bytearray()
    payload += struct.pack("<II", ADB_FORMAT_MAGIC, ADB_SCHEMA_PACKAGE)
    payload += block(ADB_BLOCK_ADB, bytes(db.buf))

    for path_idx, dirname in enumerate(dir_names, start=1):
        for file_idx, name in enumerate(dir_files[dirname], start=1):
            entry = dict(dirs[dirname])[name]
            if entry.target is not None or not entry.data:
                continue
            payload += block(ADB_BLOCK_DATA,
                             struct.pack("<II", path_idx, file_idx) + entry.data)

    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
    compressed = compressor.compress(bytes(payload)) + compressor.flush()

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "wb") as handle:
        handle.write(b"ADBd" + compressed)

    return len(payload), len(compressed) + 4


def read_text(path):
    with open(path, "rb") as handle:
        return handle.read()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candy-go-bin", required=True)
    parser.add_argument("--out", default="dist")
    args = parser.parse_args()

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    binary = read_text(args.candy_go_bin)
    if binary[:4] != b"\x7fELF" or len(binary) < 64:
        sys.exit("candy-go: not an ELF binary")
    machine = struct.unpack_from("<H", binary, 18)[0]
    if machine != 183:
        sys.exit("candy-go: expected AArch64 ELF, e_machine=%d" % machine)

    lmo_dir = os.path.join(out_dir, "lmo")
    po_path = os.path.join(root, "po", "zh_Hans", "candy.po")
    wrote = write_lmo(po_path, os.path.join(lmo_dir, "candy.zh-cn.lmo"))
    for alias in ("zh_Hans", "zh-Hans"):
        with open(os.path.join(lmo_dir, "candy.zh-cn.lmo"), "rb") as src, \
                open(os.path.join(lmo_dir, "candy.%s.lmo" % alias), "wb") as dst:
            dst.write(src.read())
    print("translations: %d entries" % wrote)

    mtime = int(os.environ.get("SOURCE_DATE_EPOCH", time.time()))
    build_time = mtime

    def read(rel):
        return read_text(os.path.join(root, rel))

    candy_files = {
        "/usr/bin/candy-go": PackageFile(0o755, binary, mtime=mtime),
        "/usr/libexec/candy-firewall": PackageFile(0o755, read("candy-go/files/candy-firewall"), mtime=mtime),
        "/etc/init.d/candy": PackageFile(0o755, read("candy-go/files/candy.init"), mtime=mtime),
        "/etc/config/candy": PackageFile(0o600, read("candy-go/files/candy.config"), mtime=mtime),
        "/etc/uci-defaults/99-candy-go": PackageFile(0o755, read("candy-go/files/candy.uci-defaults"), mtime=mtime),
    }
    postrm = read("candy-go/files/candy.postrm")
    candy_meta = {
        "name": "candy-go",
        "version": PKG_VERSION,
        "arch": "aarch64_generic",
        "description": "Candy Go mesh VPN client",
        "license": "GPL-3.0-or-later",
        "origin": "luci-app-candy",
        "maintainer": "rock339",
        "url": "https://github.com/rock339/candy-go",
        "depends": ["kmod-tun"],
        "build_time": build_time,
        "scripts": {"post-deinstall": postrm},
        "installed_size": sum(len(f.data or b"") for f in candy_files.values()) + len(postrm) or 1,
    }
    candy_apk = os.path.join(out_dir, "candy-go_%s_aarch64_generic.apk" % PKG_VERSION)

    lmo = {}
    for name in sorted(os.listdir(lmo_dir)):
        lmo["/usr/lib/lua/luci/i18n/" + name] = PackageFile(
            0o644, read_text(os.path.join(lmo_dir, name)), mtime=mtime)

    luci_files = {
        "/usr/share/luci/menu.d/luci-app-candy.json":
            PackageFile(0o644, read("root/usr/share/luci/menu.d/luci-app-candy.json"), mtime=mtime),
        "/usr/share/rpcd/acl.d/luci-app-candy.json":
            PackageFile(0o644, read("root/usr/share/rpcd/acl.d/luci-app-candy.json"), mtime=mtime),
        "/usr/libexec/candy-logtail":
            PackageFile(0o755, read("root/usr/libexec/candy-logtail"), mtime=mtime),
        "/www/luci-static/resources/candy/common.js":
            PackageFile(0o644, read("htdocs/luci-static/resources/candy/common.js"), mtime=mtime),
        "/www/luci-static/resources/view/candy/overview.js":
            PackageFile(0o644, read("htdocs/luci-static/resources/view/candy/overview.js"), mtime=mtime),
        "/www/luci-static/resources/view/candy/settings.js":
            PackageFile(0o644, read("htdocs/luci-static/resources/view/candy/settings.js"), mtime=mtime),
    }
    luci_files.update(lmo)
    luci_meta = {
        "name": "luci-app-candy",
        "version": PKG_VERSION,
        "arch": "noarch",
        "description": "LuCI support for Candy Go",
        "license": "GPL-3.0-or-later",
        "origin": "luci-app-candy",
        "maintainer": "rock339",
        "url": "https://github.com/rock339/luci-app-candy",
        "depends": ["luci-base", "candy-go", "rpcd"],
        "build_time": build_time,
        "installed_size": sum(len(f.data or b"") for f in luci_files.values()) or 1,
    }
    luci_apk = os.path.join(out_dir, "luci-app-candy_%s_noarch.apk" % PKG_VERSION)

    for meta, files, path in ((candy_meta, candy_files, candy_apk),
                              (luci_meta, luci_files, luci_apk)):
        raw_size, apk_size = build_apk(meta, files, path)
        print("%s: adb=%d apk=%d" % (os.path.basename(path), raw_size, apk_size))

    release_bin = os.path.join(out_dir, "candy-go_%s_linux_arm64" % VERSION)
    with open(release_bin, "wb") as handle:
        handle.write(binary)
    os.chmod(release_bin, 0o755)
    print("binary: %s" % os.path.basename(release_bin))


if __name__ == "__main__":
    main()
