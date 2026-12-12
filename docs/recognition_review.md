# Receipt recognition review — 2026-12-12

## What changed

The API retains every LayoutLMv3 token in `raw_fields`, including O, and the complete adapted OCR output in `raw_ocr` (lines, scores, native geometry and rejected/unpositioned words). `recognition_candidates` supplies every positioned field word and full OCR line for the viewer. Unpositioned words remain in raw OCR; their full line is available instead of inventing a word box.

Review offers three layers: all predicted words, all OCR lines and editable receipt fields. Users can filter labels, inspect scores/text, choose a destination and apply a candidate value. A full OCR line can supply a name/date. Original predictions survive edits and browser saves. Excluded service, footer and free-option candidates remain inspectable and can be restored as items.

Metadata proposals prefer the top multi-line merchant heading and exclude contact/payment branding. Dates tolerate missing spaces and attached times. Summary labels and row geometry, including estimated text slope, take precedence over conflicting model labels. Tips, service fees and positive discounts have separate editable fields. Both subtotal/discount conventions are supported. A clearly read quantity of 1 permits a reviewable unit/line-price proposal without multiplication; other ambiguous quantities remain unresolved.

## Development comparison

Three existing development receipts were processed with four deterministic preparations and identical OCR/LayoutLMv3 weights. These are **not unseen final evaluation data**. Mean OCR line scores are diagnostics, **not accuracy**, and do not automatically select a variant.

| Input | Original | Contrast | White margin | Enlargement |
| --- | --- | --- | --- | --- |
| Page 005 restaurant: item amount | Unknown; OCR reads $75.99 and quantity 7 | $15.99; OCR reads quantity 1 | $15.99 | Unknown; quantity still ambiguous |
| Page 001 order ticket: date | Missing | Missing | 2026-08-05 | Missing |
| Page 001 order ticket: total | $3.95 | $3.95 | $3.95 | $3.95 |
| Page 002 recreation store: two item amounts | $2.00, $3.00 | $2.00, $3.00 | Unknown, $3.00 | $2.00, $3.00 |

| Input | Original mean score | Contrast | White margin | Enlargement |
| --- | ---: | ---: | ---: | ---: |
| Page 005 | 0.9464 | 0.9533 | 0.9639 | 0.9636 |
| Page 001 | 0.9670 | 0.9790 | 0.9630 | 0.9164 |
| Page 002 | 0.9819 | 0.9877 | 0.9671 | 0.9824 |

All four page 005 variants produce merchant + branch, date 2026-09-13, subtotal $15.99, tax $1.88, tip $2.40, service fee $2.88 and total $23.15. Service-fee `$288` is only proposed as $2.88 when the remaining printed amounts reconcile exactly; it carries a warning and retains the raw token. Contrast reads `$2.88` directly. The result contains one billable dish with Mixed / Very Spicy as options. Dish spelling still needs review.

Page 001 prints an order total without a separate item price/subtotal/tax, so these amounts are not inferred from the total. Some customer/service text remains uncertain and requires manual cleanup. Page 002 demonstrates why adding a margin is not universally better. **Original remains the default**; the upload page lets the user choose another preparation and compare results.

Preparations: EXIF-corrected RGB original; grayscale + 1% autocontrast; white border of 15% of the shorter dimension (minimum 16 pixels); Lanczos enlargement up to 2× and a 2560-pixel longest side. Larger originals are not downscaled by the enlargement option. OCR and fields always use the exact prepared PNG shown in the viewer. Original uploads remain downloadable.

OCR models: `PP-OCRv5_mobile_det`, `en_PP-OCRv5_mobile_rec`, CPU 4 threads, detection max side 2560. Layout weights SHA-256: `df0a2f575ebded17afd750566faff8c4779d96412746e8e9de4b4c412bbc2283`. OCR + field inference took 13.29–32.19 seconds per variant, excluding initialization and classification. Assembly was refreshed from saved raw predictions after the rules were finalized; those timings measure the original model calls.

Reproduce from the repository root, using a new output directory:

```powershell
.\.venv-backend\Scripts\python.exe scripts/compare_receipt_preprocessing.py data/images/pdf_page_005.jpg data/images/pdf_page_001.jpg data/images/pdf_page_002.jpg --output runs/preprocessing_comparison_new
```

Local artifacts: `runs/preprocessing_review_20261212/comparison.json`, plus each input/profile's exact preview, OCR, field tokens and assembled receipt. Full predictions and images are ignored by Git.

## Browser verification

The actual page 005 JPG was uploaded through the web form with **Add a white margin**. Its result showed 76 field boxes, 38 OCR lines, one billable item and five separated service/option candidates. Clicking raw `$288` opened its inspector with Service fee as the linked target. The value was checked against the image and entered as 2.88. The dish name was corrected to `Soondubu Jjigae`, then the receipt was confirmed.

History displayed the confirmed $23.15 record. After refreshing the browser and reopening it, the corrected name, tip, service fee, preview and all 114 recognition candidates persisted. Raw dish tokens kept their original model spelling. Desktop and narrow layouts were inspected. This adds one real test receipt to the browser's personal history; pre-existing records were left intact.

Automated verification: 117 backend tests, 24 frontend tests, TypeScript/Vite production build, and targeted evidence regressions after the final attached-label parser adjustment. Tests cover raw-data preservation, geometry, metadata ambiguity, missing date spaces, fee/discount reconciliation, candidate assignment, restoration of excluded text, IndexedDB persistence and existing app flows.

## Limits

The trained models have not changed. OCR, field and category predictions can still be wrong. Multiple conflicting taxes/fees and amounts without a safe unique match need manual review. Old saved receipts lacking raw evidence remain intact; upload them again to obtain complete layers. Category charts use item amounts and do not distribute receipt-level tax, tip, fee or discount adjustments. These are development checks, not an end-to-end accuracy claim. No commits or pushes were made by this implementation task.
