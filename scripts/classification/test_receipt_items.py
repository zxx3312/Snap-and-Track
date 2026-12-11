"""Score an item classifier on the reviewed real-receipt reference. Run from the repository root."""
import argparse
import hashlib
import json
from pathlib import Path

import torch
from sklearn.metrics import classification_report, confusion_matrix
from transformers import AutoModelForSequenceClassification, AutoTokenizer


REFERENCE = Path("runs/paddle_layout_20261209_202137_053ddb/receipt154_item_reference_v2.jsonl")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, help="Name under models/ and results/.")
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    args = parser.parse_args()
    model_dir = Path("models") / args.run
    # receipt154_item_reference_v4.jsonl is reported under receipt154_v4.
    out = Path("results") / args.run / ("receipt154_" + args.reference.stem.rsplit("_", 1)[-1])
    out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line) for line in args.reference.read_text(encoding="utf8").splitlines()]
    scored = [r for r in rows if r["score_classifier"]]
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir, local_files_only=True).eval()
    model.to("cuda" if torch.cuda.is_available() else "cpu")
    names = [model.config.id2label[i] for i in range(model.config.num_labels)]
    probs = []
    with torch.inference_mode():
        for i in range(0, len(scored), 64):
            batch = tokenizer([r["layout_text"] for r in scored[i:i + 64]], padding=True, truncation=True,
                              max_length=96, return_tensors="pt").to(model.device)
            probs.append(model(**batch).logits.float().softmax(1).cpu())
    probs = torch.cat(probs)
    gold = [r["gold_label"] for r in scored]
    predicted = [names[i] for i in probs.argmax(1).tolist()]
    report = classification_report(gold, predicted, labels=names, output_dict=True, zero_division=0)
    metrics = dict(model=str(model_dir), reference=str(args.reference),
                   reference_sha256=hashlib.sha256(args.reference.read_bytes()).hexdigest(),
                   input_field="layout_text", total_pages=len({r["page"] for r in rows}),
                   scored_pages=len({r["page"] for r in scored}), scored=len(scored),
                   correct=sum(g == p for g, p in zip(gold, predicted)), labels=names, report=report,
                   confusion_matrix_true_by_predicted=confusion_matrix(gold, predicted, labels=names).tolist())
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf8")
    with (out / "predictions.jsonl").open("w", encoding="utf8") as f:
        for r, p, score in zip(scored, predicted, probs.max(1).values.tolist()):
            f.write(json.dumps(dict(item_id=r["item_id"], page=r["page"], layout_text=r["layout_text"],
                                    gold_label=r["gold_label"], predicted_label=p,
                                    correct=p == r["gold_label"], confidence=round(score, 6)),
                               ensure_ascii=False) + "\n")
    print(f'{args.run}: {metrics["correct"]}/{len(scored)} accuracy {report["accuracy"]:.4f} '
          f'macro-F1 {report["macro avg"]["f1-score"]:.4f}')


if __name__ == "__main__":
    main()
