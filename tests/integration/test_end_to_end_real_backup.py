import math
import os
from pathlib import Path

from pypdf import PdfReader

from plex_poster_pdf_lib.app import run
from plex_poster_pdf_lib.db import connect_read_only, query_items
from plex_poster_pdf_lib.paths import resolve_plex_paths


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
