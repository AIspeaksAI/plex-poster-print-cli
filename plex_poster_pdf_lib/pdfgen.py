import math
import os
import tempfile
from collections.abc import Callable, Iterable
from typing import Optional

from PIL import Image
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas as pdf_canvas

from .models import MediaItem, PdfResult


PAGE_WIDTH = 8.5 * inch
PAGE_HEIGHT = 11.0 * inch
MARGIN = 0.5 * inch
TOP_PAD = 1.30 * inch
POSTER_W = 2.43 * inch
POSTER_H = 3.65 * inch
H_GUTTER = 0.1 * inch
V_GUTTER = 0.1 * inch


def chunks_of(items: list[MediaItem], chunk_size: int) -> Iterable[list[MediaItem]]:
    for start in range(0, len(items), chunk_size):
        yield items[start : start + chunk_size]


def get_xy(col: int, row: int) -> tuple[float, float]:
    x = MARGIN + col * (POSTER_W + H_GUTTER)
    y = PAGE_HEIGHT - MARGIN - TOP_PAD - (row + 1) * POSTER_H - row * V_GUTTER
    return x, y


def _prepare_image(image: Image.Image) -> Image.Image:
    prepared = image.resize((1000, 1500), Image.LANCZOS)
    if prepared.mode != "RGB":
        prepared = prepared.convert("RGB")
    return prepared


def _draw_poster(
    canvas_obj: pdf_canvas.Canvas, image: Image.Image, x: float, y: float
) -> None:
    prepared = _prepare_image(image)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
    tmp_path = tmp.name
    tmp.close()
    try:
        prepared.save(tmp_path, format="JPEG", quality=90)
        canvas_obj.drawImage(
            tmp_path,
            x,
            y,
            width=POSTER_W,
            height=POSTER_H,
            preserveAspectRatio=False,
        )
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _draw_page_number(
    canvas_obj: pdf_canvas.Canvas, page_num: int, total_pages: int
) -> None:
    canvas_obj.setFont("Helvetica", 9)
    canvas_obj.setFillColorRGB(0.5, 0.5, 0.5)
    canvas_obj.drawCentredString(PAGE_WIDTH / 2, 0.25 * inch, f"Page {page_num} of {total_pages}")


def generate_pdf(
    items: list[MediaItem],
    output_path: str,
    poster_loader: Callable[[MediaItem], Image.Image],
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> PdfResult:
    if not items:
        raise ValueError("No items supplied for PDF generation")

    output_dir = os.path.dirname(os.path.abspath(output_path))
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    canvas_obj = pdf_canvas.Canvas(output_path, pagesize=(PAGE_WIDTH, PAGE_HEIGHT))
    total_pages = math.ceil(len(items) / 6)
    processed = 0

    for page_num, chunk in enumerate(chunks_of(items, 6), start=1):
        for index, item in enumerate(chunk):
            col, row = index % 3, index // 3
            x, y = get_xy(col, row)
            image = poster_loader(item)
            _draw_poster(canvas_obj, image, x, y)
            processed += 1
            if progress_callback is not None:
                progress_callback(processed, len(items))
        _draw_page_number(canvas_obj, page_num, total_pages)
        canvas_obj.showPage()

    canvas_obj.save()
    return PdfResult(
        output_path=os.path.abspath(output_path),
        total_items=len(items),
        total_pages=total_pages,
    )
