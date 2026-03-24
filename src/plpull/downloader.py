"""Audio search and MP3 extraction via yt-dlp, with ID3 tags."""

from __future__ import annotations

import re
from pathlib import Path

import yt_dlp
from mutagen.id3 import TIT2, TPE1, TRCK
from mutagen.mp3 import MP3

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


def _id3_utf16(text: str) -> tuple[int, str]:
    """ID3v2.3 text frame: UTF-16 with BOM for broad player support."""
    return (1, text)


def write_standard_id3(
    mp3_path: Path,
    *,
    artist: str,
    title: str,
    track_number: int,
    total_tracks: int | None = None,
) -> None:
    """
    Set ID3v2.3 tags so players show separate Artist and Title (not merged in Title).

    Filename can stay ``001 Artist - Title.mp3``; tags use plain artist and title only.
    """
    artist = (artist or "").strip() or "Unknown Artist"
    title = (title or "").strip() or "Unknown Title"

    audio = MP3(mp3_path)
    if audio.tags is None:
        audio.add_tags()

    tags = audio.tags
    assert tags is not None
    tags.delall("TIT2")
    tags.delall("TPE1")
    tags.delall("TRCK")
    enc, tit = _id3_utf16(title)
    tags.add(TIT2(encoding=enc, text=tit))
    enc_a, art = _id3_utf16(artist)
    tags.add(TPE1(encoding=enc_a, text=art))
    trck = str(track_number)
    if total_tracks is not None and total_tracks > 0:
        trck = f"{track_number}/{total_tracks}"
    tags.add(TRCK(encoding=1, text=trck))

    audio.save(v2_version=3)


def download_track_as_mp3(
    *,
    out_dir: Path,
    index: int,
    artists: str,
    title: str,
    pad_width: int,
    total_tracks: int | None = None,
) -> Path:
    """
    Search via yt-dlp, download best audio, convert to MP3, apply standard ID3 tags.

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

    write_standard_id3(
        mp3_path,
        artist=artists,
        title=title,
        track_number=index,
        total_tracks=total_tracks,
    )
    return mp3_path
