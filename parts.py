"""Index a public ZIP by its tail and fetch an identified member within budget."""

import argparse
import http.client
import io
import re
import struct
import sys
import zipfile
import zlib
from pathlib import Path
from urllib.parse import urlsplit

import catalog
import network
import public_client as client
from roundcheck import encode, fields, fingerprint, read, receipt, text
from verify import load, require, sha

VERSION = "science-engine/zip-1"
MAX_MEMBER = 128 * 1024**2
MAX_TAIL = 1024**2
MAX_LIST = 2 * 1024**2
MAX_SIZE = 2**50
HOST = "oer.hpc.msstate.edu"
HEADER = struct.Struct("<4s5H3I2H")


def segment(source, local, length, start=None, total=None):
    """One suffix or exact interval, without redirects or whole-body fallback."""
    require(0 < length <= MAX_MEMBER, "invalid read size")
    if local is not None:
        require(local.is_file() and not local.is_symlink(), "expected local archive")
        with local.open("rb") as file:
            size = file.seek(0, 2)
            require(total is None or size == total, "archive size changed")
            pos = max(size - length, 0) if start is None else start
            file.seek(pos)
            body = file.read(length)
            require(len(body) == min(size, length), "short local read")
            return size, body
    link = urlsplit(source["url"])
    require(
        link.scheme == "https"
        and link.netloc == HOST
        and re.fullmatch(
            r"/okeanos/(ex[0-9]{4}[a-z0-9]*)/\1-DIVE[0-9]{2}-(images|videos|ancillary-data)\.zip",
            link.path,
        )
        and not link.query
        and not link.fragment,
        "use a supported Okeanos archive or a permitted local file",
    )
    wanted = f"-{length}" if start is None else f"{start}-{start + length - 1}"
    conn = http.client.HTTPSConnection(HOST, timeout=40)
    try:
        conn.request(
            "GET",
            link.path,
            headers={"Range": "bytes=" + wanted, "Accept-Encoding": "identity"},
        )
        response = conn.getresponse()
        span = re.fullmatch(
            r"bytes ([0-9]+)-([0-9]+)/([0-9]+)", response.getheader("Content-Range", "")
        )
        require(
            response.status == 206
            and span
            and response.getheader("Content-Encoding", "identity") == "identity",
            "expected partial response",
        )
        first, last, size = map(int, span.groups())
        pos = max(0, size - length) if start is None else start
        count = min(length, size)
        require(
            0 < size <= MAX_SIZE
            and (total is None or size == total)
            and pos == first
            and last == first + count - 1
            and last < size
            and response.getheader("Content-Length") == str(count),
            "unexpected archive interval",
        )
        raw = response.read(count)
        require(len(raw) == count, "short archive read")
        return size, raw
    finally:
        conn.close()


class Tail(io.BytesIO):
    """Expose real file offsets to the standard ZIP reader, with no remote seeks."""

    def __init__(self, size, data):
        self.base = size - len(data)
        super().__init__(data)

    def tell(self):
        return self.base + super().tell()

    def seek(self, offset, whence=0):
        if whence == 0:
            require(offset >= self.base, "directory exceeds tail budget")
            offset -= self.base
        return self.base + super().seek(offset, whence)


def check_source(source):
    catalog.dataset(source)
    require(
        source["format"] == "zip" and source["bytes"] is None,
        "use a ZIP link without a bundled file",
    )


