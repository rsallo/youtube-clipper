"""Chrome native messaging host: saves one section of a YouTube video to Downloads.

Chrome starts this process for each clip and sends {"videoId", "start", "end"}.
It replies with "progress" messages, then a single "done" or "error".
stdout carries the protocol, so nothing else may print to it.
"""
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

BIN_DIR = Path(sys.executable).parent


def read_message():
    header = sys.stdin.buffer.read(4)
    if len(header) < 4:
        return None
    return json.loads(sys.stdin.buffer.read(struct.unpack("=I", header)[0]))


def send(message):
    data = json.dumps(message).encode()
    try:
        sys.stdout.buffer.write(struct.pack("=I", len(data)) + data)
        sys.stdout.buffer.flush()
    except OSError:
        pass  # browser closed; let the clip finish anyway


def video_url(video_id):
    return f"https://www.youtube.com/watch?v={video_id}"


def validate(message):
    video_id, start, end = (message.get(key) for key in ("videoId", "start", "end"))
    if not isinstance(video_id, str) or not re.fullmatch(r"[\w-]{11}", video_id, re.ASCII):
        raise ValueError("Unrecognised video ID.")
    for value in (start, end):
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("Start and end must be numbers.")
    if not 0 <= start < end:
        raise ValueError("The end must be after the start.")
    return video_id, start, end


def label(seconds):
    """83.5 -> 01m23.5s (colons aren't allowed in filenames)."""
    tenths = round(seconds * 10)
    hours, minutes, rest = tenths // 36000, tenths // 600 % 60, tenths % 600 / 10
    return (f"{hours}h" if hours else "") + f"{minutes:02d}m{rest:04.1f}s"


def build_command(video_id, start, end, folder):
    command = [
        sys.executable, "-m", "yt_dlp",
        "--ignore-config", "--no-playlist", "--no-colors", "--windows-filenames",
        # Re-encode around the cuts so the clip starts and ends where it was marked.
        "--download-sections", f"*{start}-{end}", "--force-keyframes-at-cuts",
        # Best quality up to 1080p, preferring codecs that play everywhere.
        "--format", "bv*+ba/b", "--format-sort", "res:1080,vcodec:h264,acodec:aac",
        "--merge-output-format", "mp4", "--remux-video", "mp4",
        "--output", str(folder).replace("%", "%%")
        + f"/%(title).120B [{label(start)}-{label(end)}] [%(id)s].%(ext)s",
        "--no-quiet", "--print", "after_move:CLIP_PATH=%(filepath)s",
    ]
    node = shutil.which("node")
    if node:
        command += ["--js-runtimes", f"node:{node}"]
    return command + ["--", video_url(video_id)]


def save_clip(video_id, start, end, folder):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    process = subprocess.Popen(
        build_command(video_id, start, end, folder),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", env=env,  # text mode also splits on ffmpeg's \r
    )
    path, error, last_percent = None, None, -1
    for line in process.stdout:
        line = line.strip()
        if line.startswith("CLIP_PATH="):
            path = Path(line.removeprefix("CLIP_PATH="))
        elif line.startswith("ERROR:"):
            error = line.removeprefix("ERROR:").strip()
        elif match := re.search(r"\btime=(\d+):(\d+):(\d+(?:\.\d+)?)", line):
            hours, minutes, seconds = map(float, match.groups())
            percent = min(99, int((hours * 3600 + minutes * 60 + seconds) / (end - start) * 100))
            if percent > last_percent:
                last_percent = percent
                send({"type": "progress", "percent": percent})
    if process.wait() or not path or not path.is_file():
        raise RuntimeError(error or "yt-dlp could not save this clip.")
    return path


def main():
    # Browsers start this with a minimal PATH. The installer puts ffmpeg and deno next to Python.
    os.environ["PATH"] = os.pathsep.join(
        [str(BIN_DIR), os.environ.get("PATH", ""), "/opt/homebrew/bin", "/usr/local/bin"])
    message = read_message()
    if message is None:
        return
    try:
        folder = Path.home() / "Downloads"
        folder.mkdir(exist_ok=True)
        path = save_clip(*validate(message), folder)
        send({"type": "done", "filename": path.name})
    except Exception as exc:
        send({"type": "error", "message": str(exc)[:1000]})


if __name__ == "__main__":
    main()
