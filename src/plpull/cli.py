"""CLI entry point for plpull."""

from __future__ import annotations

from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)

from plpull.downloader import download_track_as_mp3, pad_width_for_playlist
from plpull.playlist import (
    fetch_playlist_name_and_tracks,
    parse_playlist_id,
    sanitize_dir_name,
)

load_dotenv()

app = typer.Typer(
    no_args_is_help=True,
    help="Download a public playlist to MP3 (metadata from embed; audio via yt-dlp).",
)
console = Console(stderr=True)


@app.command()
def download_playlist(
    playlist_url: str = typer.Argument(
        ...,
        help="Public playlist page URL (share link).",
    ),
    output_dir: Path = typer.Option(
        Path("."),
        "--output-dir",
        "-o",
        help="Parent directory for the playlist folder (default: current working directory)",
        file_okay=False,
        dir_okay=True,
        writable=True,
        resolve_path=True,
    ),
) -> None:
    """Download tracks from a public playlist into a folder named after the playlist."""
    parent = output_dir

    try:
        playlist_id = parse_playlist_id(playlist_url)
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1) from e

    try:
        raw_name, tracks = fetch_playlist_name_and_tracks(playlist_id)
    except Exception as e:
        console.print(f"[red]Playlist error:[/red] {e}")
        raise typer.Exit(code=1) from e

    if not tracks:
        console.print("[yellow]No downloadable tracks in this playlist.[/yellow]")
        raise typer.Exit(code=0)

    folder_name = sanitize_dir_name(raw_name)
    target_dir = parent / folder_name
    target_dir.mkdir(parents=True, exist_ok=True)

    max_index = max(tr.index for tr in tracks)
    pad = pad_width_for_playlist(max_index)

    console.print(f"Playlist: [bold]{raw_name}[/bold]")
    console.print(f"Tracks: {len(tracks)} → [cyan]{target_dir}[/cyan]")

    failed: list[tuple[int, str, str, str]] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Downloading", total=len(tracks))
        for tr in tracks:
            desc = f"{tr.artists} - {tr.title}"[:60]
            progress.update(task, description=desc)
            try:
                download_track_as_mp3(
                    out_dir=target_dir,
                    index=tr.index,
                    artists=tr.artists,
                    title=tr.title,
                    pad_width=pad,
                    total_tracks=len(tracks),
                )
            except Exception as e:
                failed.append((tr.index, tr.artists, tr.title, str(e)))
            progress.advance(task)

    if failed:
        console.print(f"\n[yellow]Completed with {len(failed)} failure(s):[/yellow]")
        for idx, artists, title, err in failed:
            console.print(f"  [dim]{idx:0{pad}d}[/dim] {artists} - {title}: [red]{err}[/red]")
        raise typer.Exit(code=2)

    console.print("[green]Done.[/green]")


def run_app() -> None:
    """Invoke Typer app (for `python -m plpull`)."""
    app()


if __name__ == "__main__":
    run_app()
