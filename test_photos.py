import io
import struct
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from photos import export, FIRST, SLOT, TABLE


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.data = bytearray(0x100000)
        self.data[4:8] = b"BLDR"
        struct.pack_into("<4I", self.data, TABLE, TABLE, 0x27000, 5, 2)
        self.samples = []
        for i in range(2):
            pos = FIRST + SLOT * i
            struct.pack_into("<II", self.data, TABLE + 16 + 8*i, pos, i)
            stream = io.BytesIO()
            Image.new("RGB", (512, 384), (100*i, 0, 0)).save(stream, "JPEG")
            jpeg = stream.getvalue()
            self.samples.append(jpeg)
            self.data[pos:pos+len(jpeg)] = jpeg

    def run_export(self, mismatch=False):
        (self.folder / "copy1.bin").write_bytes(self.data)
        if mismatch:
            self.data[-1] ^= 1
        (self.folder / "copy2.bin").write_bytes(self.data)
        return export(self.folder, self.folder)

    def test_exact_bytes_and_new_directory(self):
        out = self.run_export()
        self.assertNotEqual(out, self.run_export())
        self.assertEqual([p.read_bytes() for p in sorted(out.iterdir())], self.samples)

    def test_mismatch(self):
        with self.assertRaises(ValueError):
            self.run_export(True)

    def test_duplicate_slot(self):
        struct.pack_into("<I", self.data, TABLE+24, FIRST)
        with self.assertRaises(ValueError):
            self.run_export()

    def test_truncated(self):
        self.data[FIRST+100:FIRST+SLOT] = bytes(SLOT-100)
        with self.assertRaises(ValueError):
            self.run_export()

    def test_scanner_progressive_and_embedded_thumbnail(self):
        stream = io.BytesIO()
        Image.new("RGB", (800, 600)).save(stream, "JPEG", progressive=True)
        thumb = self.samples[0]
        segment = b"\xff\xfe" + struct.pack(">H", len(thumb)+2) + thumb
        full = stream.getvalue()[:2] + segment + stream.getvalue()[2:]
        dump = self.folder / "camera.img"
        dump.write_bytes(b"prefix\xff\xd8\xff\xd8" + full + self.samples[1])
        out = export(dump, self.folder)
        self.assertEqual([p.read_bytes() for p in sorted(out.iterdir())], [full, self.samples[1]])

    def test_card_dedup_and_zip(self):
        import zipfile
        card = self.folder / "DCIM"
        card.mkdir()
        for name in ("a.jpg", "b.JPEG"):
            (card / name).write_bytes(self.samples[0])
        (card / "._hidden.JPG").write_bytes(self.samples[1])
        with self.assertRaises(ValueError):
            export(card, card)
        out = export(card, self.folder, unique=True, archive=True)
        with zipfile.ZipFile(out / "Photos.zip") as z:
            self.assertEqual(z.namelist(), ["Thumb-01.jpg"])
            self.assertEqual(z.read("Thumb-01.jpg"), self.samples[0])

    def test_scan_checks_the_pair(self):
        self.run_export()
        (self.folder / "copy2.bin").write_bytes(b"bad")
        with self.assertRaises(ValueError):
            export(self.folder, self.folder, scan=True)

    def test_preview_and_minimum(self):
        from contextlib import redirect_stdout
        stream = io.StringIO()
        dump = self.folder / "memory.bin"
        dump.write_bytes(self.samples[0] + self.samples[1])
        with redirect_stdout(stream):
            export(dump, self.folder, preview=True, minimum=384)
        self.assertEqual(stream.getvalue().count("512x384"), 2)
        self.assertEqual(list(self.folder.iterdir()), [dump])
        with self.assertRaises(ValueError):
            export(dump, self.folder, minimum=385)
