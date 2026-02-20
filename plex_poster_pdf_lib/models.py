from dataclasses import dataclass


@dataclass(frozen=True)
class PlexPaths:
    root: str
    db_path: str
    metadata_root: str


@dataclass(frozen=True)
class MediaItem:
    id: int
    title: str
    title_sort: str
    content_rating: str
    bundle_hash: str
    guid: str
    user_thumb_url: str
    section_type: int


@dataclass(frozen=True)
class PdfResult:
    output_path: str
    total_items: int
    total_pages: int
