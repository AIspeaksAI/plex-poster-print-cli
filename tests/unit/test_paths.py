import os
from pathlib import Path

import pytest

from plex_poster_pdf_lib.paths import PathResolutionError, resolve_plex_paths


def _make_fake_plex_root(root: Path) -> None:
    (root / "Metadata").mkdir(parents=True, exist_ok=True)
    db_dir = root / "Plug-in Support" / "Databases"
    db_dir.mkdir(parents=True, exist_ok=True)
    (db_dir / "com.plexapp.plugins.library.db").write_bytes(b"")


def test_resolve_plex_paths_from_cwd_layout(tmp_path: Path) -> None:
    _make_fake_plex_root(tmp_path)
    paths = resolve_plex_paths(cwd=str(tmp_path))
    assert paths.root == str(tmp_path.resolve())
    assert paths.metadata_root == str((tmp_path / "Metadata").resolve())
    assert paths.db_path.endswith(os.path.join("Plug-in Support", "Databases", "com.plexapp.plugins.library.db"))


def test_resolve_plex_paths_from_nested_layout(tmp_path: Path) -> None:
    nested = tmp_path / "Plex Media Server"
    _make_fake_plex_root(nested)
    paths = resolve_plex_paths(cwd=str(tmp_path))
    assert paths.root == str(nested.resolve())


def test_external_root_blocked_by_default(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    external = tmp_path / "external_plex"
    _make_fake_plex_root(external)

    with pytest.raises(PathResolutionError, match="outside workspace"):
        resolve_plex_paths(cwd=str(workspace), plex_root=str(external), allow_external=False)


def test_external_root_allowed_with_flag(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    external = tmp_path / "external_plex"
    _make_fake_plex_root(external)

    paths = resolve_plex_paths(cwd=str(workspace), plex_root=str(external), allow_external=True)
    assert paths.root == str(external.resolve())


def test_missing_layout_returns_error(tmp_path: Path) -> None:
    with pytest.raises(PathResolutionError, match="Could not locate Plex data root"):
        resolve_plex_paths(cwd=str(tmp_path))
