"""Audio search and MP3 extraction via yt-dlp."""

from __future__ import annotations

import re
from pathlib import Path

import yt_dlp

INVALID_FS_CHARS = re.compile(r'[\\/:*?"<>|]')


def sanitize_filename_component(s: str) -> str:
    """Make a single path component safe for the filesystem."""
    s = INVALID_FS_CHARS.sub("_", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or "track"


def build_track_filename(index: int, artists: str, title: str, pad_width: int) -> str:
    """Return basename without extension, e.g. 001 AK - Discovery."""
    num = f"{index:0{pad_width}d}"
    a = sanitize_filename_component(artists)
    t = sanitize_filename_component(title)
    return f"{num} {a} - {t}"


def pad_width_for_playlist(max_index: int) -> int:
    """At least 3 digits (001) unless playlist is huge."""
    return max(3, len(str(max_index)))


def build_search_query(artists: str, title: str) -> str:
    return f"{artists} - {title} official audio"


def download_track_as_mp3(
    *,
    out_dir: Path,
    index: int,
    artists: str,
    title: str,
    pad_width: int,
) -> Path:
    """
    Search via yt-dlp, download best audio, convert to MP3.

    Returns path to the written .mp3 file.
    """
    base = build_track_filename(index, artists, title, pad_width)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_template = str(out_dir / f"{base}.%(ext)s")

    query = build_search_query(artists, title)
    search_url = f"ytsearch1:{query}"

    ydl_opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "format": "bestaudio/best",
        "outtmpl": out_template,
        "noplaylist": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }
        ],
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([search_url])

    mp3_path = out_dir / f"{base}.mp3"
    if not mp3_path.is_file():
        raise FileNotFoundError(f"Expected MP3 not found after download: {mp3_path}")
    return mp3_path
