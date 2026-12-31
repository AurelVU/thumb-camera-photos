"""Experimental Linux / Windows front end for the pinned G6 backup reader."""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import usb.core

from photos import export

REVISION = "44dfc97d390cd8bd80b01e1aba2eeb90edf5805d"
READER = Path(__file__).resolve().parent / "thumb-cam"


def load_reader():
    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(READER), *args], text=True
        ).strip()

    if not (READER / "src" / "backup.py").is_file():
        raise ValueError("Install thumb-cam as described in README.md")
    if git("rev-parse", "HEAD") != REVISION or git(
        "status", "--porcelain", "--ignored", "--", "src"
    ):
        raise ValueError(f"Expected clean thumb-cam sources at {REVISION}")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(READER / "src"))
    import backup
    if sys.platform == "win32":
        import libusb_package
        backup.usb_link.BACKEND = libusb_package.get_libusb1_backend()
    if backup.usb_link.BACKEND is None:
        raise RuntimeError("libusb unavailable. See the platform setup in README.md")
    return backup


def check_linux(dev, sysfs=Path("/sys/bus/usb/devices"),
                mountinfo=Path("/proc/self/mountinfo")):
    # Select this physical USB device, never another disk with a similar label.
    matches = []
    for node in sysfs.iterdir():
        if not (node / "busnum").exists():
            continue
        if (int((node / "busnum").read_text()), int((node / "devnum").read_text())) == (
            dev.bus, dev.address
        ):
            matches.append(node.resolve())
    if len(matches) != 1:
        raise RuntimeError("Cannot identify the camera in sysfs")
    blocks = {p.read_text().strip(): p.parent.name
              for p in matches[0].rglob("dev") if "block" in p.parts}
    if not blocks:
        raise RuntimeError("No camera disk detected. Insert microSD before connecting.")
    mounted = {line.split()[2] for line in mountinfo.read_text().splitlines()}
    busy = sorted(blocks[key] for key in blocks.keys() & mounted)
    if busy:
        raise RuntimeError("Unmount the camera volumes first: " + ", ".join(busy))


def check_windows(dev):
    # WinUSB owns the interface. Do not detach a storage driver on Windows.
    try:
        dev.get_active_configuration()
    except (usb.core.USBError, NotImplementedError, ValueError) as exc:
        raise RuntimeError("Cannot open the camera with libusb. Check WinUSB in Device Manager.") from exc


def windows_compat():
    # Windows libusb does not implement Linux kernel-driver queries.
    # Preserve genuine errors and all reader identity checks.
    original = usb.core.Device.is_kernel_driver_active

    def query(device, interface):
        try:
            return original(device, interface)
        except (NotImplementedError, usb.core.USBError) as error:
            if isinstance(error, usb.core.USBError) and error.backend_error_code != -12:
                raise
            return False

    usb.core.Device.is_kernel_driver_active = query


def backup_pair(reader, root):
    connection = reader.enter_loader()
    try:
        reader.load_helper(connection, reader.ro_payload.build())
        if reader.request(connection, 0, 0, 3) != reader.CHIP:
            raise RuntimeError("Unexpected storage chip. Stopped before reading.")
        first, second = [reader.copy_storage(connection, f"Copy {i} of 2") for i in (1, 2)]
    finally:
        connection.release()
    if first != second or len(first) != reader.SIZE or first[4:8] != b"BLDR":
        raise RuntimeError("Backup size, header or comparison failed")
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="Thumb-Backup-", dir=root))
    for index, data in enumerate((first, second), 1):
        (folder / f"copy{index}.bin").write_bytes(data)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Check reader and USB without rebooting")
    mode.add_argument("--backup", action="store_true", help="Read two backups and export JPEGs")
    parser.add_argument("-o", "--output", type=Path, default=Path.home() / "Downloads")
    args = parser.parse_args()
    if sys.platform not in ("linux", "win32"):
        parser.error("Use bash download.command on macOS")
    if sys.platform == "linux" and os.geteuid() == 0:
        parser.error("Run as a regular user with USB access, not sudo")
    reader = load_reader()
    link = reader.usb_link
    dev = link.find_camera()
    if sys.platform == "linux":
        check_linux(dev)
    else:
        check_windows(dev)
    if link.descriptors(dev) != (link.STOCK_DEVICE, link.STOCK_CONFIG):
        raise RuntimeError("Unrecognized camera USB descriptors")
    if link.usb.util.get_string(dev, 3) != link.STOCK_STAMP:
        raise RuntimeError("Unexpected camera USB signature")
    print("Camera USB identity matches. Loader access and firmware version are not verified.")
    if args.check:
        return
    if input("Confirm E08-5295G 260713 V1.1 and closed card files. Type G6 to restart: ").strip() != "G6":
        sys.exit("Cancelled")
    if sys.platform == "linux":
        check_linux(dev)
    else:
        windows_compat()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=args.output):
        pass
    link.usb.util.dispose_resources(dev)
    try:
        folder = backup_pair(reader, args.output)
    finally:
        print("USB session ended. Disconnect and power-cycle the camera.")
    print("Verified backups:", folder)
    print("Photos:", export(folder, args.output))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError,
            usb.core.NoBackendError, EOFError) as exc:
        sys.exit(f"Stopped: {exc}")