def validate(spec, source):
    check_source(source)
    fields(spec, {"protocol", "source", "bytes", "directory", "members"})
    require(
        spec["protocol"] == VERSION and spec["source"] == receipt(source),
        "changed collection description",
    )
    fingerprint(spec["directory"])
    members = spec["members"]
    require(
        type(spec["bytes"]) is int
        and 0 < spec["bytes"] <= MAX_SIZE
        and type(members) is list
        and 1 <= len(members) <= 4096,
        "invalid collection size",
    )
    previous = 0
    seen = set()
    for row in members:
        fields(row, {"path", "offset", "span", "packed", "bytes", "crc32", "method"})
        path = row["path"]
        text(path)
        require(
            path not in seen
            and "\\" not in path
            and ":" not in path
            and not {"", ".", ".."} & set(path.split("/")),
            "unsafe or repeated member name",
        )
        seen.add(path)
        require(
            all(
                type(v) is int and 0 <= v <= MAX_SIZE
                for k, v in row.items()
                if k != "path"
            ),
            "invalid member fields",
        )
        end = row["offset"] + row["span"]
        require(
            previous <= row["offset"]
            and end <= spec["bytes"]
            and HEADER.size + len(path) + row["packed"] <= row["span"]
            and row["crc32"] < 2**32
            and row["method"] in (0, 8)
            and (row["method"] or row["packed"] == row["bytes"]),
            "invalid member layout",
        )
        previous = end
    require(len(encode(spec)) <= MAX_LIST, "collection listing too large")
    return spec


def index(source, local=None, tail_bytes=131072):
    check_source(source)
    require(0 < tail_bytes <= MAX_TAIL, "invalid tail budget")
    size, data = segment(source, local, tail_bytes)
    buf = Tail(size, data)
    with zipfile.ZipFile(buf) as archive:
        entries = sorted(archive.infolist(), key=lambda e: e.header_offset)
        require(
            len(entries) <= 8192 and buf.base <= archive.start_dir < size,
            "invalid directory",
        )
        end_positions = [e.header_offset for e in entries[1:]] + [archive.start_dir]
        members = []
        for e, end in zip(entries, end_positions):
            require(
                e.orig_filename == e.filename
                and e.header_offset >= 0
                and end > e.header_offset
                and not e.flag_bits & ~0x806,
                "unsupported ZIP flags or layout",
            )
            if not e.is_dir():
                members.append(
                    dict(
                        path=e.filename,
                        offset=e.header_offset,
                        span=end - e.header_offset,
                        packed=e.compress_size,
                        bytes=e.file_size,
                        crc32=e.CRC,
                        method=e.compress_type,
                    )
                )
        spec = dict(
            protocol=VERSION,
            source=receipt(source),
            bytes=size,
            directory=sha(data[archive.start_dir - buf.base :]),
            members=members,
        )
    return validate(spec, source)


def publish(feed, add):
    base = catalog.BASE / "collections"
    require(not base.is_symlink(), "invalid collections folder")
    for file in sorted(base.glob("*.json")):
        key = catalog.slug(file.stem)
        record = feed[key]
        spec = validate(load(read(file, MAX_LIST)), record["source"])
        record["collection"] = dict(
            files=len(spec["members"]),
            archive_bytes=spec["bytes"],
            listing=add(f"collections/{key}.json", encode(spec)),
        )


def open_list(api, key, expected=None):
    catalog.slug(key)
    network.size(api.index["datasets"], "datasets.json", network.MAX_FEED)
    item = load(api.datasets())[key]
    meta = item["collection"]
    doc = meta["listing"]
    path = f"collections/{key}.json"
    network.size(doc, path, MAX_LIST)
    require(expected is None or expected == doc["sha256"], "collection changed")
    raw = api.checked(doc, path)
    spec = validate(load(raw), item["source"])
    require(
        type(meta["files"]) is int
        and type(meta["archive_bytes"]) is int
        and raw == encode(spec)
        and meta["files"] == len(spec["members"])
        and meta["archive_bytes"] == spec["bytes"],
        "inconsistent listing",
    )
    return item["source"], spec


def listing(spec, suffix="", part=1, of=1):
    require(1 <= part <= of <= 4096, "expected part between 1 and worker count")
    pin = receipt(spec)
    matches = [m for m in spec["members"] if m["path"].endswith(suffix)]
    rows = [
        dict(
            id=receipt([pin, m]),
            path=m["path"],
            read_bytes=m["span"],
            output_bytes=m["bytes"],
        )
        for m in matches[part - 1 :: of]
    ]
    return dict(
        collection=pin,
        archive_bytes=spec["bytes"],
        files=len(spec["members"]),
        matching=len(matches),
        suffix=suffix,
        part=part,
        of=of,
        items=rows,
    )


