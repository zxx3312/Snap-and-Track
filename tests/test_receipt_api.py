"""Offline API/assembly checks; model predictions are injected, never fabricated in production."""
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import sys
from threading import Event
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from receipt_api import create_app
from receipt_assembly import assemble, apply_classifications, APP_SCHEMA, LEGACY_SCHEMA, money, receipt_date
from receipt_ocr import dump_json
from receipt_service import Settings, ReceiptPipeline, prepare_preview


@pytest.fixture
def settings():
    return Settings(data_dir=ROOT / ".test_runs" / ("api_" + uuid4().hex))


def token(word_id, text, label, box, line_id=None):
    return dict(word_id=word_id, ocr_region_id=word_id, text=text, label=label,
                box=box, confidence=.95, line_id=word_id if line_id is None else line_id)


def fields():
    return [token(0, "TEST MARKET", "MERCHANT", [100, 20, 400, 50]),
            token(1, "12/11/2026", "DATE", [100, 60, 400, 90]),
            token(2, "MILK", "ITEM_NAME", [100, 200, 400, 230]),
            token(3, "$3.48", "LINE_AMOUNT", [700, 200, 850, 230]),
            token(4, "3.48", "SUBTOTAL", [700, 600, 850, 630]),
            token(5, "0.28", "TAX", [700, 650, 850, 680]),
            token(6, "3.76", "TOTAL", [700, 700, 850, 730])]


def receipt(tokens=None):
    return assemble(fields() if tokens is None else tokens, [500, 1000], "test", "http://testserver/preview", "test.png", "image/png")


def png():
    stream = BytesIO()
    Image.new("RGB", (50, 100), "white").save(stream, "PNG")
    return stream.getvalue()


def wait_job(client, job_id):
    end = time.monotonic() + 5
    while time.monotonic() < end:
        response = client.get(f"/receipt-jobs/{job_id}")
        assert response.status_code == 200
        status = response.json()
        if status["status"] in {"complete", "failed", "cancelled"}:
            return status
        time.sleep(.01)
    pytest.fail("Job did not finish")


def injected_pipeline(directory, metadata, report):
    for stage in ("ocr", "fields", "pairing", "classification"):
        report(stage)
    result = assemble(fields(), metadata["image_size"], metadata["job_id"], metadata["image_url"],
                      metadata["file_name"], metadata["file_type"])
    apply_classifications(result, [{"category": "N05", "confidence": .82}], APP_SCHEMA)
    return result


def test_pairing_uses_geometry_and_preserves_pixel_coordinate_space():
    r = receipt()
    assert r["items"][0]["price_cents"] == 348
    assert r["items"][0]["box"] == [50, 200, 200, 230]
    assert r["store"] == "TEST MARKET" and r["date"] == "2026-12-11"
    assert (r["subtotal_cents"], r["tax_cents"], r["total_cents"]) == (348, 28, 376)
    assert not r["confirmed"]


def test_does_not_reuse_a_price_or_guess_an_ambiguous_amount():
    data = fields()
    data.append(token(7, "BREAD", "ITEM_NAME", [420, 200, 650, 230]))
    assert all(i["price_cents"] is None for i in receipt(data)["items"])
    data = fields()
    data[3]["label"] = "ITEM_PRICE_UNSPECIFIED"
    assert receipt(data)["items"][0]["review_reasons"]
    data.append(token(7, "2", "QUANTITY", [50, 200, 90, 230]))
    assert receipt(data)["items"][0]["price_cents"] is None
    assert money("$ 1,234.56") == 123456
    assert money("3.48 5.00") is None
    assert money("-3.48") is None
    assert money("34B") is None


def test_missing_fields_and_conflicting_totals_are_not_invented():
    r = receipt([])
    assert r["store"] == r["date"] == "" and r["total_cents"] is None and not r["items"]
    assert receipt(fields() + [token(7, "99.99", "TOTAL", [700, 800, 850, 830])])["total_cents"] is None


def test_english_dates_and_merchant_contact_lines():
    assert receipt_date("Nov 20 2026 4:39P") == "2026-11-20"
    assert receipt_date("SEPT. 2nd, 2026") == "2026-09-02"
    assert receipt_date("February 30 2026") == ""
    assert receipt_date("Nov 20 2026 and 11/21/2026") == ""
    r = receipt(fields() + [token(7, "help@example.edu", "MERCHANT", [100, 100, 400, 130]),
                            token(8, "www.example.edu", "MERCHANT", [100, 900, 400, 930])])
    assert r["store"] == "TEST MARKET"


