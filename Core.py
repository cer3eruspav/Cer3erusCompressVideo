"""
Cer3erusCompressVideo - Shared video compression engine.
CER3ERUS TECH | DAD Project
"""

import csv
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime
from pathlib import Path


PROGRAM_DIR = Path(__file__).resolve().parent
HANDBRAKE_BUNDLED_PATH = PROGRAM_DIR / "HandBrakeCLI.exe"
HANDBRAKE_CLI = None
STATE_PATH = PROGRAM_DIR / "conversion-state.json"
LOG_PATH = PROGRAM_DIR / "conversion-results.csv"
COMPLETION_SOUND = PROGRAM_DIR / "Notification.wav"
MAX_CONCURRENT_JOBS = 2
MAX_ATTEMPTS_PER_FILE = 2
ENCODING_PROGRESS = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
SSIM_SAMPLE_COUNT = 16
SSIM_REJECTION_THRESHOLD = 0.90
MAX_DURATION_DIFFERENCE_FRAMES = 5
YOUTUBE_RESOLUTION_LEVELS = (4320, 2160, 1440, 1080, 720, 480, 360, 240, 144)
IDLE_COUNTDOWN_SECONDS = 10
DASHBOARD_REFRESH_SECONDS = 0.25
PROGRESS_BAR_WIDTH = 24


ENGLISH_MESSAGES = {
    "title": "Cer3erusCompressVideo - Video compression queue",
    "usage": "Usage: drag one or more video files onto this shortcut, or pass their paths.",
    "example": 'Example: run.bat "D:\\Videos\\clip.mp4"',
    "check_usage": "Use --check to verify that HandBrakeCLI is available.",
    "searching_handbrake": "Searching for HandBrakeCLI in PATH, Windows registration, and application folders...",
    "handbrake_found": "HandBrakeCLI found: {path}",
    "handbrake_not_found": (
        "HandBrakeCLI was not found. Place HandBrakeCLI.exe in {path} or add it to PATH."
    ),
    "check_ok": "HandBrakeCLI is ready: {path}",
    "output_location": "Each MP4 output will be saved beside its source video using a unique filename.",
    "input_missing": "Input file not found or is not a file: {path}",
    "input_duplicate": "Skipped duplicate input: {path}",
    "output_folder_unwritable": "The source folder is not writable; no output can be created beside {path}.",
    "no_valid_inputs": "No valid input files were provided.",
    "recovered": "Recovered {count} unfinished job(s) from the previous run.",
    "checkpoint_invalid": "Could not read the previous queue checkpoint: {error}",
    "checkpoint_remove_failed": "Could not remove a partial output before retrying: {path} ({error})",
    "started": "[Starting] {name}",
    "overall": "\rCompleted {completed}/{total} | {percent:.1f}% | ETA {eta}",
    "encoder_fallback": "[Fallback] NVENC failed for {name}; retrying with x265 on the CPU.",
    "verified": "[Verify] Checking output: {name}",
    "quality_check": "[Quality] Comparing source and output: {name}",
    "quality_score": "[Quality] {name}: SSIM {score:.4f}, {source_height}p -> {output_height}p.",
    "quality_rejected": (
        "[Rejected] {name}: {reason}. Output removed; source retained."
    ),
    "quality_check_failed": (
        "[Quality check failed] {name}: {error}. Output removed; source retained."
    ),
    "queued_heading": "Waiting queue ({count}):",
    "queue_prompt": "Drop or paste video path(s) here and press Enter:",
    "queue_countdown": "Queue empty. Closing in {seconds}s; add files to continue.",
    "queue_clear_instruction": "To clear the queue, close this window, then run clear_pending_queue.bat in the program folder.",
    "queue_item_added": "[Queued] Added {count} file(s): {names}",
    "queue_input_invalid": "[Input] No valid video files were added.",
    "queue_duplicate": "[Input] Already queued this run: {path}",
    "retry_queued": "[Retry] {name} failed on attempt {attempt}; moved to the end of the queue.",
    "retry_exhausted": (
        "[Dropped] {name} failed after {attempts} attempts; removed from the queue."
    ),
    "retry_cleanup_failed": (
        "[Retry unavailable] Could not remove the previous output for {name}: {error}"
    ),
    "queue_more": "... and {count} more queued file(s)",
    "worker_idle": "Worker {worker}: idle",
    "worker_active": "Worker {worker}: {name} {bar} {percent:5.1f}%",
    "queue_status": "Finished {completed} | In queue {queued} | Active {active}",
    "converted_deleted": "[Done] {name}: reduced by {percent:.1f}%; source deleted.",
    "converted_kept": "[Kept] {name}: output is not smaller; source retained.",
    "skipped_not_smaller": "[Skipped] {name}: output reached the source size; source retained.",
    "failed_output": "[Error] Conversion failed or output is invalid: {name}; source retained.",
    "source_missing": "[Error] Source file disappeared before verification: {name}.",
    "all_done": "All queued conversions have finished.",
    "sound_missing": "Completion sound was not found: {path}",
    "sound_error": "Could not play the completion sound: {error}",
    "popup_error": "Could not display the completion notice: {error}",
    "popup_title": "Conversion complete",
    "popup_text": "All queued video conversions have finished.\nEach MP4 output is beside its source video.\n\nThis window closes in 10 seconds.",
    "error": "[Error] {error}",
    "warning": "[Warning] {message}",
}


