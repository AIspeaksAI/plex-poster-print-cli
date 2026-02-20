import io
import os
import time
from pathlib import Path

from PIL import Image

from plex_poster_pdf_lib.models import MediaItem
from plex_poster_pdf_lib.posters import compute_guid_hash, resolve_poster_image


def _write_image(path: Path, color: tuple[int, int, int]) -> None:
    image = Image.new("RGB", (40, 60), color)
    image.save(path, format="JPEG")


def _bundle_root(metadata_root: Path, section_folder: str, bundle_hash: str) -> Path:
    return metadata_root / section_folder / bundle_hash[0] / f"{bundle_hash[1:]}.bundle" / "Contents"


def _make_item(bundle_hash: str, guid: str = "plex://movie/unit", section_type: int = 1) -> MediaItem:
    return MediaItem(
        id=1,
        title="Unit Test Title",
        title_sort="Unit Test Title",
        content_rating="3",
        bundle_hash=bundle_hash,
        guid=guid,
        section_type=section_type,
    )


def test_resolve_prefers_uploads_over_wildcard(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "a" * 40
    root = _bundle_root(metadata_root, "Movies", bundle_hash)
    uploads = root / "Uploads" / "posters"
    wildcard = root / "_combined" / "posters"
    uploads.mkdir(parents=True)
    wildcard.mkdir(parents=True)

    _write_image(wildcard / "poster_wild", (0, 0, 255))
    _write_image(uploads / "poster_upload", (255, 0, 0))

    image = resolve_poster_image(_make_item(bundle_hash), str(metadata_root))
    assert image.getpixel((1, 1))[0] > image.getpixel((1, 1))[2]


def test_resolve_selects_latest_file_within_folder(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "b" * 40
    root = _bundle_root(metadata_root, "Movies", bundle_hash)
    posters_dir = root / "_combined" / "posters"
    posters_dir.mkdir(parents=True)

    older = posters_dir / "old"
    newer = posters_dir / "new"
    _write_image(older, (0, 255, 0))
    time.sleep(0.01)
    _write_image(newer, (255, 0, 0))
    os.utime(newer, None)

    image = resolve_poster_image(_make_item(bundle_hash), str(metadata_root))
    assert image.getpixel((1, 1))[0] > 200


def test_resolve_uses_guid_fallback_when_hash_missing(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    guid = "plex://movie/fallback-guid"
    fallback_hash = compute_guid_hash(guid)
    root = _bundle_root(metadata_root, "Movies", fallback_hash)
    posters_dir = root / "_combined" / "posters"
    posters_dir.mkdir(parents=True)
    _write_image(posters_dir / "poster", (123, 50, 50))

    item = _make_item(bundle_hash="", guid=guid)
    image = resolve_poster_image(item, str(metadata_root))
    assert image.getpixel((1, 1))[0] > 100


def test_corrupt_poster_in_priority_folder_falls_through(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "c" * 40
    root = _bundle_root(metadata_root, "Movies", bundle_hash)
    uploads = root / "Uploads" / "posters"
    wildcard = root / "_combined" / "posters"
    uploads.mkdir(parents=True)
    wildcard.mkdir(parents=True)

    (uploads / "bad").write_bytes(b"this is not an image")
    _write_image(wildcard / "good", (0, 0, 255))

    image = resolve_poster_image(_make_item(bundle_hash), str(metadata_root))
    assert image.getpixel((1, 1))[2] > 150


def test_missing_poster_returns_placeholder_and_warns(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    stderr = io.StringIO()

    image = resolve_poster_image(_make_item("d" * 40), str(metadata_root), stderr=stderr)
    assert image.size == (1000, 1500)
    assert "WARN: No poster found" in stderr.getvalue()
