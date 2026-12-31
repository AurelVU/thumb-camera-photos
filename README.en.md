# Thumb Camera Photos

[Русский](README.md)

Recover original JPEGs locally from a camera memory dump, a pair of backups, or a photo directory. The exporter preserves the JPEG bytes and creates a new output directory for each run. File export was tested on macOS with Python 3.12.

![Yellow G6 Thumb Camera with 1984 printed on the front](camera.jpg)

*AI-edited image based on a photo of our camera.*

## Why photos showed up on the camera but not on the Mac

We took several pictures without a microSD card. We could see them in the camera gallery, but the Mac detected a webcam over USB. After we inserted a card, Finder showed only the card. The earlier shots stayed in internal memory, and the camera menu offered no way to copy them.

We read the internal memory twice in service mode, compared the two copies and followed the gallery index to five 512 × 384 JPEGs. We recovered all five without opening the camera or changing its firmware.

## Will it work with my camera?

**Direct USB backup** requires a Mac, a microSD card and a G6 with board `E08-5295G` and firmware `260713 V1.1`. Check both values under Version in the camera settings. The 1984 label alone cannot identify the hardware. The card lets the G6 enter USB storage mode.

**Already have a memory dump or photo folder?** You can export files without connecting a camera. For other models, preview intact JPEGs in a dump with `python photos.py camera.bin --list` after installation.

## Install

```bash
git clone https://github.com/AurelVU/thumb-camera-photos.git
cd thumb-camera-photos
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows use `py -3.12 -m venv .venv` and activate with `.venv\Scripts\Activate.ps1` in PowerShell.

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

## USB on macOS

**Only use the USB reader with G6 Thumb Camera 1984, board E08-5295G, firmware 260713 V1.1.** Check Version on the camera first. Other cameras can use file export if you already have their backups.

The launcher uses [hamzzgab/thumb-cam](https://github.com/hamzzgab/thumb-cam/tree/44dfc97d390cd8bd80b01e1aba2eeb90edf5805d) for backup. Review the pinned reader before granting administrator privileges.

```bash
brew install libusb
git clone https://github.com/hamzzgab/thumb-cam.git thumb-cam
git -C thumb-cam checkout --detach 44dfc97d390cd8bd80b01e1aba2eeb90edf5805d
```

1. Turn off the camera, insert microSD and connect via USB. Wait for the disk in Finder. Close all files on the card and disconnect other cameras.
2. Run `bash download.command`. The reader uses sudo, may forcibly unmount the card and restarts the camera. Approve BLDR promptly if macOS asks. The reader runs temporarily in camera RAM.
3. Keep the cable connected through both reads. After BACKUP GOOD, Finder opens the output folder. Disconnect and power-cycle the camera. Keep the private backups under `thumb-cam/firmware/` offline.
4. If the loader times out, wait for the command to exit, power-cycle and reconnect. Stop on a device or backup mismatch. To retry export only, pass the timestamped backup directory to photos.py.

## Tests

Run `python -m unittest -v`. The tests use synthetic images. File export reproduced five original G6 photos byte for byte. The launcher was tested with a simulated connection. The real backup used an adapted version of the reader.
