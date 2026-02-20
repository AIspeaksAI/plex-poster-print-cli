import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from plex_poster_pdf_lib.paths import PathResolutionError, resolve_plex_paths


@pytest.fixture(scope="session")
def real_backup_paths():
    try:
        return resolve_plex_paths(cwd=os.getcwd(), allow_external=False)
    except PathResolutionError as exc:
        pytest.skip(f"Real Plex backup not available in this workspace: {exc}")
