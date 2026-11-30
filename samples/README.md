# Sample uploads

Files for trying the document upload by hand (F-004). Upload them via the "Documents" section
of the running app.

## `valid/` – should upload (201)
| File | What it shows |
|---|---|
| `sourdough-notes.md` | Markdown with headings, a table and a numbered list |
| `team-meeting-2026-11-24.txt` | Plain-text notes with decisions and dates |
| `reading-list.md` | Short notes and a quote |
| `unicode-with-bom.txt` | Non-ASCII text; starts with a UTF-8 BOM, which the backend strips |

## `invalid/` – one file per error case
| File | Expected |
|---|---|
| `sourdough-copy.md` | `409` – same bytes as `valid/sourdough-notes.md` (upload that first) |
| `report.pdf` | `415` – not `.txt` / `.md` (pick "All files" in the file dialog) |
| `too-large.txt` | `413` – 1.1 MB, above the 1 MiB limit |
| `empty.txt` | `422` – empty file |
| `latin1-encoded.txt` | `422` – cp1252 bytes, not valid UTF-8 |
| `nul-byte.txt` | `422` – contains a NUL byte |

These files depend on their exact bytes, so `.gitattributes` turns off line-ending conversion
for `samples/`. Don't re-save them in an editor.
