import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import download


class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.reader = Mock(SIZE=16, CHIP=b"abc")
        self.reader.request.return_value = b"abc"
        self.data = b"0000BLDR12345678"
        self.reader.copy_storage.return_value = self.data

    def test_backup(self):
        out = download.backup_pair(self.reader, self.root)
        for i in (1, 2):
            self.assertEqual((out / f"copy{i}.bin").read_bytes(), self.data)
        self.reader.enter_loader.return_value.release.assert_called_once()

    def test_wrong_chip(self):
        self.reader.request.return_value = b"bad"
        with self.assertRaises(RuntimeError):
            download.backup_pair(self.reader, self.root)
        self.reader.copy_storage.assert_not_called()
        self.reader.enter_loader.return_value.release.assert_called_once()

    def test_difference(self):
        self.reader.copy_storage.side_effect = [self.data, bytes(16)]
        with self.assertRaises(RuntimeError):
            download.backup_pair(self.reader, self.root)
        self.assertFalse(list(self.root.iterdir()))

    def test_linux_mounts(self):
        device = Mock(bus=2, address=7)
        sysfs = self.root / "devices"
        node = sysfs / "2-1"
        part = node / "host0/block/sdb/sdb1"
        part.mkdir(parents=True)
        (part / "dev").write_text("8:17")
        (node / "busnum").write_text("2")
        (node / "devnum").write_text("7")
        info = self.root / "mountinfo"
        info.write_text("60 27 8:17 / /media/disk rw - vfat /dev/sdb1 rw")
        with self.assertRaisesRegex(RuntimeError, "sdb1"):
            download.check_linux(device, sysfs, info)
        info.write_text("60 27 8:12 / /media/other rw - vfat /dev/sda12 rw")
        download.check_linux(device, sysfs, info)
        device.address = 8
        with self.assertRaises(RuntimeError):
            download.check_linux(device, sysfs, info)

    def test_windows_unsupported_query(self):
        with patch.object(download.usb.core.Device, "is_kernel_driver_active",
                          side_effect=NotImplementedError):
            download.windows_compat()
            self.assertFalse(download.usb.core.Device.is_kernel_driver_active(Mock(), 0))

    def test_windows_unavailable(self):
        dev = Mock()
        dev.get_active_configuration.side_effect = NotImplementedError
        with self.assertRaisesRegex(RuntimeError, "WinUSB"):
            download.check_windows(dev)

    def test_check_does_not_restart(self):
        link = self.reader.usb_link
        link.descriptors.return_value = link.STOCK_DEVICE, link.STOCK_CONFIG
        link.usb.util.get_string.return_value = link.STOCK_STAMP
        with patch.object(download.sys, "platform", "win32"), \
             patch.object(download.sys, "argv", ["download.py", "--check"]), \
             patch.object(download, "load_reader", return_value=self.reader):
            download.main()
            self.reader.enter_loader.assert_not_called()
            link.descriptors.return_value = None
            with self.assertRaises(RuntimeError):
                download.main()
            self.reader.enter_loader.assert_not_called()
