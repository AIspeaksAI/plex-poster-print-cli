import sqlite3
from pathlib import Path

from .models import MediaItem


def connect_read_only(db_path: str) -> sqlite3.Connection:
    resolved = Path(db_path).resolve().as_posix()
    conn = sqlite3.connect(f"file:{resolved}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def list_libraries(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM library_sections ORDER BY name COLLATE NOCASE ASC"
    ).fetchall()
    return [str(row["name"]) for row in rows]


def get_library_info(conn: sqlite3.Connection, library_name: str) -> tuple[int, int]:
    section_row = conn.execute(
        "SELECT id, section_type FROM library_sections WHERE name = ?",
        (library_name,),
    ).fetchone()
    if section_row is None:
        raise LookupError(library_name)
    total_items = conn.execute(
        """
        SELECT COUNT(*)
        FROM metadata_items
        WHERE library_section_id = ?
          AND metadata_type IN (1, 2)
        """,
        (section_row["id"],),
    ).fetchone()[0]
    return int(section_row["section_type"]), int(total_items)


def query_items(
    conn: sqlite3.Connection, library_name: str, content_rating: str
) -> list[MediaItem]:
    rows = conn.execute(
        """
        SELECT
            mi.id,
            mi.title,
            mi.title_sort,
            mi.content_rating,
            mi.hash AS bundle_hash,
            mi.guid,
            mi.user_thumb_url,
            ls.section_type
        FROM metadata_items mi
        JOIN library_sections ls ON mi.library_section_id = ls.id
        WHERE
            ls.name = :library_name
            AND mi.content_rating = :content_rating
            AND mi.metadata_type IN (1, 2)
        ORDER BY mi.title_sort COLLATE NOCASE ASC
        """,
        {"library_name": library_name, "content_rating": content_rating},
    ).fetchall()

    items: list[MediaItem] = []
    for row in rows:
        items.append(
            MediaItem(
                id=int(row["id"]),
                title=str(row["title"] or ""),
                title_sort=str(row["title_sort"] or row["title"] or ""),
                content_rating=str(row["content_rating"] or ""),
                bundle_hash=str(row["bundle_hash"] or ""),
                guid=str(row["guid"] or ""),
                user_thumb_url=str(row["user_thumb_url"] or ""),
                section_type=int(row["section_type"]),
            )
        )
    return items
