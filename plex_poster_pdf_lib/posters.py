import glob
import hashlib
import os
import sys
from urllib.parse import urlparse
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


def _all_poster_dirs(bundle_root: str) -> list[str]:
    priority = [
        os.path.join(bundle_root, "Uploads", "posters"),
        os.path.join(bundle_root, "_stored", "posters"),
    ]
    for folder in sorted(glob.glob(os.path.join(bundle_root, "*", "posters"))):
        if folder not in priority:
            priority.append(folder)
    return priority


def _selected_poster_dirs(bundle_root: str, user_thumb_url: str) -> list[str]:
    scheme = urlparse(user_thumb_url).scheme
    if scheme == "upload":
        return [os.path.join(bundle_root, "Uploads", "posters")]
    if scheme == "metadata":
        dirs = [os.path.join(bundle_root, "_stored", "posters")]
        for folder in sorted(glob.glob(os.path.join(bundle_root, "*", "posters"))):
            if folder not in dirs:
                dirs.append(folder)
        return dirs
    return _all_poster_dirs(bundle_root)


def _selected_basename(user_thumb_url: str) -> str:
    return os.path.basename(urlparse(user_thumb_url).path)


def _iter_folder_files(folder: str) -> Iterable[str]:
    if not os.path.isdir(folder):
        return
    for path in glob.glob(os.path.join(folder, "*")):
        if os.path.isfile(path):
            yield path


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


def _fallback_rank(path: str, section_type: int, dir_rank: int) -> tuple[int, int, int, str]:
    name = os.path.basename(path).lower()
    preferred_marker = ".series_" if section_type == 2 else ".movie_"
    preferred_penalty = 0 if preferred_marker in name else 1
    entity_penalty = 1 if ("season" in name or "episode" in name) else 0
    return preferred_penalty, entity_penalty, dir_rank, os.path.basename(path)


def _find_selected_poster(bundle_root: str, user_thumb_url: str) -> Optional[str]:
    wanted = _selected_basename(user_thumb_url)
    if not wanted:
        return None
    for folder in _selected_poster_dirs(bundle_root, user_thumb_url):
        for file_path in _iter_folder_files(folder):
            if os.path.basename(file_path) == wanted:
                return file_path
    return None


def _find_fallback_poster(bundle_root: str, section_type: int) -> Optional[str]:
    candidates: list[tuple[tuple[int, int, int, str], str]] = []
    for dir_rank, folder in enumerate(_all_poster_dirs(bundle_root)):
        for file_path in _iter_folder_files(folder):
            candidates.append((_fallback_rank(file_path, section_type, dir_rank), file_path))
    if not candidates:
        return None
    candidates.sort(key=lambda row: row[0])
    for _, file_path in candidates:
        if _open_verified_image(file_path) is not None:
            return file_path
    return None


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

        if item.user_thumb_url:
            selected_path = _find_selected_poster(bundle_root, item.user_thumb_url)
            if selected_path:
                selected_image = _open_verified_image(selected_path)
                if selected_image is not None:
                    return selected_image
                print(
                    f'WARN: Selected poster unreadable for "{item.title}" '
                    f'({item.user_thumb_url}) - using fallback',
                    file=err,
                )
            else:
                print(
                    f'WARN: Selected poster missing for "{item.title}" '
                    f'({item.user_thumb_url}) - using fallback',
                    file=err,
                )

        fallback_path = _find_fallback_poster(bundle_root, item.section_type)
        if fallback_path:
            fallback_image = _open_verified_image(fallback_path)
            if fallback_image is not None:
                return fallback_image

    print(f'WARN: No poster found for "{item.title}" - using placeholder', file=err)
    return create_placeholder_image(item.title)
