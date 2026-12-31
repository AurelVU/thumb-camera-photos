# Thumb Camera Photos

[Русский](README.md)

Recover original JPEGs locally from a camera memory dump, a pair of backups, or a photo directory. The exporter preserves the JPEG bytes and creates a new output directory for each run. File export uses Python 3.12 on Windows, Linux and macOS.

![Yellow G6 Thumb Camera with 1984 printed on the front](camera.jpg)

*AI-edited image based on a photo of our camera.*

## Why photos showed up on the camera but not on the Mac

We took several pictures without a microSD card. We could see them in the camera gallery, but the Mac detected a webcam over USB. After we inserted a card, Finder showed only the card. The earlier shots stayed in internal memory, and the camera menu offered no way to copy them.

We read the internal memory twice in service mode, compared the two copies and followed the gallery index to five 512 × 384 JPEGs. We recovered all five without opening the camera or changing its firmware.

## Will it work with my camera?

| System | File export | Direct USB |
| --- | --- | --- |
| Windows | Python 3.12 | Experimental, requires WinUSB |
| Linux | Python 3.12 | Experimental, requires libusb and device access |
| macOS | Python 3.12 | Via `download.command` |

**Direct USB backup** requires a microSD card and a G6 with board `E08-5295G` and firmware `260713 V1.1`. Check both values under Version in the camera settings. The 1984 label alone cannot identify the hardware. The card lets the G6 enter USB storage mode.

**Already have a memory dump or photo folder?** You can export files without connecting a camera. For other models, preview intact JPEGs in a dump with `python photos.py camera.bin --list` after installation.

## Install

```bash
git clone https://github.com/AurelVU/thumb-camera-photos.git
cd thumb-camera-photos
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**Linux / macOS**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Choose a source

```bash
python photos.py ./backup
python photos.py ./backup --scan --list
python photos.py camera.bin --list
python photos.py camera.bin --min-side 300 --unique --zip -o ./result
python photos.py "/Volumes/Untitled/DCIM" --zip
```

- A directory with `copy1.bin` and `copy2.bin` triggers a byte comparison. The default G6 reader follows the gallery table. Use `--scan` for other layouts.
- A single dump is scanned without a second copy. The scanner can find complete, contiguous JPEGs, including menu graphics and old photos. It cannot reconstruct missing segments.
- A photo directory imports JPG and JPEG files recursively, skipping hidden entries. Choose an output path outside the input tree.

Use `--list` to preview dimensions without writing. The tested G6 stored 512 × 384 photos. A minimum short side of 300 pixels excluded its menu graphics. Adjust the filter for your camera. Generic scans and directory imports accept up to 128 MiB per JPEG and 64 megapixels. The optional `--unique` flag skips identical files. Use `--zip` to include Photos.zip. Output defaults to Downloads.

## USB backup

**Only use the USB reader with G6 Thumb Camera 1984, board E08-5295G, firmware 260713 V1.1.** Check Version on the camera first. Other cameras can use file export if you already have their backups.

The launcher uses [hamzzgab/thumb-cam](https://github.com/hamzzgab/thumb-cam/tree/44dfc97d390cd8bd80b01e1aba2eeb90edf5805d) for backup. Review the pinned reader before granting administrator privileges.

```bash
git clone https://github.com/hamzzgab/thumb-cam.git thumb-cam
git -C thumb-cam checkout --detach 44dfc97d390cd8bd80b01e1aba2eeb90edf5805d
```

### Windows and Linux

USB access on these platforms is experimental. Tests simulate the camera. Skip this section for file export.

Turn off the camera, insert microSD, connect over USB and close all card files. Disconnect other cameras. Back up important card files first.

**Windows.** Both the camera and its BLDR loader need a compatible [WinUSB driver](https://github.com/libusb/libusb/wiki/Windows). The [libusb-package](https://pypi.org/project/libusb-package/) dependency supplies a library only. Check Device Manager. The default mass storage driver can block access. Changing drivers can hide the card from Explorer. If compatible drivers are unavailable, use file export or another system. Never change the USB controller driver.

**Linux.** On Debian or Ubuntu run `sudo apt install libusb-1.0-0`. Unmount the card partitions in your file manager without powering down the device. Both USB identities need access for your regular account. On a system with udev and systemd-logind an administrator can put these rules in `/etc/udev/rules.d/70-thumb-camera.rules` for the active local user.

```udev
SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="0219", ATTR{idProduct}=="3280", TAG+="uaccess"
SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="1908", ATTR{idProduct}=="3319", TAG+="uaccess"
```

After updating the rules, run `sudo udevadm control --reload-rules`, reconnect and unmount the card again.

**On both platforms**, run these commands separately from the project directory with the Python environment active. The first checks USB identity without restarting the camera. It cannot verify the firmware version or loader access. Stop if it fails.

```text
python download.py --check
python download.py --backup
```

Type `G6` only after confirming the version. Keep the cable connected until the command exits. The reader compares two complete reads. Verified backups and original JPEGs go into separate `Thumb-Backup-…` and `Thumb-Photos-…` folders in Downloads. Use `-o` to change the destination. Keep the backups private. Disconnect and power-cycle after the command exits.

### macOS

Install libusb with `brew install libusb`.

1. Turn off the camera, insert microSD and connect via USB. Wait for the disk in Finder. Close all files on the card and disconnect other cameras.
2. Run `bash download.command`. The reader uses sudo, may forcibly unmount the card and restarts the camera. Approve BLDR promptly if macOS asks. The reader runs temporarily in camera RAM.
3. Keep the cable connected through both reads. After BACKUP GOOD, Finder opens the output folder. Disconnect and power-cycle the camera. Keep the private backups under `thumb-cam/firmware/` offline.
4. If the loader times out, wait for the command to exit, power-cycle and reconnect. Stop on a device or backup mismatch. To retry export only, pass the timestamped backup directory to photos.py.

## Tests

Run `python -m unittest -v`. The tests use synthetic images. File export reproduced five original G6 photos byte for byte. The launcher was tested with a simulated connection. The real backup used an adapted version of the reader.
