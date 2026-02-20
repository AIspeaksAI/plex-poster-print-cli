from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader

from plex_poster_pdf_lib.models import MediaItem
from plex_poster_pdf_lib.pdfgen import generate_pdf, get_xy


def _items(count: int) -> list[MediaItem]:
    return [
        MediaItem(
            id=index,
            title=f"Item {index}",
            title_sort=f"Item {index}",
            content_rating="3",
            bundle_hash="a" * 40,
            guid=f"plex://item/{index}",
            section_type=1,
        )
        for index in range(count)
    ]


def test_get_xy_coordinates() -> None:
    assert get_xy(0, 0) == pytest.approx((36.0, 399.6))
    assert get_xy(2, 1) == pytest.approx((400.32, 129.6))


def test_generate_pdf_pages_progress_and_page_numbers(tmp_path: Path) -> None:
    output = tmp_path / "out.pdf"
    progress: list[tuple[int, int]] = []

    def poster_loader(_: MediaItem) -> Image.Image:
        return Image.new("RGB", (20, 30), (200, 100, 50))

    result = generate_pdf(
        _items(7),
        str(output),
        poster_loader=poster_loader,
        progress_callback=lambda current, total: progress.append((current, total)),
    )

    assert result.total_pages == 2
    assert output.exists()
    reader = PdfReader(str(output))
    assert len(reader.pages) == 2
    page_text = "\n".join((page.extract_text() or "") for page in reader.pages)
    assert "Page 1 of 2" in page_text
    assert "Page 2 of 2" in page_text
    assert progress[-1] == (7, 7)
    assert len(progress) == 7


def test_generate_pdf_rejects_empty_input(tmp_path: Path) -> None:
    output = tmp_path / "empty.pdf"
    with pytest.raises(ValueError):
        generate_pdf([], str(output), poster_loader=lambda _: Image.new("RGB", (1, 1)))
