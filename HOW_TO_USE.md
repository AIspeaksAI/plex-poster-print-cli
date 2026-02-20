# Step-by-Step Guide: Plex Poster PDF Generator

## 1. Open a terminal in your Plex backup folder

Use the folder that contains:

- `Metadata/`
- `Plug-in Support/Databases/com.plexapp.plugins.library.db`
- `plex_poster_pdf.py`

## 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

Optional (for tests):

```bash
python -m pip install -r requirements-dev.txt
```

## 3. Generate a PDF for a library + rating

Run with exact library name and exact rating string:

```bash
python plex_poster_pdf.py --library "Movies" --rating "3"
```

Select grid mode explicitly (optional; default is `3x2`):

```bash
python plex_poster_pdf.py --library "Movies" --rating "3" --grid 3x2
python plex_poster_pdf.py --library "Movies" --rating "3" --grid 3x3
```

More examples:

```bash
python plex_poster_pdf.py --library "Movies" --rating "4"
python plex_poster_pdf.py --library "Movies" --rating "5"
python plex_poster_pdf.py --library "TV Shows" --rating "3"
python plex_poster_pdf.py --library "TV Shows" --rating "4"
python plex_poster_pdf.py --library "TV Shows" --rating "5"
```

Default filename format when `--output` is not provided:

`output_{library}_{rating}_{grid}.pdf`

## 4. Choose a custom output filename (optional)

```bash
python plex_poster_pdf.py --library "TV Shows" --rating "5" --output "tvshows_r5.pdf"
```

## 5. Disable auto-open (optional)

```bash
python plex_poster_pdf.py --library "Movies" --rating "3" --no-open
```

## 6. Understand common outcomes

- If library does not exist: exits with code `1` and prints available libraries.
- If no matches for rating: prints warning, exits `0`, and does not create a PDF.
- If poster is missing/corrupt: uses a generated placeholder poster.

## 7. Dev/Test safety behavior

By default, the tool only allows Plex roots inside your current workspace backup.

If you must target an external Plex root, pass both flags:

```bash
python plex_poster_pdf.py --library "Movies" --rating "3" --plex-root "C:\\path\\to\\plex" --allow-external-plex-root
```

## 8. Run automated tests

```bash
python -m pytest -q
```

This includes:

- Unit tests for path resolution, DB querying, poster resolution, and PDF layout.
- Integration tests for:
  - `Movies` with ratings `3`, `4`, `5`
  - `TV Shows` with ratings `3`, `4`, `5`
