"""Export JPEGs from camera backups or memory cards without recompression."""
import argparse
import hashlib
import io
import mmap
import os
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

TABLE = 0xD8000
SLOT = 0x5000
FIRST = TABLE + 0x1000
MAX_JPEG = 128 * 1024 * 1024


def jpeg_end(data, start, stop):
    """Walk JPEG segments so EXIF thumbnails cannot cut the main image short."""
    if data[start:start+3] != b"\xff\xd8\xff":
        return None
    pos = start + 2
    scan = False
    while pos < stop:
        if scan:
            pos = data.find(b"\xff", pos, stop)
            if pos == -1:
                return None
        if data[pos] != 255:
            return None
        while pos < stop and data[pos] == 255:
            pos += 1
        if pos == stop:
            return None
        marker = data[pos]
        pos += 1
        if marker == 0xD9:
            return pos
        if scan and (marker == 0 or 0xD0 <= marker <= 0xD7):
            continue
        if marker in (0, 0xD8) or pos + 2 > stop:
            return None
        length = int.from_bytes(data[pos:pos+2], "big")
        if length < 2:
            return None
        pos += length
        scan = marker == 0xDA
    return None


def dimensions(blob):
    with Image.open(io.BytesIO(blob), formats=["JPEG"]) as pic:
        if pic.width * pic.height > 64_000_000:
            raise ValueError("Image exceeds 64 megapixels")
        pic.load()
        return pic.size


def verify_pair(first, second):
    with first.open("rb") as a, second.open("rb") as b:
        while True:
            chunk = a.read(1048576)
            if chunk != b.read(1048576):
                raise ValueError("Backups differ. Repeat the backup before exporting.")
            if not chunk:
                return


def gallery(path):
    if path.stat().st_size != 0x100000:
        raise ValueError("Expected a 1 MiB G6 backup")
    data = path.read_bytes()
    base, size, capacity, count = struct.unpack_from("<4I", data, TABLE)
    if (data[4:8], base, size, capacity) != (b"BLDR", TABLE, 0x27000, 5) or count > capacity:
        raise ValueError("Unknown G6 layout. Use --scan for a generic JPEG search.")
    seen = set()
    for i in range(count):
        pos, _ = struct.unpack_from("<II", data, TABLE + 16 + 8*i)
        if pos not in range(FIRST, FIRST + SLOT * capacity, SLOT) or pos in seen:
            raise ValueError(f"Invalid slot for photo {i+1}")
        seen.add(pos)
        end = jpeg_end(data, pos, pos + SLOT)
        if end is None:
            raise ValueError(f"Damaged JPEG in slot {i+1}")
        blob = data[pos:end]
        yield blob, dimensions(blob)


def scan_backup(path):
    if not path.stat().st_size:
        return
    with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        cursor = 0
        while (start := data.find(b"\xff\xd8\xff", cursor)) != -1:
            cursor = start + 2
            end = jpeg_end(data, start, min(len(data), start + MAX_JPEG))
            if end is None:
                continue
            blob = data[start:end]
            try:
                size = dimensions(blob)
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                continue
            yield blob, size
            cursor = end


def card_files(root):
    for directory, folders, names in os.walk(root):
        folders[:] = sorted(f for f in folders if not f.startswith("."))
        for name in sorted(names):
            path = Path(directory) / name
            if name.startswith(".") or path.suffix.lower() not in (".jpg", ".jpeg"):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            try:
                if path.stat().st_size > MAX_JPEG:
                    raise ValueError("JPEG exceeds 128 MiB")
                blob = path.read_bytes()
                size = dimensions(blob)
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
                print(f"Skipped {path}: {exc}", file=sys.stderr)
                continue
            yield blob, size


def candidates(source, scan):
    if source.is_file():
        print("Single input file: no second backup to compare.", file=sys.stderr)
        yield from scan_backup(source)
        return
    if not source.is_dir():
        raise ValueError("Source does not exist")
    a, b = source / "copy1.bin", source / "copy2.bin"
    if a.exists() or b.exists():
        verify_pair(a, b)
        if scan:
            yield from scan_backup(a)
        else:
            yield from list(gallery(a))  # validate all slots before writing
    elif scan:
        raise ValueError("--scan needs a file or a folder with both backups")
    else:
        yield from card_files(source)


def export(folder, destination, *, scan=False, minimum=0, unique=False, preview=False, archive=False):
    if folder.is_dir() and not preview and destination.resolve().is_relative_to(folder.resolve()):
        if not (folder / "copy1.bin").exists():
            raise ValueError("Choose an output directory outside the source tree")
    seen = set()
    out = None
    count = 0
    for blob, (width, height) in candidates(folder, scan):
        if min(width, height) < minimum:
            continue
        if unique:
            digest = hashlib.sha256(blob).digest()
            if digest in seen:
                continue
            seen.add(digest)
        count += 1
        name = f"Thumb-{count:02}.jpg"
        if preview:
            print(f"{name}  {width}x{height}  {len(blob)} bytes")
            continue
        if out is None:
            destination.mkdir(parents=True, exist_ok=True)
            out = Path(tempfile.mkdtemp(prefix="Thumb-Photos-", dir=destination))
        (out / name).write_bytes(blob)
    if not count:
        raise ValueError("No matching JPEGs found")
    if archive and out:
        with zipfile.ZipFile(out / "Photos.zip", "x", allowZip64=True) as z:
            for path in sorted(out.glob("Thumb-*.jpg")):
                z.write(path, path.name)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Backup pair directory, single dump, or photo directory")
    parser.add_argument("-o", "--output", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--scan", action="store_true", help="Search a verified pair for all JPEGs, including UI assets")
    parser.add_argument("--min-side", type=int, default=0, help="Minimum shorter side in pixels")
    parser.add_argument("--unique", action="store_true", help="Skip byte-identical duplicates")
    parser.add_argument("--list", action="store_true", help="Preview without writing files")
    parser.add_argument("--zip", action="store_true", help="Include Photos.zip in the result")
    args = parser.parse_args()
    if args.min_side < 0:
        parser.error("--min-side must be nonnegative")
    try:
        out = export(args.source, args.output, scan=args.scan, minimum=args.min_side,
                     unique=args.unique, preview=args.list, archive=args.zip)
        if out:
            print(out)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        sys.exit(f"Export failed: {error}")


if __name__ == "__main__":
    main()