def ensure_dependencies():
    """Install missing third-party Python packages if any are added later."""
    required = {"cv2": "opencv-python-headless"}
    missing = []

    for module_name, package_name in required.items():
        if importlib.util.find_spec(module_name) is None:
            missing.append(package_name)

    if missing:
        print("[Auto-Install] Installing: {0}".format(", ".join(missing)))
        subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
        print("[Auto-Install] Complete. Restarting...")
        os.execv(sys.executable, [sys.executable] + sys.argv)


def _registry_handbrake_candidates():
    if os.name != "nt":
        return

    try:
        import winreg
    except ImportError:
        return

    roots = (
        winreg.HKEY_CURRENT_USER,
        winreg.HKEY_LOCAL_MACHINE,
    )
    views = (
        getattr(winreg, "KEY_WOW64_64KEY", 0),
        getattr(winreg, "KEY_WOW64_32KEY", 0),
    )
    uninstall_key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"

    for root in roots:
        for view in views:
            try:
                with winreg.OpenKey(root, uninstall_key, 0, winreg.KEY_READ | view) as key:
                    item_count = winreg.QueryInfoKey(key)[0]
                    for index in range(item_count):
                        try:
                            subkey_name = winreg.EnumKey(key, index)
                            with winreg.OpenKey(key, subkey_name) as subkey:
                                display_name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                                if "handbrake" not in str(display_name).lower():
                                    continue
                                for value_name in ("InstallLocation", "DisplayIcon"):
                                    try:
                                        value = str(winreg.QueryValueEx(subkey, value_name)[0])
                                    except OSError:
                                        continue
                                    value = value.strip().strip('"').split(",", 1)[0]
                                    base = Path(os.path.expandvars(value))
                                    if base.suffix.lower() == ".exe":
                                        yield base
                                    else:
                                        yield base / "HandBrakeCLI.exe"
                                        yield base / "HandBrake" / "HandBrakeCLI.exe"
                        except OSError:
                            continue
            except OSError:
                continue


def _handbrake_candidates():
    yield HANDBRAKE_BUNDLED_PATH

    ignored_directories = {
        ".git",
        ".venv",
        "__pycache__",
        "legacy",
        "node_modules",
        "venv",
    }
    for current_root, directories, files in os.walk(PROGRAM_DIR):
        relative_depth = len(Path(current_root).relative_to(PROGRAM_DIR).parts)
        directories[:] = [
            name for name in directories
            if name.lower() not in ignored_directories
        ]
        if relative_depth >= 4:
            directories[:] = []
        if any(name.lower() == "handbrakecli.exe" for name in files):
            yield Path(current_root) / next(
                name for name in files if name.lower() == "handbrakecli.exe"
            )

    configured = os.environ.get("HANDBRAKE_CLI")
    if configured:
        yield Path(os.path.expandvars(configured.strip().strip('"')))

    for executable_name in ("HandBrakeCLI.exe", "HandBrakeCLI"):
        located = shutil.which(executable_name)
        if located:
            yield Path(located)

    yield from _registry_handbrake_candidates()

    roots = [
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        os.environ.get("LOCALAPPDATA"),
        os.environ.get("ProgramData"),
    ]
    for raw_root in roots:
        if not raw_root:
            continue
        root = Path(os.path.expandvars(raw_root))
        if not root.is_dir():
            continue
        if root.name.lower() == "local":
            root = root / "Programs"
        elif root.name.lower() == "programdata":
            root = root / "chocolatey" / "bin"
        for relative_path in (
            Path("HandBrakeCLI.exe"),
            Path("HandBrake") / "HandBrakeCLI.exe",
            Path("HandBrake") / "HandBrakeCLI" / "HandBrakeCLI.exe",
        ):
            yield root / relative_path

def find_handbrake_cli(messages):
    print(format_message(messages, "searching_handbrake"))
    seen = set()
    for candidate in _handbrake_candidates():
        candidate_key = os.path.normcase(str(candidate))
        if candidate_key in seen:
            continue
        seen.add(candidate_key)
        if candidate.is_file() and candidate.name.lower() == "handbrakecli.exe":
            path = candidate.resolve()
            print(format_message(messages, "handbrake_found", path=path))
            return path

    print(format_message(messages, "handbrake_not_found", path=HANDBRAKE_BUNDLED_PATH))
    return None


def choose_output_path(source, reserved_paths=None):
    if reserved_paths is None:
        reserved_paths = set()
    output = source.with_name(source.stem + "_compressed.mp4")
    index = 2
    while (
        output.exists()
        or os.path.normcase(str(output.resolve())) in reserved_paths
        or os.path.normcase(str(output.resolve())) == os.path.normcase(str(source.resolve()))
    ):
        output = source.with_name(
            "{0}_compressed_{1}.mp4".format(source.stem, index)
        )
        index += 1
    return output


def format_message(messages, key, **values):
    return messages[key].format(**values)


