# Bird Photo Catalog

![Project preview](docs/project-preview.webp)

Demonstration data. Bird photographs: U.S. Fish and Wildlife Service (public domain), via Wikimedia Commons: [house sparrow 1](https://commons.wikimedia.org/wiki/File:House_sparrow_(53616704931).jpg), [house sparrow 2](https://commons.wikimedia.org/wiki/File:House_sparrow_(53617045114).jpg), [house sparrow 3](https://commons.wikimedia.org/wiki/File:House_sparrow_(53615834727).jpg), [cardinal 1](https://commons.wikimedia.org/wiki/File:Northern_cardinal_(33300622800).jpg), [cardinal 2](https://commons.wikimedia.org/wiki/File:Northern_cardinal_(49984793468).jpg), [mourning dove](https://commons.wikimedia.org/wiki/File:Mourning_Dove_1.jpg).

A local-first photo library with English and Traditional Chinese interfaces, independent bird-name language preferences, eBird checklist matching, and optional GPU-assisted bird identification. Keep original photos and one SQLite database on a Windows PC; use a GPU laptop as an inference worker. Family members can browse in read-only mode without editing or seeing original file paths.

## Server (Windows)

Requires Python 3.12 or later (server verified on Windows Python 3.15.3). In PowerShell:

```powershell
git clone https://github.com/ChrisTorng/BirdPhotoCatalog.git
cd BirdPhotoCatalog
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py --data D:\BirdPhotoCatalogData
```

Open http://127.0.0.1:8765 and sign in with the admin token printed in the server console. Add one or more photo roots under **Manage**, then scan recursively. The originals are read-only; exact duplicates are linked by SHA-256, preserving recognition and manual edits if files move or are renamed. Recompressed photos are not treated as identical. Keep the live database outside OneDrive; back up the data folder with the server stopped (or use SQLite's online backup API). Thumbnails are rebuildable.

To access the same site from another PC or phone on your home network, use:

```powershell
.\.venv\Scripts\python.exe server.py --data D:\BirdPhotoCatalogData --host 0.0.0.0 --allow-host YOUR-PC --allow-host 192.168.1.100
```

Replace the host name and IP with the actual values. Allow TCP 8765 only on the intended private subnet in Windows Firewall. Browse to `http://YOUR-PC:8765`. Do not expose this service through internet port forwarding. HTTP does not encrypt photos or tokens; use HTTPS (`--ssl-certfile` / `--ssl-keyfile`) or existing Tailscale over untrusted networks. Family view is read-only. Start with `--family-all` only on a trusted private LAN if every device there may browse all indexed photos. Without the flag, only previously shared photos are visible. Original files, administrative controls and private checklist details remain owner-only.

SMB is optional: the server reads its local drive and the GPU worker retrieves jobs through the API. It can also scan authenticated read-only UNC shares using SMB 2/3, when configured.

## NVIDIA CUDA GPU worker

Use the same checkout on the NVIDIA GPU computer; no need to copy SQLite or photos. Install compatible CUDA-enabled PyTorch and torchvision using the [official PyTorch installer selector](https://pytorch.org/get-started/locally/). Check [ONNX Runtime CUDA/cuDNN compatibility](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html).

```powershell
py -3.12 -m venv .venv-gpu
# Run the official PyTorch CUDA installation command using .\.venv-gpu\Scripts\python.exe -m pip
.\.venv-gpu\Scripts\python.exe -m pip install -r requirements-worker.txt
.\.venv-gpu\Scripts\python.exe worker.py --download-models
.\.venv-gpu\Scripts\python.exe worker.py --server http://YOUR-PC:8765 --device cuda
```

Enter the worker token (not the admin token). Select **Identify page** or **Identify all pending** in the browser. The worker downloads each original, verifies its checksum, runs inference locally, then returns boxes and candidate species. Interrupted jobs can be reclaimed; manual corrections always take precedence. CUDA startup fails explicitly if unavailable. For a CPU-only test, install CPU PyTorch/torchvision and `onnxruntime` instead of `onnxruntime-gpu`, then use `--device cpu`.

## eBird and bird names

- Import the personal CSV/ZIP from [Download My Data](https://ebird.org/downloadMyData). Re-imports replace observations for the included Submission IDs without duplicating checklists.
- Import both [Chinese taxonomy](https://api.ebird.org/v2/ref/taxonomy/ebird?fmt=csv&locale=zh) and [English taxonomy](https://api.ebird.org/v2/ref/taxonomy/ebird?fmt=csv&locale=en). The library includes the [eBirdScripts aliases](https://github.com/ChrisTorng/eBirdScripts/blob/main/counter/aliases.mjs). Name preference is independent of interface language.
- EXIF capture time is preferred; folder date is the fallback. Match checklists by date, confirmed location aliases and checklist time. Ambiguous matches remain manual. Explicit folder species take precedence over the selected checklist; strong outside-list visual disagreements are flagged for review only.
- A checklist is a candidate list, not evidence that each species appears in a particular photo. Out-of-list suggestions are flagged; distant/ambiguous detections may remain unidentified. No automatic edits to eBird.
- Public API keys do not authorize personal historical data access. Import the official personal export or an owner-provided eBirdDashboard snapshot locally with `python dashboard_import.py --data PATH snapshot.json`. No eBird password is required. Snapshot imports are manual; public hotspot occurrence history is not yet automatically incorporated. The personal checklist controls preselection, not raw visual scores. The model stores the global top ten alongside up to ten checklist candidates, sorted by unchanged similarity. When a checklist is matched, the detail view shows checklist candidates plus only global alternatives scoring higher than the best checklist candidate; raw scores remain intact. Large disagreements are flagged for review; blurry or weak detections remain unknown; close checklist matches preselect the highest-ranked candidate and stay marked for review. Bird names use official eBird Traditional Chinese or English taxonomy and the selected abbreviation mode. The gallery groups photos by checklist interval, lists unique recognized species in photo order, and shows remaining checklist species in parentheses. Brightness adjustments are stored per photo independently of species confirmation, without changing the original file. Draw or remove bird rectangles, then identify the remaining unlabelled rectangles directly; existing labels are preserved. A manually selected checklist species does not require a model score.

## Archive workflow

Open **Archive** as an administrator. From the Pictures root, select **ToArchive (new imports)** or **Root pure YYYY-MM-DD folders** for legacy imports. Each individual original capture timestamp is compared with complete eBird checklist intervals. Preview first; ambiguous, overlapping, missing-duration or unsupported items stay in place. Explicitly confirmed matches are proposed under `<year> eBird/Bird/<date-folder>`; confirmed unmatched items under `ManualReview/<year>/<date-folder>`. Existing descriptive folders and older year trees are not traversed. The tool preserves checksum identity, existing model results, checklist linkage and updates indexed paths after a verified move. It does not overwrite or remove source folders. See [archive workflow](ARCHIVING.md).

## Browsing and review

Folder tree, compact paginated photo grid, lazy thumbnail loading, capture-date order, date/location filters, any/all selected species, family/genus, minimum number of bird boxes, unknown-species filter, manual box editing and sharing. JPEG, PNG, WebP, TIFF and BMP are supported; RAW/HEIC are not yet supported. Counts are detected or manually reviewed boxes, not guaranteed counts of every visible bird. Folder, filters, page and open photo are restored from the URL; filters start collapsed. In the gallery, use arrows or Tab/Shift+Tab to navigate, Space to select and Enter to open. In detail, arrows/PageUp/PageDown navigate and Ctrl+Enter confirms and advances (returning to the gallery after the last photo). Number keys select bird boxes and Delete removes the selected detection, not the photo. Click a box to zoom into it; zoom and pan up to the native image resolution as the owner. Neighboring previews are prefetched with a bounded cache; recognition updates existing cards rather than recreating the grid. Select photos for batch identification or confirmation; batch confirmation only accepts completed, non-blurry, fully identified, unchanged results.

## Models and licensing

- [WingCLIP-0.3](https://huggingface.co/johnlian/WingCLIP-0.3), pinned FP32 ONNX export and label matrix. Model weights are **CC BY-NC 4.0** (non-commercial); not redistributed in this repository. The published benchmark is North America-focused, not a Taiwan accuracy guarantee.
- [torchvision Faster R-CNN ResNet50 FPN v2](https://pytorch.org/vision/stable/models/generated/torchvision.models.detection.fasterrcnn_resnet50_fpn_v2.html), COCO bird detector with overlapping tiles and duplicate suppression. Small birds may be missed; cosine similarity is not a calibrated probability.
- Original application code is MIT. Model weights, third-party taxonomy and photographs retain their own rights. No paid API, cloud deployment, CI artifacts, or photo upload to a model provider.

## Tests

```sh
python -m unittest discover -s tests -v
```

See [test report](TESTING.md) for verification and remaining hardware checks.

Photo management: on the owner gallery, select or deselect photos (possible blur candidates are preselected for review; no detected birds is a separate informational badge), then confirm Move to trash. Originals are moved only to a recoverable photo-trash directory under catalog data, with a per-file recovery manifest. Multiple indexed copies and modified files are refused. No automatic deletion. Re-identify older results to use the updated detector and blur suggestions.
