"""Offline coordinate, PDF, export, and inference-wiring tests. No OCR downloads."""
import hashlib
import json
from pathlib import Path
import sys
import uuid
from zipfile import ZipFile

import nbformat
import numpy as np
from PIL import Image
import pytest
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import receipt_ocr as ocr


@pytest.fixture
def scratch():
    directory = ROOT / ".test_runs" / ("ocr_" + uuid.uuid4().hex[:10])
    directory.mkdir(parents=True)
    return directory


def result():
    return {"rec_texts": ["MILK 3.48"], "rec_scores": np.array([0.9]),
            "rec_polys": np.array([[[10, 20], [90, 20], [90, 40], [10, 40]]]),
            "text_word": [["MILK", "3.48"]],
            "text_word_boxes": [np.array([[10, 20, 50, 40], [60, 20, 90, 40]])],
            "model_settings": {"use_doc_preprocessor": False, "use_textline_orientation": False}}


def test_word_geometry_and_line_confidence():
    parsed = ocr.adapt_paddle_result({"res": result()}, (100, 150))
    assert [row["text"] for row in parsed["units"]] == ["MILK", "3.48"]
    assert parsed["units"][1]["box"] == [60, 20, 90, 40]
    assert all(row["recognition_score_level"] == "line" for row in parsed["units"])
    assert [row["unit_id"] for row in parsed["units"]] == [0, 1]


def test_polygon_words_and_empty_regions():
    raw = result()
    del raw["text_word_boxes"]
    raw["text_word"] = [["MILK", " ", "3.48"]]
    raw["text_word_region"] = [[[ [10,20],[50,20],[50,40],[10,40] ],
                                [[50,20],[59,20],[59,40],[50,40]],
                                [[60,20],[90,20],[90,40],[60,40]]]]
    assert len(ocr.adapt_paddle_result(raw, (100,150))["units"]) == 2


def test_punctuation_rejoins_without_changing_ocr_text():
    raw = result()
    raw["rec_texts"] = ["MILK $3.48"]
    raw["text_word"] = [["MILK", "$", "3", ".", "48"]]
    raw["text_word_boxes"] = [[[10,20,50,40],[60,20,65,40],[65,20,70,40],
                               [70,20,74,40],[74,20,90,40]]]
    parsed=ocr.adapt_paddle_result(raw,(100,150))
    assert [u["text"] for u in parsed["units"]] == ["MILK","$3.48"]
    assert parsed["units"][1]["box"] == [60,20,90,40]
    assert len(parsed["lines"][0]["paddle_word_tokens"]) == 5


def test_sloped_line_word_boxes_follow_both_line_edges():
    raw = result()
    raw["rec_polys"] = [[[10,40],[90,20],[90,40],[10,60]]]
    # PaddleX 3.3 emits zero-height words here: y0 == y2 == 40.
    raw["text_word_boxes"] = [[[10,40,50,40],[60,40,90,40]]]
    parsed = ocr.adapt_paddle_result(raw, (100,150))
    assert parsed["units"][0]["box"] == [10,30,50,60]
    assert parsed["units"][1]["box"] == [60,20,90,48]
    assert parsed["lines"][0]["paddle_word_tokens"][0]["native_paddle_box"] == [10,40,50,40]


def test_sloped_line_prefers_native_polygon_over_flattened_box():
    raw = result()
    raw["rec_polys"] = [[[10,50],[90,10],[90,30],[10,70]]]
    raw["text_word_region"] = [[[[10,50],[50,50],[50,30],[10,30]],
                                 [[60,50],[90,50],[90,30],[60,30]]]]
    raw["text_word_boxes"] = [[[10,30,50,50],[60,30,90,50]]]
    parsed = ocr.adapt_paddle_result(raw, (100,150))
    assert parsed["units"][0]["box"] == [10,30,50,70]
    assert parsed["units"][1]["box"] == [60,10,90,45]


def test_alignment_fallback_preserves_observed_words():
    raw = result()
    raw["rec_texts"] = ["MILK 3.49"]
    parsed=ocr.adapt_paddle_result(raw,(100,150))
    assert parsed["lines"][0]["word_alignment"] == "paddle_tokens_unmerged"
    assert parsed["units"][1]["text"] == "3.48"