def save_conversion_state(pending_jobs, progress_by_source):
    if not pending_jobs:
        try:
            STATE_PATH.unlink()
        except FileNotFoundError:
            pass
        return

    state = []
    for source, output in pending_jobs:
        try:
            source_size = source.stat().st_size
        except OSError:
            source_size = 0

        state.append(
            {
                "Source": str(source),
                "Output": str(output),
                "FileName": source.stem,
                "Progress": progress_by_source.get(source, 0.0),
                "SourceSize": source_size,
                "SavedAt": datetime.now().astimezone().isoformat(),
            }
        )

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(PROGRAM_DIR),
            prefix="conversion-state-",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            json.dump(state, temporary_file, ensure_ascii=False, indent=2)
            temporary_path = Path(temporary_file.name)
        os.replace(str(temporary_path), str(STATE_PATH))
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def load_recovered_sources(messages):
    if not STATE_PATH.is_file():
        return []

    try:
        with STATE_PATH.open("r", encoding="utf-8-sig") as state_file:
            saved_state = json.load(state_file)
        if not isinstance(saved_state, list):
            raise ValueError("The checkpoint root must be a JSON array.")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(format_message(messages, "checkpoint_invalid", error=error))
        return []

    recovered = []
    seen_sources = set()
    reserved_outputs = set()
    for item in saved_state:
        if not isinstance(item, dict) or not item.get("Source"):
            continue

        source = Path(str(item["Source"]))
        try:
            source = source.resolve()
        except OSError:
            continue
        source_key = os.path.normcase(str(source))
        if source_key in seen_sources or not source.is_file():
            continue
        seen_sources.add(source_key)

        saved_output = item.get("Output")
        output = Path(str(saved_output)) if saved_output else choose_output_path(source, reserved_outputs)
        try:
            output = output.resolve()
        except OSError:
            continue
        if os.path.normcase(str(source)) == os.path.normcase(str(output.resolve())):
            continue
        output_key = os.path.normcase(str(output))
        if output_key in reserved_outputs:
            continue
        reserved_outputs.add(output_key)
        if output.is_file() and float(item.get("Progress", 0) or 0) > 0:
            try:
                output.unlink()
            except OSError as error:
                raise RuntimeError(
                    format_message(
                        messages,
                        "checkpoint_remove_failed",
                        path=output,
                        error=error,
                    )
                )
        recovered.append((source, output))

    return recovered


def prepare_inputs(raw_paths, messages):
    inputs = []
    seen_paths = set()

    for raw_path in raw_paths:
        source = Path(raw_path)
        if not source.is_file():
            print(format_message(messages, "input_missing", path=raw_path))
            continue

        source = source.resolve()
        source_key = os.path.normcase(str(source))
        if source_key in seen_paths:
            print(format_message(messages, "input_duplicate", path=source))
            continue
        seen_paths.add(source_key)
        inputs.append(source)

    return inputs


def append_conversion_result(result):
    file_exists = LOG_PATH.is_file()
    with LOG_PATH.open("a", encoding="utf-8", newline="") as log_file:
        writer = csv.writer(log_file)
        if not file_exists or LOG_PATH.stat().st_size == 0:
            writer.writerow(
                [
                    "RunId",
                    "FileName",
                    "SourceBytes",
                    "OutputBytes",
                    "StartedAt",
                    "FinishedAt",
                    "DurationSeconds",
                    "OutputValid",
                    "SavedPercent",
                    "Status",
                ]
            )
        writer.writerow(
            [
                result["RunId"],
                result["FileName"],
                result["SourceBytes"],
                result["OutputBytes"],
                result["StartedAt"],
                result["FinishedAt"],
                result["DurationSeconds"],
                result["OutputValid"],
                result["SavedPercent"],
                result["Status"],
            ]
        )


def run_encoder(source, output, encoder, preset, source_size, progress_callback):
    command = [
        str(HANDBRAKE_CLI),
        "-i",
        str(source),
        "-o",
        str(output),
        "-e",
        encoder,
        "-q",
        "28",
        "--encoder-preset",
        preset,
        "--all-audio",
    ]
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    initial_output_size = output.stat().st_size if output.is_file() else 0

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        creationflags=creation_flags,
    )

    for line in process.stdout:
        match = ENCODING_PROGRESS.search(line)
        if match:
            progress_callback(float(match.group(1)))

        try:
            current_output_size = output.stat().st_size
        except OSError:
            current_output_size = 0
        if (
            current_output_size >= source_size
            and current_output_size > initial_output_size
        ):
            process.terminate()
            process.wait()
            process.stdout.close()
            return "not_smaller", process.returncode

    process.stdout.close()
    return_code = process.wait()
    if return_code == 0:
        progress_callback(100.0)
        return "encoded", return_code
    return "failed", return_code


