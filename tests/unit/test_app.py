import io

import pytest

from plex_poster_pdf_lib import app
from plex_poster_pdf_lib.models import MediaItem, PdfResult


class _FakeConn:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def close(self):
        return None


def test_parser_default_grid_is_3x2() -> None:
    parser = app._build_parser()
    args = parser.parse_args(["--library", "Movies", "--rating", "3"])
    assert args.grid == "3x2"


def test_parser_rejects_invalid_grid() -> None:
    parser = app._build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--library", "Movies", "--rating", "3", "--grid", "2x2"])


def test_default_output_path_includes_grid() -> None:
    assert (
        app.default_output_path("TV Shows", "PG-13", "3x3")
        == "output_TV_Shows_PG-13_3x3.pdf"
    )


def test_run_uses_grid_for_page_count_and_message(monkeypatch) -> None:
    monkeypatch.setattr(
        app,
        "resolve_plex_paths",
        lambda **kwargs: type(
            "Paths",
            (),
            {"db_path": "fake.db", "metadata_root": "Metadata"},
        )(),
    )
    monkeypatch.setattr(app, "connect_read_only", lambda _db_path: _FakeConn())
    monkeypatch.setattr(app, "list_libraries", lambda _conn: ["Movies"])
    monkeypatch.setattr(app, "get_library_info", lambda _conn, _library: (1, 100))

    items = [
        MediaItem(
            id=index,
            title=f"Item {index}",
            title_sort=f"Item {index}",
            content_rating="3",
            bundle_hash="a" * 40,
            guid=f"plex://item/{index}",
            user_thumb_url="",
            section_type=1,
        )
        for index in range(7)
    ]
    monkeypatch.setattr(app, "query_items", lambda _conn, _library, _rating: items)
    monkeypatch.setattr(app, "resolve_poster_image", lambda item, _metadata_root, stderr=None: object())

    recorded = {}

    def _fake_generate_pdf(
        _items,
        output_path,
        poster_loader,
        grid_mode="3x2",
        progress_callback=None,
    ):
        recorded["grid_mode"] = grid_mode
        if progress_callback is not None:
            for idx in range(len(_items)):
                progress_callback(idx + 1, len(_items))
        return PdfResult(output_path=output_path, total_items=len(_items), total_pages=1)

    monkeypatch.setattr(app, "generate_pdf", _fake_generate_pdf)

    stdout = io.StringIO()
    stderr = io.StringIO()
    code = app.run(
        [
            "--library",
            "Movies",
            "--rating",
            "3",
            "--grid",
            "3x3",
            "--no-open",
        ],
        stdout=stdout,
        stderr=stderr,
        open_after=False,
    )

    assert code == 0
    assert recorded["grid_mode"] == "3x3"
    assert "grid 3x3, 1 pages, 7 posters" in stdout.getvalue()
