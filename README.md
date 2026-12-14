# Snap-and-Track

CS 441 receipt recognition project. LayoutLMv3 identifies receipt fields, and DistilBERT assigns item lines to 12 categories. Both models have been fine-tuned on public data. The web inference backend connects PaddleOCR → LayoutLMv3 → conservative amount pairing → DistilBERT and returns predictions that the user can check; end-to-end performance still needs to be evaluated.

## Web frontend

The English single-user frontend is in [`frontend/`](frontend/README.md). It covers upload, review and editing, spending statistics and history; it has no model introduction page.
Run: `cd frontend` → `npm ci` → `npm run dev`.
It supports a separate sample workspace, local manual entry, real recognition, persistent browser storage and statistics over confirmed amounts. Real recognition requires starting the backend below and setting the frontend environment variable.
See [`docs/frontend_requirements.md`](docs/frontend_requirements.md) for the requirements analysis, backend dependencies and data contract.

## Web inference backend

See [`docs/backend.md`](docs/backend.md) for installation, model paths and the API. With the dependencies installed, start it from the repository root:

```powershell
.\.venv-backend\Scripts\python.exe -m uvicorn receipt_api:app --app-dir src --host 127.0.0.1 --port 8000
```

Set `VITE_API_BASE_URL=http://127.0.0.1:8000` in `frontend/.env.local`, then restart Vite. The backend makes the real predictions; edited history is still stored in the browser's IndexedDB, so no separate database service is needed. Differences in category boundaries of the local v1.1 classifier trigger a review notice, and the original predictions are kept.

The web app now supports the new N01–N12 categories from the classification branch and the brand/store context post-processing. Old history records keep their original categories and are shown separately in the statistics. This machine only has the v1.1 classifier weights; the experiment reports on the v5/v7 branches do not include runnable weights, so the app currently runs in legacy-model compatibility mode. Adding a new safetensors model export enables the new inference automatically; see [`docs/backend.md`](docs/backend.md) for the paths and acceptance notes.

See [`docs/web_handoff.md`](docs/web_handoff.md) for how to start this integration, the manual acceptance steps and the results on real receipts.

## File locations

```text
Snap-and-Track/
├── notebooks/01_train_layoutlmv3_colab.ipynb  # The only Colab training entry point
├── notebooks/03_paddleocr_layoutlmv3_colab.ipynb # OCR and field inference on real receipts (self-contained)
├── src/receipt_layoutlmv3.py                 # Data conversion, metrics and inference code
├── src/receipt_ocr.py                        # PDF/images, PaddleOCR word boxes, model loading and result export
├── scripts/run_receipt_ocr.py                # Local OCR inference entry point
├── scripts/build_ocr_notebook.py             # Builds the self-contained OCR notebook
├── requirements-ocr.txt                     # Pinned CPU OCR / Transformers dependencies
├── scripts/build_layoutlmv3_notebook.py      # Embeds the source code in the training notebook
├── scripts/classification/                  # Item classification: data building, relabeling, tokenization, training and plots
├── docs/item_labeling_guidelines.md          # C01–C12 labeling guidelines
├── results/distilbert_items_v1/              # First classification experiment and label review
├── results/distilbert_items_v1_1/            # Updated classification experiment, baseline comparison and curves
├── tests/test_layoutlmv3_pipeline.py         # Offline checks
├── results/layoutlmv3_v3/                    # Executed notebook, real metrics and charts
├── docs/project_proposal.docx               # Project proposal
├── models/                                 # Local model ZIPs; weights are not in Git
├── data/raw/                               # Later raw receipts; data is not in Git
├── archive/notebooks/                       # Copies of the original v2/v3 notebooks, local only
└── data/testset.pdf                         # Local self-collected receipt PDF, not in Git
```

## Real receipts: PaddleOCR → LayoutLMv3

Upload [`notebooks/03_paddleocr_layoutlmv3_colab.ipynb`](notebooks/03_paddleocr_layoutlmv3_colab.ipynb)
to a new Colab T4 runtime. All helper code is embedded, so there is no need to upload Python files or push this branch.

Your own PDF and the trained model ZIP are read from Google Drive; they are not in the public repository. The default paths are below.
You can also point `INPUT_PATH` and `MODEL_PATH` in the notebook to where your files actually are:

```text
MyDrive/Snap-and-Track/data/testset.pdf
MyDrive/Snap-and-Track/models/layoutlmv3_receipts_v3_model.zip
```

The default `PAGE_NUMBERS=[1, 2, 3]` checks the connection on the first 3 pages; set it to `None` to process all pages.
With `OCR_ONLY=True`, LayoutLMv3 is not loaded. The OCR models are downloaded automatically in the cloud, and OCR runs on the CPU.
LayoutLMv3 uses the T4. No second set of CUDA dependencies is installed and the model is not retrained.

