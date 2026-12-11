"""Offline DistilBERT fine-tuning. Run from the repository root with a CUDA GPU."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unicodedata

import numpy as np
import torch
from datasets import load_from_disk
from sklearn.metrics import accuracy_score, classification_report, f1_score
from torch.utils.data import DataLoader
from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                          get_linear_schedule_with_warmup, set_seed)


DATA = Path("data/classification")
BASE = Path("models/distilbert-base-uncased")
LABELS = list(range(12))
CONFIG = dict(seed=441, epochs=4, batch_size=16, accumulation=2, learning_rate=2e-5,
              weight_decay=.01, warmup_fraction=.1, gradient_clip=1., max_length=96,
              selection="validation macro-F1 over all 12 classes, earliest tie",
              loss="inverse-square-root training class frequency, normalized to mean sample weight one")


def save_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def audit(ds, tokenizer, directory):
    rows = {}
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf8"))
    names = [manifest["labels"][str(i)]["category_id"] for i in LABELS]
    for split in ("train", "validation"):
        rows[split] = [json.loads(s) for s in (directory / f"{split}.jsonl").read_text(encoding="utf8").splitlines()]
        raw, data = rows[split], ds[split]
        assert len(raw) == len(data) and set(data.unique("labels")) == set(LABELS)
        assert data.features["labels"].names == names
        assert all(r["category_id"] == names[r["label"]] and r["text"].strip() for r in raw)
        assert [r["label"] for r in raw] == data["labels"]
        encoded = tokenizer([r["text"] for r in raw], padding="max_length", truncation=True,
                            max_length=CONFIG["max_length"])
        for field in ("attention_mask", "input_ids"):
            assert encoded[field] == data[field]
    for field in ("group", "item_text"):
        groups = [{normalized(r[field]) for r in split} for split in rows.values()]
        assert not groups[0].intersection(groups[1]), field
    return rows, names


def collate(rows):
    # Drop right padding from the stored tensors batch by batch.
    mask = torch.stack([r["attention_mask"] for r in rows])
    length = min(mask.shape[1], 8 * math.ceil(mask.sum(1).max().item() / 8))
    return dict(input_ids=torch.stack([r["input_ids"][:length] for r in rows]),
                attention_mask=mask[:, :length], labels=torch.stack([r["labels"] for r in rows]))


@torch.inference_mode()
def predict(model, loader):
    model.eval()
    logits = []
    for batch in loader:
        logits.append(model(**{k: v.cuda() for k, v in batch.items() if k != "labels"}).logits.cpu())
    return torch.cat(logits).float().softmax(1)


def metrics(y, p):
    return dict(samples=len(y), accuracy=accuracy_score(y, p),
                macro_f1=f1_score(y, p, labels=LABELS, average="macro", zero_division=0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="distilbert_items_v1")
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--seed", type=int, default=CONFIG["seed"])
    args = parser.parse_args()
    CONFIG["seed"] = args.seed  # Recorded in run.json with the rest of CONFIG.
    set_seed(CONFIG["seed"])
    assert torch.cuda.is_available()
    tokenizer = AutoTokenizer.from_pretrained(BASE, local_files_only=True)
    ds = load_from_disk(str(args.data / "distilbert_dataset"))
    raw, names = audit(ds, tokenizer, args.data)
    best_path = Path("models") / args.run
    result = Path("results") / args.run
    if best_path.exists() or result.exists():
        raise FileExistsError("Choose a fresh --run name to preserve existing training runs.")
    result.mkdir(parents=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE, num_labels=len(names), local_files_only=True,
        id2label=dict(enumerate(names)), label2id={v: i for i, v in enumerate(names)}).cuda()
    train, val = [DataLoader(ds[s].with_format("torch"), batch_size=CONFIG["batch_size"],
                             shuffle=s == "train", collate_fn=collate) for s in ("train", "validation")]
    counts = np.bincount(ds["train"]["labels"])
    weights = np.power(counts, -.5)
    weights /= np.average(weights, weights=counts)
    criterion = torch.nn.CrossEntropyLoss(weight=torch.tensor(weights, device="cuda", dtype=torch.float32),
                                          reduction="sum")
    params = list(model.named_parameters())
    opt = torch.optim.AdamW([{"params": [p for n, p in params if p.ndim > 1], "weight_decay": .01},
                             {"params": [p for n, p in params if p.ndim == 1], "weight_decay": 0}],
                            lr=CONFIG["learning_rate"])
    total = math.ceil(len(train) / CONFIG["accumulation"]) * CONFIG["epochs"]
    sched = get_linear_schedule_with_warmup(opt, round(CONFIG["warmup_fraction"] * total), total)
    save_json(result / "run.json", dict(**CONFIG, gpu=torch.cuda.get_device_name(), torch=torch.__version__,
              base_revision=(BASE / "revision.txt").read_text().strip(), optimizer_steps=total,
              data=str(args.data), split_sha256={s: hashlib.sha256((args.data / f"{s}.jsonl").read_bytes()).hexdigest() for s in raw},
              train_class_counts=counts.tolist(), class_weights=weights.tolist()))
    y = np.array(ds["validation"]["labels"])
    def evaluate(probs):
        nll = -np.log(probs.numpy()[np.arange(len(y)), y].clip(1e-30))
        return dict(validation_loss=float(np.mean(nll * weights[y])), **metrics(y, probs.argmax(1).numpy()))

    base_probs = predict(model, val)
    history = [dict(epoch=0, train_loss=None, **evaluate(base_probs))]
    print(history[0], flush=True)
    save_json(result / "history.json", history)
    best = -1
    # A temporary checkpoint holds the current winner until all epochs finish.
    with TemporaryDirectory(dir=result) as tmp:
        for epoch in range(1, CONFIG["epochs"] + 1):
            model.train()
            loss_sum = 0.
            group_size = 0
            for i, batch in enumerate(train, 1):
                labels = batch.pop("labels").cuda()
                logits = model(**{k: v.cuda() for k, v in batch.items()}).logits
                loss = criterion(logits, labels)
                if not torch.isfinite(loss):
                    raise ValueError("Non-finite training loss")
                loss.backward()
                group_size += len(labels)
                loss_sum += loss.item()
                if i % CONFIG["accumulation"] == 0 or i == len(train):
                    for p in model.parameters():
                        if p.grad is not None:
                            p.grad.div_(group_size)
                    torch.nn.utils.clip_grad_norm_(model.parameters(), CONFIG["gradient_clip"], error_if_nonfinite=True)
                    opt.step()
                    sched.step()
                    opt.zero_grad(set_to_none=True)
                    group_size = 0
            probs = predict(model, val)
            report = evaluate(probs)
            history.append(dict(epoch=epoch, train_loss=loss_sum / len(ds["train"]), **report))
            print(history[-1], flush=True)
            save_json(result / "history.json", history)
            if report["macro_f1"] > best:
                best, selected = report["macro_f1"], epoch
                model.save_pretrained(tmp)
        del model, opt
        model = AutoModelForSequenceClassification.from_pretrained(tmp, local_files_only=True).cuda()
        probs = predict(model, val)
        predictions = probs.argmax(1).numpy()
        assert abs(metrics(y, predictions)["macro_f1"] - best) < 1e-9
        model.save_pretrained(best_path)
        tokenizer.save_pretrained(best_path)
    sources = np.array([r["source"] for r in raw["validation"]])
    summary = dict(best_epoch=selected, overall=metrics(y, predictions), by_source={},
                   per_class=classification_report(y, predictions, labels=LABELS, target_names=names,
                                                   output_dict=True, zero_division=0))
    for source in sorted(set(sources)):
        idx = sources == source
        summary["by_source"][source] = dict(metrics(y[idx], predictions[idx]),
            present_classes=len(set(y[idx])), macro_f1_present=f1_score(y[idx], predictions[idx],
            labels=np.unique(y[idx]), average="macro", zero_division=0))
    save_json(result / "validation_metrics.json", summary)
    with (result / "validation_predictions.jsonl").open("w", encoding="utf8") as f:
        for i, (r, pred, score) in enumerate(zip(raw["validation"], predictions, probs.max(1).values.tolist())):
            f.write(json.dumps(dict(**r, predicted=names[pred], confidence=score,
                                    base_predicted=names[base_probs[i].argmax().item()],
                                    base_confidence=base_probs[i].max().item()), ensure_ascii=False) + "\n")
    print(summary["overall"], flush=True)


if __name__ == "__main__":
    main()
