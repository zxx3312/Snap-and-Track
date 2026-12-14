"""Build the standalone inference notebook without downloading data or weights."""
from pathlib import Path
import textwrap
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(textwrap.dedent(text).strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(textwrap.dedent(text).strip()))


md('''
# Snap-and-Track: PaddleOCR → LayoutLMv3 on real receipts (Colab)

This is an inference notebook and does not retrain the model. It takes a PDF, a single image or an image directory and outputs OCR text/word boxes, field predictions, CSV files and visualizations.
**It does not include item and price pairing, DistilBERT classification or accuracy calculation.** The outputs are predictions, not human-labeled ground truth.

1. Upload this notebook to Colab and use a **new T4 runtime**. The helper Python files are already embedded.
2. Put the full image package and the downloaded LayoutLMv3 ZIP on Google Drive; this is needed only once:
   - `MyDrive/Snap-and-Track/data/receipt_images_154.zip` (154 prepared JPGs)
   - `MyDrive/Snap-and-Track/models/layoutlmv3_receipts_v3_model.zip`
   You can also set the actual path of existing files in the configuration without renaming them. They are local private files and cannot be downloaded automatically from the public GitHub repository.
3. Run in order. The public OCR weights are downloaded automatically; the image package is copied to the runtime and unzipped, and the trained model is read from Drive.
4. The default `PAGE_NUMBERS=None` processes all 154 images; each result is saved immediately to a new run directory on Drive.
5. Download the result ZIP in the last section. Do not treat automatic predictions as ground truth, and do not tune repeatedly on the final test receipts.

PaddleOCR is pinned to 3.3.2 and uses the English recognition model and word-level boxes. OCR runs on the CPU; LayoutLMv3 uses the T4 automatically.
Page orientation is handled only at the input stage; rotation and unwarping inside OCR are turned off so that the image and coordinates match.
''')

md('''
## 1. Install pinned dependencies

Colab's own PyTorch is kept and no Paddle GPU/CUDA package is installed. If a notice says that the version of a loaded library changed, restart the session as prompted and run again.
This notebook is only for OCR; the install step removes `langchain` and `langchain-community`, which are not needed,
so that PaddleX 3.3.2 does not import `langchain.docstore`, which newer LangChain versions removed.
If this error has already appeared in the current session, run the install cell first, then choose "Runtime → Restart session" and run again from section 1.
After the restart, section 2 creates a new output directory; the images and model on Drive do not need to be uploaded again.
''')
requirements = (ROOT / "requirements-ocr.txt").read_text(encoding="utf-8")
cells.append(nbf.v4.new_code_cell("%%writefile /content/requirements-ocr.txt\n" + requirements))
code('''
%pip install -q -r /content/requirements-ocr.txt
# These optional retrieval packages are unused by this OCR-only application.
# PaddleX 3.3.2 eagerly imports their legacy APIs when they are installed.
%pip uninstall -y langchain langchain-community
''')
code('''
import os
os.environ["USE_TF"] = "0"
os.environ["USE_FLAX"] = "0"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

from importlib.metadata import version
import numpy as np
import pandas as pd
if np.__version__ != version("numpy") or pd.__version__ != version("pandas"):
    raise RuntimeError("The dependencies are installed, but old versions are still in memory. Restart the session from the Colab menu, then run from section 1.")
import torch
# Fail early, before mounting Drive, extracting images or loading model weights.
try:
    from paddleocr import PaddleOCR
except ModuleNotFoundError as error:
    if error.name and error.name.startswith("langchain"):
        raise RuntimeError("PaddleX detected an old LangChain import state. Run the install cell, restart the session, then run from section 1.") from error
    raise
print("Python/PaddleOCR/Transformers:")
import sys
print(sys.version.split()[0], version("paddleocr"), version("transformers"))
print("LayoutLMv3 device:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")
''')

