# Plex Poster PDF Generator

Python CLI that reads a local Plex backup, filters items by exact library name and content rating, and generates a print-ready poster PDF in either `3x2` or `3x3` grid mode.

## What It Does

- Reads Plex DB in read-only mode.
- Validates library name exactly.
- Filters by exact `content_rating`.
- Resolves poster images from Plex metadata bundles.
- Uses a placeholder image if a poster is missing/corrupt.
- Generates a paginated PDF and opens it automatically on Windows.

## Project Files

- `plex_poster_pdf.py`: CLI entrypoint.
- `plex_poster_pdf_lib/`: app modules.
- `tests/`: unit + integration tests.
- `requirements.txt`: runtime dependencies.
- `requirements-dev.txt`: test dependencies.
- `HOW_TO_USE.md`: step-by-step usage guide.

## Requirements

- Python 3.9+
- Windows (for auto-open via `os.startfile`)
- Local Plex backup data available in:
  - current working directory, or
  - `./Plex Media Server`

Expected DB path:

`Plug-in Support/Databases/com.plexapp.plugins.library.db`

## Install

```bash
python -m pip install -r requirements.txt
```

For development/testing:

```bash
python -m pip install -r requirements-dev.txt
```

## Basic Usage

```bash
python plex_poster_pdf.py --library "Movies" --rating "3"
```

Choose grid mode:

```bash
python plex_poster_pdf.py --library "Movies" --rating "3" --grid 3x2
python plex_poster_pdf.py --library "Movies" --rating "3" --grid 3x3
```

Optional output path:

```bash
python plex_poster_pdf.py --library "TV Shows" --rating "5" --output "tvshows_rating5.pdf"
```

Skip auto-open:

```bash
python plex_poster_pdf.py --library "Movies" --rating "4" --no-open
```

Default output filename format:

`output_{library}_{rating}_{grid}.pdf`

## Safety Guard (Dev/Test)

By default, Plex root resolution is restricted to the current workspace backup. External roots are blocked unless explicitly allowed:

```bash
python plex_poster_pdf.py --library "Movies" --rating "3" --plex-root "C:\\path\\to\\plex" --allow-external-plex-root
```

## Run Tests

```bash
python -m pytest -q
```
