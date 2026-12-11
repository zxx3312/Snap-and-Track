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
# Snap-and-Track：真实小票 PaddleOCR → LayoutLMv3（Colab）

这是推理 notebook，不重新训练模型。输入 PDF、单张图片或图片目录，输出 OCR 文字/词框、字段预测、CSV 和可视化图。
**不包含商品与价格配对、DistilBERT 分类或准确率计算。** 输出是预测，不是人工标注的正确答案。

1. 把这个 notebook 上传 Colab，使用**新的 T4 运行时**。辅助 Python 文件已经内嵌。
2. 把完整图片包和已下载的 LayoutLMv3 ZIP 放到 Google Drive，一次即可：
   - `MyDrive/Snap-and-Track/data/receipt_images_154.zip`（154 张整理后的 JPG）
   - `MyDrive/Snap-and-Track/models/layoutlmv3_receipts_v3_model.zip`
   也可以在配置中指定已有文件的实际路径，不必改名。它们是本地私有文件，无法从公开 GitHub 自动下载。
3. 按顺序运行。公开 OCR 权重自动下载；图片包自动复制到运行时并解压，训练好的模型从 Drive 读取。
4. 默认 `PAGE_NUMBERS=None`，处理全部 154 张图片；每张结果立即保存到 Drive 的新运行目录。
5. 最后一节下载结果 ZIP。不要把自动预测当作 ground truth，也不要把最终测试小票用于反复调参。

PaddleOCR 固定为 3.3.2，使用英文识别模型和词级框。OCR 在 CPU 上运行；LayoutLMv3 自动使用 T4。
页面方向只在输入阶段统一处理，关闭 OCR 内部旋转和去畸变，确保图像与坐标对应。
''')

md('''
## 1. 安装固定依赖

保留 Colab 自带的 PyTorch，不安装 Paddle GPU/CUDA 包。若提示已加载库版本改变，按提示重启会话后重新运行。
本 notebook 专用于 OCR；安装步骤会移除无需使用的 `langchain` 和 `langchain-community`，
避免 PaddleX 3.3.2 导入已被新版 LangChain 移除的 `langchain.docstore`。
若当前会话已经出现这个报错，先运行安装单元格，再选择「运行时 → 重启会话」，然后从第 1 节重新运行。
重启后第 2 节会生成新的输出目录；无需重新上传 Drive 中的图片和模型。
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
    raise RuntimeError("依赖已安装，但旧版本仍在内存中。请在 Colab 菜单重启会话，再从第 1 节运行。")
import torch
# Fail early, before mounting Drive, extracting images or loading model weights.
try:
    from paddleocr import PaddleOCR
except ModuleNotFoundError as error:
    if error.name and error.name.startswith("langchain"):
        raise RuntimeError("PaddleX 检测到了旧的 LangChain 导入状态。请运行安装单元格，重启会话，再从第 1 节运行。") from error
    raise
print("Python/PaddleOCR/Transformers:")
import sys
print(sys.version.split()[0], version("paddleocr"), version("transformers"))
print("LayoutLMv3 device:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")
''')

md('''
## 2. 文件路径和运行范围

`PAGE_NUMBERS` 使用从 1 开始的页码；图片输入只能选择 `[1]` 或 `None`。
目录输入按文件名排序，不递归读取；`PAGE_NUMBERS` 对应排序后的图片编号，`None` 处理目录中全部图片。
`ROTATION_CCW` 可设为 0/90/180/270，表示 OCR 前统一逆时针旋转；如页面方向不一致，应分别处理。
`OCR_ONLY=True` 可以只检查 OCR，不需要 LayoutLMv3 模型包。
默认从 `INPUT_ZIP` 读取完整图片包；已有 PDF、图片或图片目录可设 `INPUT_ZIP=None` 后修改 `INPUT_PATH`。
`EXPECTED_IMAGES=154` 检查本次完整数据数量；其他数据集可修改数量或设为 `None`。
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
INPUT_ZIP = ASSET_ROOT / "data/receipt_images_154.zip"  # None = 直接使用 INPUT_PATH。
INPUT_PATH = ASSET_ROOT / "data/images"
EXPECTED_IMAGES = 154
MODEL_PATH = ASSET_ROOT / "models/layoutlmv3_receipts_v3_model.zip"

