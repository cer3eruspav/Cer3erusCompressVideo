# Cer3erusCompressVideo

> A Windows drag-and-drop video compressor in the **DAD (Drag & Drop)** series by **CER3ERUS TECH**.

## Origin Story & Motivation

This tool began when a personal video library grew large enough that converting files one at a time became tedious. Dev + AI (GitHub Copilot Desktop) evolved the original worker into a drag-and-drop queue that compresses videos in parallel, checks the output, and keeps the original whenever the result is not both valid and smaller.

## Features

- Create one desktop shortcut named `Cer3erusCompressVideo.lnk` for the currently selected language.
- Drop video files onto a shortcut to start a queue without typing commands.
- Process up to two videos concurrently.
- Encode with H.265 using NVIDIA NVENC first; fall back to x265 on the CPU if NVENC fails.
- Include all audio tracks in the output.
- Check output validity, sampled-frame SSIM, resolution tier, and duration before considering the source for deletion.
- Delete a source only when the output passes every quality gate and is smaller; otherwise keep the source.
- Add more video paths while the queue is running; retry technical failures once at the end of the queue.
- Save a queue checkpoint and recover unfinished work after an interrupted run.
- Show a live queue and horizontal progress bars for both workers; close after a 10-second idle countdown.

## How to Use

1. Extract the downloaded ZIP into a folder where the program can write files. Keep the files together, including `ThaiVersion`.
2. Double-click `CreateShortcuts.bat`. It creates `Cer3erusCompressVideo.lnk` on your Desktop with the included icon.
3. Copy that shortcut into the folder containing your videos, then drag video files onto it. Compressed MP4 files are saved beside their sources.
4. While the command window is open, drop or paste additional video paths into it and press Enter to queue them. The live queue shows both workers. Add files during the 10-second idle countdown to continue.
5. To switch to Thai, copy all files inside `ThaiVersion` into the program folder and overwrite the matching files. This also replaces the CMD status messages with Thai. The existing shortcut keeps working and now launches Thai. To create it again, run the same `CreateShortcuts.bat` after the switch.

> **Important:** The source is deleted automatically only if the output is valid, smaller, passes SSIM (at least `0.90`), drops by no more than one YouTube resolution tier, and differs in duration by no more than five source frames. A rejected output is removed and the source is retained. Keep a separate backup if you need to retain every original.

To clear a saved pending queue, close the compressor window first, then run `clear_pending_queue.bat` in the program folder. It does not delete media files.

<!-- Add a drag-and-drop screenshot or GIF here when one is available. -->

## Technical Details & Problem Solving

- `HandBrakeCLI.exe` is not included in the GitHub source repository. Install HandBrake separately; the program searches the bundled path, `PATH`, and standard Windows installation locations.
- NVENC H.265 is attempted first, with x265 on the CPU as a fallback if NVENC fails.
- OpenCV compares up to 16 sampled frames with SSIM. An SSIM score below `0.90`, a drop of more than one YouTube resolution tier, or a duration difference beyond five source frames rejects the output.
- Resolution is a rejection limit, not a downscaling target; the program does not intentionally lower resolution.
- Technical encoding or validation errors are retried once at the end of the queue. Quality-rejected and non-smaller outputs are skipped without retrying.
- Output files use a unique name beside each source, and the original is removed only after all acceptance checks pass and the output is smaller.
- Queue state and conversion history are stored beside the program, so extract it into a writable folder.

Two concurrent encodes can use substantial GPU, CPU, and memory resources. NVENC and x265 use the current encoder settings in `Core.py`; AV1 is not included.

## Requirements & Setup

- Windows 10 or Windows 11
- Python 3 with the Windows `py -3` launcher
- `opencv-python-headless` is installed automatically on first launch if missing; an internet connection is needed for that installation
- HandBrake is installed separately; `HandBrakeCLI` must be available to the program
- An NVIDIA GPU is recommended for NVENC; x265 CPU encoding is the fallback
- The program folder and each source video's folder must be writable

## File Structure

```text
Cer3erusCompressVideo/
├── icon.ico
├── Core.py
├── Main.py
├── run.bat
├── CreateShortcuts.bat
├── CreateShortcuts.ps1
├── clear_pending_queue.bat
├── clear_pending_queue.ps1
├── HandBrakeCLI-COPYING.txt
├── HandBrakeCLI-NOTICE.txt
├── Notification.wav
├── requirements.txt
├── .gitignore
├── README.md
├── อ่านฉัน.md
├── LICENSE
├── resources/
│   └── support-qr.png
└── ThaiVersion/
    ├── Main.py
    ├── run.bat
    ├── CreateShortcuts.bat
    └── CreateShortcuts.ps1
```

`Core.py` contains the shared engine. `Main.py` selects English; the files with matching names in `ThaiVersion` select Thai, including the CMD status messages, and can be copied over the program folder without replacing `Core.py`.

`CreateShortcuts.bat` creates `Cer3erusCompressVideo.lnk` on the current user's Desktop with the included `icon.ico`. Copy the shortcut into a video folder. Shortcuts are generated locally so they point to the extracted program location.

`conversion-results.csv` is kept locally as conversion history and excluded from version control.

## Author & Credits

- **Developer:** CER3ERUS TECH
- **GitHub:** [cer3eruspav](https://github.com/cer3eruspav)
- **Project:** DAD (Drag & Drop) Series
- **Encoding engine:** [HandBrake](https://handbrake.fr/)
- **License:** See [LICENSE](./LICENSE).

## Contact

For project questions, contact [cer3eruspav@gmail.com](mailto:cer3eruspav@gmail.com).

## Support the Developer (Optional) 💛

If this tool saved you time and you'd like to say thanks, a small tip is always appreciated — but never expected.

**USDT (TRON / TRC-20) address**

```text
TQSPCZAYQGe5pabMMToDpS2yQMWvXuQW
```

![USDT on TRON support QR code](./resources/support-qr.png)

> **TRC-20 network only.** Sending on the wrong network may result in permanent loss.
