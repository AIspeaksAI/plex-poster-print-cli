import glob
import hashlib
import os
import sys
from typing import Iterable, Optional, TextIO

from PIL import Image, ImageDraw, ImageFont

from .models import MediaItem


PLACEHOLDER_SIZE = (1000, 1500)
PLACEHOLDER_COLOR = (58, 58, 58)
TEXT_COLOR = (255, 255, 255)


def _section_folder(section_type: int) -> str:
    if section_type == 1:
        return "Movies"
    if section_type == 2:
        return "TV Shows"
    raise ValueError(f"Unsupported section_type: {section_type}")


def compute_guid_hash(guid: str) -> str:
    return hashlib.sha1(guid.encode("utf-8")).hexdigest()


def build_bundle_root(metadata_root: str, section_type: int, bundle_hash: str) -> str:
    if not bundle_hash:
        return ""
    return os.path.join(
        metadata_root,
        _section_folder(section_type),
        bundle_hash[0],
        f"{bundle_hash[1:]}.bundle",
        "Contents",
    )


def _pick_latest_file(folder: str) -> Optional[str]:
    files = [path for path in glob.glob(os.path.join(folder, "*")) if os.path.isfile(path)]
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def _poster_dirs(bundle_root: str) -> Iterable[str]:
    priority = [
        os.path.join(bundle_root, "Uploads", "posters"),
        os.path.join(bundle_root, "_stored", "posters"),
    ]
    for folder in priority:
        yield folder
    for folder in sorted(glob.glob(os.path.join(bundle_root, "*", "posters"))):
        if folder not in priority:
            yield folder


def _open_verified_image(path: str) -> Optional[Image.Image]:
    try:
        with Image.open(path) as probe:
            probe.verify()
        with Image.open(path) as img:
            return img.copy()
    except Exception:
        return None


def _load_title_font(size: int) -> ImageFont.ImageFont:
    font_names = [
        "arial.ttf",
        "segoeui.ttf",
        "DejaVuSans.ttf",
    ]
    for font_name in font_names:
        try:
            return ImageFont.truetype(font_name, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def _wrap_text(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int
) -> list[str]:
    words = (text or "").split()
    if not words:
        return ["Untitled"]

    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def create_placeholder_image(title: str) -> Image.Image:
    image = Image.new("RGB", PLACEHOLDER_SIZE, PLACEHOLDER_COLOR)
    draw = ImageDraw.Draw(image)
    font = _load_title_font(48)
    lines = _wrap_text(draw, title, font, max_width=900)

    line_spacing = 12
    line_heights: list[int] = []
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        line_heights.append(bbox[3] - bbox[1])
    total_height = sum(line_heights) + line_spacing * max(0, len(lines) - 1)
    y = (PLACEHOLDER_SIZE[1] - total_height) // 2

    for line, height in zip(lines, line_heights):
        width = draw.textlength(line, font=font)
        x = (PLACEHOLDER_SIZE[0] - width) / 2
        draw.text((x, y), line, font=font, fill=TEXT_COLOR)
        y += height + line_spacing

    return image


def resolve_poster_image(
    item: MediaItem,
    metadata_root: str,
    stderr: Optional[TextIO] = None,
) -> Image.Image:
    err = stderr or sys.stderr

    hashes: list[str] = []
    if item.bundle_hash:
        hashes.append(item.bundle_hash)

    guid_hash = compute_guid_hash(item.guid) if item.guid else ""
    if not hashes and guid_hash:
        hashes.append(guid_hash)
    elif hashes and guid_hash:
        primary_root = build_bundle_root(metadata_root, item.section_type, hashes[0])
        if not os.path.isdir(primary_root) and guid_hash != hashes[0]:
            hashes.append(guid_hash)

    for bundle_hash in hashes:
        bundle_root = build_bundle_root(metadata_root, item.section_type, bundle_hash)
        if not bundle_root or not os.path.isdir(bundle_root):
            continue
        for folder in _poster_dirs(bundle_root):
            latest = _pick_latest_file(folder)
            if not latest:
                continue
            image = _open_verified_image(latest)
            if image is not None:
                return image

    print(f'WARN: No poster found for "{item.title}" - using placeholder', file=err)
    return create_placeholder_image(item.title)