PAGE_NUMBERS = None  # 全部图片；仅检查前 3 张时改为 [1, 2, 3]。
DPI = 300
ROTATION_CCW = 0
OCR_ONLY = False
LAYOUT_DEVICE = "auto"
RESUME_FROM = None  # 中断后可填 Drive 上已有结果目录，复用已完成页到新目录。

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
                raise ValueError(f"图片 ZIP 应只包含 images/ 下不重名的图片：{item.filename}")
            names.add(item.filename.casefold())
        if EXPECTED_IMAGES is not None and len(members) != EXPECTED_IMAGES:
            raise ValueError(f"预期 {EXPECTED_IMAGES} 张图片，ZIP 中有 {len(members)} 张")
        for item in members:
            target = local_inputs / item.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, target.open("wb") as destination:
                shutil.copyfileobj(source, destination)
    INPUT_PATH = local_inputs / "images"

if not INPUT_PATH.is_file() and not INPUT_PATH.is_dir():
    raise FileNotFoundError(f"找不到输入，请修改 INPUT_PATH 指向已有的 PDF、图片或图片目录：{INPUT_PATH}")
if not OCR_ONLY and not MODEL_PATH.exists():
    raise FileNotFoundError(f"找不到训练好的模型，请修改 MODEL_PATH 指向 ZIP 或解压的 model 文件夹：{MODEL_PATH}")
print("Input:", INPUT_PATH)
if INPUT_PATH.is_dir():
    image_count = sum(p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp") for p in INPUT_PATH.iterdir())
    if EXPECTED_IMAGES is not None and image_count != EXPECTED_IMAGES:
        raise ValueError(f"预期 {EXPECTED_IMAGES} 张图片，目录中有 {image_count} 张")
    print("Input images:", image_count)
print("Output:", RUN_DIR)
''')

md('''
## 3. 写入内嵌模块

不需要上传 `.py`，也不依赖 GitHub 分支是否已推送。ZIP 内的 Python 和 pickle 文件不会被执行。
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
## 4. 执行 OCR 和字段提取

首次运行会下载两个公开 OCR 模型。每页处理完成就保存，失败会写入 `run_manifest.json` 并报错，不会静默跳过。
使用 Drive 时，输出直接保存在 `MyDrive/Snap-and-Track/runs/`。若运行中断，重新连接、运行安装单元格，
将 `RESUME_FROM` 设为上次的完整运行目录，再依次运行后续单元格；程序会创建新目录并复用已完成结果。
保存的 `images/page_XXXX.png` 是两个模型共用的坐标基准图。OCR 框以像素计，字段框以 0–1000 计。
词级 OCR 分数继承所在文字行的识别分数，字段 softmax 分数也未校准，不能直接当作实际正确率。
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
## 5. 查看预测

图中的编号对应 JSON/CSV 的顺序。`field_candidates` 仅合并同一 OCR 行中相邻的同标签词，
尚未确定最终店名/日期/总额，也未把商品名与价格关联。`ITEM_PRICE_UNSPECIFIED` 仍是不确定的价格字段。
若 OCR 漏字或错字，后面的字段模型通常不能恢复正确原文。
`needs_review` 表示词框被裁剪或部分词无法定位；无法定位的词保存在 `ocr.json` 的 `rejected_words`，
不会伪造坐标送入字段模型。`complete` 仅表示所有页处理完毕，不表示识别正确或无需复核。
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
## 6. 保存和下载

结果 ZIP 包含每页图片、OCR、字段预测和运行清单，不包含模型权重。
这些结果含真实小票内容，默认保存到自己的 Drive / 本地，不进入 Git。
确认第 4 节显示 `Status: complete` 且有 154 条页面记录。下载完整 `*_results.zip`，
另用 Colab 的「文件 → 下载 → 下载 .ipynb」保留包含运行输出的 notebook。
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
下一步：冻结开发设置、接入商品与价格配对，再接分类器；使用人工答案评估独立自采测试集。
本 notebook 只接入 PaddleOCR；proposal 中的 Tesseract 对比和提取 baseline 尚需单独完成。

接口依据：
- [PaddleOCR 3.3 使用说明](https://www.paddleocr.ai/v3.3.0/en/version3.x/pipeline_usage/OCR.html)
- [PaddleOCR 3.3.2 Python 接口](https://github.com/PaddlePaddle/PaddleOCR/blob/v3.3.2/paddleocr/_pipelines/ocr.py)
- [LayoutLMv3 输入格式](https://huggingface.co/docs/transformers/model_doc/layoutlmv3)
''')

notebook = nbf.v4.new_notebook(cells=cells)
filename = "03_paddleocr_layoutlmv3_colab.ipynb"
notebook.metadata = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}, "accelerator": "GPU",
                     "colab": {"name": filename, "provenance": [], "gpuType": "T4"}}
nbf.validate(notebook)
nbf.write(notebook, ROOT / "notebooks" / filename)
print(f"Wrote {filename} ({len(cells)} cells)")
