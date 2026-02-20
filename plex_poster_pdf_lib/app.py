import argparse
import math
import os
import sqlite3
import sys
from typing import List, Optional, TextIO

from .db import connect_read_only, get_library_info, list_libraries, query_items
from .paths import PathResolutionError, resolve_plex_paths
from .pdfgen import generate_pdf, get_grid_layout
from .posters import resolve_poster_image


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate a Plex poster grid PDF.")
    parser.add_argument(
        "-l",
        "--library",
        required=True,
        help='Exact Plex library name (example: "Movies").',
    )
    parser.add_argument(
        "-r",
        "--rating",
        required=True,
        help='Exact content rating string (example: "PG-13").',
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Output PDF file path.",
    )
    parser.add_argument(
        "--grid",
        choices=["3x2", "3x3"],
        default="3x2",
        help="Poster grid layout mode.",
    )
    parser.add_argument(
        "--plex-root",
        default=None,
        help="Optional Plex root path override.",
    )
    parser.add_argument(
        "--allow-external-plex-root",
        action="store_true",
        help="Allow --plex-root outside the current workspace.",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not auto-open the generated PDF.",
    )
    return parser


def _safe_output_name(value: str) -> str:
    return value.replace(" ", "_")


def default_output_path(library: str, rating: str, grid: str) -> str:
    return (
        f"output_{_safe_output_name(library)}_"
        f"{_safe_output_name(rating)}_{_safe_output_name(grid)}.pdf"
    )


def _print_progress(current: int, total: int, stream: TextIO) -> None:
    if total <= 0:
        return
    width = 36
    fill = int(width * (current / total))
    bar = "#" * fill + "-" * (width - fill)
    ending = "\n" if current >= total else ""
    print(f"\r[{bar}] {current}/{total}", end=ending, file=stream, flush=True)


def _open_pdf(path: str) -> None:
    abs_path = os.path.abspath(path)
    if not hasattr(os, "startfile"):
        raise RuntimeError("os.startfile is unavailable on this platform")
    os.startfile(abs_path)  # type: ignore[attr-defined]


def run(
    argv: Optional[List[str]] = None,
    cwd: Optional[str] = None,
    stdout: Optional[TextIO] = None,
    stderr: Optional[TextIO] = None,
    open_after: Optional[bool] = None,
) -> int:
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    args = _build_parser().parse_args(argv)

    should_open = (not args.no_open) if open_after is None else open_after

    try:
        paths = resolve_plex_paths(
            cwd=cwd,
            plex_root=args.plex_root,
            allow_external=args.allow_external_plex_root,
        )
    except PathResolutionError as exc:
        print(str(exc), file=err)
        return 1

    try:
        conn = connect_read_only(paths.db_path)
    except sqlite3.Error as exc:
        print(f'Error: Unable to open database "{paths.db_path}": {exc}', file=err)
        return 1

    print("Connecting to Plex database...  OK", file=out)

    try:
        with conn:
            libraries = list_libraries(conn)
            if args.library not in libraries:
                print(f'Error: Library "{args.library}" not found.', file=err)
                available = ", ".join(libraries) if libraries else "(none)"
                print(f"Available libraries: {available}", file=err)
                return 1

            section_type, library_total = get_library_info(conn, args.library)
            print(
                f'Library "{args.library}" found (section_type={section_type}, '
                f"{library_total} total items)",
                file=out,
            )

            items = query_items(conn, args.library, args.rating)
    except sqlite3.Error as exc:
        print(f"Error: Database query failed: {exc}", file=err)
        return 1
    finally:
        conn.close()

    print(
        f'Filter: content_rating = "{args.rating}" -> {len(items)} matches',
        file=out,
    )

    if not items:
        print("WARN: No items matched filter. PDF was not generated.", file=out)
        return 0

    layout = get_grid_layout(args.grid)
    output_path = args.output or default_output_path(args.library, args.rating, args.grid)
    total_pages = math.ceil(len(items) / layout.posters_per_page)
    print(
        f"\nGenerating PDF: {output_path} "
        f"(grid {args.grid}, {total_pages} pages, {len(items)} posters)",
        file=out,
    )

    def _poster_loader(item):
        return resolve_poster_image(item, paths.metadata_root, stderr=err)

    try:
        result = generate_pdf(
            items,
            output_path,
            poster_loader=_poster_loader,
            grid_mode=args.grid,
            progress_callback=lambda current, total: _print_progress(current, total, out),
        )
    except OSError as exc:
        print(f'Error: Cannot write output file "{output_path}": {exc}', file=err)
        return 1
    except Exception as exc:
        print(f"Error: PDF generation failed: {exc}", file=err)
        return 1

    print(f"\nPDF saved -> {result.output_path}", file=out)
    if should_open:
        print("Opening PDF...", file=out)
        try:
            _open_pdf(result.output_path)
        except Exception as exc:
            print(f"WARN: Could not auto-open PDF: {exc}", file=err)

    return 0


def main(argv: Optional[List[str]] = None) -> int:
    return run(argv=argv)