def unpack(row, data):
    """Read a single local header. Never extract paths or trust expansion sizes."""
    marker, _, flags, method, _, _, crc, packed, size, n, x = HEADER.unpack_from(data)
    start = HEADER.size + n + x
    name = data[HEADER.size : HEADER.size + n].decode(
        "utf-8" if flags & 0x800 else "cp437"
    )
    require(
        marker == b"PK\x03\x04"
        and not flags & ~0x806
        and row["path"] == name
        and method == row["method"]
        and crc == row["crc32"]
        and size == row["bytes"]
        and packed == row["packed"]
        and start + packed == len(data),
        "ZIP member header changed",
    )
    body = data[start:]
    if method == 8:
        stream = zlib.decompressobj(-15)
        body = stream.decompress(body, size + 1)
        require(
            stream.eof and not stream.unused_data and not stream.unconsumed_tail,
            "invalid or oversized deflate stream",
        )
    require(len(body) == size and zlib.crc32(body) == crc, "member size or CRC differs")
    return body


def fetch(source, spec, member, dest, local, maximum, expected=None):
    validate(spec, source)
    if expected is not None:
        fingerprint(expected)
    pin = receipt(spec)
    fingerprint(member)
    row = next((m for m in spec["members"] if receipt([pin, m]) == member), None)
    require(row is not None, "unknown or retired member")
    require(
        max(row["span"], row["bytes"]) <= maximum <= MAX_MEMBER,
        "outside read or output budget",
    )
    require(not dest.exists() and not dest.is_symlink(), "choose a new folder")
    _, data = segment(source, local, row["span"], row["offset"], spec["bytes"])
    raw = unpack(row, data)
    digest = sha(raw)
    require(expected is None or expected == digest, "member SHA-256 changed")
    result = dict(
        collection=pin,
        member=member,
        source=source,
        path=row["path"],
        offset=row["offset"],
        read_bytes=len(data),
        output_bytes=len(raw),
        sha256=digest,
    )
    dest.mkdir(mode=0o700, parents=True)
    for filename, content in [("payload.bin", raw), ("receipt.json", encode(result))]:
        with (dest / filename).open("xb") as f:
            f.write(content)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    produce = sub.add_parser("index")
    produce.add_argument("--root", type=Path)
    produce.add_argument("--tail-bytes", type=int, default=131072)
    show = sub.add_parser("list")
    show.add_argument("--suffix", default="")
    show.add_argument("--part", nargs=2, type=int, metavar=("I", "N"), default=[1, 1])
    take = sub.add_parser("fetch")
    for command in (show, take, produce):
        command.add_argument("name")
    take.add_argument("member")
    take.add_argument("dest", type=Path)
    take.add_argument("--max-bytes", type=int, default=8 * 1024**2)
    take.add_argument("--expect-file")
    for p in (produce, take):
        group = p.add_mutually_exclusive_group(required=True)
        group.add_argument("--noaa", action="store_true")
        group.add_argument("--file", type=Path)
    for p in (show, take):
        p.add_argument("--mirror", type=Path)
        p.add_argument("--repo")
        p.add_argument("--ref", default="main")
        p.add_argument("--pin")
        p.add_argument("--expect")
    a = cli.parse_args()
    if a.action == "index":
        catalog.use_root(a.root)
        source = catalog.lookup(catalog.index()["datasets"], a.name)
        return index(source, a.file, a.tail_bytes)
    api = client.Exchange(a.ref, a.pin, repo=a.repo, mirror=a.mirror)
    source, spec = open_list(api, a.name, a.expect)
    if a.action == "list":
        return dict(source=source, **listing(spec, a.suffix, *a.part))
    return fetch(source, spec, a.member, a.dest, a.file, a.max_bytes, a.expect_file)


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(encode(main()))
    except (
        *network.ERRORS,
        struct.error,
        zipfile.BadZipFile,
        NotImplementedError,
        zlib.error,
    ) as exc:
        sys.exit(str(exc))
