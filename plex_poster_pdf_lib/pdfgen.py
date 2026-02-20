import math
import os
import tempfile
from dataclasses import dataclass
from collections.abc import Callable, Iterable
from typing import Optional

from PIL import Image
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas as pdf_canvas

from .models import MediaItem, PdfResult


PAGE_WIDTH = 8.5 * inch
PAGE_HEIGHT = 11.0 * inch
MARGIN = 0.5 * inch
H_GUTTER = 0.1 * inch
V_GUTTER = 0.1 * inch


@dataclass(frozen=True)
class GridLayout:
    mode: str
    cols: int
    rows: int
    poster_w: float
    poster_h: float
    h_gutter: float
    v_gutter: float
    x_offset: float
    top_offset: float

    @property
    def posters_per_page(self) -> int:
        return self.cols * self.rows


def get_grid_layout(mode: str) -> GridLayout:
    printable_w = PAGE_WIDTH - (2 * MARGIN)
    printable_h = PAGE_HEIGHT - (2 * MARGIN)

    if mode == "3x2":
        poster_w = 2.43 * inch
        poster_h = 3.65 * inch
        return GridLayout(
            mode=mode,
            cols=3,
            rows=2,
            poster_w=poster_w,
            poster_h=poster_h,
            h_gutter=H_GUTTER,
            v_gutter=V_GUTTER,
            # Preserve historical 3x2 placement exactly.
            x_offset=0.0,
            top_offset=1.30 * inch,
        )

    if mode == "3x3":
        cols = 3
        rows = 3
        ratio_w = 2.0
        ratio_h = 3.0

        max_w = (printable_w - ((cols - 1) * H_GUTTER)) / cols
        max_h = (printable_h - ((rows - 1) * V_GUTTER)) / rows

        # Preserve 2:3 poster ratio while fitting both width and height constraints.
        candidate_w_from_h = max_h * (ratio_w / ratio_h)
        poster_w = min(max_w, candidate_w_from_h)
        poster_h = poster_w * (ratio_h / ratio_w)
        if poster_h > max_h:
            poster_h = max_h
            poster_w = poster_h * (ratio_w / ratio_h)

        grid_w = (cols * poster_w) + ((cols - 1) * H_GUTTER)
        grid_h = (rows * poster_h) + ((rows - 1) * V_GUTTER)

        return GridLayout(
            mode=mode,
            cols=cols,
            rows=rows,
            poster_w=poster_w,
            poster_h=poster_h,
            h_gutter=H_GUTTER,
            v_gutter=V_GUTTER,
            x_offset=(printable_w - grid_w) / 2,
            top_offset=(printable_h - grid_h) / 2,
        )

    raise ValueError(f"Unsupported grid mode: {mode}")


def chunks_of(items: list[MediaItem], chunk_size: int) -> Iterable[list[MediaItem]]:
    for start in range(0, len(items), chunk_size):
        yield items[start : start + chunk_size]


def get_xy(col: int, row: int, layout: Optional[GridLayout] = None) -> tuple[float, float]:
    active = layout or get_grid_layout("3x2")
    x = MARGIN + active.x_offset + col * (active.poster_w + active.h_gutter)
    y = PAGE_HEIGHT - MARGIN - active.top_offset - (row + 1) * active.poster_h - row * active.v_gutter
    return x, y


def _prepare_image(image: Image.Image) -> Image.Image:
    prepared = image.resize((1000, 1500), Image.LANCZOS)
    if prepared.mode != "RGB":
        prepared = prepared.convert("RGB")
    return prepared


def _draw_poster(
    canvas_obj: pdf_canvas.Canvas,
    image: Image.Image,
    x: float,
    y: float,
    layout: GridLayout,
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
            width=layout.poster_w,
            height=layout.poster_h,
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
    grid_mode: str = "3x2",
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> PdfResult:
    if not items:
        raise ValueError("No items supplied for PDF generation")

    output_dir = os.path.dirname(os.path.abspath(output_path))
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    layout = get_grid_layout(grid_mode)
    canvas_obj = pdf_canvas.Canvas(output_path, pagesize=(PAGE_WIDTH, PAGE_HEIGHT))
    total_pages = math.ceil(len(items) / layout.posters_per_page)
    processed = 0

    for page_num, chunk in enumerate(chunks_of(items, layout.posters_per_page), start=1):
        for index, item in enumerate(chunk):
            col, row = index % layout.cols, index // layout.cols
            x, y = get_xy(col, row, layout=layout)
            image = poster_loader(item)
            _draw_poster(canvas_obj, image, x, y, layout)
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