md('''
## 2. File paths and run range

`PAGE_NUMBERS` uses page numbers starting at 1; for an image input only `[1]` or `None` can be chosen.
A directory input is sorted by file name and not read recursively; `PAGE_NUMBERS` refers to the sorted image numbers, and `None` processes all images in the directory.
`ROTATION_CCW` can be 0/90/180/270 and applies one counterclockwise rotation before OCR; if page orientations differ, process them separately.
With `OCR_ONLY=True` you can check only OCR, without the LayoutLMv3 model package.
By default the full image package is read from `INPUT_ZIP`; for an existing PDF, image or image directory, set `INPUT_ZIP=None` and change `INPUT_PATH`.
`EXPECTED_IMAGES=154` checks the number of images in this dataset; for other datasets change the number or set it to `None`.
''')
code('''
from pathlib import Path
from datetime import datetime, timezone
import uuid
import shutil
from zipfile import ZipFile
from pathlib import PurePosixPath

USE_GOOGLE_DRIVE = True
if USE_GOOGLE_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")

ASSET_ROOT = Path("/content/drive/MyDrive/Snap-and-Track") if USE_GOOGLE_DRIVE else Path("/content")
INPUT_ZIP = ASSET_ROOT / "data/receipt_images_154.zip"  # None = use INPUT_PATH directly.
INPUT_PATH = ASSET_ROOT / "data/images"
EXPECTED_IMAGES = 154
MODEL_PATH = ASSET_ROOT / "models/layoutlmv3_receipts_v3_model.zip"

PAGE_NUMBERS = None  # All images; use [1, 2, 3] to check only the first 3.
DPI = 300
ROTATION_CCW = 0
OCR_ONLY = False
LAYOUT_DEVICE = "auto"
RESUME_FROM = None  # After an interruption, set this to the existing result directory on Drive to reuse finished pages in a new directory.

WORK_ROOT = Path("/content/snap_and_track_ocr")
run_name = "paddle_layout_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
RUN_ROOT = ASSET_ROOT / "runs" if USE_GOOGLE_DRIVE else WORK_ROOT / "runs"
RUN_DIR = RUN_ROOT / run_name
MODEL_CACHE = WORK_ROOT / "model_cache"

if INPUT_ZIP is not None:
    local_inputs = WORK_ROOT / "inputs" / uuid.uuid4().hex
    local_inputs.mkdir(parents=True)
    local_zip = local_inputs / "input.zip"
    shutil.copy2(INPUT_ZIP, local_zip)
    with ZipFile(local_zip) as archive:
        members = [item for item in archive.infolist() if not item.is_dir()]
        names = set()
        for item in members:
            parts = PurePosixPath(item.filename).parts
            if (len(parts) != 2 or parts[0] != "images" or parts[1] in (".", "..")
                    or chr(92) in item.filename or ":" in item.filename
                    or PurePosixPath(item.filename).suffix.lower() not in (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp")
                    or item.filename.casefold() in names):
                raise ValueError(f"The image ZIP must contain only images under images/ without repeated names: {item.filename}")
            names.add(item.filename.casefold())
        if EXPECTED_IMAGES is not None and len(members) != EXPECTED_IMAGES:
            raise ValueError(f"Expected {EXPECTED_IMAGES} images, but the ZIP has {len(members)}")
        for item in members:
            target = local_inputs / item.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, target.open("wb") as destination:
                shutil.copyfileobj(source, destination)
    INPUT_PATH = local_inputs / "images"

if not INPUT_PATH.is_file() and not INPUT_PATH.is_dir():
    raise FileNotFoundError(f"Input not found; set INPUT_PATH to an existing PDF, image or image directory: {INPUT_PATH}")
if not OCR_ONLY and not MODEL_PATH.exists():
    raise FileNotFoundError(f"Trained model not found; set MODEL_PATH to the ZIP or the unzipped model folder: {MODEL_PATH}")
print("Input:", INPUT_PATH)
if INPUT_PATH.is_dir():
    image_count = sum(p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp") for p in INPUT_PATH.iterdir())
    if EXPECTED_IMAGES is not None and image_count != EXPECTED_IMAGES:
        raise ValueError(f"Expected {EXPECTED_IMAGES} images, but the directory has {image_count}")
    print("Input images:", image_count)
print("Output:", RUN_DIR)
''')

md('''
## 3. Write the embedded modules

There is no need to upload `.py` files, and this does not depend on whether the GitHub branch was pushed. Python and pickle files inside the ZIP are not executed.
''')
for name in ("receipt_layoutlmv3.py", "receipt_ocr.py"):
    cells.append(nbf.v4.new_code_cell(f"%%writefile /content/{name}\n" + (ROOT / "src" / name).read_text(encoding="utf-8")))
code('''
import importlib
if "/content" not in sys.path:
    sys.path.insert(0, "/content")
import receipt_layoutlmv3
import receipt_ocr
importlib.reload(receipt_layoutlmv3)
importlib.reload(receipt_ocr)
''')

