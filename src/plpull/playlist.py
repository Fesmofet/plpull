"""Public playlist metadata: embed page (default) and optional Web API."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

import spotipy
from spotipy.exceptions import SpotifyException
from spotipy.oauth2 import SpotifyClientCredentials


PLAYLIST_ID_RE = re.compile(
    r"(?:open\.spotify\.com/playlist/|spotify:playlist:)([A-Za-z0-9]+)",
    re.IGNORECASE,
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.+?)</script>',
    re.DOTALL,
)


@dataclass(frozen=True)
class TrackInfo:
    """One playlist row suitable for download naming and search."""

    index: int  # 1-based position in playlist
    title: str
    artists: str  # joined primary artists


def parse_playlist_id(url_or_id: str) -> str:
    """Extract playlist ID from a supported share URL or return bare ID."""
    s = url_or_id.strip()
    m = PLAYLIST_ID_RE.search(s)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9]+", s):
        return s
    raise ValueError(
        "Could not parse playlist ID. Paste a full playlist share link "
        "(e.g. open.spotify.com/playlist/…)."
    )


def _is_premium_developer_wall(exc: SpotifyException) -> bool:
    if exc.http_status != 403:
        return False
    text = f"{exc.msg or ''} {exc.reason or ''}".lower()
    if "premium" in text and "owner" in text:
        return True
    if "premium subscription" in text:
        return True
    return False


def _api_client(client_id: str, client_secret: str) -> spotipy.Spotify:
    auth = SpotifyClientCredentials(
        client_id=client_id,
        client_secret=client_secret,
    )
    return spotipy.Spotify(auth_manager=auth)


def _fetch_from_web_api(
    sp: spotipy.Spotify, playlist_id: str
) -> tuple[str, list[TrackInfo]]:
    meta = sp.playlist(playlist_id, fields="name")
    name = meta["name"] if meta and meta.get("name") else "playlist"

    tracks: list[TrackInfo] = []
    offset = 0
    limit = 100
    playlist_index = 0

    while True:
        batch = sp.playlist_tracks(
            playlist_id,
            limit=limit,
            offset=offset,
            additional_types=("track",),
        )
        items = batch.get("items") or []
        if not items:
            break

        for item in items:
            playlist_index += 1
            t = item.get("track")
            if not t or t.get("is_local"):
                continue
            if t.get("name") is None:
                continue
            title = str(t["name"]).strip()
            artists_list = t.get("artists") or []
            artist_names = [
                str(a["name"]).strip() for a in artists_list if a and a.get("name")
            ]
            artists = ", ".join(artist_names) if artist_names else "Unknown Artist"
            tracks.append(TrackInfo(index=playlist_index, title=title, artists=artists))

        if len(items) < limit:
            break
        offset += limit

    return name, tracks


def fetch_playlist_from_embed(playlist_id: str) -> tuple[str, list[TrackInfo]]:
    """
    Load playlist name and tracks from the provider's public embed page.

    Works for public playlists only; page layout may change without notice.
    """
    url = f"https://open.spotify.com/embed/playlist/{playlist_id}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(
            f"Could not load playlist embed (HTTP {e.code}). "
            "The playlist may be private or the link invalid."
        ) from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Network error loading playlist embed: {e}") from e

    m = NEXT_DATA_RE.search(html)
    if not m:
        raise RuntimeError(
            "Could not parse playlist data from the embed page. "
            "If the playlist is public, the site layout may have changed."
        ) from None

    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise RuntimeError("Invalid JSON in embed page.") from e

    entity = (
        data.get("props", {})
        .get("pageProps", {})
        .get("state", {})
        .get("data", {})
        .get("entity")
    )
    if not isinstance(entity, dict):
        raise RuntimeError(
            "Unexpected embed page structure (missing playlist entity)."
        )

    raw_name = (entity.get("title") or entity.get("name") or "").strip()
    name = raw_name if raw_name else "playlist"

    track_list = entity.get("trackList") or []
    if not track_list:
        raise RuntimeError(
            "No tracks on the embed page. The playlist may be empty or not public."
        )

    tracks: list[TrackInfo] = []
    for i, row in enumerate(track_list, start=1):
        if not isinstance(row, dict):
            continue
        et = row.get("entityType")
        if et is not None and et != "track":
            continue
        title = (row.get("title") or "").strip()
        if not title:
            continue
        artists = (row.get("subtitle") or "").strip() or "Unknown Artist"
        tracks.append(TrackInfo(index=i, title=title, artists=artists))

    if not tracks:
        raise RuntimeError("No tracks could be parsed from embed data.")

    return name, tracks


def _prefer_web_api() -> bool:
    v = os.environ.get("SPOTIFY_PREFER_WEB_API", "").strip().lower()
    return v in ("1", "true", "yes", "on")


def fetch_playlist_name_and_tracks(playlist_id: str) -> tuple[str, list[TrackInfo]]:
    """
    Return playlist name and ordered tracks.

    By default, metadata is read from the public embed page. Optional env
    ``SPOTIFY_PREFER_WEB_API=1`` with ``SPOTIFY_CLIENT_ID`` /
    ``SPOTIFY_CLIENT_SECRET`` uses the Web API first, then embed on known errors.
    """
    env_id = os.environ.get("SPOTIFY_CLIENT_ID", "").strip()
    env_secret = os.environ.get("SPOTIFY_CLIENT_SECRET", "").strip()

    if _prefer_web_api() and env_id and env_secret:
        try:
            sp = _api_client(env_id, env_secret)
            return _fetch_from_web_api(sp, playlist_id)
        except SpotifyException as e:
            if _is_premium_developer_wall(e):
                return fetch_playlist_from_embed(playlist_id)
            raise

    return fetch_playlist_from_embed(playlist_id)


def sanitize_dir_name(name: str) -> str:
    """Remove characters invalid on Windows and most Unix filesystems."""
    bad = r'\/:*?"<>|'
    cleaned = "".join("_" if c in bad else c for c in name)
    cleaned = cleaned.strip().rstrip(".")
    return cleaned or "playlist"