def test_following_row_price_requires_unique_match_and_review():
    data = fields()
    data[3]["box"] = [700, 235, 850, 260]
    data[3]["label"] = "ITEM_PRICE_UNSPECIFIED"
    r = receipt(data)
    assert r["items"][0]["price_cents"] == 348
    assert any("following row" in s for s in r["items"][0]["review_reasons"])
    data.append(token(7, "2@", "QUANTITY", [50, 235, 90, 260]))
    assert receipt(data)["items"][0]["price_cents"] is None
    data.append(token(8, "$3.48", "ITEM_PRICE_UNSPECIFIED", [150, 235, 290, 260]))
    assert receipt(data)["items"][0]["price_cents"] == 348
    data[-1]["text"] = "$1.74"
    assert receipt(data)["items"][0]["price_cents"] is None


def test_same_row_item_wins_over_previous_row_and_tax_flags_are_auditable():
    data = fields()
    data[3]["box"] = [700, 235, 850, 260]
    data.extend([token(7, "APPLES", "ITEM_NAME", [100, 235, 400, 260]),
                 token(8, "NF", "ITEM_NAME", [550, 235, 600, 260])])
    r = receipt(data)
    assert [(i["name"], i["price_cents"]) for i in r["items"]] == [("MILK", None), ("APPLES", 348)]
    assert r["omitted_candidates"][0]["text"] == "NF"
    data = fields()
    data[2]["text"] = "NF"
    assert receipt(data)["items"][0]["name"] == "NF"  # Never discard standalone abbreviations.


def test_legacy_category_does_not_silently_relabel_canned_fish():
    r = receipt()
    apply_classifications(r, [{"category": "C04", "confidence": .91}], LEGACY_SCHEMA)
    item = r["items"][0]
    assert item["model_prediction"]["category"] == "C04"
    assert item["predicted_category"] is None and item["final_category"] is None
    assert r["warnings"] and item["review_reasons"]
    r = receipt()
    apply_classifications(r, [{"category": "C05", "confidence": .82}], LEGACY_SCHEMA)
    assert r["items"][0]["final_category"] == "N05"


def test_upload_poll_preview_and_result_survive_restart(settings):
    with TestClient(create_app(settings, injected_pipeline)) as client:
        response = client.post("/receipt-jobs", files={"file": ("receipt.png", png(), "image/png")},
                               headers={"Origin": "http://127.0.0.1:5173"})
        assert response.status_code == 202
        assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
        job_id = response.json()["job_id"]
        result = wait_job(client, job_id)
        assert result["status"] == "complete"
        assert result["receipt"]["items"][0]["price_cents"] == 348
        assert result["receipt"]["items"][0]["predicted_category"] == "N05"
        preview = client.get(result["receipt"]["image_url"])
        assert preview.status_code == 200 and preview.headers["content-type"] == "image/png"
    with TestClient(create_app(settings, injected_pipeline)) as client:
        assert client.get(f"/receipt-jobs/{job_id}").json() == result
        assert client.get("/receipt-jobs/not-a-uuid").status_code == 404
        assert "access-control-allow-origin" not in client.get("/health", headers={"Origin": "https://example.com"}).headers


@pytest.mark.parametrize("name,body,code", [("test.txt", b"text", 415), ("empty.png", b"", 422),
                                            ("broken.png", b"not an image", 422),
                                            ("broken.pdf", b"not a PDF", 422)])
def test_rejects_bad_uploads(settings, name, body, code):
    with TestClient(create_app(settings, injected_pipeline)) as client:
        response = client.post("/receipt-jobs", files={"file": (name, body)})
        assert response.status_code == code
        assert not list((settings.data_dir / "jobs").glob("*/status.json"))


def test_rejects_oversize_and_multipage_pdf(settings):
    with TestClient(create_app(replace(settings, max_upload_bytes=8), injected_pipeline)) as client:
        assert client.post("/receipt-jobs", files={"file": ("large.png", png())}).status_code == 413
    with pymupdf.open() as pdf:
        pdf.new_page(); pdf.new_page()
        data = pdf.tobytes()
    with TestClient(create_app(settings, injected_pipeline)) as client:
        response = client.post("/receipt-jobs", files={"file": ("two.pdf", data, "application/pdf")})
        assert response.status_code == 422 and "one-page" in response.json()["detail"]


def test_single_pdf_and_exif_preview(settings):
    settings.data_dir.mkdir(parents=True)
    with pymupdf.open() as pdf:
        pdf.new_page(width=72, height=144)
        pdf.save(settings.data_dir / "one.pdf")
    assert prepare_preview(settings.data_dir / "one.pdf", settings.data_dir / "pdf.png") == [200, 400]
    image = Image.new("RGB", (40, 60), "white")
    exif = Image.Exif(); exif[274] = 6
    image.save(settings.data_dir / "rotated.jpg", exif=exif)
    assert prepare_preview(settings.data_dir / "rotated.jpg", settings.data_dir / "rotated.png") == [60, 40]


