"""Schema boundaries and the real research postprocessor, without model downloads."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from uuid import uuid4
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from receipt_assembly import APP_SCHEMA, LEGACY_SCHEMA, PREVIOUS_SCHEMA, apply_classifications
from receipt_classifier import model_schema
from receipt_postprocess import ReceiptPostprocessor, LABELS


def receipt():
    return {"items": [{"predicted_category": None, "final_category": None, "review_reasons": []}], "warnings": []}


@pytest.mark.parametrize("old,new", [("C05", "N05"), ("C08", "N09"), ("C09", "N10"), ("C10", "N11"), ("C11", "N11"), ("C06", None), ("C07", None), ("C04", None)])
def test_legacy_mapping_never_guesses_split_categories(old, new):
    r = receipt()
    apply_classifications(r, [{"category": old, "confidence": .9}], LEGACY_SCHEMA)
    assert r["items"][0]["final_category"] == new
    assert r["items"][0]["model_prediction"]["category"] == old
    if new is None:
        assert r["items"][0]["review_reasons"]


def test_postprocessing_keeps_raw_output_and_validates_probabilities():
    processor = ReceiptPostprocessor()
    probs = dict.fromkeys(LABELS, .01)
    probs.update(N06=.54, N08=.36)
    prediction = {"category": "N06", "confidence": .54, "probabilities": probs}
    before = deepcopy(prediction)
    adjusted = processor("", ["NISSIN CUP NOODLES"], [prediction])
    assert prediction == before
    assert adjusted[0]["category"] == "N08" and adjusted[0]["evidence"]["brand"] == "cup noodles"
    assert sum(adjusted[0]["probabilities"].values()) == pytest.approx(1)
    r = receipt()
    apply_classifications(r, [prediction], APP_SCHEMA, adjusted)
    item = r["items"][0]
    assert item["predicted_category"] == "N06" and item["final_category"] == "N08"
    assert item["confidence"] == .54 and item["model_prediction"]["probabilities"] == probs
    assert item["review_reasons"]
    for invalid in ({"N01": 1}, {**probs, "N08": float('nan')}, dict.fromkeys(LABELS, 0)):
        with pytest.raises(ValueError):
            processor("", ["ITEM"], [{"probabilities": invalid}])


def test_export_schema_detects_labels_and_rejects_configuration_mismatch():
    directory = ROOT / ".test_runs" / ("schema_" + uuid4().hex)
    directory.mkdir(parents=True)
    for prefix, schema in (("C", LEGACY_SCHEMA), ("N", APP_SCHEMA)):
        (directory / "config.json").write_text(json.dumps({"model_type": "distilbert", "id2label": {str(i): f"{prefix}{i+1:02d}" for i in range(12)}}), encoding="utf-8")
        assert model_schema(directory) == schema
        with pytest.raises(ValueError, match="does not match"):
            model_schema(directory, APP_SCHEMA if prefix == "C" else PREVIOUS_SCHEMA)


def test_schema_id_mismatch_is_rejected_instead_of_relabelled():
    with pytest.raises(ValueError, match="invalid category"):
        apply_classifications(receipt(), [{"category": "C08", "confidence": .8}], APP_SCHEMA)


def test_current_export_loader_preserves_label_ids_and_all_probabilities(monkeypatch):
    # A tiny untrained fixture exercises loading only; it is not an application model.
    monkeypatch.setenv("USE_TF", "0")
    monkeypatch.setenv("USE_FLAX", "0")
    from transformers import DistilBertConfig, DistilBertForSequenceClassification, BertTokenizerFast
    from receipt_classifier import load_classifier
    directory = ROOT / ".test_runs" / ("n_export_" + uuid4().hex)
    directory.mkdir(parents=True)
    (directory / "vocab.txt").write_text("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\nmilk\nbread\napple\n", encoding="utf-8")
    BertTokenizerFast(vocab_file=str(directory / "vocab.txt")).save_pretrained(directory)
    labels = list(reversed(LABELS))
    config = DistilBertConfig(vocab_size=8, n_layers=1, n_heads=2, dim=8, hidden_dim=16,
                             num_labels=12, id2label=dict(enumerate(labels)),
                             label2id={label: i for i, label in enumerate(labels)})
    DistilBertForSequenceClassification(config).save_pretrained(directory, safe_serialization=True)
    predict, metadata = load_classifier(directory, directory / "cache", "cpu")
    predictions = predict(["milk", "bread"])
    assert metadata["labels"] == LABELS
    assert predict([]) == []
    for prediction in predictions:
        assert set(prediction["probabilities"]) == set(LABELS)
        assert sum(prediction["probabilities"].values()) == pytest.approx(1)
        assert prediction["confidence"] == max(prediction["probabilities"].values())
        assert prediction["category"] == max(prediction["probabilities"], key=prediction["probabilities"].get)
