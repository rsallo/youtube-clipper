# YouTube Clipper

Mark a start and end while watching a YouTube video and save that section to your Downloads folder as an MP4.

## Install

Needs Python 3.10+ and Chrome (or another Chromium browser: Edge, Brave, Arc, Vivaldi).

1. In this folder, run `python3 install.py` (Windows: `py install.py`).
2. Open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked** and choose the `extension` folder.
3. Reload any open YouTube tabs.

## Use

Click ✂ in the player controls (or the extension's toolbar icon), or use the keys:

| Key | Action |
| --- | --- |
| `[` | Set start to the current time |
| `]` | Set end to the current time |
| `\` | Save the clip |

You can also type times, such as `1:23.5`. **Preview** plays the selected section.
Shorts and embedded videos aren't supported.

## How it works

The extension sends the video ID and times to a small local helper (`host/host.py`) through Chrome's native
messaging. The helper runs yt-dlp and ffmpeg to fetch and cut that section, up to 1080p. There is no server.
Clips are re-encoded so the cuts land where you marked them, so long clips take longer.

## If saving stops working

YouTube changes often and yt-dlp updates to match. Run `install.py` again to get the latest version.

To uninstall, remove the extension and delete the `.youtube-clipper` folder in your home folder.

Downloading may be against YouTube's Terms of Service. Only clip videos you have the right to use.

## Tests

    python3 -m unittest discover tests