def test_failures_cancel_and_queue_limit_are_visible(settings):
    def broken(*args):
        raise ValueError("The configured model is missing.")
    with TestClient(create_app(settings, broken)) as client:
        job_id = client.post("/receipt-jobs", files={"file": ("test.png", png())}).json()["job_id"]
        assert wait_job(client, job_id)["error"] == "The configured model is missing."
    gate, entered = Event(), Event()
    def blocking(directory, metadata, report):
        entered.set()
        assert gate.wait(5)
        return injected_pipeline(directory, metadata, report)
    with TestClient(create_app(replace(settings, max_pending=1), blocking)) as client:
        try:
            job_id = client.post("/receipt-jobs", files={"file": ("test.png", png())}).json()["job_id"]
            assert entered.wait(2)
            assert client.post("/receipt-jobs", files={"file": ("test.png", png())}).status_code == 429
            assert client.delete(f"/receipt-jobs/{job_id}").json()["status"] == "cancelling"
        finally:
            gate.set()
        assert wait_job(client, job_id)["status"] == "cancelled"


def test_interrupted_job_becomes_failed_after_restart(settings):
    job_id = str(uuid4())
    directory = settings.data_dir / "jobs" / job_id
    directory.mkdir(parents=True)
    dump_json(directory / "status.json", {"status": "running", "stage": "fields", "job_id": job_id})
    with TestClient(create_app(settings, injected_pipeline)) as client:
        assert client.get(f"/receipt-jobs/{job_id}").json()["status"] == "failed"


@pytest.mark.parametrize("schema", [LEGACY_SCHEMA, APP_SCHEMA])
def test_pipeline_connects_ocr_fields_pairing_classifier(monkeypatch, settings, schema):
    import receipt_service as service
    settings.data_dir.mkdir(parents=True)
    image_path = settings.data_dir / "preview.png"
    Image.new("RGB", (1000, 1000), "white").save(image_path)
    tokens = fields()
    tokens[0]["text"] = "MARKET"
    raw = {"rec_texts": [t["text"] for t in tokens], "rec_scores": [.95] * len(tokens),
           "rec_boxes": [t["box"] for t in tokens], "text_word": [[t["text"]] for t in tokens],
           "text_word_boxes": [[t["box"]] for t in tokens]}
    class Engine:
        def predict(self, **kwargs):
            assert kwargs["input"].shape == (1000, 1000, 3)
            return [raw]
    pipeline = ReceiptPipeline(settings)
    pipeline.schema = schema
    monkeypatch.setattr(pipeline, "check", lambda: [])
    monkeypatch.setattr(service, "create_paddle_engine", lambda config: Engine())
    monkeypatch.setattr(service, "load_field_predictor", lambda *args: (lambda path, units: tokens, {}))
    def classify(names):
        if schema == LEGACY_SCHEMA:
            return [{"category": "C05", "confidence": .82} for _ in names]
        probabilities = {f"N{i:02d}": .89 if i == 5 else .01 for i in range(1, 13)}
        return [{"category": "N05", "confidence": .89, "probabilities": probabilities} for _ in names]
    monkeypatch.setattr(service, "load_classifier", lambda *args: (classify, {}))
    stages = []
    result = pipeline(settings.data_dir, {"job_id": "test", "image_size": [1000, 1000],
                      "image_url": "http://testserver/preview", "file_name": "test.png", "file_type": "image/png"}, stages.append)
    assert stages == ["ocr", "fields", "pairing", "classification"]
    assert result["items"][0]["price_cents"] == 348
    assert result["items"][0]["final_category"] == "N05"
    assert len(result["raw_fields"]) == len(tokens)
    assert len(result["raw_ocr"]["units"]) == len(tokens)
    assert len([c for c in result["recognition_candidates"] if c["source"] == "layoutlmv3"]) == len(tokens)
    assert ("postprocessing" in result["items"][0]) == (schema == APP_SCHEMA)


def test_preprocessing_choice_validated_and_preview_matches_ocr_canvas(settings):
    with TestClient(create_app(settings, injected_pipeline)) as client:
        assert client.post("/receipt-jobs", files={"file": ("receipt.png", png())},
                           data={"preprocessing": "invented"}).status_code == 422
        response = client.post("/receipt-jobs", files={"file": ("receipt.png", png())}, data={"preprocessing": "padded"})
        result = wait_job(client, response.json()["job_id"])
        assert result["receipt"]["image_width"] == 82
        assert result["receipt"]["image_height"] == 132
        preview = Image.open(BytesIO(client.get(result["receipt"]["image_url"]).content))
        assert preview.size == (82, 132)
