"""Offline coordinate, PDF, export, and inference-wiring tests. No OCR downloads."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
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


@pytest.mark.parametrize("side", ["left", "right"])
def test_word_edge_intersection_is_clipped_and_audited(side):
    # Synthetic 247px-wide sloped line: 5px overshoot is just beyond 2%.
    # Keep the intersecting part and make the geometry uncertainty visible.
    polygon = [[10,40],[257,36],[258,99],[11,103]]
    box = [[251,40],[262,40],[262,99],[251,99]] if side == "right" else [
        [5,40],[16,40],[16,99],[5,99]]
    raw = {"rec_texts":[":"], "rec_scores":[0.9], "rec_polys":[polygon],
           "text_word":[[":"]], "text_word_region":[[box]]}
    parsed = ocr.adapt_paddle_result(raw, (300,150))
    atom = parsed["lines"][0]["paddle_word_tokens"][0]
    assert atom["native_paddle_box"] == box
    assert atom["geometry_adjustments"][0][side + "_overhang_pixels"] == 5.0
    assert atom["geometry_adjustments"][0]["retained_width_fraction"] == pytest.approx(6/11)
    assert parsed["needs_review"] and parsed["units"][0]["needs_review"]
    x0,y0,x1,y1 = parsed["units"][0]["box"]
    assert 10 <= x0 < x1 <= 258 and 36 <= y0 < y1 <= 103


@pytest.mark.parametrize("span", [(258,262), (16,5)])
def test_word_edge_clipping_rejects_disjoint_and_inverted_spans(span):
    polygon = [[10,40],[257,36],[258,99],[11,103]]
    with pytest.raises(ocr.UnusableWordBox, match="no positive intersection"):
        ocr._project_paddle_word_box([span[0],40,span[1],99], polygon)


def test_short_line_eight_pixel_overshoot_is_not_a_page_failure():
    raw = {"rec_texts":["1.7"], "rec_scores":[.9],
           "rec_polys":[[[10,20],[88,20],[88,85],[10,85]]],
           "text_word":[["1.7"]], "text_word_boxes":[[[20,20,96,85]]]}
    parsed = ocr.adapt_paddle_result(raw, (100,150))
    assert parsed["units"][0]["box"] == [20,20,88,85]
    assert parsed["adjusted_word_count"] == 1
    assert parsed["lines"][0]["paddle_word_tokens"][0]["geometry_adjustments"][0]["retained_width_fraction"] == pytest.approx(68/76)


def test_unpositionable_words_are_preserved_for_review_not_given_fake_boxes():
    raw = result()
    raw["text_word_boxes"][0][0] = [91,20,99,40]
    parsed = ocr.adapt_paddle_result(raw, (100,150))
    assert [u["text"] for u in parsed["units"]] == ["3.48"]
    assert parsed["rejected_words"][0]["text"] == "MILK"
    assert parsed["lines"][0]["text"] == "MILK 3.48"
    assert parsed["lines"][0]["word_alignment"] == "incomplete_geometry"
    assert parsed["needs_review"]


@pytest.mark.parametrize("mutation", ["orientation", "missing_words", "length", "nan", "score"])
def test_invalid_ocr_fails_instead_of_silent_misalignment(mutation):
    raw = result()
    if mutation == "orientation": raw["model_settings"]["use_doc_preprocessor"] = True
    if mutation == "missing_words": del raw["text_word"]
    if mutation == "length": raw["rec_scores"] = []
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


def test_image_directory_preserves_sorted_sources_and_pixels(scratch):
    source = scratch / "inputs"
    source.mkdir()
    Image.new("RGB", (100,150), "red").save(source / "B.PNG")
    Image.new("RGB", (100,150), "blue").save(source / "a.jpg")
    (source / "README.txt").write_text("not an image")
    pages = list(ocr.iter_receipt_images(source, scratch / "images"))
    assert [p["source_filename"] for p in pages] == ["a.jpg", "B.PNG"]
    assert [p["page"] for p in pages] == [1, 2]
    for page in pages:
        assert page["source_sha256"] == ocr.sha256_file(source/page["source_filename"])
        with Image.open(page["source_path"]) as original, Image.open(page["image_path"]) as saved:
            assert original.convert("RGB").tobytes() == saved.tobytes()
    selected = list(ocr.iter_receipt_images(source, scratch / "selected", [2]))
    assert selected[0]["page"] == 2 and selected[0]["source_filename"] == "B.PNG"


def test_directory_rejects_changed_snapshot_and_empty_inputs(scratch):
    source = scratch / "inputs"
    source.mkdir()
    with pytest.raises(ValueError, match="No supported images"):
        list(ocr.iter_receipt_images(source, scratch / "empty"))
    Image.new("RGB", (100,150), "white").save(source / "photo.png")
    snapshot = ocr._directory_inputs(source)
    Image.new("RGB", (100,150), "black").save(source / "photo.png")
    with pytest.raises(ValueError, match="changed after snapshot"):
        list(ocr.iter_receipt_images(source, scratch / "changed", input_files=snapshot))


class FakeOCR:
    def __init__(self, blank=False): self.blank = blank
    def predict(self, **kwargs):
        assert kwargs["return_word_box"] is True
        assert kwargs["use_doc_unwarping"] is False
        assert kwargs["input"].shape == (150,100,3)
        assert kwargs["input"].dtype == np.uint8
        return [{"rec_texts":[],"rec_scores":[],"rec_polys":[]}] if self.blank else [result()]


def test_unicode_paths_pass_exact_bgr_pixels_to_ocr(scratch):
    source = scratch / "收据：彩色.png"
    pixels = np.zeros((150,100,3), dtype=np.uint8)
    pixels[:] = [12,78,194]
    pixels[20:40,10:90] = [231,45,67]
    Image.fromarray(pixels).save(source)
    class ColorOCR(FakeOCR):
        def predict(self, **kwargs):
            assert kwargs["input"].flags.c_contiguous
            np.testing.assert_array_equal(kwargs["input"], pixels[:,:,::-1])
            return super().predict(**kwargs)
    summary = ocr.run_pipeline(source, scratch / "输出", ocr_engine=ColorOCR())
    assert summary["status"] == "complete"
    with Image.open(summary["pages"][0]["image_path"]) as canvas:
        np.testing.assert_array_equal(np.asarray(canvas), pixels)


@pytest.mark.parametrize("change", [None, "contents", "name", "added"])
def test_directory_resume_checks_all_names_and_hashes(scratch, change):
    source = scratch / "inputs"
    source.mkdir()
    for name in ("first.png", "second.png"):
        Image.new("RGB", (100,150), "white").save(source/name)
    previous = scratch / "previous"
    ocr.run_pipeline(source, previous, page_numbers=[1], ocr_engine=FakeOCR())
    if change == "contents": Image.new("RGB", (100,150), "black").save(source/"second.png")
    if change == "name": (source/"second.png").rename(source/"renamed.png")
    if change == "added": Image.new("RGB", (100,150), "white").save(source/"third.png")
    if change:
        with pytest.raises(ValueError, match="Cannot resume: input_sha256"):
            ocr.run_pipeline(source,scratch/"resumed",resume_from=previous,ocr_engine=FakeOCR())
    else:
        class RemainingOnly(FakeOCR):
            calls = 0
            def predict(self, **kwargs):
                self.calls += 1
                assert self.calls == 1
                return super().predict(**kwargs)
        summary=ocr.run_pipeline(source,scratch/"resumed",resume_from=previous,ocr_engine=RemainingOnly())
        assert summary["status"] == "complete" and len(summary["input_files"]) == 2
        assert [p["source_filename"] for p in summary["pages"]] == ["first.png", "second.png"]
        assert summary["pages"][1]["duplicate_of_page"] == 1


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


def test_resume_reuses_complete_pages_and_runs_only_remaining_pages(scratch):
    source = scratch / "receipts.pdf"
    document = pymupdf.open()
    for _ in range(3): document.new_page(width=100,height=150)
    document.save(source)
    document.close()
    class Interrupted(FakeOCR):
        calls = 0
        def predict(self, **kwargs):
            self.calls += 1
            if self.calls == 2: raise RuntimeError("interrupted")
            return super().predict(**kwargs)
    previous = scratch / "previous"
    with pytest.raises(RuntimeError, match="interrupted"):
        ocr.run_pipeline(source, previous, dpi=72, ocr_engine=Interrupted())
    old_manifest = (previous / "run_manifest.json").read_bytes()
    old_result = (previous / "page_0001/ocr.json").read_bytes()
    class Counting(FakeOCR):
        def __init__(self): super().__init__(); self.called = []
        def predict(self, **kwargs):
            self.called.append(True)
            return super().predict(**kwargs)
    engine = Counting()
    new = scratch / "resumed"
    summary = ocr.run_pipeline(source,new,dpi=72,ocr_engine=engine,resume_from=previous)
    assert len(engine.called) == 2
    assert summary["status"] == "complete" and [p["page"] for p in summary["pages"]] == [1,2,3]
    assert summary["pages"][1]["duplicate_of_page"] == 1
    assert (previous / "run_manifest.json").read_bytes() == old_manifest
    assert (new / "page_0001/ocr.json").read_bytes() == old_result
    # A fully finished run can be reused without invoking OCR at all.
    engine.called.clear()
    ocr.run_pipeline(source,scratch/"copied",dpi=72,ocr_engine=engine,resume_from=new)
    assert engine.called == []


@pytest.mark.parametrize("mismatch", ["input", "dpi", "rotation", "mode", "weights", "missing", "image"])
def test_resume_rejects_changed_inputs_and_incomplete_artifacts(scratch, mismatch):
    source = scratch / "photo.png"
    Image.new("RGB", (100,150), "white").save(source)
    previous = scratch / "previous"
    ocr.run_pipeline(source,previous,ocr_engine=FakeOCR())
    options = {}
    if mismatch == "input": Image.new("RGB",(100,150),"black").save(source)
    if mismatch == "dpi": options["dpi"] = 144
    if mismatch == "rotation": options["rotation"] = 90
    if mismatch == "mode": options["field_predictor"] = lambda *args: []
    if mismatch == "weights":
        manifest=json.loads((previous/"run_manifest.json").read_text())
        manifest["layoutlmv3"]={"weights_sha256":"different"}
        ocr.dump_json(previous/"run_manifest.json",manifest)
    if mismatch == "missing": (previous/"page_0001/ocr.json").rename(previous/"page_0001/ocr.backup")
    if mismatch == "image": Image.new("RGB",(100,150),"black").save(previous/"images/page_0001.png")
    with pytest.raises(ValueError,match="Cannot resume"):
        ocr.run_pipeline(source,scratch/"resumed",ocr_engine=FakeOCR(),resume_from=previous,**options)


def test_all_unpositioned_words_are_needs_review_not_blank(scratch):
    source=scratch/"photo.png"
    Image.new("RGB",(100,150),"white").save(source)
    class Unpositioned(FakeOCR):
        def predict(self, **kwargs):
            raw=result()
            raw["text_word_boxes"]=[[[91,20,95,40],[96,20,99,40]]]
            return [raw]
    def predictor(*args): raise AssertionError("Unpositioned words must not reach field model")
    summary=ocr.run_pipeline(source,scratch/"review",ocr_engine=Unpositioned(),field_predictor=predictor)
    assert summary["status"] == "complete"
    assert summary["pages"][0]["status"] == "needs_review"
    assert summary["pages"][0]["unpositioned_word_count"] == 2


def test_resume_recovers_review_flags_from_legacy_word_edits(scratch):
    source=scratch/"photo.png"
    Image.new("RGB",(100,150),"white").save(source)
    class Clipped(FakeOCR):
        def predict(self, **kwargs):
            raw=result()
            raw["text_word_boxes"][0][1,2] = 95
            return [raw]
    previous=scratch/"previous"
    ocr.run_pipeline(source,previous,ocr_engine=Clipped())
    manifest=json.loads((previous/"run_manifest.json").read_text())
    for key in ("needs_review","adjusted_word_count","unpositioned_word_count"):
        manifest["pages"][0].pop(key,None)
    ocr.dump_json(previous/"run_manifest.json",manifest)
    observation=json.loads((previous/"page_0001/ocr.json").read_text())
    for key in ("needs_review","adjusted_word_count","rejected_words"):
        observation.pop(key,None)
    ocr.dump_json(previous/"page_0001/ocr.json",observation)
    resumed=ocr.run_pipeline(source,scratch/"resumed",ocr_engine=FakeOCR(),resume_from=previous)
    assert resumed["pages"][0]["needs_review"]
    assert resumed["pages"][0]["adjusted_word_count"] == 1
    assert resumed["review_page_count"] == 1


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


@pytest.mark.parametrize("case", ["valid", "count", "traversal", "duplicate"])
def test_colab_archive_preparation_preserves_images_and_rejects_bad_inputs(scratch, case):
    notebook = nbformat.read(ROOT/"notebooks/03_paddleocr_layoutlmv3_colab.ipynb", as_version=4)
    configuration = next(cell.source for cell in notebook.cells
                         if cell.cell_type == "code" and "INPUT_ZIP =" in cell.source)
    preparation = configuration.split("if INPUT_ZIP is not None:", 1)[1].split("if not INPUT_PATH.is_file()", 1)[0]
    preparation = "if INPUT_ZIP is not None:" + preparation
    source = scratch / "source.png"
    Image.new("RGB", (7,9), (12,78,194)).save(source)
    archive_path = scratch / "inputs.zip"
    names = ["images/a.png", "images/b.png"]
    if case == "traversal": names[1] = "images/../../outside.png"
    if case == "duplicate": names[1] = "images/A.png"
    with ZipFile(archive_path, "w") as archive:
        for name in names: archive.write(source, name)
    environment = {"INPUT_ZIP": archive_path, "WORK_ROOT": scratch/"work",
                   "EXPECTED_IMAGES": 154 if case == "count" else 2,
                   "uuid": uuid, "shutil": shutil, "ZipFile": ZipFile, "PurePosixPath": PurePosixPath}
    if case != "valid":
        with pytest.raises(ValueError): exec(preparation, environment)
        assert not (scratch/"outside.png").exists()
    else:
        exec(preparation, environment)
        assert sorted(p.name for p in environment["INPUT_PATH"].iterdir()) == ["a.png", "b.png"]
        assert (environment["INPUT_PATH"]/"a.png").read_bytes() == source.read_bytes()
