"""Offline checks for Stage 2 categorization baseline module and Colab notebook."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import random
import shutil
import sys
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import expense_categorizer_baseline as cat


class CategorizerBaselineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / ".test_runs" / uuid.uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_categories_canonicalization_and_mappers(self) -> None:
        self.assertEqual(len(cat.CATEGORIES), 12)
        self.assertEqual(cat.CATEGORIES[0], "C01")
        self.assertEqual(cat.CATEGORIES[-1], "C12")
        self.assertEqual(cat.CATEGORY_NAMES["C01"], "新鲜水果")
        self.assertEqual(cat.CATEGORY_NAMES["C10"], "现制肉禽水产菜肴")
        self.assertEqual(cat.CATEGORY_NAMES["C11"], "现制主食、汤菜与套餐")
        self.assertEqual(cat.CATEGORY_NAMES["C12"], "非食品生活用品")

        self.assertEqual(cat.canonical_category_label("c1"), "C01")
        self.assertEqual(cat.canonical_category_label("C05 乳制品、鸡蛋与豆腐"), "C05")
        self.assertEqual(cat.canonical_category_label("非食品生活用品"), "C12")
        self.assertIsNone(cat.canonical_category_label("unknown_category"))
        self.assertEqual(cat.normalize_text(float("nan")), "")
        self.assertIsNone(cat.canonical_category_label(float("nan")))

        self.assertEqual(cat.map_openfoodfacts_category("Fresh fruits, Apples"), "C01")
        self.assertEqual(cat.map_openfoodfacts_category("Fresh vegetables, Spinach"), "C02")
        self.assertEqual(cat.map_openfoodfacts_category("Frozen vegetables, Frozen peas"), "C03")
        self.assertEqual(cat.map_openfoodfacts_category("Poultry, Chicken breast"), "C04")
        self.assertEqual(cat.map_openfoodfacts_category("Dairy, Milk"), "C05")
        self.assertEqual(cat.map_openfoodfacts_category("Bread, Bakery, Cookies"), "C06")
        self.assertEqual(cat.map_openfoodfacts_category("Instant noodles, Ramen"), "C07")
        self.assertEqual(cat.map_openfoodfacts_category("Fruit juices, Orange juice"), "C08")
        self.assertEqual(cat.map_openfoodfacts_category("Condiments, Olive oil, Sauces"), "C09")
        self.assertIsNone(cat.map_openfoodfacts_category(""))
        self.assertEqual(cat.map_nonfood_category("Paper towels, Laundry detergent"), "C12")

    def test_formatting_and_short_form(self) -> None:
        formatted = cat.format_classifier_input("GV WHL MLK 1GAL", store_name="Walmart", section_header="DAIRY")
        self.assertEqual(formatted, "Walmart | DAIRY | GV WHL MLK 1GAL")
        short, store = cat.synthesize_receipt_short_form("Great Value Whole Milk", rng=random.Random(7))
        self.assertTrue(len(short) >= 2)
        self.assertTrue(bool(store))
        single, _ = cat.synthesize_receipt_short_form("Apples", rng=random.Random(7))
        self.assertTrue(len(single) >= 2)
        cjk, _ = cat.synthesize_receipt_short_form("苹果", rng=random.Random(7))
        self.assertTrue(bool(cjk))

    def test_group_split_no_leakage(self) -> None:
        records = [
            {"group_id": "g1", "item_text": "Whole Milk", "label": "C05"},
            {"group_id": "g1", "item_text": "GV WHL MLK", "label": "C05"},
            {"group_id": "g2", "item_text": "Bananas", "label": "C01"},
            {"group_id": "g2", "item_text": "BNNAS 1LB", "label": "C01"},
            {"group_id": "g3", "item_text": "Dish Soap", "label": "C12"},
            {"group_id": "g4", "item_text": "Chicken Fried Rice", "label": "C11"},
            {"group_id": "g5", "item_text": "Roast Duck", "label": "C10"},
        ]
        train, val = cat.split_records_by_group(records, val_ratio=0.2, seed=42)
        train_groups = {r["group_id"] for r in train}
        val_groups = {r["group_id"] for r in val}
        self.assertEqual(train_groups & val_groups, set())
        self.assertEqual(len(train) + len(val), len(records))

    def test_prepared_category_mappers_and_simulated_fallback(self) -> None:
        self.assertEqual(
            cat.map_openfoodfacts_category("prepared poultry", product_name="Rotisserie chicken"),
            "C10",
        )
        self.assertEqual(
            cat.map_openfoodfacts_category("prepared soup", product_name="Tomato soup"),
            "C11",
        )
        self.assertEqual(
            cat.map_openfoodfacts_category("", product_name="Roast Beef Deli Plate"),
            "C10",
        )
        self.assertEqual(
            cat.map_openfoodfacts_category("", product_name="Turkey and Gravy Combo"),
            "C11",
        )

        simulated = cat.make_prepared_food_templates([], minimum_groups_per_class=50)
        for code in ("C10", "C11"):
            class_rows = [row for row in simulated if row["label"] == code]
            self.assertEqual(len(class_rows), 50)
            self.assertTrue(all(row["source_type"] == "simulated" for row in class_rows))
            self.assertEqual(len({row["group_id"] for row in class_rows}), 50)

    def test_deduplicate_records_unifies_query_prefix_and_drops_conflicts(self) -> None:
        rows = [
            {
                "group_id": "off_c01_fruit:0123",
                "barcode": "0123",
                "source": "off_c01_fruit",
                "item_text": "Organic Gala Apple",
                "label": "C01",
            },
            {
                "group_id": "raw_meta_Grocery:asin-0123",
                "barcode": "0123",
                "source": "raw_meta_Grocery",
                "item_text": "Organic Apple",
                "label": "C01",
            },
            {
                "group_id": "custom:receipt-7",
                "barcode": "0123",
                "source": "custom_labeled",
                "source_type": "custom",
                "item_text": "Human Verified Organic Apple",
                "label": "C01",
            },
            {
                "group_id": "raw_meta_Grocery:asin-1",
                "product_id": "asin-1",
                "source": "raw_meta_Grocery",
                "item_text": "Dish Soap",
                "label": "C12",
            },
            {
                "group_id": "raw_meta_Beauty:asin-2",
                "product_id": "asin-2",
                "source": "raw_meta_Beauty",
                "item_text": "Dish Soap",
                "label": "C11",
            },
        ]
        deduplicated, stats = cat.deduplicate_records(rows)
        self.assertEqual(len(deduplicated), 1)
        self.assertEqual(deduplicated[0]["label"], "C01")
        self.assertEqual(deduplicated[0]["source"], "custom_labeled")
        self.assertTrue(deduplicated[0]["group_id"].startswith("group:"))
        self.assertEqual(stats["conflicting_product_groups_dropped"], 1)
        self.assertEqual(cat.strip_group_query_prefix("off_c01_fruit:0123"), "0123")

    def test_stratified_group_split_covers_every_category_without_leakage(self) -> None:
        rows = [
            {
                "group_id": f"{code}:{index}",
                "product_id": f"{code}-{index}",
                "source": "public",
                "item_text": f"{code} product {index}",
                "label": code,
            }
            for code in cat.CATEGORIES
            for index in range(50)
        ]
        train, val = cat.split_records_stratified_by_group(rows, seed=17)
        train_groups = {row["group_id"] for row in train}
        val_groups = {row["group_id"] for row in val}
        self.assertFalse(train_groups & val_groups)
        cat.assert_class_support(train, val)
        for code in cat.CATEGORIES:
            self.assertGreaterEqual(sum(row["label"] == code for row in train), 20)
            self.assertGreaterEqual(sum(row["label"] == code for row in val), 5)

    def test_receipt_short_forms_keep_source_group_and_are_seeded(self) -> None:
        rows = [{
            "group_id": "group:abc",
            "product_id": "abc",
            "source": "simulated_template",
            "item_text": "Rotisserie Chicken Deli Plate",
            "label": "C10",
        }]
        first = cat.make_receipt_short_forms(rows, seed=42)
        second = cat.make_receipt_short_forms(rows, seed=42)
        self.assertEqual(first, second)
        self.assertEqual(first[0]["group_id"], rows[0]["group_id"])
        self.assertEqual(first[0]["label"], "C10")
        self.assertTrue(first[0]["is_synthetic"])

    def test_lookup_baseline_and_roundtrip(self) -> None:
        train = [
            {"store_name": "Walmart", "item_text": "GV WHL MLK 1GAL", "label": "C05"},
            {"store_name": "Walmart", "item_text": "GV WHL MLK 1GAL", "label": "乳制品、鸡蛋与豆腐"},
            {"store_name": "Target", "item_text": "DISH SOAP", "label": "C12"},
        ]
        model = cat.LookupBaseline().fit(train)
        preds = model.predict_with_details([
            {"store_name": "Walmart", "item_text": "gv whl mlk 1gal"},
            {"store_name": "Meijer", "item_text": "dish soap"},
            {"store_name": "Walmart", "item_text": "UNKNOWN ITEM"},
        ])
        self.assertEqual(preds[0]["label"], "C05")
        self.assertEqual(preds[0]["label_name"], "乳制品、鸡蛋与豆腐")
        self.assertEqual(preds[0]["match_type"], "store_item_exact")
        self.assertEqual(preds[1]["label"], "C12")
        self.assertEqual(preds[1]["match_type"], "item_only_exact")
        self.assertEqual(preds[2]["match_type"], "majority_fallback")

        reloaded = cat.LookupBaseline.from_dict(model.to_dict())
        self.assertEqual(reloaded.predict([{"store_name": "Walmart", "item_text": "GV WHL MLK 1GAL"}]), ["C05"])

    def test_wildreceipt_item_extraction(self) -> None:
        class_list = self.tmp_dir / "class_list.txt"
        class_list.write_text("1 Store_name_value\n11 Prod_item_value\n", encoding="utf-8")
        train_txt = self.tmp_dir / "train.txt"
        train_txt.write_text(
            json.dumps({
                "file_name": "img/1.jpg",
                "annotations": [
                    {"label": 1, "text": "WALMART"},
                    {"label": 11, "text": "GV MILK"},
                    {"label": 11, "text": "PAPER TOWELS"},
                ],
            }) + "\n",
            encoding="utf-8",
        )
        rows = cat.extract_wildreceipt_items(train_txt, class_list)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["store_name"], "WALMART")
        self.assertEqual(rows[1]["item_text"], "PAPER TOWELS")

    def test_confidence_threshold_and_stage1_grouping(self) -> None:
        report = cat.confidence_threshold_report(
            ["C05", "C12", "C01"],
            ["C05", "C12", "C05"],
            [0.95, 0.80, 0.40],
            thresholds=(0.0, 0.7),
        )
        self.assertAlmostEqual(report[0]["accepted_accuracy"], 2 / 3)
        self.assertAlmostEqual(report[1]["accepted_accuracy"], 1.0)
        self.assertAlmostEqual(report[1]["accepted_share"], 2 / 3)

        train = [
            {"store_name": "WALMART", "item_text": "GV WHL MLK", "label": "C05"},
            {"store_name": "WALMART", "item_text": "PAPER TOWELS", "label": "C12"},
        ]
        lookup = cat.LookupBaseline().fit(train)
        stage1_tokens = [
            {"text": "WALMART", "box": [100, 20, 300, 50], "label": "MERCHANT"},
            {"text": "GV", "box": [100, 120, 140, 140], "label": "ITEM_NAME"},
            {"text": "WHL", "box": [150, 122, 200, 142], "label": "ITEM_NAME"},
            {"text": "MLK", "box": [210, 121, 260, 141], "label": "ITEM_NAME"},
            {"text": "$3.48", "box": [700, 121, 780, 141], "label": "LINE_AMOUNT"},
        ]
        record = cat.categorize_receipt_items(stage1_tokens, lookup, review_threshold=0.7)
        self.assertEqual(record["store_name"], "WALMART")
        self.assertEqual(len(record["items"]), 1)
        self.assertEqual(record["items"][0]["item_text"], "GV WHL MLK")
        self.assertEqual(record["items"][0]["line_price"], "$3.48")
        self.assertEqual(record["items"][0]["category"], "C05")
        self.assertEqual(record["items"][0]["category_name"], "乳制品、鸡蛋与豆腐")
        self.assertFalse(record["items"][0]["needs_review"])

    def test_generated_notebook_valid_and_synced(self) -> None:
        nb_path = ROOT / "notebooks" / "02_train_categorization_baseline_colab_v2.ipynb"
        self.assertTrue(nb_path.is_file())
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertEqual(nb["nbformat"], 4)
        embedded_cells = [
            c for c in nb["cells"]
            if c["cell_type"] == "code"
            and "EMBEDDED_MODULE_SOURCE =" in "".join(c["source"])
        ]
        self.assertEqual(len(embedded_cells), 1)
        loader_source = "".join(embedded_cells[0]["source"])
        src_body = (ROOT / "src" / "expense_categorizer_baseline.py").read_text(encoding="utf-8").rstrip("\n")
        self.assertIn(f"EMBEDDED_MODULE_SOURCE = {src_body!r}", loader_source)
        self.assertIn('WORK_DIR / "expense_categorizer_baseline.py"', loader_source)

        cells_by_id = {cell.get("id"): cell for cell in nb["cells"]}
        fetch_source = "".join(cells_by_id["a0645fba"]["source"])
        self.assertIn("HF_TOKEN = get_token()", fetch_source)
        self.assertIn("CREATE SECRET hf_auth", fetch_source)
        self.assertIn("headers=headers", fetch_source)
        split_source = "".join(cells_by_id["e1ac7c31"]["source"])
        self.assertLess(
            split_source.index("cat.split_records_stratified_by_group"),
            split_source.index("cat.make_receipt_short_forms("),
        )
        self.assertIn("val_receipt_short_records = cat.make_receipt_short_forms", split_source)
        self.assertIn("MINIMUM_GROUPS_PER_CLASS", split_source)
        report_source = "".join(cells_by_id["e8fb204e"]["source"])
        self.assertIn('normalize="true"', report_source)
        self.assertIn("plt.savefig(output_path, dpi=300, bbox_inches=\"tight\")", report_source)
        self.assertIn("per_class_f1.png", report_source)
        self.assertIn("threshold_curve.png", report_source)

        for idx, cell in enumerate(nb["cells"]):
            if cell["cell_type"] != "code":
                continue
            lines = [
                line for line in cell["source"]
                if not line.lstrip().startswith(("%", "!"))
            ]
            ast.parse("".join(lines), filename=f"cell_{idx}")


if __name__ == "__main__":
    unittest.main()
