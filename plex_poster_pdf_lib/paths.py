import os
from typing import Optional

from .models import PlexPaths


DB_RELATIVE_PATH = os.path.join(
    "Plug-in Support", "Databases", "com.plexapp.plugins.library.db"
)


class PathResolutionError(RuntimeError):
    pass


def _is_within(child_path: str, parent_path: str) -> bool:
    child = os.path.abspath(child_path)
    parent = os.path.abspath(parent_path)
    try:
        return os.path.commonpath([child, parent]) == parent
    except ValueError:
        return False


def _candidate_has_layout(root_path: str) -> bool:
    metadata_root = os.path.join(root_path, "Metadata")
    db_path = os.path.join(root_path, DB_RELATIVE_PATH)
    return os.path.isdir(metadata_root) and os.path.isfile(db_path)


def resolve_plex_paths(
    cwd: Optional[str] = None,
    plex_root: Optional[str] = None,
    allow_external: bool = False,
) -> PlexPaths:
    workspace = os.path.abspath(cwd or os.getcwd())

    if plex_root:
        candidates = [os.path.abspath(plex_root)]
    else:
        candidates = [
            workspace,
            os.path.join(workspace, "Plex Media Server"),
        ]

    chosen = ""
    for candidate in candidates:
        if _candidate_has_layout(candidate):
            chosen = candidate
            break

    if not chosen:
        if plex_root:
            explicit = os.path.abspath(plex_root)
            expected_db = os.path.join(explicit, DB_RELATIVE_PATH)
            raise PathResolutionError(
                "Error: Plex root not found or incomplete at "
                f'"{explicit}". Expected "Metadata" and "{expected_db}".'
            )
        checked = ", ".join(f'"{c}"' for c in candidates)
        raise PathResolutionError(
            "Error: Could not locate Plex data root. Checked: "
            f"{checked}. Expected a valid Plex backup layout."
        )

    if not allow_external and not _is_within(chosen, workspace):
        raise PathResolutionError(
            'Error: Refusing Plex root outside workspace: '
            f'"{chosen}". Use --allow-external-plex-root to override.'
        )

    db_path = os.path.join(chosen, DB_RELATIVE_PATH)
    metadata_root = os.path.join(chosen, "Metadata")
    return PlexPaths(
        root=os.path.abspath(chosen),
        db_path=os.path.abspath(db_path),
        metadata_root=os.path.abspath(metadata_root),
    )