@pytest.mark.parametrize("mutation", ["orientation", "missing_words", "length", "bounds", "nan", "score"])
def test_invalid_ocr_fails_instead_of_silent_misalignment(mutation):
    raw = result()
    if mutation == "orientation": raw["model_settings"]["use_doc_preprocessor"] = True
    if mutation == "missing_words": del raw["text_word"]
    if mutation == "length": raw["rec_scores"] = []
    if mutation == "bounds": raw["text_word_boxes"][0][0,2] = 999
    if mutation == "nan": raw["text_word_boxes"] = [[[10,20,float("nan"),40],[60,20,90,40]]]
    if mutation == "score": raw["rec_scores"] = [1.5]
    with pytest.raises(ValueError): ocr.adapt_paddle_result(raw, (100,150))


def test_empty_page_is_not_a_fabricated_prediction():
    parsed = ocr.adapt_paddle_result({"rec_texts":[],"rec_scores":[],"rec_polys":[]}, (100,150))
    assert parsed["units"] == []


def test_cached_ocr_paths_allow_offline_reuse(scratch, monkeypatch):
    monkeypatch.setenv("PADDLE_PDX_CACHE_HOME",str(scratch))
    folder=scratch/"official_models/test_model"
    folder.mkdir(parents=True)
    assert ocr._cached_ocr_model("test_model",None) is None
    for name in ("inference.json","inference.pdiparams","inference.yml"):
        (folder/name).write_text("test")
    assert ocr._cached_ocr_model("test_model",None) == str(folder)
    with pytest.raises(ValueError,match="Incomplete"):
        ocr._cached_ocr_model("test_model",str(scratch/"missing"))


def test_pdf_selection_rotation_and_duplicate_audit(scratch):
    document = pymupdf.open()
    for _ in range(2):
        page = document.new_page(width=100,height=150)
        page.insert_text((10,30), "SAME RECEIPT")
    document.save(scratch / "source.pdf")
    document.close()
    pages = list(ocr.iter_receipt_images(scratch/"source.pdf", scratch/"images", [1,2], dpi=72, rotation=90))
    assert pages[0]["image_size"] == [150,100]
    assert pages[1]["duplicate_of_page"] == 1
    with pytest.raises(ValueError):
        list(ocr.iter_receipt_images(scratch/"source.pdf", scratch/"invalid", [0], dpi=72))
    with pytest.raises(ValueError):
        list(ocr.iter_receipt_images(scratch/"source.pdf", scratch/"invalid2", [1,1], dpi=72))


def test_exif_orientation_is_applied_once(scratch):
    image = Image.new("RGB", (100,150), "white")
    exif = Image.Exif()
    exif[274] = 6
    image.save(scratch/"photo.jpg", exif=exif)
    page = next(ocr.iter_receipt_images(scratch/"photo.jpg", scratch/"images"))
    assert page["image_size"] == [150,100]
    with Image.open(page["image_path"]) as saved:
        assert saved.getexif().get(274, 1) == 1


class FakeOCR:
    def __init__(self, blank=False): self.blank = blank
    def predict(self, **kwargs):
        assert kwargs["return_word_box"] is True
        assert kwargs["use_doc_unwarping"] is False
        with Image.open(kwargs["input"]) as image: assert image.size == (100,150)
        return [{"rec_texts":[],"rec_scores":[],"rec_polys":[]}] if self.blank else [result()]


def test_pdf_image_to_ocr_to_field_outputs(scratch):
    source = scratch/"photo.png"
    Image.new("RGB", (100,150), "white").save(source)
    def predictor(path, units):
        assert units[1]["box"] == [60,20,90,40]
        return [{"word_id":i,"ocr_region_id":i,"text":u["text"],
                 "box":[u["box"][0]*10,133,u["box"][2]*10,267],
                 "label":label,"confidence":.8}
                for i,(u,label) in enumerate(zip(units,["ITEM_NAME","ITEM_PRICE_UNSPECIFIED"]))]
    run = scratch/"run"
    summary = ocr.run_pipeline(source, run, ocr_engine=FakeOCR(), field_predictor=predictor)
    assert summary["status"] == "complete" and summary["mode"] == "ocr_and_fields"
    fields = json.loads((run/"page_0001/fields.json").read_text())
    assert [s["text"] for s in fields["field_candidates"]] == ["MILK","3.48"]
    assert fields["tokens"][1]["ocr_score"] == .9
    assert not fields["is_ground_truth"]
    assert (run/"page_0001/field_boxes.png").is_file()
    with pytest.raises(FileExistsError): ocr.run_pipeline(source, run, ocr_engine=FakeOCR())


