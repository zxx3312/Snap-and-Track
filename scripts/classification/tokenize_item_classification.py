"""Pack the labeled JSONL as a Hugging Face DatasetDict for DistilBERT."""
import argparse
import json
from pathlib import Path

from datasets import ClassLabel, Dataset, DatasetDict, load_from_disk
from transformers import AutoTokenizer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/classification"))
    parser.add_argument("--tokenizer", default=None, help="Defaults to the tokenizer inside --data.")
    args = parser.parse_args()
    spec = json.loads((args.data / "manifest.json").read_text(encoding="utf8"))
    labels = ClassLabel(names=[spec["labels"][str(i)]["category_id"] for i in range(12)])
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer or str(args.data / "tokenizer"))
    ds = DatasetDict()
    for split in ("train", "validation"):
        with (args.data / f"{split}.jsonl").open(encoding="utf8") as f:
            rows = [json.loads(line) for line in f]
        batch = tokenizer([r["text"] for r in rows], truncation=True, max_length=96,
                          padding="max_length", return_token_type_ids=False)
        ds[split] = Dataset.from_dict({**batch, "labels": [r["label"] for r in rows]})
        ds[split] = ds[split].cast_column("labels", labels)
    path = args.data / "distilbert_dataset"
    ds.save_to_disk(str(path))
    saved = load_from_disk(str(path))
    for split, data in saved.items():
        assert data.num_rows == ds[split].num_rows
        assert set(data.unique("labels")) == set(range(12))
        assert data.features["labels"].names == labels.names
        assert all(len(ids) == len(mask) == 96 and ids[0] == tokenizer.cls_token_id
                   for ids, mask in zip(data["input_ids"], data["attention_mask"]))
    print(saved)


if __name__ == "__main__":
    main()
