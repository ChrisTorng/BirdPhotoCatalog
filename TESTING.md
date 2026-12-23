# Initial verification

- Eight catalog/API tests: checksum deduplication after moves, offline root preservation, eBird CSV/ZIP import and checklist time matching, bilingual taxonomy, folder overrides, EXIF orientation, shared-only guest access, job lease and stale-edit protection, multi-species/count filters.
- Real HTTP worker test on CPU using the actual WingCLIP-0.3 FP32 model and torchvision Faster R-CNN detector. A public [bird photograph](https://eckerlab.org/img/example/bird.jpg) with one close bird and three distant birds yielded four boxes; the tiny birds were left unidentified. The main gull was ambiguous between candidate species, not marked as confirmed. A public [dog photograph](https://github.com/pytorch/hub/blob/master/images/dog.jpg) yielded zero bird boxes. Images and model weights are not committed.
- Chromium browser E2E: admin token sign-in, compact gallery, four bounding boxes, manual sharing, save, sign out and guest-only photo visibility; desktop and 390 px mobile layouts checked; interface language switching passed.
- Need to validate the worker on the user's actual RTX 3070 and connect to the home Windows host. Taiwan species accuracy, large-library speed, model selection and geographic/monthly priors need a representative labeled sample.

## Archive workflow verification (Windows / Python 3.15.3)

16 tests passed (9 catalog/API + 7 archive tests), including synthetic same-volume moves, no-overwrite, stale content rejection, overlapping and incomplete checklist intervals, retained SHA-256/model results after source relocation, persisted checklist links, matching-cache reuse, and owner-only archive routes. The real source was previewed and indexed without moving any original media. No GPU inference was performed in this phase.
