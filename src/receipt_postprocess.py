"""Adapter for the classification branch's N01–N12 receipt-level adjustment."""
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
LABELS = [f"N{i:02d}" for i in range(1, 13)]


class ReceiptPostprocessor:
    def __init__(self):
        # Reuse the research implementation, with repository-absolute assets.
        script_dir = str(ROOT / "scripts" / "classification")
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        from postprocess_items import Brands, StoreTypes, adjust
        self.adjust = adjust
        self.brands = Brands(ROOT / "data/brand_table/brands.json")
        self.stores = StoreTypes(ROOT / "data/store_types/store_keywords_learned.json",
                                 ROOT / "data/classification_v3_space/word_counts.json")

    def __call__(self, merchant, names, predictions):
        if len(names) != len(predictions):
            raise ValueError("Wrong number of predictions for receipt post-processing.")
        items = []
        for name, prediction in zip(names, predictions):
            scores = prediction.get("probabilities", {})
            if set(scores) != set(LABELS):
                raise ValueError("Post-processing requires all 12 N-category probabilities.")
            values = [scores[label] for label in LABELS]
            if any(not isinstance(p, (int, float)) or not math.isfinite(p) or p < 0 or p > 1 for p in values) or not math.isclose(sum(values), 1, abs_tol=1e-5):
                raise ValueError("Invalid classifier probability distribution.")
            items.append({"text": name, "probs": values})
        adjusted = self.adjust({"merchant": merchant, "items": items}, self.brands, self.stores)
        return [{"category": result["label"], "score": max(result["probs"]),
                 "probabilities": dict(zip(LABELS, result["probs"])),
                 "evidence": {k: v for k, v in result.items() if k not in {"label", "probs"}},
                 "method": "brand_and_context_v1_learned_keywords"} for result in adjusted]
