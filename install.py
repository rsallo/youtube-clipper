#!/usr/bin/env python3
"""Installs or updates the local helper. Safe to run again at any time."""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

HOST_NAME = "com.youtube_clipper.host"
REPO = Path(__file__).resolve().parent
HOME = Path.home()
INSTALL_DIR = HOME / ".youtube-clipper"
WINDOWS = os.name == "nt"


def extension_id():
    """Chrome derives the ID from the manifest's public key, so it is the same on every machine."""
    key = json.loads((REPO / "extension/manifest.json").read_text())["key"]
    digest = hashlib.sha256(base64.b64decode(key)).hexdigest()[:32]
    return "".join(chr(ord("a") + int(c, 16)) for c in digest)


def install_helper():
    print("Installing yt-dlp, deno and ffmpeg (a minute or so the first time)...")
    env_dir = INSTALL_DIR / "venv"
    venv.create(env_dir, with_pip=True)
    bin_dir = env_dir / ("Scripts" if WINDOWS else "bin")
    python = bin_dir / ("python.exe" if WINDOWS else "python")
    subprocess.run([python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    "--upgrade", "yt-dlp[default]", "deno", "imageio-ffmpeg"], check=True)
    bundled = subprocess.run([python, "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
                             check=True, capture_output=True, text=True).stdout.strip()
    shutil.copy2(bundled, bin_dir / ("ffmpeg.exe" if WINDOWS else "ffmpeg"))
    host = INSTALL_DIR / "host.py"
    shutil.copy2(REPO / "host/host.py", host)

    if WINDOWS:
        launcher = INSTALL_DIR / "host.bat"
        launcher.write_text('@echo off\r\n"%~dp0venv\\Scripts\\python.exe" "%~dp0host.py"\r\n', newline="")
    else:
        launcher = INSTALL_DIR / "host.sh"
        launcher.write_text('#!/bin/sh\ndir=$(dirname "$0")\nexec "$dir/venv/bin/python" "$dir/host.py"\n')
        launcher.chmod(0o755)
    return launcher


def register(launcher):
    manifest = json.dumps({
        "name": HOST_NAME,
        "description": "Saves YouTube clips to the Downloads folder",
        "path": str(launcher),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{extension_id()}/"],
    }, indent=2)

    if WINDOWS:
        import winreg
        path = INSTALL_DIR / f"{HOST_NAME}.json"
        path.write_text(manifest)
        for browser in (r"Google\Chrome", r"Microsoft\Edge", "Chromium"):
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                                   rf"Software\{browser}\NativeMessagingHosts\{HOST_NAME}")
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(path))
        return

    if sys.platform == "darwin":
        base = HOME / "Library/Application Support"
        browsers = ["Google/Chrome", "Chromium", "Microsoft Edge", "BraveSoftware/Brave-Browser",
                    "Arc/User Data", "Vivaldi"]
    else:
        base = HOME / ".config"
        browsers = ["google-chrome", "chromium", "microsoft-edge", "BraveSoftware/Brave-Browser", "vivaldi"]
    for index, browser in enumerate(browsers):
        profile = base / browser
        if index == 0 or profile.is_dir():  # always Chrome, others only if they're in use
            folder = profile / "NativeMessagingHosts"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{HOST_NAME}.json").write_text(manifest)


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit(f"Python 3.10 or newer is needed (this is {sys.version.split()[0]}). Get it from python.org.")
    register(install_helper())
    print("Helper installed. If you haven't loaded the extension yet:\n"
          "  1. Open chrome://extensions and turn on Developer mode\n"
          f"  2. Click 'Load unpacked' and choose {REPO / 'extension'}\n"
          "  3. Reload any open YouTube tabs")
