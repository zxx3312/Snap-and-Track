"""Build the standalone Colab notebook for Stage 2 categorization baselines.

Generation is completely offline and embeds src/expense_categorizer_baseline.py
into notebooks/02_train_categorization_baseline_colab.ipynb.
"""
from __future__ import annotations

import json
from pathlib import Path
import textwrap
import uuid


ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = ROOT / "src" / "expense_categorizer_baseline.py"
OUT_PATH = ROOT / "notebooks" / "02_train_categorization_baseline_colab.ipynb"


def _to_source_lines(text: str) -> list[str]:
    clean = textwrap.dedent(text).strip("\n")
    if not clean:
        return []
    return clean.splitlines(keepends=True)


def _cell_id(index: int, kind: str) -> str:
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"snap-and-track-cat-v2-{index}-{kind}").hex[:8]


def make_notebook() -> dict:
    cells = []

    def md(text: str) -> None:
        cells.append({
            "cell_type": "markdown",
            "id": _cell_id(len(cells), "md"),
            "metadata": {},
            "source": _to_source_lines(text),
        })

    def code(text: str) -> None:
        cells.append({
            "cell_type": "code",
            "execution_count": None,
            "id": _cell_id(len(cells), "code"),
            "metadata": {},
            "outputs": [],
            "source": _to_source_lines(text),
        })

    md("""
    # Snap-and-Track：第二阶段小票商品 12 类分类 Baseline 训练（Colab）

    **只需上传本 notebook，不需要上传仓库里的 Python 文件。** CPU 运行时即可完成，无需 GPU 或 TPU。

    本 notebook 实现第二阶段的 **Lookup 查表法** 与 **Character n-gram TF-IDF + Logistic Regression** 对照组，对应你们的实际 **12 个消费类别（C01–C12）**：

    | 类别ID | 类别名称 | 主要来源说明 |
    |---|---|---|
    | `C01` | 新鲜水果 | Open Food Facts + 自采小票 |
    | `C02` | 新鲜蔬菜 | Open Food Facts + 自采小票 |
    | `C03` | 冷冻蔬菜 | Open Food Facts + 自采小票 |
    | `C04` | 零售肉禽水产及加工肉 | Open Food Facts + 自采小票 |
    | `C05` | 乳制品、鸡蛋与豆腐 | Open Food Facts + 自采小票 |
    | `C06` | 粮谷、烘焙与甜食 | Open Food Facts + Amazon + 自采小票 |
    | `C07` | 面条与速食主餐 | Open Food Facts + Amazon + 自采小票 |
    | `C08` | 果汁与饮用水 | Open Food Facts + Amazon + 自采小票 |
    | `C09` | 调味品、涂抹酱与食用油 | Open Food Facts + Amazon + 自采小票 |
    | `C10` | 现制肉禽水产菜肴 | 现制餐饮/熟食（**主要靠自采/人工标注表格**） |
    | `C11` | 现制主食、汤菜与套餐 | 现制餐饮/套餐（**主要靠自采/人工标注表格**） |
    | `C12` | 非食品生活用品 | Open Beauty Facts + Amazon 日用品 + 自采小票 |

    > **重要说明**：
    > 1. `C10` 和 `C11` 是餐厅/现制熟食菜肴与套餐，零售条码数据库（Open Food Facts）里很少覆盖，因此强烈建议把你们表格里已标好的 158 条（或 96 条均衡子集）Excel/CSV 上传到 Colab，在配置里填入 `CUSTOM_LABELED_FILE_PATH` 一起训练和评估！
    > 2. 支持直接读取 `.xlsx` 或 `.csv`（支持 `C01`..`C12` 或中文类别名自动识别）。
    """)

    md("""
    ## 1. 安装依赖

    只在全新 Colab 运行时执行一次；CPU 环境即可。
    """)
    code("""
    %pip install -q "duckdb>=1.1,<2" "scikit-learn>=1.5,<1.8" "pandas>=2.2,<3" "openpyxl>=3.1,<4" "matplotlib>=3.9,<4" "huggingface_hub>=0.25,<1" "requests>=2.32,<3" "tqdm>=4.67,<5"
    """)

    md("""
    ## 2. 配置开关（按需修改）

    - `SMOKE_TEST=True`：每类只抽几十条样本快速跑通流程（仅用于调试）。
    - `CUSTOM_LABELED_FILE_PATH`：上传你们的 `.xlsx` 或 `.csv` 标注表后填路径，例如 `"/content/receipt_items_labeled.xlsx"`。如果只用自己的表、不拉公开商品库，可以把 `USE_OPEN_FOOD_FACTS = False`、`USE_AMAZON_META = False`。
    - `EXTRACT_WILDRECEIPT_ITEMS=True`：顺便把 WildReceipt `train.txt` 的商品名提取成待标注 CSV（可继续补充标注 `C01–C12`）。
    """)
    code("""
    from pathlib import Path
    import gzip
    import io
    import json
    import random
    import shutil
    import sys

    import duckdb
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    import requests
    from huggingface_hub import HfApi
    from sklearn.metrics import ConfusionMatrixDisplay, confusion_matrix
    from tqdm.auto import tqdm

    SMOKE_TEST = False
    SEED = 42
    RUN_NAME = "categorizer_baseline_c01_c12_v1"

    USE_OPEN_FOOD_FACTS = True
    USE_AMAZON_META = True
    EXTRACT_WILDRECEIPT_ITEMS = True
    INCLUDE_SYNTHETIC_SHORT_FORMS = True
    USE_GOOGLE_DRIVE = False

    # 如果上传了自己已标注的 .xlsx 或 .csv，请在这里填路径，例如 "/content/my_labeled_items.xlsx"
    CUSTOM_LABELED_FILE_PATH = ""
    CUSTOM_SHEET_NAME = 0  # 若是 Excel 多工作表，可填工作表名字或索引

    OFF_PER_QUERY_LIMIT = 60 if SMOKE_TEST else 800
    AMAZON_PER_CONFIG_LIMIT = 60 if SMOKE_TEST else 600
    SYNTHETIC_COPIES_PER_ITEM = 1

    if USE_GOOGLE_DRIVE:
        from google.colab import drive
        drive.mount("/content/drive")
        WORK_DIR = Path("/content/drive/MyDrive/snap_and_track_runs") / RUN_NAME
    else:
        WORK_DIR = Path("/content/snap_and_track_cat") / RUN_NAME

    DATA_DIR = WORK_DIR / "data"
    EXPORT_DIR = WORK_DIR / "export"
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    print("工作目录:", WORK_DIR)
    """)

    md("""
    ## 3. 写入独立工具模块 (`expense_categorizer_baseline.py`)

    内嵌仓库里的 `src/expense_categorizer_baseline.py`，里面包含 `C01–C12` 定义、标签规范化、公开数据源映射、小票缩写生成、查表法、TF-IDF + Logistic Regression 与评估函数。
    """)

    module_src = SRC_PATH.read_text(encoding="utf-8").rstrip("\n")
    cells.append({
        "cell_type": "code",
        "execution_count": None,
        "id": _cell_id(len(cells), "code"),
        "metadata": {},
        "outputs": [],
        "source": f"%%writefile /content/expense_categorizer_baseline.py\n{module_src}\n".splitlines(keepends=True),
    })

    code("""
    if "/content" not in sys.path:
        sys.path.insert(0, "/content")
    import importlib
    import expense_categorizer_baseline as cat
    importlib.reload(cat)
    for code_id in cat.CATEGORIES:
        print(f"{code_id}: {cat.CATEGORY_NAMES[code_id]}")
    """)

    md("""
    ## 4. 从公开商品库抽样并映射到 C01–C09 / C12

    - 使用 DuckDB 远程读取 `openfoodfacts/product-database` 的 `food.parquet`、`beauty.parquet`（对应 `C01–C09` 和 `C12`）。
    - 流式读取 `McAuley-Lab/Amazon-Reviews-2023` 元数据（补充 `C12` 非食品生活用品，以及部分 `C06`–`C09`）。
    - 注意：如果网络波动导致某个远程子集拉取失败，会自动跳过并继续，不会整段中断。
    """)
    code("""
    def _safe_str(val) -> str:
        if val is None:
            return ""
        if isinstance(val, (list, tuple, np.ndarray)):
            items = [cat.normalize_text(x) for x in list(val) if x is not None and not isinstance(x, (dict, list, tuple, np.ndarray))]
            return ", ".join(x for x in items if x)
        if isinstance(val, dict):
            return cat.normalize_text(val.get("en") or val.get("text") or "")
        if pd.isna(val):
            return ""
        return cat.normalize_text(str(val))


    def _extract_off_name(name_val) -> str:
        if name_val is None:
            return ""
        if isinstance(name_val, (list, tuple, np.ndarray)):
            items = list(name_val)
            if not items:
                return ""
            en = [
                x.get("text")
                for x in items
                if isinstance(x, dict) and x.get("lang") in ("en", "main") and x.get("text")
            ]
            if en:
                return cat.normalize_text(en[0])
            for x in items:
                if isinstance(x, dict) and x.get("text"):
                    return cat.normalize_text(x.get("text"))
                if isinstance(x, str) and x.strip():
                    return cat.normalize_text(x)
            return ""
        if isinstance(name_val, dict):
            return cat.normalize_text(name_val.get("en") or name_val.get("text") or "")
        if pd.isna(name_val):
            return ""
        return cat.normalize_text(str(name_val))


    def sample_open_food_facts(limit_per_query: int) -> list[dict]:
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs;")
        base = "https://huggingface.co/datasets/openfoodfacts/product-database/resolve/main"

        food_queries = [
            ("off_c01_fruit", "lower(categories) LIKE '%fruit%' AND lower(categories) NOT LIKE '%juice%'", "C01"),
            ("off_c02_fresh_veg", "lower(categories) LIKE '%vegetable%' AND lower(categories) NOT LIKE '%frozen%'", "C02"),
            ("off_c03_frozen_veg", "lower(categories) LIKE '%frozen vegetable%'", "C03"),
            ("off_c04_meat_seafood", "(lower(categories) LIKE '%meat%' OR lower(categories) LIKE '%seafood%' OR lower(categories) LIKE '%fish%' OR lower(categories) LIKE '%poultry%')", "C04"),
            ("off_c05_dairy_egg_tofu", "(lower(categories) LIKE '%dairy%' OR lower(categories) LIKE '%milk%' OR lower(categories) LIKE '%cheese%' OR lower(categories) LIKE '%yogurt%' OR lower(categories) LIKE '%egg%' OR lower(categories) LIKE '%tofu%')", "C05"),
            ("off_c06_grain_bakery_sweet", "(lower(categories) LIKE '%bread%' OR lower(categories) LIKE '%cereal%' OR lower(categories) LIKE '%bakery%' OR lower(categories) LIKE '%chocolate%' OR lower(categories) LIKE '%biscuit%' OR lower(categories) LIKE '%rice%')", "C06"),
            ("off_c07_noodle_instant", "(lower(categories) LIKE '%noodle%' OR lower(categories) LIKE '%pasta%' OR lower(categories) LIKE '%frozen meal%' OR lower(categories) LIKE '%pizza%' OR lower(categories) LIKE '%ready meal%')", "C07"),
            ("off_c08_juice_water", "(lower(categories) LIKE '%juice%' OR lower(categories) LIKE '%water%')", "C08"),
            ("off_c09_condiment_oil", "(lower(categories) LIKE '%sauce%' OR lower(categories) LIKE '%condiment%' OR lower(categories) LIKE '%olive oil%' OR lower(categories) LIKE '%jam%' OR lower(categories) LIKE '%spread%' OR lower(categories) LIKE '%spice%')", "C09"),
        ]

        collected = []
        for tag, where_clause, expected_hint in food_queries:
            sql = f'''
                SELECT code, product_name, brands, categories
                FROM '{base}/food.parquet'
                WHERE product_name IS NOT NULL AND categories IS NOT NULL
                  AND {where_clause}
                LIMIT {limit_per_query}
            '''
            try:
                df = con.execute(sql).fetchdf()
            except Exception as err:
                print(f"[警告] {tag} 拉取失败，跳过: {err}")
                continue

            kept = 0
            for _, row in df.iterrows():
                name_str = _extract_off_name(row.get("product_name"))
                if len(name_str) < 2:
                    continue
                cats_str = _safe_str(row.get("categories"))
                target = cat.map_openfoodfacts_category(cats_str, product_name=name_str) or expected_hint
                brands = cat.normalize_text(_safe_str(row.get("brands")).split(",")[0])
                code_str = _safe_str(row.get("code")) or cat.stable_id(name_str)
                collected.append({
                    "group_id": f"{tag}:{code_str}",
                    "source": tag,
                    "store_name": brands,
                    "section_header": "",
                    "item_text": name_str,
                    "label": target,
                    "is_synthetic": False,
                })
                kept += 1
            print(f"{tag} ({expected_hint}): 抽样 {len(df)} 行 -> 保留 {kept} 条")

        # C12 非食品生活用品（来自 Open Beauty Facts）
        try:
            df_beauty = con.execute(f'''
                SELECT code, product_name, brands, categories
                FROM '{base}/beauty.parquet'
                WHERE product_name IS NOT NULL
                LIMIT {limit_per_query}
            ''').fetchdf()
            kept_c12 = 0
            for _, row in df_beauty.iterrows():
                name_str = _extract_off_name(row.get("product_name"))
                if len(name_str) < 2:
                    continue
                brands = cat.normalize_text(_safe_str(row.get("brands")).split(",")[0])
                code_str = _safe_str(row.get("code")) or cat.stable_id(name_str)
                collected.append({
                    "group_id": f"off_beauty:{code_str}",
                    "source": "off_beauty",
                    "store_name": brands,
                    "section_header": "",
                    "item_text": name_str,
                    "label": "C12",
                    "is_synthetic": False,
                })
                kept_c12 += 1
            print(f"off_beauty (C12): 抽样 {len(df_beauty)} 行 -> 保留 {kept_c12} 条")
        except Exception as err:
            print(f"[警告] off_beauty 拉取失败，跳过: {err}")

        return collected


    def sample_amazon_metadata(limit_per_config: int) -> list[dict]:
        repo = "McAuley-Lab/Amazon-Reviews-2023"
        configs = [
            ("raw_meta_Health_and_Household", "meta_Health_and_Household.jsonl", "C12"),
            ("raw_meta_Beauty_and_Personal_Care", "meta_Beauty_and_Personal_Care.jsonl", "C12"),
            ("raw_meta_Grocery_and_Gourmet_Food", "meta_Grocery_and_Gourmet_Food.jsonl", None),
        ]
        api = HfApi()
        try:
            repo_files = set(api.list_repo_files(repo, repo_type="dataset"))
        except Exception as err:
            print(f"[警告] 无法列出 Amazon-Reviews-2023 文件，跳过: {err}")
            return []

        collected = []
        for config_name, base_filename, default_code in configs:
            candidates = [f for f in repo_files if f.endswith(base_filename) or f.endswith(base_filename + ".gz")]
            if not candidates:
                print(f"[警告] 未找到 {base_filename}，跳过")
                continue
            remote_path = sorted(candidates)[0]
            url = f"https://huggingface.co/datasets/{repo}/resolve/main/{remote_path}"
            kept = 0
            try:
                with requests.get(url, stream=True, timeout=(20, 60)) as resp:
                    resp.raise_for_status()
                    if remote_path.endswith(".gz"):
                        stream = io.TextIOWrapper(gzip.GzipFile(fileobj=resp.raw), encoding="utf-8", errors="ignore")
                    else:
                        stream = (line.decode("utf-8", errors="ignore") for line in resp.iter_lines() if line)
                    for idx, raw_line in enumerate(stream):
                        if kept >= limit_per_config or idx >= limit_per_config * 4:
                            break
                        try:
                            obj = json.loads(raw_line)
                        except json.JSONDecodeError:
                            continue
                        title = cat.normalize_text(obj.get("title"))
                        if len(title) < 3:
                            continue
                        short_title = " ".join(title.split()[:8])
                        cats = obj.get("categories") or []
                        cats_str = " ".join(cats) if isinstance(cats, list) else str(cats)
                        if default_code is not None:
                            target = default_code
                        else:
                            target = cat.map_openfoodfacts_category(cats_str, product_name=short_title)
                        if target not in cat.CATEGORY2ID:
                            continue
                        store = cat.normalize_text(obj.get("store") or "")
                        asin = str(obj.get("parent_asin") or obj.get("asin") or cat.stable_id(short_title))
                        collected.append({
                            "group_id": f"{config_name}:{asin}",
                            "source": config_name,
                            "store_name": store,
                            "section_header": "",
                            "item_text": short_title,
                            "label": target,
                            "is_synthetic": False,
                        })
                        kept += 1
            except Exception as err:
                print(f"[警告] 读取 {config_name} 出错，已保留 {kept} 条: {err}")
            print(f"{config_name}: 收集 {kept} 条")
        return collected


    raw_records = []
    if USE_OPEN_FOOD_FACTS:
        raw_records.extend(sample_open_food_facts(OFF_PER_QUERY_LIMIT))
    if USE_AMAZON_META:
        raw_records.extend(sample_amazon_metadata(AMAZON_PER_CONFIG_LIMIT))

    print("公开数据源共收集原始映射样本:", len(raw_records))
    """)

    md("""
    ## 5. 读取自采/已标注表格（`.xlsx` / `.csv`）+ 可选提取 WildReceipt

    - **强烈建议**：把你们自己标注好的 158 条（含 `C10`、`C11` 等现制菜肴）`.xlsx` 或 `.csv` 上传到 Colab，在配置单元填好 `CUSTOM_LABELED_FILE_PATH`。
    - 下面的代码会自动识别常见列名（如 `item_text` / `商品名` / `商品行`、`store_name` / `店名` / `商家`、`label` / `类别ID` / `类别名称`），并把 `C01` 或 `新鲜水果` 自动统一为标准代码 `C01`–`C12`。
    """)
    code("""
    def _pick_col(df: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
        lower_map = {str(c).strip().lower(): c for c in df.columns}
        for cand in candidates:
            if cand.lower() in lower_map:
                return lower_map[cand.lower()]
        return None


    custom_records = []
    if CUSTOM_LABELED_FILE_PATH:
        cpath = Path(CUSTOM_LABELED_FILE_PATH)
        if cpath.suffix.lower() in (".xlsx", ".xls"):
            custom_df = pd.read_excel(cpath, sheet_name=CUSTOM_SHEET_NAME)
        else:
            custom_df = pd.read_csv(cpath)

        col_item = _pick_col(custom_df, ("item_text", "item", "product_name", "商品名", "商品名称", "商品", "商品行", "text"))
        col_label = _pick_col(custom_df, ("label", "category_id", "类别id", "类别", "类别名称", "category"))
        col_store = _pick_col(custom_df, ("store_name", "store", "merchant", "店名", "商家", "商户"))
        col_section = _pick_col(custom_df, ("section_header", "section", "分区"))
        col_group = _pick_col(custom_df, ("group_id", "receipt_id", "小票id"))

        if not col_item or not col_label:
            raise ValueError(f"未能识别商品列或类别列，现有列名: {list(custom_df.columns)}")

        skipped = 0
        for idx, row in custom_df.iterrows():
            txt = cat.normalize_text(row.get(col_item))
            lbl = cat.canonical_category_label(row.get(col_label))
            if not txt or lbl not in cat.CATEGORY2ID:
                skipped += 1
                continue
            custom_records.append({
                "group_id": str(row.get(col_group) or f"custom:{idx}") if col_group else f"custom:{idx}",
                "source": "custom_labeled",
                "store_name": cat.normalize_text(row.get(col_store) if col_store else ""),
                "section_header": cat.normalize_text(row.get(col_section) if col_section else ""),
                "item_text": txt,
                "label": lbl,
                "is_synthetic": False,
            })
        print(f"已载入自采标注样本: {len(custom_records)} 条 (跳过未标注或无效行: {skipped})")

    if EXTRACT_WILDRECEIPT_ITEMS:
        import tarfile
        wild_url = "https://download.openmmlab.com/mmocr/data/wildreceipt.tar"
        wild_tar = DATA_DIR / "wildreceipt.tar"
        if not wild_tar.is_file():
            with requests.get(wild_url, stream=True, timeout=(30, 180)) as resp:
                resp.raise_for_status()
                with wild_tar.open("wb") as out:
                    for chunk in resp.iter_content(1024 * 1024):
                        if chunk:
                            out.write(chunk)
        wild_dir = DATA_DIR / "wildreceipt_raw"
        wild_dir.mkdir(parents=True, exist_ok=True)
        with tarfile.open(wild_tar, "r:*") as tar:
            for member in tar.getmembers():
                if member.name.endswith(("train.txt", "class_list.txt")) and member.isfile():
                    target = wild_dir / Path(member.name).name
                    with tar.extractfile(member) as src, target.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
        wild_rows = cat.extract_wildreceipt_items(wild_dir / "train.txt", wild_dir / "class_list.txt")
        wild_csv = EXPORT_DIR / "wildreceipt_items_for_labeling.csv"
        cat.write_csv(wild_csv, wild_rows)
        print(f"已导出 {len(wild_rows)} 条 WildReceipt 商品行供人工标注 C01-C12: {wild_csv}")

    assert raw_records or custom_records, "没有任何可用训练样本，请开启公开数据源或提供 CUSTOM_LABELED_FILE_PATH。"
    """)

    md("""
    ## 6. 生成小票缩写变体 + 按 `group_id` 划分训练/验证集

    - 只对公开商品库（全称商品名）做缩写合成增强，真实自采小票保留原始写法（也可同样共享 `group_id` 防泄漏）。
    - 如果传入了自己的标注表格（`custom_records`），**会单独额外报告模型在纯自采验证集上的表现**，避免被公开商品库样本稀释。
    """)
    code("""
    rng = random.Random(SEED)
    base_records = list(raw_records) + list(custom_records)
    augmented_records = list(base_records)

    if INCLUDE_SYNTHETIC_SHORT_FORMS and raw_records:
        synth_list = []
        for rec in raw_records:
            for _ in range(SYNTHETIC_COPIES_PER_ITEM):
                short_txt, chosen_store = cat.synthesize_receipt_short_form(
                    rec["item_text"], store_name=rec["store_name"], rng=rng
                )
                synth_list.append({
                    "group_id": rec["group_id"],
                    "source": rec["source"] + "_short",
                    "store_name": chosen_store,
                    "section_header": rec.get("section_header", ""),
                    "item_text": short_txt,
                    "label": rec["label"],
                    "is_synthetic": True,
                })
        augmented_records.extend(synth_list)

    train_records, val_records = cat.split_records_by_group(augmented_records, val_ratio=0.2, seed=SEED)
    print(f"总样本数: {len(augmented_records)} | 训练集: {len(train_records)} | 验证集: {len(val_records)}")

    dist_df = pd.DataFrame({
        "类别名称": [cat.CATEGORY_NAMES[c] for c in cat.CATEGORIES],
        "train": [sum(r["label"] == c for r in train_records) for c in cat.CATEGORIES],
        "validation": [sum(r["label"] == c for r in val_records) for c in cat.CATEGORIES],
    }, index=cat.CATEGORIES)
    display(dist_df)
    """)

    md("""
    ## 7. 训练并评估两个 Baseline：查表法 vs TF-IDF + Logistic Regression

    同时做「仅商品名」vs「店名 + 商品名」对比。
    """)
    code("""
    y_val = [r["label"] for r in val_records]

    lookup_model = cat.LookupBaseline(use_item_fallback=True, default_label="C12").fit(train_records)
    lookup_details = lookup_model.predict_with_details(val_records)
    lookup_pred = [d["label"] for d in lookup_details]
    lookup_metrics = cat.classification_metrics(y_val, lookup_pred)
    lookup_hit_rate = sum(d["match_type"] != "majority_fallback" for d in lookup_details) / len(lookup_details)

    tfidf_min_df = 2 if len(train_records) >= 50 else 1
    tfidf_model = cat.TfidfLogRegBaseline(
        ngram_range=(3, 5), min_df=tfidf_min_df, c_value=2.0,
        include_store=True, include_section=True, random_state=SEED,
    ).fit(train_records)
    tfidf_details = tfidf_model.predict_with_confidence(val_records)
    tfidf_pred = [d["label"] for d in tfidf_details]
    tfidf_conf = [d["confidence"] for d in tfidf_details]
    tfidf_metrics = cat.classification_metrics(y_val, tfidf_pred)

    tfidf_no_store = cat.TfidfLogRegBaseline(
        ngram_range=(3, 5), min_df=tfidf_min_df, c_value=2.0,
        include_store=False, include_section=False, random_state=SEED,
    ).fit(train_records)
    no_store_pred = tfidf_no_store.predict(val_records)
    no_store_metrics = cat.classification_metrics(y_val, no_store_pred)

    summary_rows = [
        {
            "model": "Lookup Baseline (exact match)",
            "accuracy": lookup_metrics["accuracy"],
            "macro_f1_present": lookup_metrics["macro_f1_present_classes"],
            "macro_f1_fixed_12": lookup_metrics["macro_f1_fixed_12_classes"],
            "weighted_f1": lookup_metrics["weighted_f1"],
            "extra": f"exact_hit_rate={lookup_hit_rate:.2%}",
        },
        {
            "model": "TF-IDF (char 3-5) + LogReg [item only]",
            "accuracy": no_store_metrics["accuracy"],
            "macro_f1_present": no_store_metrics["macro_f1_present_classes"],
            "macro_f1_fixed_12": no_store_metrics["macro_f1_fixed_12_classes"],
            "weighted_f1": no_store_metrics["weighted_f1"],
            "extra": "no store_name",
        },
        {
            "model": "TF-IDF (char 3-5) + LogReg [store + item]",
            "accuracy": tfidf_metrics["accuracy"],
            "macro_f1_present": tfidf_metrics["macro_f1_present_classes"],
            "macro_f1_fixed_12": tfidf_metrics["macro_f1_fixed_12_classes"],
            "weighted_f1": tfidf_metrics["weighted_f1"],
            "extra": "with store_name",
        },
    ]

    custom_val = [r for r in val_records if r.get("source") == "custom_labeled"]
    if custom_val:
        custom_y = [r["label"] for r in custom_val]
        custom_pred = tfidf_model.predict(custom_val)
        custom_m = cat.classification_metrics(custom_y, custom_pred)
        summary_rows.append({
            "model": "TF-IDF [store + item] (Custom Val Only)",
            "accuracy": custom_m["accuracy"],
            "macro_f1_present": custom_m["macro_f1_present_classes"],
            "macro_f1_fixed_12": custom_m["macro_f1_fixed_12_classes"],
            "weighted_f1": custom_m["weighted_f1"],
            "extra": f"n={len(custom_val)}",
        })

    summary_df = pd.DataFrame(summary_rows)
    display(summary_df)
    """)

    md("""
    ## 8. C01–C12 各类别详细报告、混淆矩阵与置信度阈值分析
    """)
    code("""
    per_class_rows = []
    for code_id in cat.CATEGORIES:
        row = tfidf_metrics["per_class"][code_id]
        per_class_rows.append({
            "category_id": code_id,
            "category_name": cat.CATEGORY_NAMES[code_id],
            "precision": row["precision"],
            "recall": row["recall"],
            "f1": row["f1-score"],
            "support": int(row["support"]),
        })
    per_class_df = pd.DataFrame(per_class_rows)
    display(per_class_df)

    threshold_rows = cat.confidence_threshold_report(
        y_val, tfidf_pred, tfidf_conf, thresholds=(0.0, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
    )
    threshold_df = pd.DataFrame(threshold_rows)
    display(threshold_df)

    present = tfidf_metrics["present_classes"]
    cm = confusion_matrix(y_val, tfidf_pred, labels=present)
    fig, ax = plt.subplots(figsize=(9, 8))
    ConfusionMatrixDisplay(cm, display_labels=present).plot(ax=ax, xticks_rotation=45, colorbar=False)
    ax.set_title("TF-IDF + LogReg Confusion Matrix (C01-C12)")
    plt.tight_layout()
    cm_path = EXPORT_DIR / "confusion_matrix.png"
    fig.savefig(cm_path, dpi=150)
    plt.show()
    """)

    md("""
    ## 9. 串联示范：从第一阶段 LayoutLMv3 词输出 → 商品配对 → C01–C12 分类
    """)
    code("""
    sample_stage1_tokens = [
        {"text": "TRADER JOE'S", "box": [200, 40, 520, 80], "label": "MERCHANT"},
        {"text": "ORGANIC", "box": [100, 200, 210, 230], "label": "ITEM_NAME"},
        {"text": "BANANAS", "box": [220, 202, 340, 232], "label": "ITEM_NAME"},
        {"text": "$1.99", "box": [700, 205, 810, 235], "label": "LINE_AMOUNT"},
        {"text": "WHOLE", "box": [100, 260, 190, 290], "label": "ITEM_NAME"},
        {"text": "MILK", "box": [200, 261, 270, 291], "label": "ITEM_NAME"},
        {"text": "1GAL", "box": [280, 262, 360, 292], "label": "ITEM_NAME"},
        {"text": "$4.29", "box": [700, 263, 810, 293], "label": "LINE_AMOUNT"},
        {"text": "DISH", "box": [100, 320, 170, 350], "label": "ITEM_NAME"},
        {"text": "SOAP", "box": [180, 321, 260, 351], "label": "ITEM_NAME"},
        {"text": "$3.49", "box": [700, 323, 810, 353], "label": "LINE_AMOUNT"},
    ]
    receipt_json = cat.categorize_receipt_items(sample_stage1_tokens, tfidf_model, review_threshold=0.7)
    print(json.dumps(receipt_json, ensure_ascii=False, indent=2))
    """)

    md("""
    ## 10. 导出模型、报告并下载 ZIP
    """)
    code("""
    tfidf_model.save(EXPORT_DIR / "tfidf_logreg_model.pkl")
    (EXPORT_DIR / "lookup_baseline.json").write_text(
        json.dumps(lookup_model.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (EXPORT_DIR / "category_schema.json").write_text(
        json.dumps(cat.CATEGORY_NAMES, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (EXPORT_DIR / "metrics.json").write_text(
        json.dumps({
            "smoke_test": SMOKE_TEST,
            "seed": SEED,
            "train_size": len(train_records),
            "val_size": len(val_records),
            "lookup": {
                "accuracy": lookup_metrics["accuracy"],
                "macro_f1_present": lookup_metrics["macro_f1_present_classes"],
                "macro_f1_fixed_12": lookup_metrics["macro_f1_fixed_12_classes"],
                "exact_hit_rate": lookup_hit_rate,
            },
            "tfidf_logreg": {
                "accuracy": tfidf_metrics["accuracy"],
                "macro_f1_present": tfidf_metrics["macro_f1_present_classes"],
                "macro_f1_fixed_12": tfidf_metrics["macro_f1_fixed_12_classes"],
                "weighted_f1": tfidf_metrics["weighted_f1"],
            },
            "tfidf_logreg_item_only": {
                "accuracy": no_store_metrics["accuracy"],
                "macro_f1_present": no_store_metrics["macro_f1_present_classes"],
                "macro_f1_fixed_12": no_store_metrics["macro_f1_fixed_12_classes"],
            },
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    per_class_df.to_csv(EXPORT_DIR / "per_class_report.csv", index=False)
    threshold_df.to_csv(EXPORT_DIR / "threshold_report.csv", index=False)
    shutil.copy2("/content/expense_categorizer_baseline.py", EXPORT_DIR / "expense_categorizer_baseline.py")

    zip_base = str(WORK_DIR / (RUN_NAME + ("_SMOKE" if SMOKE_TEST else "") + "_artifacts"))
    zip_path = Path(shutil.make_archive(zip_base, "zip", EXPORT_DIR))
    print("已生成导出包:", zip_path, f"({zip_path.stat().st_size / (1024*1024):.2f} MiB)")

    try:
        from google.colab import files
        files.download(str(zip_path))
    except ImportError:
        print("非 Colab 环境，请直接从本地路径获取 ZIP:", zip_path)
    """)

    return {
        "cells": cells,
        "metadata": {
            "colab": {
                "name": OUT_PATH.name,
                "provenance": [],
            },
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.12",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    notebook = make_notebook()
    OUT_PATH.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({len(notebook['cells'])} cells)")


if __name__ == "__main__":
    main()