Processing steps: PDF rendering or image EXIF correction → PaddleOCR English word-level recognition → the same image/coordinates go into LayoutLMv3.
Rotation and unwarping inside OCR are turned off so that the coordinates stay consistent with the input image; if needed, set one rotation at the input stage.
The defaults are `PP-OCRv5_mobile_det` and `en_PP-OCRv5_mobile_rec`. Each word inherits the OCR score of its text line.
It is stored separately from the field model score, and neither is a calibrated accuracy.
Punctuation pieces in amounts, dates and similar text are recombined using the space boundaries of the OCR text; word boxes on tilted lines are remapped from the detection quadrilateral.
This corrects the overly flat horizontal word boxes of PaddleX 3.3. The original word boxes stay in the JSON for checking.
Word boxes that overflow are intersected with the detected line; the clipping is recorded in `paddle_word_tokens[].geometry_adjustments` and marked
`needs_review`. Words with no intersection or no usable position are saved in `rejected_words`; no coordinates are made up and they are not sent to the field model.
Field predictions and the CSV also keep the review flag; non-finite coordinates, missing word boxes or mismatched array lengths still raise an error.

The result directory contains:

- `run_manifest.json`: input hash, settings, versions, page numbers, records of exact duplicate images and run status.
- `images/page_XXXX.png`: the reference image whose coordinates both OCR and the field model use.
- `page_XXXX/ocr.json`, `ocr_boxes.png`: recognized text, pixel word boxes, recognition scores and the image with boxes drawn.
- `page_XXXX/fields.json`, `tokens.csv`, `field_boxes.png`: field predictions and normalized coordinates.

`field_candidates` only merges adjacent words with the same label on the same OCR line; they are not guaranteed to be final transaction fields.
It does not pair items with prices or classify spending. `ITEM_PRICE_UNSPECIFIED` must not be treated as the final amount of an item.
The notebook ends with a ZIP download of the results, which can also be backed up to Drive; the ZIP does not repeat the model weights.
Local results go to the ignored `runs/` folder, so real receipt content is not committed automatically.

Local run (requires an existing PyTorch; a separate Python environment is recommended):

```powershell
python -m pip install -r requirements-ocr.txt
python scripts/run_receipt_ocr.py --input data/testset.pdf --model models/layoutlmv3_receipts_v3_model.zip --pages 1 --output runs/ocr_page1
# OCR check only:
python scripts/run_receipt_ocr.py --input data/testset.pdf --ocr-only --pages 1 --output runs/ocr_only_page1
# Resume from an interrupted directory: finished pages are kept in the new directory and only the rest are computed.
python scripts/run_receipt_ocr.py --input data/testset.pdf --model models/layoutlmv3_receipts_v3_model.zip --resume-from runs/previous_run
# Process a prepared directory of complete images:
python scripts/run_receipt_ocr.py --input data/images --model models/layoutlmv3_receipts_v3_model.zip --layout-device cpu --output runs/ocr_full_images
```

The output directory must be new, which prevents overwriting earlier experiments. On an error, a failure manifest is kept and the error is reported clearly; blank or unrecognized pages are recorded as `no_text`, and no results are made up.
Resuming checks the input hash, OCR settings, image parameters, field model weights and the files of saved pages; the old directory is unchanged.
An image directory is sorted by file name, and only supported formats such as JPG/PNG in the top level are read; the manifest records each image's original file name, hash and page number.
Resuming an image directory checks the full list of file names and contents; after adding, removing, renaming or changing images, you must start a new run.
The Colab notebook runs all 154 images by default: upload `receipt_images_154.zip` (containing `images/*.jpg`) to
`MyDrive/Snap-and-Track/data/`, upload the model package to `MyDrive/Snap-and-Track/models/`, then run the notebook in order.
`PAGE_NUMBERS=None` and `OCR_ONLY=False` are already set. Images are unzipped to local Colab storage, and the results of each page are saved to a new `runs/` directory on Drive.
When it finishes, download the `*_results.zip` generated in the last section and save the `.ipynb` with its outputs; after an interruption, set `RESUME_FROM` to the old run directory on Drive to resume.
If Colab reports `No module named 'langchain.docstore'`, run `%pip uninstall -y langchain langchain-community`,
then restart the session and run again from section 1. The optional retrieval module of PaddleX 3.3.2 uses an old LangChain interface.
This OCR pipeline does not need these two packages; the notebook's install cell already handles this and checks the PaddleOCR import before reading data.
If `--pages` is omitted, all pages are resumed. The matching notebook setting is `RESUME_FROM`. Reuse across different processing versions is recorded page by page.
`complete` means that all selected pages were processed, and `needs_review` pages still need a manual check; neither means that an evaluation was passed.
Separate the development receipts from the final test receipts in advance; the final test results must not be used for tuning. The outputs above are predictions, not ground truth or final evaluation scores.

## DistilBERT item classification

The final version is **v12**: DistilBERT reads the item name and store name, then price, a brand dictionary and receipt context correct the result. The categories are N01–N12, defined in [label_scheme_v4.md](docs/label_scheme_v4.md).

