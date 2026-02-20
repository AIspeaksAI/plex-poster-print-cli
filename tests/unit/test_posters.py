import io
from pathlib import Path

from PIL import Image

from plex_poster_pdf_lib.models import MediaItem
from plex_poster_pdf_lib.posters import compute_guid_hash, resolve_poster_image


def _write_image(path: Path, color: tuple[int, int, int]) -> None:
    image = Image.new("RGB", (40, 60), color)
    image.save(path, format="JPEG")


def _bundle_root(metadata_root: Path, section_folder: str, bundle_hash: str) -> Path:
    return metadata_root / section_folder / bundle_hash[0] / f"{bundle_hash[1:]}.bundle" / "Contents"


def _make_item(
    bundle_hash: str,
    guid: str = "plex://movie/unit",
    section_type: int = 1,
    user_thumb_url: str = "",
) -> MediaItem:
    return MediaItem(
        id=1,
        title="Unit Test Title",
        title_sort="Unit Test Title",
        content_rating="3",
        bundle_hash=bundle_hash,
        guid=guid,
        user_thumb_url=user_thumb_url,
        section_type=section_type,
    )


def test_resolve_uses_selected_metadata_poster(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "a" * 40
    root = _bundle_root(metadata_root, "TV Shows", bundle_hash)
    posters = root / "_combined" / "posters"
    posters.mkdir(parents=True)

    _write_image(posters / "tv.plex.agents.series_selected", (0, 0, 255))
    _write_image(posters / "tv.plex.agents.series_other", (255, 0, 0))

    image = resolve_poster_image(
        _make_item(
            bundle_hash,
            section_type=2,
            user_thumb_url="metadata://posters/tv.plex.agents.series_selected",
        ),
        str(metadata_root),
    )
    assert image.getpixel((1, 1))[2] > 150


def test_resolve_uses_selected_upload_poster(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "b" * 40
    root = _bundle_root(metadata_root, "Movies", bundle_hash)
    uploads = root / "Uploads" / "posters"
    wildcard = root / "_combined" / "posters"
    uploads.mkdir(parents=True)
    wildcard.mkdir(parents=True)

    _write_image(uploads / "picked_upload", (255, 0, 0))
    _write_image(wildcard / "tv.plex.agents.movie_other", (0, 0, 255))

    image = resolve_poster_image(
        _make_item(bundle_hash, user_thumb_url="upload://posters/picked_upload"),
        str(metadata_root),
    )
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


def test_missing_selected_warns_and_uses_deterministic_fallback(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "c" * 40
    root = _bundle_root(metadata_root, "TV Shows", bundle_hash)
    posters = root / "_combined" / "posters"
    posters.mkdir(parents=True)

    _write_image(posters / "z_misc", (255, 0, 0))
    _write_image(posters / "tv.plex.agents.series_best", (0, 0, 255))
    stderr = io.StringIO()

    image = resolve_poster_image(
        _make_item(
            bundle_hash,
            section_type=2,
            user_thumb_url="metadata://posters/tv.plex.agents.series_missing",
        ),
        str(metadata_root),
        stderr=stderr,
    )
    assert image.getpixel((1, 1))[2] > 150
    assert "Selected poster missing" in stderr.getvalue()


def test_unreadable_selected_warns_and_falls_back(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "e" * 40
    root = _bundle_root(metadata_root, "TV Shows", bundle_hash)
    posters = root / "_combined" / "posters"
    posters.mkdir(parents=True)

    (posters / "tv.plex.agents.series_selected").write_bytes(b"not a valid image")
    _write_image(posters / "tv.plex.agents.series_ok", (0, 0, 255))
    stderr = io.StringIO()

    image = resolve_poster_image(
        _make_item(
            bundle_hash,
            section_type=2,
            user_thumb_url="metadata://posters/tv.plex.agents.series_selected",
        ),
        str(metadata_root),
        stderr=stderr,
    )
    assert image.getpixel((1, 1))[2] > 150
    assert "Selected poster unreadable" in stderr.getvalue()


def test_fallback_uses_folder_priority_when_scores_match(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "f" * 40
    root = _bundle_root(metadata_root, "Movies", bundle_hash)
    uploads = root / "Uploads" / "posters"
    wildcard = root / "_combined" / "posters"
    uploads.mkdir(parents=True)
    wildcard.mkdir(parents=True)

    _write_image(uploads / "a_first", (255, 0, 0))
    _write_image(wildcard / "b_second", (0, 0, 255))

    image = resolve_poster_image(_make_item(bundle_hash), str(metadata_root))
    assert image.getpixel((1, 1))[0] > 150


def test_fallback_prefers_entity_marker(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    bundle_hash = "1" * 40
    root = _bundle_root(metadata_root, "Movies", bundle_hash)
    uploads = root / "Uploads" / "posters"
    wildcard = root / "_combined" / "posters"
    uploads.mkdir(parents=True)
    wildcard.mkdir(parents=True)

    _write_image(uploads / "plain_a", (255, 0, 0))
    _write_image(wildcard / "tv.plex.agents.movie_best", (0, 0, 255))

    image = resolve_poster_image(_make_item(bundle_hash), str(metadata_root))
    assert image.getpixel((1, 1))[2] > 150


def test_missing_poster_returns_placeholder_and_warns(tmp_path: Path) -> None:
    metadata_root = tmp_path / "Metadata"
    stderr = io.StringIO()

    image = resolve_poster_image(_make_item("d" * 40), str(metadata_root), stderr=stderr)
    assert image.size == (1000, 1500)
    assert "WARN: No poster found" in stderr.getvalue()