def _read_video_metadata(capture, cv2):
    width = int(round(capture.get(cv2.CAP_PROP_FRAME_WIDTH)))
    height = int(round(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frame_count = int(round(capture.get(cv2.CAP_PROP_FRAME_COUNT)))
    if width <= 0 or height <= 0:
        raise RuntimeError("Could not read the video's frame dimensions.")
    return {
        "width": width,
        "height": height,
        "fps": fps,
        "frame_count": frame_count,
    }


def _resolution_level(width, height):
    resolution = min(width, height)
    if resolution < YOUTUBE_RESOLUTION_LEVELS[-1]:
        return len(YOUTUBE_RESOLUTION_LEVELS)
    return min(
        range(len(YOUTUBE_RESOLUTION_LEVELS)),
        key=lambda index: (
            abs(resolution - YOUTUBE_RESOLUTION_LEVELS[index]),
            -index,
        ),
    )


def _ssim_score(reference_frame, output_frame, cv2, numpy):
    output_height, output_width = output_frame.shape[:2]
    if reference_frame.shape[:2] != output_frame.shape[:2]:
        interpolation = (
            cv2.INTER_AREA
            if reference_frame.shape[1] > output_width
            or reference_frame.shape[0] > output_height
            else cv2.INTER_CUBIC
        )
        reference_frame = cv2.resize(
            reference_frame,
            (output_width, output_height),
            interpolation=interpolation,
        )

    reference = cv2.cvtColor(reference_frame, cv2.COLOR_BGR2YCrCb).astype(numpy.float64)
    output = cv2.cvtColor(output_frame, cv2.COLOR_BGR2YCrCb).astype(numpy.float64)
    kernel_size = min(11, output_height, output_width)
    if kernel_size % 2 == 0:
        kernel_size -= 1
    if kernel_size < 3:
        raise RuntimeError("Video frames are too small for SSIM comparison.")

    kernel = (kernel_size, kernel_size)
    reference_mean = cv2.GaussianBlur(reference, kernel, 1.5)
    output_mean = cv2.GaussianBlur(output, kernel, 1.5)
    reference_mean_sq = reference_mean * reference_mean
    output_mean_sq = output_mean * output_mean
    mean_product = reference_mean * output_mean
    reference_variance = cv2.GaussianBlur(reference * reference, kernel, 1.5) - reference_mean_sq
    output_variance = cv2.GaussianBlur(output * output, kernel, 1.5) - output_mean_sq
    covariance = cv2.GaussianBlur(reference * output, kernel, 1.5) - mean_product

    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    score_map = (
        (2 * mean_product + c1) * (2 * covariance + c2)
    ) / (
        (reference_mean_sq + output_mean_sq + c1)
        * (reference_variance + output_variance + c2)
    )
    score = float(numpy.mean(score_map))
    if not numpy.isfinite(score):
        raise RuntimeError("SSIM calculation returned an invalid score.")
    return score


def compare_video_quality(source, output):
    try:
        import cv2
        import numpy
    except ImportError as error:
        raise RuntimeError("OpenCV is required for video quality validation.") from error

    source_capture = None
    output_capture = None

    try:
        source_capture = cv2.VideoCapture(str(source))
        output_capture = cv2.VideoCapture(str(output))
        if not source_capture.isOpened() or not output_capture.isOpened():
            raise RuntimeError(
                "Could not decode both source and output videos for quality validation."
            )

        source_info = _read_video_metadata(source_capture, cv2)
        output_info = _read_video_metadata(output_capture, cv2)
        source_resolution = min(source_info["width"], source_info["height"])
        output_resolution = min(output_info["width"], output_info["height"])
        resolution_drop = max(
            0,
            _resolution_level(output_info["width"], output_info["height"])
            - _resolution_level(source_info["width"], source_info["height"]),
        )
        if resolution_drop > 1:
            return {
                "accepted": False,
                "score": None,
                "reason": (
                    "resolution dropped from {0}p to {1}p "
                    "({2} YouTube quality levels)"
                ).format(source_resolution, output_resolution, resolution_drop),
                "source_resolution": source_resolution,
                "output_resolution": output_resolution,
            }

        source_fps = source_info["fps"]
        output_fps = output_info["fps"]
        if (
            source_fps <= 0
            or output_fps <= 0
            or source_info["frame_count"] <= 0
            or output_info["frame_count"] <= 0
        ):
            raise RuntimeError("Could not determine both video durations.")

        source_duration = source_info["frame_count"] / source_fps
        output_duration = output_info["frame_count"] / output_fps
        duration_difference = abs(source_duration - output_duration)
        duration_difference_frames = duration_difference * source_fps
        if duration_difference_frames > MAX_DURATION_DIFFERENCE_FRAMES + 1e-6:
            return {
                "accepted": False,
                "score": None,
                "reason": (
                    "video duration differs by {0:.3f} seconds "
                    "({1:.2f} source frames; maximum is {2})"
                ).format(
                    duration_difference,
                    duration_difference_frames,
                    MAX_DURATION_DIFFERENCE_FRAMES,
                ),
                "source_resolution": source_resolution,
                "output_resolution": output_resolution,
            }

        duration = min(source_duration, output_duration)
        sample_count = min(SSIM_SAMPLE_COUNT, max(1, int(duration * 2)))
        sample_times = [
            duration * (index + 0.5) / sample_count
            for index in range(sample_count)
        ]
        sample_positions = [
            (
                min(
                    source_info["frame_count"] - 1,
                    int(sample_time * source_fps),
                ),
                min(
                    output_info["frame_count"] - 1,
                    int(sample_time * output_fps),
                ),
            )
            for sample_time in sample_times
        ]

        scores = []
        for source_frame_index, output_frame_index in sample_positions:
            source_capture.set(cv2.CAP_PROP_POS_FRAMES, source_frame_index)
            output_capture.set(cv2.CAP_PROP_POS_FRAMES, output_frame_index)
            source_read, source_frame = source_capture.read()
            output_read, output_frame = output_capture.read()
            if not source_read or not output_read:
                raise RuntimeError("Could not read matching video frames for SSIM comparison.")
            scores.append(_ssim_score(source_frame, output_frame, cv2, numpy))

        score = float(numpy.mean(scores))
        accepted = score >= SSIM_REJECTION_THRESHOLD
        reason = "" if accepted else "SSIM score {0:.4f} is below {1:.2f}".format(
            score,
            SSIM_REJECTION_THRESHOLD,
        )
        return {
            "accepted": accepted,
            "score": score,
            "reason": reason,
            "source_resolution": source_resolution,
            "output_resolution": output_resolution,
        }
    except (cv2.error, ValueError, OverflowError) as error:
        raise RuntimeError("OpenCV could not compare the video frames: {0}".format(error))
    finally:
        if source_capture is not None:
            source_capture.release()
        if output_capture is not None:
            output_capture.release()


def discard_output(output):
    try:
        output.unlink()
    except FileNotFoundError:
        pass


def convert_file(source, output, run_id, progress_callback, messages, event_callback=None):
    started = datetime.now().astimezone()
    start_clock = time.monotonic()
    source_size = source.stat().st_size
    notify = event_callback or print

    result = {
        "RunId": run_id,
        "FileName": source.stem,
        "SourceBytes": source_size,
        "OutputBytes": 0,
        "StartedAt": started.isoformat(),
        "FinishedAt": "",
        "DurationSeconds": 0,
        "OutputValid": False,
        "SavedPercent": 0,
        "Status": "FailedOrInvalidOutput",
        "Source": source,
        "Output": output,
    }

    try:
        encoder_status, _ = run_encoder(
            source, output, "nvenc_h265", "slow", source_size, progress_callback
        )
        if encoder_status == "failed":
            notify(format_message(messages, "encoder_fallback", name=source.stem))
            if output.is_file():
                output.unlink()
            encoder_status, _ = run_encoder(
                source, output, "x265", "medium", source_size, progress_callback
            )

        if encoder_status == "not_smaller":
            result["OutputBytes"] = output.stat().st_size if output.is_file() else 0
            discard_output(output)
            result["Status"] = "SkippedOutputNotSmaller"
            return finish_result(result, start_clock)

        if encoder_status != "encoded" or not output.is_file() or output.stat().st_size == 0:
            result["OutputBytes"] = output.stat().st_size if output.is_file() else 0
            discard_output(output)
            return finish_result(result, start_clock)

        result["OutputBytes"] = output.stat().st_size
        notify(format_message(messages, "verified", name=source.stem))
        verification = subprocess.run(
            [str(HANDBRAKE_CLI), "--scan", "-i", str(output)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        result["OutputValid"] = verification.returncode == 0
        if not result["OutputValid"]:
            discard_output(output)
            return finish_result(result, start_clock)

        notify(format_message(messages, "quality_check", name=source.stem))
        try:
            quality = compare_video_quality(source, output)
        except RuntimeError as error:
            result["Error"] = str(error)
            result["Status"] = "QualityCheckFailed"
            discard_output(output)
            notify(
                format_message(
                    messages,
                    "quality_check_failed",
                    name=source.stem,
                    error=error,
                )
            )
            return finish_result(result, start_clock)

        result["QualityScore"] = quality["score"]
        if quality["score"] is not None:
            notify(
                format_message(
                    messages,
                    "quality_score",
                    name=source.stem,
                    score=quality["score"],
                    source_height=quality["source_resolution"],
                    output_height=quality["output_resolution"],
                )
            )
        if not quality["accepted"]:
            result["Status"] = "QualityRejected"
            discard_output(output)
            notify(
                format_message(
                    messages,
                    "quality_rejected",
                    name=source.stem,
                    reason=quality["reason"],
                )
            )
            return finish_result(result, start_clock)

        if not source.is_file():
            result["Status"] = "SourceMissing"
            return finish_result(result, start_clock)

        source_size = source.stat().st_size
        output_size = output.stat().st_size
        result["SourceBytes"] = source_size
        result["OutputBytes"] = output_size

        if output_size > 0 and output_size < source_size:
            result["SavedPercent"] = round(
                (1 - (output_size / source_size)) * 100, 1
            )
            source.unlink()
            result["Status"] = "ConvertedAndSourceDeleted"
        else:
            discard_output(output)
            result["Status"] = "SkippedOutputNotSmaller"
    except (OSError, subprocess.SubprocessError) as error:
        result["Error"] = str(error)
        if result["OutputValid"] and result["Status"] not in (
            "QualityRejected",
            "QualityCheckFailed",
        ):
            result["Status"] = "ConvertedSourceKept"
        else:
            try:
                discard_output(output)
            except OSError as cleanup_error:
                result["Error"] = "{0}; also failed to remove output: {1}".format(
                    error,
                    cleanup_error,
                )

    return finish_result(result, start_clock)


def finish_result(result, start_clock):
    finished = datetime.now().astimezone()
    result["FinishedAt"] = finished.isoformat()
    result["DurationSeconds"] = round(time.monotonic() - start_clock, 1)
    return result


def format_eta(seconds):
    total_seconds = max(0, int(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return "{0:02d}:{1:02d}:{2:02d}".format(hours, minutes, seconds)


def show_progress(messages, completed, total, progress_by_source, started_at):
    active_progress = sum(progress_by_source.values())
    overall = min(100.0, ((completed + active_progress / 100.0) / total) * 100.0)
    elapsed = time.monotonic() - started_at
    remaining = elapsed * (100.0 - overall) / overall if overall > 0 else 0
    print(
        format_message(
            messages,
            "overall",
            completed=completed,
            total=total,
            percent=overall,
            eta=format_eta(remaining),
        ),
        end="",
        flush=True,
    )
    return overall


def enable_live_console_input():
    if os.name != "nt" or not sys.stdin.isatty() or not sys.stdout.isatty():
        return None

    try:
        import ctypes
        import msvcrt

        kernel32 = ctypes.windll.kernel32
        kernel32.GetStdHandle.argtypes = [ctypes.c_uint32]
        kernel32.GetStdHandle.restype = ctypes.c_void_p
        kernel32.GetConsoleMode.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint32),
        ]
        kernel32.GetConsoleMode.restype = ctypes.c_int
        kernel32.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel32.SetConsoleMode.restype = ctypes.c_int
        output_handle = kernel32.GetStdHandle(0xFFFFFFF5)
        console_mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(output_handle, ctypes.byref(console_mode)):
            return None
        if not kernel32.SetConsoleMode(output_handle, console_mode.value | 0x0004):
            return None
        return msvcrt
    except (AttributeError, ImportError, OSError):
        return None


def poll_live_console_input(msvcrt, input_buffer, submit_line):
    received_input = False
    while msvcrt.kbhit():
        character = msvcrt.getwch()
        if character in ("\x00", "\xe0"):
            if msvcrt.kbhit():
                msvcrt.getwch()
            continue
        if character in ("\r", "\n"):
            line = "".join(input_buffer).strip()
            input_buffer.clear()
            if line:
                submit_line(line)
            received_input = True
        elif character == "\b":
            if input_buffer:
                input_buffer.pop()
            received_input = True
        elif character == "\x03":
            received_input = True
        elif character >= " ":
            input_buffer.append(character)
            received_input = True
    return received_input


def add_live_queue_items(
    line,
    queue,
    pending_jobs,
    seen_sources,
    reserved_outputs,
    messages,
    event_callback,
):
    try:
        raw_paths = shlex.split(line, posix=False)
    except ValueError:
        raw_paths = [line]

    added = []
    for raw_path in raw_paths:
        path_text = raw_path.strip().strip('"')
        if not path_text:
            continue
        source = Path(path_text)
        if not source.is_file():
            event_callback(format_message(messages, "input_missing", path=path_text))
            continue

        source = source.resolve()
        source_key = os.path.normcase(str(source))
        if source_key in seen_sources:
            event_callback(format_message(messages, "queue_duplicate", path=source))
            continue

        seen_sources.add(source_key)
        output = choose_output_path(source, reserved_outputs)
        reserved_outputs.add(os.path.normcase(str(output.resolve())))
        item = (source, output)
        queue.append(item)
        pending_jobs.append(item)
        added.append(source.name)

    if added:
        event_callback(
            format_message(
                messages,
                "queue_item_added",
                count=len(added),
                names=", ".join(added),
            )
        )
    elif raw_paths:
        event_callback(messages["queue_input_invalid"])
    return bool(added)


def _fit_console_line(value, width):
    if len(value) <= width:
        return value
    if width <= 3:
        return value[:width]
    return value[:width - 3] + "..."


def render_queue_dashboard(
    messages,
    queue,
    worker_slots,
    completed,
    progress_by_source,
    progress_lock,
    recent_events,
    event_lock,
    input_buffer,
    countdown_seconds,
):
    columns = max(40, shutil.get_terminal_size((100, 30)).columns)
    with progress_lock:
        progress_snapshot = dict(progress_by_source)
    with event_lock:
        events_snapshot = list(recent_events)

    lines = [
        messages["title"],
        format_message(
            messages,
            "queue_status",
            completed=completed,
            queued=len(queue),
            active=sum(source is not None for source, _ in worker_slots.values()),
        ),
        "",
    ]
    visible_queue_count = min(len(queue), 8)
    lines.append(format_message(messages, "queued_heading", count=len(queue)))
    if visible_queue_count:
        for source, _ in list(queue)[:visible_queue_count]:
            lines.append("  - " + source.name)
        if len(queue) > visible_queue_count:
            lines.append(
                format_message(
                    messages,
                    "queue_more",
                    count=len(queue) - visible_queue_count,
                )
            )
    else:
        lines.append("  (empty)")

    lines.append("")
    for worker in range(1, MAX_CONCURRENT_JOBS + 1):
        source, _ = worker_slots.get(worker, (None, None))
        if source is None:
            lines.append(format_message(messages, "worker_idle", worker=worker))
            continue
        percent = progress_snapshot.get(source, 0.0)
        filled = int(PROGRESS_BAR_WIDTH * min(100.0, max(0.0, percent)) / 100.0)
        bar = "[" + "#" * filled + "-" * (PROGRESS_BAR_WIDTH - filled) + "]"
        lines.append(
            format_message(
                messages,
                "worker_active",
                worker=worker,
                name=source.name,
                bar=bar,
                percent=percent,
            )
        )

    lines.append("")
    lines.extend(events_snapshot[-4:])
    lines.append("")
    if countdown_seconds is None:
        lines.append(messages["queue_prompt"])
    else:
        lines.append(
            format_message(
                messages,
                "queue_countdown",
                seconds=countdown_seconds,
            )
        )
    lines.append("> " + "".join(input_buffer))
    lines.append(messages["queue_clear_instruction"])
    sys.stdout.write(
        "\x1b[H"
        + "\r\n".join(_fit_console_line(line, columns) for line in lines)
        + "\x1b[J"
    )
    sys.stdout.flush()


def play_completion_notice(messages, show_popup=True):
    if not COMPLETION_SOUND.is_file():
        print(format_message(messages, "sound_missing", path=COMPLETION_SOUND))
    else:
        try:
            import winsound

            winsound.PlaySound(
                str(COMPLETION_SOUND),
                winsound.SND_FILENAME
                | (winsound.SND_SYNC if show_popup else winsound.SND_ASYNC),
            )
        except (OSError, RuntimeError) as error:
            print(format_message(messages, "sound_error", error=error))

    if not show_popup:
        return

    try:
        import tkinter as tk
    except ImportError as error:
        print(format_message(messages, "popup_error", error=error))
        return

    try:
        window = tk.Tk()
        window.title(messages["popup_title"])
        window.attributes("-topmost", True)
        window.geometry("460x200")
        window.resizable(False, False)
        label = tk.Label(
            window,
            text=messages["popup_text"],
            justify="center",
            wraplength=430,
        )
        label.pack(expand=True, fill="both", padx=12, pady=12)
        window.after(10000, window.destroy)
        window.mainloop()
    except (OSError, RuntimeError, tk.TclError) as error:
        print(format_message(messages, "popup_error", error=error))


def run_queue(input_jobs, messages):
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    queue = deque(input_jobs)
    pending_jobs = list(input_jobs)
    progress_by_source = {}
    progress_lock = threading.Lock()
    event_lock = threading.Lock()
    recent_events = deque(maxlen=50)
    future_sources = {}
    worker_slots = {
        worker: (None, None)
        for worker in range(1, MAX_CONCURRENT_JOBS + 1)
    }
    completed = 0
    batch_started = time.monotonic()
    msvcrt = enable_live_console_input()
    live_console = msvcrt is not None
    input_buffer = []
    seen_sources = {
        os.path.normcase(str(source.resolve()))
        for source, _ in input_jobs
    }
    attempts_by_source = {}
    reserved_outputs = {
        os.path.normcase(str(output.resolve()))
        for _, output in input_jobs
    }
    countdown_deadline = None
    last_render = 0.0
    last_checkpoint = 0.0

    def update_progress(source, value):
        with progress_lock:
            progress_by_source[source] = min(100.0, max(0.0, value))

    def log_event(message):
        if live_console:
            with event_lock:
                recent_events.append(str(message))
        else:
            print(message)

    def submit_line(line):
        nonlocal countdown_deadline
        if add_live_queue_items(
            line,
            queue,
            pending_jobs,
            seen_sources,
            reserved_outputs,
            messages,
            log_event,
        ):
            countdown_deadline = None
            save_conversion_state(pending_jobs, progress_by_source)

    log_event(messages["output_location"])
    save_conversion_state(pending_jobs, progress_by_source)
    try:
        with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_JOBS) as executor:
            while True:
                if live_console:
                    input_activity = poll_live_console_input(
                        msvcrt,
                        input_buffer,
                        submit_line,
                    )
                    if input_activity and countdown_deadline is not None and input_buffer:
                        countdown_deadline = time.monotonic() + IDLE_COUNTDOWN_SECONDS

                while queue and len(future_sources) < MAX_CONCURRENT_JOBS:
                    source, output = queue.popleft()
                    source_key = os.path.normcase(str(source.resolve()))
                    attempts_by_source.setdefault(source_key, 1)
                    slot = next(
                        worker
                        for worker in range(1, MAX_CONCURRENT_JOBS + 1)
                        if all(active[0] != worker for active in future_sources.values())
                    )
                    log_event(format_message(messages, "started", name=source.stem))
                    future = executor.submit(
                        convert_file,
                        source,
                        output,
                        run_id,
                        lambda value, current=source: update_progress(current, value),
                        messages,
                        log_event,
                    )
                    future_sources[future] = (slot, source, output)
                    worker_slots[slot] = (source, 0.0)
                    progress_by_source[source] = 0.0

                if queue or future_sources:
                    countdown_deadline = None
                elif live_console:
                    if countdown_deadline is None:
                        countdown_deadline = time.monotonic() + IDLE_COUNTDOWN_SECONDS
                    remaining = countdown_deadline - time.monotonic()
                    if remaining <= 0 and not input_buffer:
                        break
                else:
                    break

                if future_sources:
                    done, _ = wait(
                        list(future_sources),
                        timeout=DASHBOARD_REFRESH_SECONDS if live_console else 1.0,
                        return_when=FIRST_COMPLETED,
                    )
                else:
                    time.sleep(DASHBOARD_REFRESH_SECONDS if live_console else 0.1)
                    done = set()

                for future in done:
                    slot, source, output = future_sources.pop(future)
                    worker_slots[slot] = (None, None)
                    try:
                        result = future.result()
                    except Exception as error:
                        try:
                            discard_output(output)
                        except OSError as cleanup_error:
                            error = RuntimeError(
                                "{0}; also failed to remove output: {1}".format(
                                    error,
                                    cleanup_error,
                                )
                            )
                        result = {
                            "RunId": run_id,
                            "FileName": source.stem,
                            "SourceBytes": source.stat().st_size if source.is_file() else 0,
                            "OutputBytes": 0,
                            "StartedAt": datetime.now().astimezone().isoformat(),
                            "FinishedAt": datetime.now().astimezone().isoformat(),
                            "DurationSeconds": 0,
                            "OutputValid": False,
                            "SavedPercent": 0,
                            "Status": "FailedOrInvalidOutput",
                            "Error": str(error),
                            "Source": source,
                            "Output": output,
                        }

                    if result.get("Error"):
                        log_event(format_message(messages, "error", error=result["Error"]))
                    status = result["Status"]
                    source_key = os.path.normcase(str(source.resolve()))
                    attempt = attempts_by_source.get(source_key, 1)
                    retry_queued = False
                    if status in ("FailedOrInvalidOutput", "QualityCheckFailed", "ConvertedSourceKept"):
                        if attempt < MAX_ATTEMPTS_PER_FILE:
                            try:
                                discard_output(output)
                            except OSError as cleanup_error:
                                result["Status"] = "RetryCleanupFailed"
                                result["Error"] = str(cleanup_error)
                                log_event(
                                    format_message(
                                        messages,
                                        "retry_cleanup_failed",
                                        name=result["FileName"],
                                        error=cleanup_error,
                                    )
                                )
                            else:
                                attempts_by_source[source_key] = attempt + 1
                                queue.append((source, output))
                                retry_queued = True
                                log_event(
                                    format_message(
                                        messages,
                                        "retry_queued",
                                        name=result["FileName"],
                                        attempt=attempt + 1,
                                    )
                                )
                        else:
                            log_event(
                                format_message(
                                    messages,
                                    "retry_exhausted",
                                    name=result["FileName"],
                                    attempts=attempt,
                                )
                            )

                    if status == "ConvertedAndSourceDeleted":
                        log_event(
                            format_message(
                                messages,
                                "converted_deleted",
                                name=result["FileName"],
                                percent=result["SavedPercent"],
                            )
                        )
                    elif status == "ConvertedSourceKept":
                        if not result.get("Error"):
                            log_event(
                                format_message(
                                    messages,
                                    "converted_kept",
                                    name=result["FileName"],
                                )
                            )
                    elif status == "SkippedOutputNotSmaller":
                        log_event(
                            format_message(
                                messages,
                                "skipped_not_smaller",
                                name=result["FileName"],
                            )
                        )
                    elif status in ("QualityRejected", "QualityCheckFailed"):
                        pass
                    elif status == "SourceMissing":
                        log_event(
                            format_message(
                                messages,
                                "source_missing",
                                name=result["FileName"],
                            )
                        )
                    else:
                        log_event(
                            format_message(
                                messages,
                                "failed_output",
                                name=result["FileName"],
                            )
                        )

                    append_conversion_result(result)
                    progress_by_source.pop(source, None)
                    if not retry_queued:
                        pending_jobs.remove((source, output))
                        completed += 1
                    save_conversion_state(pending_jobs, progress_by_source)
                    last_checkpoint = time.monotonic()

                now = time.monotonic()
                if live_console:
                    if now - last_render >= DASHBOARD_REFRESH_SECONDS:
                        remaining = (
                            countdown_deadline - now
                            if countdown_deadline is not None
                            and not queue
                            and not future_sources
                            else None
                        )
                        seconds = (
                            max(0, int(remaining + 0.999))
                            if remaining is not None
                            else None
                        )
                        render_queue_dashboard(
                            messages,
                            queue,
                            worker_slots,
                            completed,
                            progress_by_source,
                            progress_lock,
                            recent_events,
                            event_lock,
                            input_buffer,
                            seconds,
                        )
                        last_render = now
                    if now - last_checkpoint >= 1.0:
                        save_conversion_state(pending_jobs, progress_by_source)
                        last_checkpoint = now
                elif future_sources:
                    with progress_lock:
                        show_progress(
                            messages,
                            completed,
                            completed + len(queue) + len(future_sources),
                            dict(progress_by_source),
                            batch_started,
                        )
                    save_conversion_state(pending_jobs, progress_by_source)
                    last_checkpoint = now

        if live_console:
            sys.stdout.write("\r\n")
            sys.stdout.flush()
        print(messages["all_done"])
        play_completion_notice(messages, show_popup=not live_console)
    except Exception:
        save_conversion_state(pending_jobs, progress_by_source)
        raise

    return 0


def print_usage(messages):
    print(messages["title"])
    print(messages["usage"])
    print(messages["example"])
    print(messages["check_usage"])


def main(messages=None):
    global HANDBRAKE_CLI

    ensure_dependencies()
    if messages is None:
        messages = ENGLISH_MESSAGES

    arguments = sys.argv[1:]
    if "--help" in arguments or "-h" in arguments:
        print_usage(messages)
        return 0

    if not arguments and "--check" not in arguments:
        print_usage(messages)
        return 1

    HANDBRAKE_CLI = find_handbrake_cli(messages)
    if HANDBRAKE_CLI is None:
        return 1

    if "--check" in arguments:
        print(format_message(messages, "check_ok", path=HANDBRAKE_CLI))
        print(messages["output_location"])
        return 0

    try:
        recovered = load_recovered_sources(messages)
        if recovered:
            print(format_message(messages, "recovered", count=len(recovered)))
        new_inputs = prepare_inputs(arguments, messages)
        input_jobs = list(recovered)
        seen = set()
        reserved_outputs = {
            os.path.normcase(str(output.resolve()))
            for _, output in recovered
        }
        for source, _ in recovered:
            key = os.path.normcase(str(source))
            seen.add(key)

        for source in new_inputs:
            key = os.path.normcase(str(source))
            if key in seen:
                continue
            seen.add(key)
            output = choose_output_path(source, reserved_outputs)
            reserved_outputs.add(os.path.normcase(str(output.resolve())))
            input_jobs.append((source, output))

        if not input_jobs:
            print(messages["no_valid_inputs"])
            return 1

        return run_queue(input_jobs, messages)
    except (OSError, RuntimeError, ValueError) as error:
        print(format_message(messages, "error", error=error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
