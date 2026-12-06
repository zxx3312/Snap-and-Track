"""Compare the epoch-zero, previous, and new classifiers on the v1.1 validation rows."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, MaxNLocator
import numpy as np
from datasets import load_from_disk
from sklearn.metrics import f1_score
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification

from train_item_classifier import collate, predict, save_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="distilbert_items_v1_1")
    parser.add_argument("--previous", default="distilbert_items_v1")
    args = parser.parse_args()
    result = Path("results") / args.run
    config = json.loads((result / "run.json").read_text())
    data = Path(config["data"])
    rows = [json.loads(s) for s in (result / "validation_predictions.jsonl").read_text(encoding="utf8").splitlines()]
    ds = load_from_disk(str(data / "distilbert_dataset"))["validation"]
    y = np.asarray(ds["labels"])
    assert [r["label"] for r in rows] == y.tolist()
    loader = DataLoader(ds.with_format("torch"), batch_size=config["batch_size"], collate_fn=collate)
    old = AutoModelForSequenceClassification.from_pretrained(Path("models") / args.previous, local_files_only=True).cuda()
    names = ds.features["labels"].names
    assert [old.config.id2label[i] for i in range(12)] == names
    preds = {"Base": np.array([names.index(r["base_predicted"]) for r in rows]),
             "Previous": predict(old, loader).argmax(1).numpy(),
             "Retrained": np.array([names.index(r["predicted"]) for r in rows])}
    receipts = np.array([r["source"] == "wildreceipt" for r in rows])
    new_drinks = np.array([bool(r.get("beverage_subtype")) for r in rows])
    subsets = {"All":np.ones(len(y), dtype=bool), "Catalog":~receipts, "Receipt":receipts,
               "Original receipt rows":receipts & ~new_drinks, "New drinks":new_drinks}
    comparison = {}
    for name, p in preds.items():
        comparison[name] = {}
        for subset, idx in subsets.items():
            comparison[name][subset] = dict(n=int(idx.sum()), correct=int((y[idx]==p[idx]).sum()),
                                            accuracy=float((y[idx]==p[idx]).mean()))
        comparison[name]["macro_f1"] = float(f1_score(y,p,average="macro"))
        comparison[name]["class_f1"] = dict(zip(names, f1_score(y,p,labels=range(12),average=None,zero_division=0)))
        comparison[name]["C10_as_C11"] = int(((y==9)&(p==10)).sum())
        comparison[name]["C11_as_C07"] = int(((y==10)&(p==6)).sum())
    save_json(result/"model_comparison.json",comparison)
    history = json.loads((result/"history.json").read_text())
    epochs = [h["epoch"] for h in history]
    plt.rcParams.update({"axes.spines.top":False,"axes.spines.right":False,"font.size":10})
    fig, (a,b) = plt.subplots(1,2,figsize=(10,4.4),layout="constrained")
    for ax, fields, title in [(a,[("train_loss","Train"),("validation_loss","Validation")],"Weighted cross-entropy"),
                              (b,[("accuracy","Accuracy"),("macro_f1","Macro-F1")],"Validation performance")]:
        for (field,label),color in zip(fields,["#236f85","#af4f28"]):
            ax.plot(epochs,[h[field] for h in history],marker="o",color=color,label=label)
        ax.set(title=title,xlabel="Epoch (0 = before fine-tuning)",xticks=epochs)
        ax.grid(axis="y",alpha=.2)
        ax.legend(frameon=False)
    b.yaxis.set_major_formatter(PercentFormatter(1))
    b.set_ylim(0,1)
    fig.savefig(result/"training_curves.png",dpi=170)
    plt.close(fig)
    fig,(a,b)=plt.subplots(2,1,figsize=(10,7),layout="constrained")
    groups=["All","Catalog","Receipt","Original receipt rows","New drinks"]
    for i,(name,color) in enumerate(zip(preds,["#9da6b0","#cc824a","#196f81"])):
        values=comparison[name]
        a.bar(np.arange(len(groups))+(i-1)*.24,[values[g]["accuracy"] for g in groups],
              width=.23,color=color,label=name)
        b.plot(names,list(values["class_f1"].values()),marker="o",color=color,label=name)
    a.set_xticks(range(len(groups)),[f"{g}\n(n={subsets[g].sum()})" for g in groups])
    a.set_ylabel("Accuracy")
    a.set_title("Same validation rows for all three checkpoints")
    b.set_ylabel("F1 per class")
    for ax in [a,b]:
        ax.set_ylim(0,1.05)
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.yaxis.set_major_locator(MaxNLocator(6))
        ax.grid(axis="y",alpha=.2)
    a.legend(frameon=False,ncol=3,loc="upper left",bbox_to_anchor=(0,1.04))
    fig.savefig(result/"model_comparison.png",dpi=170)
    plt.close(fig)
    print({k:{s:v[s] for s in [*groups,"macro_f1","C10_as_C11","C11_as_C07"]} for k,v in comparison.items()})


if __name__=="__main__":
    main()
