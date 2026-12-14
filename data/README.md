# Receipt data

Everyday labeling, OCR and model evaluation all read **`data/images/`**, which has **154 RGB JPGs**.

The existing self-collected PDF is at `data/testset.pdf`. The OCR entry point is
`notebooks/03_paddleocr_layoutlmv3_colab.ipynb` or `scripts/run_receipt_ocr.py`;
predictions are saved to `runs/` in the repository, separate from the original files, and must not be used directly as human ground truth.
The current files are ignored; whether files from older versions are still in the Git history is a separate matter, and the commit history was not changed.

## Image conventions

- Photos use the confirmed crops; they were only moved and given the `photo_` prefix, without recompression.
- Each PDF page holds a single receipt image, extracted at its embedded resolution without the white page margins. The receipt content was not rescaled, cropped or redrawn.
- Both batches are `.jpg`, RGB, JPEG quality=95, without chroma subsampling. Each keeps its own pixel size and aspect ratio; long narrow receipts are not stretched to a fixed size.
- PDF page **52 is identical to page 51**, and both map to `pdf_page_051.jpg`; the source manifest keeps records for both pages.
- Only PDF pages with identical pixels were merged. Different photos, reprints or payment copies of the same physical receipt are kept, and grouping by physical receipt is not done yet. When splitting into training, validation and test sets, the same physical receipt must stay in one split.
- Fading, creases, occlusion and parts outside the frame in the original photos are kept. This directory does not yet contain manual field labels.

## Sources and reproduction

In `metadata`, `source` paths are relative to the repository root and `output` paths are relative to `data/images/`. The four crop corners are ordered top-left, top-right, bottom-right, bottom-left, and the coordinates are based on the original size after EXIF rotation.

- `scripts/crop_test_receipts.py`: does the former JPEG conversion in memory directly from HEIC, then exports the crops using the saved coordinates. Requires numpy, opencv-python, Pillow and pillow-heif. `--analyze` detects the borders again and writes check images to `tmp/receipt_review/`; `--export` exports from the existing manifest and no longer creates an extra PDF or previews.
- `scripts/extract_receipt_pdf.py`: extracts JPGs from the original PDF and merges fully identical pages. Requires Pillow and pypdf. It refuses to overwrite existing target files.

Uncropped intermediate JPGs, border check images, before/after comparisons, PDF page renders, the repeated merged PDF export and empty intermediate directories were removed. The original HEIC files, source PDF, final images and source manifest are kept.

Data in this directory is ignored by `.gitignore` by default; 103 HEIC files are already tracked by Git on the current data branch, and ignore rules do not affect tracked files. No data was committed or pushed this time.