| 452 real receipt items, input is item name + store name | Accuracy | Macro-F1 |
| --- | ---: | ---: |
| Baseline: TF-IDF + logistic regression | 64.2% | 0.574 |
| v12 (model only, mean of 3 seeds) | 71.5% | 0.668 |
| **v12 (with corrections, mean of 3 seeds)** | **75.3%** | **0.706** |
| Control: v12 (with corrections) without the store name | 72.5% | 0.703 |

The test item lines were cleaned up by hand, so this is not an end-to-end score; the test results were considered when choosing the version, so the numbers are slightly optimistic.

- Experiments, data sources, limitations and commands to reproduce: [experiment_summary.md](docs/experiment_summary.md)
- How to connect it to the web backend: [backend_design.md](docs/backend_design.md)
- The early versions v1 and v1.1 use the old categories C01–C12; their results are kept in `results/`.

## Train LayoutLMv3 on Colab

Upload only [`notebooks/01_train_layoutlmv3_colab.ipynb`](notebooks/01_train_layoutlmv3_colab.ipynb),
choose a **T4 GPU** and run from top to bottom. No other files need to be uploaded; WildReceipt, CORD and the pretrained weights
are all downloaded in Colab. Open Food Facts is used in the later classification stage and not in this notebook.

By default it trains for the full 5 epochs, then downloads a ZIP with the best model, the processor, the label mapping, the validation reports and the inference code.
`SMOKE_TEST=True` runs only 10 steps for debugging and must not be used as a real result.
Set `USE_GOOGLE_DRIVE=True` to keep checkpoints permanently; use `RESUME_FROM_CHECKPOINT=True` to resume training.

The current entry point includes the WildReceipt size audit, decoding of CORD image dictionaries, and `sub_total.*` / `subtotal.*`
label compatibility and label checks before loading. The build script no longer updates the archived notebooks.

## Completed training

The original run record is in [`results/layoutlmv3_v3/training_run.ipynb`](results/layoutlmv3_v3/training_run.ipynb).
The JSON, CSV and charts are extracted unchanged from the downloaded model ZIP. Training used 1,938 receipts and public validation used 227.
It finished 5 epochs / 610 steps in about 33.3 minutes.

| Public validation metric | Result |
| --- | ---: |
| Accuracy on labeled words | 97.23% |
| Field micro-F1 (without O) | 96.92% |
| Macro-F1 over the fixed field set (without O) | 69.75% |

See the [metrics JSON](results/layoutlmv3_v3/public_validation_metrics.json),
[per-field results](results/layoutlmv3_v3/public_validation_per_field.csv),
[training curves](results/layoutlmv3_v3/training_curves.png) and
[model manifest](results/layoutlmv3_v3/model_manifest.json).

These scores are based on the human-made text and position boxes of public data and are word-level field recognition results.
Unlabeled words are not scored, and fields with few samples are still weak; the fixed macro-F1 also includes fields that have no samples in the validation set.
This is not an end-to-end score on photos after OCR, and not a score on the final self-collected test set.
The 21 field labels of this model (including O) and the 12 spending categories are different tasks.
Ambiguous item prices in WildReceipt are kept as `ITEM_PRICE_UNSPECIFIED` and must not be used directly as the line amount.

## Saving and sharing the model

The current model package is local, at `models/layoutlmv3_receipts_v3_model.zip` (about 448 MiB), and is covered by the ignore rules.
Code, the training entry point, the proposal and lightweight results can be committed to GitHub; the model ZIP is stored separately.

Regular Git on GitHub [does not accept files larger than 100 MiB](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).
To share the model, upload the existing ZIP as a [GitHub Release asset](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
or put it on Google Drive, then add the download link here. No model download link has been published yet.
After unzipping, use `model/`, `receipt_layoutlmv3.py` and `requirements_inference.txt` from the ZIP; the last section of the training notebook has an inference example.

The current self-collected PDF is local, at `data/testset.pdf`; later original photos can go in `data/raw/`.
The training notebook does not read this PDF; the OCR notebook handles these real images.
Whether original files from older versions are still in the Git history is separate from the current ignore rules; the commit history was not rewritten.

## Changes and checks

After changing `src/receipt_layoutlmv3.py` or the build scripts, run from the repository root:

```bash
python scripts/build_layoutlmv3_notebook.py
python scripts/build_ocr_notebook.py
python -m pytest tests/test_layoutlmv3_pipeline.py -q -p no:cacheprovider
python -m pytest tests/test_receipt_ocr.py -q -p no:cacheprovider
```

The two build scripts update the training and OCR entry points and do not overwrite the finished runs in `results/`. The tests use synthetic data, a small vocabulary and a tiny randomly initialized model;
they do not download training data or pretrained weights. The automated OCR tests check PDF orientation, word box alignment, blank pages, ZIP validation and the inference connection with a stand-in OCR, without downloading weights.
Checks with the real engine must be run separately. See `src/receipt_service.py` for how the web layer connects amount pairing and the classifier; the next stage is to evaluate end-to-end performance on the self-collected receipts.
