"""Offline 12-class receipt item baselines aligned with train_item_classifier.py."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import unicodedata

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, PercentFormatter
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score)


DATA = Path("data/classification_v2")
RECEIPT154_PATH = Path("runs/paddle_layout_20261209_202137_053ddb/receipt154_item_reference_v2.jsonl")
LABELS = list(range(12))
SEED = 441


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def save_confusion_csv(path, cm, names):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["true\\pred", *names])
        for name, row in zip(names, cm):
            writer.writerow([name, *row.tolist()])


def save_confusion_png(path, cm, names, title):
    path.parent.mkdir(parents=True, exist_ok=True)
    row_sums = cm.sum(axis=1, keepdims=True)
    norm = np.divide(cm, row_sums, out=np.zeros_like(cm, dtype=float), where=row_sums > 0)
    fig, ax = plt.subplots(figsize=(8.2, 6.8), layout="constrained")
    im = ax.imshow(norm, cmap="Blues", vmin=0.0, vmax=1.0)
    ax.set_xticks(range(len(names)), names, rotation=45, ha="right")
    ax.set_yticks(range(len(names)), names)
    ax.set(xlabel="Predicted", ylabel="True", title=title)
    for i in range(len(names)):
        for j in range(len(names)):
            val = cm[i, j]
            if val > 0:
                color = "white" if norm[i, j] > 0.55 else "#1f2937"
                ax.text(j, i, str(val), ha="center", va="center", color=color, fontsize=8)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, format=PercentFormatter(1))
    fig.savefig(path, dpi=170)
    plt.close(fig)


def plot_baseline_comparison(out_dir, full_metrics, names):
    if not full_metrics:
        return
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
    fig, (a, b) = plt.subplots(2, 1, figsize=(10.5, 7.2), layout="constrained")
    groups = [
        ("Validation\n(All)", "validation", "overall"),
        ("Open Food Facts\n(Catalog)", "validation", "openfoodfacts"),
        ("WildReceipt\n(Receipt)", "validation", "wildreceipt"),
        ("Receipt154\n(Self-collected)", "receipt154", "overall"),
    ]
    colors = {"lookup": "#9da6b0", "tfidf_logreg": "#cc824a", "sbert_logreg": "#196f81"}
    labels = {"lookup": "Lookup", "tfidf_logreg": "TF-IDF + LogReg", "sbert_logreg": "SBERT + LogReg"}
    active = list(full_metrics.keys())
    width = 0.72 / max(1, len(active))
    for i, name in enumerate(active):
        offset = (i - (len(active) - 1) / 2) * width
        accs = []
        for _, split_name, key in groups:
            m = full_metrics[name].get(split_name, {})
            if key == "overall":
                accs.append(m.get("overall", {}).get("accuracy", 0.0))
            else:
                accs.append(m.get("by_source", {}).get(key, {}).get("accuracy", 0.0))
        a.bar(np.arange(len(groups)) + offset, accs, width=width * 0.94,
              color=colors.get(name, "#4b5563"), label=labels.get(name, name))
        val_per_class = full_metrics[name].get("validation", {}).get("per_class", {})
        f1s = [val_per_class.get(c, {}).get("f1-score", 0.0) for c in names]
        b.plot(names, f1s, marker="o", color=colors.get(name, "#4b5563"), label=labels.get(name, name))

    a.set_xticks(range(len(groups)), [g[0] for g in groups])
    a.set_ylabel("Accuracy")
    a.set_title("Baseline Comparison across Validation & Self-Collected Receipt154")
    b.set_ylabel("Validation F1 per class")
    for ax in (a, b):
        ax.set_ylim(0, 1.05)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.yaxis.set_major_locator(MaxNLocator(6))
        ax.grid(axis="y", alpha=0.2)
    a.legend(frameon=False, ncol=len(active), loc="upper right")
    fig.savefig(out_dir / "baseline_comparison.png", dpi=170)
    plt.close(fig)


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def load_v2_splits(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf8"))
    names = [manifest["labels"][str(i)]["category_id"] for i in LABELS]
    rows = {}
    for split in ("train", "validation"):
        rows[split] = [
            json.loads(line)
            for line in (directory / f"{split}.jsonl").read_text(encoding="utf8").splitlines()
            if line.strip()
        ]
        assert set(r["label"] for r in rows[split]) == set(LABELS), f"Missing labels in {split}"
        assert all(r["category_id"] == names[r["label"]] and r["text"].strip() for r in rows[split])
    for field in ("group", "item_text"):
        groups = [{normalized(r[field]) for r in split} for split in rows.values()]
        assert not groups[0].intersection(groups[1]), f"Leakage detected on {field}"
    return rows, names


def load_receipt154(path, names):
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]
    scored = []
    for r in rows:
        if r.get("score_classifier") is True:
            label_idx = names.index(r["gold_label"])
            scored.append({
                "text": r["layout_text"],
                "label": label_idx,
                "category_id": r["gold_label"],
                "source": "receipt154",
                "item_id": r["item_id"],
                "page": r["page"],
            })
    return scored


def add_stores(rows, pages_dir):
    """Give the receipt rows the v12 input "item [SEP] store"; no other receipt-level information is used."""
    from build_store_input import model_text, segmenter
    from evaluate_postprocess import merchant
    segment = segmenter()
    stores = {page: merchant(pages_dir / f"page_{page:04d}") for page in {r["page"] for r in rows}}
    return [{**r, "item_text": r["text"], "text": model_text(r["text"], stores[r["page"]], segment)} for r in rows]


def metrics(y, p):
    return dict(
        samples=int(len(y)),
        accuracy=float(accuracy_score(y, p)),
        macro_f1=float(f1_score(y, p, labels=LABELS, average="macro", zero_division=0)),
    )


def evaluate_predictions(rows, preds, names):
    y = np.array([r["label"] for r in rows])
    p = np.asarray(preds)
    sources = np.array([r["source"] for r in rows])
    cm = confusion_matrix(y, p, labels=LABELS)
    summary = dict(
        overall=metrics(y, p),
        by_source={},
        per_class=classification_report(
            y, p, labels=LABELS, target_names=names, output_dict=True, zero_division=0
        ),
        confusion_matrix=cm.tolist(),
    )
    for source in sorted(set(sources)):
        idx = sources == source
        summary["by_source"][source] = dict(
            metrics(y[idx], p[idx]),
            present_classes=int(len(set(y[idx]))),
            macro_f1_present=float(
                f1_score(y[idx], p[idx], labels=np.unique(y[idx]), average="macro", zero_division=0)
            ),
        )
    return summary, cm


def save_predictions_jsonl(path, rows, preds, probs, names):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf8") as f:
        for i, (r, pred) in enumerate(zip(rows, preds)):
            conf = float(probs[i].max()) if probs is not None else 1.0
            f.write(json.dumps({**r, "predicted": names[int(pred)], "confidence": conf}, ensure_ascii=False) + "\n")


class LookupBaseline:
    def fit(self, train_rows):
        text_counts = defaultdict(Counter)
        item_counts = defaultdict(Counter)
        global_counts = Counter()
        for r in train_rows:
            y = r["label"]
            text_counts[normalized(r["text"])][y] += 1
            item_counts[normalized(r["item_text"])][y] += 1
            global_counts[y] += 1
        self.text_map = {k: min(c.items(), key=lambda kv: (-kv[1], kv[0]))[0] for k, c in text_counts.items()}
        self.item_map = {k: min(c.items(), key=lambda kv: (-kv[1], kv[0]))[0] for k, c in item_counts.items()}
        self.default_label = int(min(global_counts.items(), key=lambda kv: (-kv[1], kv[0]))[0])
        return self

    def predict(self, rows):
        preds = []
        for r in rows:
            key_text, key_item = normalized(r["text"]), normalized(r.get("item_text", r["text"]))
            if key_text in self.text_map:
                preds.append(self.text_map[key_text])
            elif key_item in self.item_map:
                preds.append(self.item_map[key_item])
            else:
                preds.append(self.default_label)
        return np.array(preds), None

    def save(self, model_dir, names):
        save_json(
            model_dir / "model.json",
            {
                "type": "lookup",
                "labels": names,
                "default_label": self.default_label,
                "text_map": self.text_map,
                "item_map": self.item_map,
            },
        )


class TfidfLogRegBaseline:
    def __init__(self, sample_weights):
        self.sample_weights = sample_weights
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        self.clf = LogisticRegression(max_iter=1000, random_state=SEED)

    def fit(self, train_rows):
        X = self.vectorizer.fit_transform([r["text"] for r in train_rows])
        y = np.array([r["label"] for r in train_rows])
        self.clf.fit(X, y, sample_weight=self.sample_weights[y])
        return self

    def predict(self, rows):
        X = self.vectorizer.transform([r["text"] for r in rows])
        return self.clf.predict(X), self.clf.predict_proba(X)

    def save(self, model_dir, names):
        model_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {"type": "tfidf_logreg", "labels": names, "vectorizer": self.vectorizer, "clf": self.clf},
            model_dir / "model.joblib",
        )


class SbertLogRegBaseline:
    def __init__(self, sample_weights, model_name="all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer
        self.model_name = model_name
        self.sample_weights = sample_weights
        self.encoder = SentenceTransformer(model_name)
        self.clf = LogisticRegression(max_iter=1000, random_state=SEED)

    def fit(self, train_rows):
        X = self.encoder.encode([r["text"] for r in train_rows], show_progress_bar=False, normalize_embeddings=True)
        y = np.array([r["label"] for r in train_rows])
        self.clf.fit(X, y, sample_weight=self.sample_weights[y])
        return self

    def predict(self, rows):
        X = self.encoder.encode([r["text"] for r in rows], show_progress_bar=False, normalize_embeddings=True)
        return self.clf.predict(X), self.clf.predict_proba(X)

    def save(self, model_dir, names):
        model_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {"type": "sbert_logreg", "encoder_name": self.model_name, "labels": names, "clf": self.clf},
            model_dir / "model.joblib",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--test-154", type=Path, default=RECEIPT154_PATH)
    parser.add_argument("--out", type=Path, default=Path("results/baselines_v2"))
    parser.add_argument("--models-dir", type=Path, default=Path("models/baselines_v2"))
    parser.add_argument(
        "--models",
        nargs="+",
        default=["lookup", "tfidf_logreg", "sbert_logreg"],
        choices=["lookup", "tfidf_logreg", "sbert_logreg"],
    )
    parser.add_argument("--store-input", action="store_true",
                        help="Add the store name to the receipt test rows, as in the v12 training data.")
    args = parser.parse_args()

    raw, names = load_v2_splits(args.data)
    test_154 = load_receipt154(args.test_154, names)
    if args.store_input:
        test_154 = add_stores(test_154, args.test_154.parent)
    y_train = np.array([r["label"] for r in raw["train"]])
    counts = np.bincount(y_train, minlength=len(LABELS))
    weights = np.power(counts, -0.5)
    weights /= np.average(weights, weights=counts)

    run_meta = dict(
        seed=SEED,
        data=str(args.data),
        test_154=str(args.test_154) if test_154 else None,
        models_dir=str(args.models_dir),
        test_store_input=args.store_input,
        loss_alignment="inverse-square-root training class frequency, normalized to mean sample weight one",
        split_sha256={
            s: hashlib.sha256((args.data / f"{s}.jsonl").read_bytes()).hexdigest()
            for s in ("train", "validation")
        },
        train_class_counts=counts.tolist(),
        class_weights=weights.tolist(),
    )
    save_json(args.out / "run.json", run_meta)

    comparison = {}
    full_metrics = {}
    for model_name in args.models:
        if model_name == "lookup":
            model = LookupBaseline()
        elif model_name == "tfidf_logreg":
            model = TfidfLogRegBaseline(weights)
        elif model_name == "sbert_logreg":
            try:
                model = SbertLogRegBaseline(weights)
            except ImportError as exc:
                print(f"[SKIP] sbert_logreg requires sentence_transformers/torch ({exc})")
                continue

        model.fit(raw["train"])
        model.save(args.models_dir / model_name, names)
        model_dir = args.out / model_name
        comparison[model_name] = {}
        full_metrics[model_name] = {}

        for split_name, split_rows in [("validation", raw["validation"]), ("receipt154", test_154)]:
            if not split_rows:
                continue
            preds, probs = model.predict(split_rows)
            summary, cm = evaluate_predictions(split_rows, preds, names)
            save_json(model_dir / f"{split_name}_metrics.json", summary)
            save_confusion_csv(model_dir / f"{split_name}_confusion.csv", cm, names)
            save_confusion_png(
                model_dir / f"{split_name}_confusion.png",
                cm,
                names,
                f"{model_name} — {split_name} confusion matrix (n={len(split_rows)})",
            )
            save_predictions_jsonl(model_dir / f"{split_name}_predictions.jsonl", split_rows, preds, probs, names)
            comparison[model_name][split_name] = {
                "overall": summary["overall"],
                "by_source": summary["by_source"],
            }
            full_metrics[model_name][split_name] = summary

        print(f"=== {model_name} saved to {args.models_dir / model_name} ===")

    save_json(args.out / "comparison_summary.json", comparison)
    plot_baseline_comparison(args.out, full_metrics, names)


if __name__ == "__main__":
    main()