def test_blank_ocr_skips_field_model(scratch):
    source=scratch/"blank.png"
    Image.new("RGB", (100,150), "white").save(source)
    def predictor(*args): raise AssertionError("Blank page must not reach LayoutLMv3")
    summary=ocr.run_pipeline(source,scratch/"run",ocr_engine=FakeOCR(True),field_predictor=predictor)
    assert summary["pages"][0]["status"] == "no_text"


def test_failed_run_has_audit(scratch):
    source=scratch/"photo.png"
    Image.new("RGB", (100,150), "white").save(source)
    class BrokenOCR:
        def predict(self, **kwargs): raise RuntimeError("engine failure")
    with pytest.raises(RuntimeError, match="engine failure"):
        ocr.run_pipeline(source,scratch/"failed",ocr_engine=BrokenOCR())
    assert json.loads((scratch/"failed/run_manifest.json").read_text())["status"] == "failed"


def make_export(path, wrong_hash=False):
    with ZipFile(path,"w") as archive:
        for name in ("config.json","preprocessor_config.json","tokenizer_config.json","vocab.json","merges.txt"):
            archive.writestr("model/"+name, "{}")
        archive.writestr("model/model.safetensors", b"fake weights")
        archive.writestr("model_manifest.json",json.dumps({"weights_sha256":"bad" if wrong_hash else hashlib.sha256(b"fake weights").hexdigest()}))
        archive.writestr("receipt_layoutlmv3.py", "raise RuntimeError('must not execute')")
        archive.writestr("../outside.py", "must not extract")
        archive.writestr("model/training_args.bin", b"must not unpickle")


def test_export_asset_allowlist_and_manifest(scratch):
    make_export(scratch/"model.zip")
    folder=ocr.resolve_model_directory(scratch/"model.zip",scratch/"cache")
    assert (folder/"model.safetensors").read_bytes() == b"fake weights"
    assert not (folder/"training_args.bin").exists()
    assert not (scratch/"outside.py").exists()
    assert ocr.resolve_model_directory(scratch/"model.zip",scratch/"cache") == folder
    (folder/"config.json").write_text("changed")
    with pytest.raises(ValueError,match="Cached model assets changed"):
        ocr.resolve_model_directory(scratch/"model.zip",scratch/"cache")


def test_model_checksum_mismatch_fails(scratch):
    make_export(scratch/"wrong.zip",wrong_hash=True)
    with pytest.raises(ValueError,match="SHA-256"):
        ocr.resolve_model_directory(scratch/"wrong.zip",scratch/"cache")


def test_notebook_is_standalone_and_compiles():
    from IPython.core.inputtransformer2 import TransformerManager
    notebook=nbformat.read(ROOT/"notebooks/03_paddleocr_layoutlmv3_colab.ipynb",as_version=4)
    nbformat.validate(notebook)
    manager=TransformerManager()
    embedded=set()
    for i,cell in enumerate(notebook.cells):
        if cell.cell_type != "code": continue
        assert cell.execution_count is None and not cell.outputs
        if cell.source.startswith("%%writefile"):
            heading,body=cell.source.split("\n",1)
            name=heading.split("/")[-1]
            source=ROOT/"src"/name if name.endswith(".py") else ROOT/name
            assert body == source.read_text(encoding="utf-8")
            embedded.add(name)
            if name.endswith(".py"): compile(body,name,"exec")
        else:
            compile(manager.transform_cell(cell.source),f"cell_{i}","exec")
    assert embedded == {"receipt_ocr.py","receipt_layoutlmv3.py","requirements-ocr.txt"}
