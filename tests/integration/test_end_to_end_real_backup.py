import math
import os
import io
import glob
from pathlib import Path

from pypdf import PdfReader

from plex_poster_pdf_lib.app import run
from plex_poster_pdf_lib.db import connect_read_only, query_items
from plex_poster_pdf_lib.paths import resolve_plex_paths
from plex_poster_pdf_lib.posters import build_bundle_root, resolve_poster_image


TEST_MATRIX = [
    ("Movies", "3"),
    ("Movies", "4"),
    ("Movies", "5"),
    ("TV Shows", "3"),
    ("TV Shows", "4"),
    ("TV Shows", "5"),
]
GRID_MODES = ["3x2", "3x3"]


def _expected_count(db_path: str, library: str, rating: str) -> int:
    conn = connect_read_only(db_path)
    try:
        return len(query_items(conn, library, rating))
    finally:
        conn.close()


def _selected_basename(url: str) -> str:
    return (url or "").split("/")[-1]


def _selected_exists_for_item(item, metadata_root: str) -> bool:
    selected = _selected_basename(item.user_thumb_url)
    if not selected:
        return False
    bundle_root = build_bundle_root(metadata_root, item.section_type, item.bundle_hash)
    if not os.path.isdir(bundle_root):
        return False

    if item.user_thumb_url.startswith("upload://"):
        dirs = [os.path.join(bundle_root, "Uploads", "posters")]
    elif item.user_thumb_url.startswith("metadata://"):
        dirs = [os.path.join(bundle_root, "_stored", "posters")]
        dirs.extend(sorted(glob.glob(os.path.join(bundle_root, "*", "posters"))))
    else:
        dirs = [
            os.path.join(bundle_root, "Uploads", "posters"),
            os.path.join(bundle_root, "_stored", "posters"),
        ]
        dirs.extend(sorted(glob.glob(os.path.join(bundle_root, "*", "posters"))))

    for folder in dirs:
        if not os.path.isdir(folder):
            continue
        for file_name in os.listdir(folder):
            if file_name == selected:
                return True
    return False


def test_workspace_resolution_stays_local(real_backup_paths) -> None:
    cwd = os.path.abspath(os.getcwd())
    resolved = resolve_plex_paths(cwd=cwd, allow_external=False)
    assert os.path.commonpath([resolved.root, cwd]) == cwd


def test_zero_match_returns_exit_0_without_file(tmp_path: Path, real_backup_paths) -> None:
    output = tmp_path / "no_match.pdf"
    code = run(
        [
            "--library",
            "Movies",
            "--rating",
            "__NO_MATCH__",
            "--output",
            str(output),
            "--no-open",
        ],
        cwd=os.getcwd(),
    )
    assert code == 0
    assert not output.exists()


def test_generate_pdf_for_all_required_library_rating_pairs(
    tmp_path: Path, real_backup_paths
) -> None:
    for library, rating in TEST_MATRIX:
        expected = _expected_count(real_backup_paths.db_path, library, rating)
        assert expected > 0, f"Expected non-zero rows for {library}/{rating}"

        for grid in GRID_MODES:
            output = tmp_path / f"{library.replace(' ', '_')}_{rating}_{grid}.pdf"
            code = run(
                [
                    "--library",
                    library,
                    "--rating",
                    rating,
                    "--grid",
                    grid,
                    "--output",
                    str(output),
                    "--no-open",
                ],
                cwd=os.getcwd(),
            )

            assert code == 0, f"Run failed for {library}/{rating}/{grid}"
            assert output.exists()
            assert output.stat().st_size > 0

            reader = PdfReader(str(output))
            posters_per_page = 6 if grid == "3x2" else 9
            expected_pages = math.ceil(expected / posters_per_page)
            assert len(reader.pages) == expected_pages
            first_page_text = reader.pages[0].extract_text() or ""
            assert "Page 1 of" in first_page_text


def test_tv_metadata_selected_posters_resolve_without_missing_warning(real_backup_paths) -> None:
    conn = connect_read_only(real_backup_paths.db_path)
    try:
        items = query_items(conn, "TV Shows", "3")
    finally:
        conn.close()

    metadata_items = [
        item
        for item in items
        if item.user_thumb_url.startswith("metadata://")
        and _selected_exists_for_item(item, real_backup_paths.metadata_root)
    ][:8]
    assert metadata_items, "Expected at least one metadata-selected TV show poster"

    for item in metadata_items:
        stderr = io.StringIO()
        image = resolve_poster_image(item, real_backup_paths.metadata_root, stderr=stderr)
        assert image is not None
        warnings = stderr.getvalue()
        assert "Selected poster missing" not in warnings
        assert "Selected poster unreadable" not in warnings


def test_tv_upload_selected_missing_emits_fallback_warning(real_backup_paths) -> None:
    conn = connect_read_only(real_backup_paths.db_path)
    try:
        items = query_items(conn, "TV Shows", "3")
    finally:
        conn.close()

    upload_missing = [
        item
        for item in items
        if item.user_thumb_url.startswith("upload://")
        and not _selected_exists_for_item(item, real_backup_paths.metadata_root)
    ]
    if not upload_missing:
        return

    sample = upload_missing[0]
    stderr = io.StringIO()
    image = resolve_poster_image(sample, real_backup_paths.metadata_root, stderr=stderr)
    assert image is not None
    assert "Selected poster missing" in stderr.getvalue()