md('''
## 4. Run OCR and field extraction

The first run downloads two public OCR models. Each page is saved as soon as it is processed; a failure is written to `run_manifest.json` and raises an error instead of being skipped silently.
With Drive, the output is saved directly to `MyDrive/Snap-and-Track/runs/`. If the run is interrupted, reconnect, run the install cell,
set `RESUME_FROM` to the full path of the last run directory, then run the later cells in order; the program creates a new directory and reuses the finished results.
The saved `images/page_XXXX.png` is the reference image whose coordinates both models use. OCR boxes are in pixels and field boxes in 0–1000.
The word-level OCR score is inherited from the recognition score of its text line, and the field softmax score is also uncalibrated; neither can be read directly as actual accuracy.
''')
code('''
summary = receipt_ocr.run_pipeline(
    INPUT_PATH, RUN_DIR,
    model_path=None if OCR_ONLY else MODEL_PATH,
    model_cache_dir=MODEL_CACHE,
    page_numbers=PAGE_NUMBERS,
    dpi=DPI,
    rotation=ROTATION_CCW,
    ocr_config=receipt_ocr.OCRConfig(),
    layout_device=LAYOUT_DEVICE,
    resume_from=RESUME_FROM,
)
print("Status:", summary["status"])
display(pd.DataFrame(summary["pages"])[["page", "status", "needs_review", "ocr_lines", "ocr_words", "field_tokens", "elapsed_seconds", "duplicate_of_page"]])
print("Geometry review pages:", summary["review_page_count"])
''')

md('''
## 5. View predictions

The numbers in the image match the order in the JSON/CSV. `field_candidates` only merges adjacent words with the same label on the same OCR line;
the final store name/date/total is not yet decided, and item names are not yet linked to prices. `ITEM_PRICE_UNSPECIFIED` is still an uncertain price field.
If OCR misses or misreads characters, the field model after it usually cannot recover the correct text.
`needs_review` means that a word box was clipped or some words could not be located; words without a position are saved in `rejected_words` in `ocr.json`,
and no coordinates are made up to send them to the field model. `complete` only means that all pages were processed, not that the recognition is correct or needs no review.
''')
code('''
import json
from IPython.display import Image as DisplayImage, display

SHOW_PAGE = summary["pages"][0]["page"]
page_dir = RUN_DIR / f"page_{SHOW_PAGE:04d}"
ocr_result = json.loads((page_dir / "ocr.json").read_text(encoding="utf-8"))
print("OCR words:")
display(pd.DataFrame(ocr_result["units"]))
display(DisplayImage(filename=str(page_dir / "ocr_boxes.png"), width=650))
if not OCR_ONLY:
    fields = json.loads((page_dir / "fields.json").read_text(encoding="utf-8"))
    print("Predicted field candidates (not ground truth):")
    display(pd.DataFrame(fields["field_candidates"]))
    display(DisplayImage(filename=str(page_dir / "field_boxes.png"), width=650))
''')

md('''
## 6. Save and download

The result ZIP contains the image, OCR and field predictions of each page and the run manifest, but not the model weights.
These results contain real receipt content; they are saved to your own Drive / local disk by default and do not go into Git.
Check that section 4 shows `Status: complete` and has 154 page records. Download the full `*_results.zip`,
and use "File → Download → Download .ipynb" in Colab to keep the notebook with its outputs.
''')
code('''
import shutil
from google.colab import files

assert summary["status"] == "complete"
if PAGE_NUMBERS is None and EXPECTED_IMAGES is not None and INPUT_PATH.is_dir():
    assert len(summary["pages"]) == EXPECTED_IMAGES
export_root = WORK_ROOT / "exports"
export_root.mkdir(parents=True, exist_ok=True)
ZIP_PATH = Path(shutil.make_archive(str(export_root / (RUN_DIR.name + "_results")), "zip", RUN_DIR))
if USE_GOOGLE_DRIVE:
    drive_results = ASSET_ROOT / "runs"
    drive_results.mkdir(parents=True, exist_ok=True)
    saved_zip = drive_results / ZIP_PATH.name
    shutil.copy2(ZIP_PATH, saved_zip)
    print("Drive backup:", saved_zip)
print("Download:", ZIP_PATH)
files.download(str(ZIP_PATH))
''')
md('''
Next steps: freeze the development settings, connect item and price pairing, then the classifier; evaluate the separate self-collected test set with human answers.
This notebook only connects PaddleOCR; the Tesseract comparison and the extraction baseline in the proposal still have to be done separately.

API references:
- [PaddleOCR 3.3 usage guide](https://www.paddleocr.ai/v3.3.0/en/version3.x/pipeline_usage/OCR.html)
- [PaddleOCR 3.3.2 Python API](https://github.com/PaddlePaddle/PaddleOCR/blob/v3.3.2/paddleocr/_pipelines/ocr.py)
- [LayoutLMv3 input format](https://huggingface.co/docs/transformers/model_doc/layoutlmv3)
''')

notebook = nbf.v4.new_notebook(cells=cells)
filename = "03_paddleocr_layoutlmv3_colab.ipynb"
notebook.metadata = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}, "accelerator": "GPU",
                     "colab": {"name": filename, "provenance": [], "gpuType": "T4"}}
nbf.validate(notebook)
nbf.write(notebook, ROOT / "notebooks" / filename)
print(f"Wrote {filename} ({len(cells)} cells)")
