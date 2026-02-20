import sqlite3
from pathlib import Path

import pytest

from plex_poster_pdf_lib.db import connect_read_only, get_library_info, list_libraries, query_items


def _seed_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE library_sections (
            id INTEGER PRIMARY KEY,
            name VARCHAR,
            section_type INTEGER
        );

        CREATE TABLE metadata_items (
            id INTEGER PRIMARY KEY,
            library_section_id INTEGER,
            metadata_type INTEGER,
            guid VARCHAR,
            hash VARCHAR,
            title VARCHAR,
            title_sort VARCHAR,
            content_rating VARCHAR,
            user_thumb_url VARCHAR
        );
        """
    )
    conn.executemany(
        "INSERT INTO library_sections(id, name, section_type) VALUES (?, ?, ?)",
        [
            (1, "Movies", 1),
            (2, "TV Shows", 2),
        ],
    )
    conn.executemany(
        """
        INSERT INTO metadata_items(
            id, library_section_id, metadata_type, guid, hash, title, title_sort, content_rating, user_thumb_url
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (10, 1, 1, "plex://movie/a", "a" * 40, "Alpha", "Alpha", "3", "metadata://posters/tv.plex.agents.movie_alpha"),
            (11, 1, 1, "plex://movie/b", "b" * 40, "beta", "beta", "3", ""),
            (12, 1, 3, "plex://movie/season", "c" * 40, "ShouldSkip", "ShouldSkip", "3", ""),
            (13, 1, 1, "plex://movie/c", "d" * 40, "Gamma", "Gamma", "4", ""),
            (20, 2, 2, "plex://show/a", "e" * 40, "Show One", "Show One", "3", "upload://posters/abc123"),
            (21, 2, 4, "plex://show/ep", "f" * 40, "Episode Skip", "Episode Skip", "3", ""),
        ],
    )
    conn.commit()
    conn.close()


@pytest.fixture
def seeded_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "test.db"
    _seed_db(db_path)
    return db_path


def test_connect_read_only_blocks_writes(seeded_db: Path) -> None:
    conn = connect_read_only(str(seeded_db))
    try:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("CREATE TABLE blocked(x INTEGER)")
    finally:
        conn.close()


def test_list_libraries(seeded_db: Path) -> None:
    conn = connect_read_only(str(seeded_db))
    try:
        assert list_libraries(conn) == ["Movies", "TV Shows"]
    finally:
        conn.close()


def test_get_library_info_counts_only_types_1_and_2(seeded_db: Path) -> None:
    conn = connect_read_only(str(seeded_db))
    try:
        section_type, total = get_library_info(conn, "Movies")
        assert section_type == 1
        assert total == 3
    finally:
        conn.close()


def test_query_items_filters_and_sorts(seeded_db: Path) -> None:
    conn = connect_read_only(str(seeded_db))
    try:
        items = query_items(conn, "Movies", "3")
    finally:
        conn.close()

    assert [item.title for item in items] == ["Alpha", "beta"]
    assert all(item.section_type == 1 for item in items)
    assert all(item.content_rating == "3" for item in items)
    assert items[0].user_thumb_url.startswith("metadata://posters/")
    assert items[1].user_thumb_url == ""
