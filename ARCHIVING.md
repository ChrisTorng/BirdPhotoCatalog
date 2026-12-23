# Archive workflow

The archive operation is separate from AI bird recognition. A photograph belongs to a birding outing only when its original EXIF capture time falls in one explicitly recorded checklist interval. Bird presence and species classification are separate later steps.

## Preview
- **Source:** a registered Pictures root. New camera imports use `Pictures/ToArchive/YYYY-MM-DD/`; legacy mode reads only exact date-named root folders in the selected year, not descriptive names, other year folders, or existing archives.
- **Proposed destinations:** `Pictures/<year> eBird/Bird/YYYY-MM-DD/` for matched birding; `Pictures/ManualReview/<year>/YYYY-MM-DD/` for confirmed unmatched. Nested relative paths and filenames are retained. Uncertain rows remain in the original folder.
- Import a recent eBird personal CSV or interval JSON snapshot using the archive admin page. A snapshot can include `coverage_dates` (to prevent guessing outside its verified period) and `checklists` rows of `[id,date,time,duration,location]`. The private dashboard interval export is not bundled or published.
- Generate a preview and review the sortable per-date rows. The preview writes only report files and catalog metadata, never changes original media. It updates previously moved photo paths when content identity is verified; same checksum retains existing results and edits. The interval snapshot, verified per-date matches, and path-to-checklist references are stored in SQLite. The pairing cache is reused only for an unchanged checksum, EXIF time, folder date, and relevant interval fingerprint.
- Missing original capture time, ambiguous/overlapping intervals (including a possibly overlapping incomplete checklist), uncovered dates, unsupported media and conflicts are flagged for review. A missing duration is not treated as zero. No bird-name inference is used.

## Move after review
The Archive admin page requires the reviewed preview checksum, explicit selection, and typed confirmation. It moves on Windows only, on the same volume, using a no-overwrite rename. Changed sources, mismatched hashes or checklist links, destination collisions and missing sources are skipped. No source directory is removed. A move journal records intent, moved, indexed, errors and index-reconciliation failures; if a move succeeds but index update fails, the tool reports it separately rather than retrying or hiding it.

CLI preview and dry-run (no real moves):

```powershell
python archive_preview.py --source "D:\Pictures\ToArchive" --target "D:\Pictures\2026 eBird" --year 2026 --checklists "D:\private\checklists.csv" --catalog "D:\BirdPhotoCatalogData\catalog.sqlite3" --out "D:\BirdPhotoCatalogData\archive-previews\new-preview"
python archive_apply.py --plan "D:\BirdPhotoCatalogData\archive-previews\new-preview\archive-plan.json" --pictures "D:\Pictures" --year 2026 --mode inbox --catalog "D:\BirdPhotoCatalogData\catalog.sqlite3"
```

A real CLI move additionally requires `--execute`, the exact `--confirm-sha256` displayed by dry-run and `--selection matched|unmatched|both`. A new preview must be reviewed before each operation. Do not expose this service outside your trusted network. The current interval snapshot contains timing data, not species observations; import complete eBird records before the separate species-ID phase.
