# plpull

CLI utility: download a **public** playlist from a share link into a folder named after the playlist. Track titles come from the provider’s **public embed** page; audio is resolved with **yt-dlp** and saved as **MP3** (requires **FFmpeg**).

**Scope:** **Public playlists only** — same as what you can open in a logged-out browser via the embed player. **Private or friends-only lists are not supported.**

## Requirements

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/) on your `PATH` (used by yt-dlp for MP3 encoding)

## Setup

1. Clone this repository.

2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   ```

   - **Windows PowerShell:** `.\.venv\Scripts\Activate.ps1`
   - **Windows CMD:** `.venv\Scripts\activate.bat`
   - **Linux / macOS:** `source .venv/bin/activate`

3. Install the package (editable):

   ```bash
   pip install -e .
   ```

No API keys or `.env` file are required for normal use.

## Usage

The `plpull` command is installed into the venv `Scripts` (Windows) or `bin` (Unix). Activate the venv or call it by full path.

**Windows (PowerShell), from the project folder:**

```powershell
.\.venv\Scripts\Activate.ps1
plpull "https://open.spotify.com/playlist/PLAYLIST_ID"
```

Without activating:

```powershell
.\.venv\Scripts\plpull.exe "https://open.spotify.com/playlist/PLAYLIST_ID"
```

Helper script (after `pip install -e .` in `.venv`):

```powershell
.\plpull.cmd "https://open.spotify.com/playlist/PLAYLIST_ID"
```

**Linux / macOS** (after `source .venv/bin/activate`):

```bash
plpull "https://open.spotify.com/playlist/PLAYLIST_ID"
```

Parent directory for the new playlist folder (default: current directory):

```powershell
.\.venv\Scripts\plpull.exe "https://open.spotify.com/playlist/PLAYLIST_ID" -o D:\Music
```

As a module:

```bash
python -m plpull "https://open.spotify.com/playlist/..."
```

### Output layout

- Folder: `{sanitized playlist name}/`
- Files: `{NNN} {Artist} - {Title}.mp3` (playlist order; leading index digits preserved in the filename).
- **ID3 tags:** `Artist` and `Title` are written separately (ID3v2.3), plus track number `N` or `N/total`, so players can show performer and track name correctly instead of merging both into the title field.

## Limitations

- **Public playlists only.**
- The track list matches the public embed; very long playlists may differ from the full in-app list in edge cases.
- Stream search matching (via yt-dlp) can pick the wrong file for ambiguous titles.

## Disclaimer

This software is provided **as is**. You are responsible for complying with the terms of any services you use and with **copyright** law in your jurisdiction. Use at your own risk.

## License

[MIT License](LICENSE) — Copyright (c) 2026 Fesmofet
