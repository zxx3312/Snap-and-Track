"""Local single-user inference API. Run one Uvicorn worker; see docs/backend.md."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from threading import BoundedSemaphore, Event, Lock
from uuid import UUID, uuid4

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from receipt_ocr import dump_json
from receipt_service import ReceiptPipeline, Settings, prepare_preview
from receipt_preprocessing import PROFILES

log = logging.getLogger(__name__)
STAGES = {"ocr", "fields", "pairing", "classification"}
TERMINAL = {"complete", "failed", "cancelled"}


class Cancelled(Exception):
    pass


class Jobs:
    def __init__(self, settings, pipeline):
        self.settings, self.pipeline = settings, pipeline
        self.root = settings.data_dir / "jobs"
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = Lock()
        self.slots = BoundedSemaphore(settings.max_pending)
        self.events = {}
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="receipt-inference")
        # Preserve completed outputs across restarts; interrupted tasks fail
        # explicitly instead of polling forever or rerunning unknown work.
        for path in self.root.glob("*/status.json"):
            status = json.loads(path.read_text(encoding="utf-8"))
            if status["status"] not in TERMINAL:
                dump_json(path, {**status, "status": "failed", "error": "The service restarted before this receipt finished. Please upload it again."})

    def directory(self, job_id):
        try:
            canonical = str(UUID(job_id))
        except ValueError:
            raise HTTPException(404, "Receipt job not found.") from None
        directory = self.root / canonical
        if not (directory / "status.json").is_file():
            raise HTTPException(404, "Receipt job not found.")
        return directory

    def read(self, job_id):
        with self.lock:
            return json.loads((self.directory(job_id) / "status.json").read_text(encoding="utf-8"))

    def update(self, job_id, **values):
        with self.lock:
            path = self.root / job_id / "status.json"
            status = json.loads(path.read_text(encoding="utf-8"))
            dump_json(path, {**status, **values, "updated_at": datetime.now(timezone.utc).isoformat()})

    def submit(self, directory, metadata):
        event = Event()
        self.events[metadata["job_id"]] = event
        self.worker.submit(self.run, directory, metadata, event)

    def run(self, directory, metadata, event):
        job_id = metadata["job_id"]
        def report(stage):
            if event.is_set():
                raise Cancelled()
            if stage not in STAGES:
                raise ValueError("Invalid processing stage.")
            self.update(job_id, status="running", stage=stage)
        try:
            report("ocr")
            receipt = self.pipeline(directory, metadata, report)
            if event.is_set():
                raise Cancelled()
            dump_json(directory / "receipt.json", receipt)
            self.update(job_id, status="complete", receipt=receipt)
        except Cancelled:
            self.update(job_id, status="cancelled", error="Recognition was cancelled.")
        except Exception as error:
            log.exception("Receipt job %s failed", job_id)
            message = str(error) if isinstance(error, (ValueError, FileNotFoundError)) else "Recognition failed. Check the backend terminal for details, then retry."
            self.update(job_id, status="failed", error=message)
        finally:
            self.events.pop(job_id, None)
            self.slots.release()

    def close(self):
        for event in list(self.events.values()):
            event.set()
        self.worker.shutdown(wait=True)


def create_app(settings=None, pipeline=None):
    settings = settings or Settings.from_env()
    pipeline = pipeline or ReceiptPipeline(settings)

    @asynccontextmanager
    async def lifespan(app):
        app.state.jobs = Jobs(settings, pipeline)
        yield
        await run_in_threadpool(app.state.jobs.close)

    app = FastAPI(title="Snap & Track inference", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.origins),
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])

    @app.get("/health")
    def health():
        problems = pipeline.check() if hasattr(pipeline, "check") else []
        return {"status": "needs_setup" if problems else "ok", "problems": problems,
                "classifier_schema": getattr(pipeline, "schema", None) or settings.classifier_schema,
                "classifier_model": settings.classifier_model.name,
                "category_schema": "receipt-12-v4",
                "classifier_mode": "current" if getattr(pipeline, "schema", None) == "receipt-12-v4" else "legacy_compatibility",
                "models_loaded": bool(getattr(pipeline, "classifier", None)),
                "history_storage": "browser-indexeddb"}

    @app.post("/receipt-jobs", status_code=202)
    async def upload(request: Request, file: UploadFile = File(...), preprocessing: str = Form("original")):
        jobs = request.app.state.jobs
        if preprocessing not in PROFILES:
            await file.close()
            raise HTTPException(422, "Unknown image preparation option.")
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in {".jpg", ".jpeg", ".png", ".heic", ".heif", ".pdf"}:
            await file.close()
            raise HTTPException(415, "Choose a JPG, PNG, HEIC or PDF file.")
        if not jobs.slots.acquire(blocking=False):
            await file.close()
            raise HTTPException(429, "The recognition queue is full. Please try again shortly.")
        job_id = str(uuid4())
        directory = jobs.root / job_id
        submitted = False
        try:
            directory.mkdir()
            source = directory / ("original" + suffix)
            size = 0
            with source.open("wb") as stream:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > settings.max_upload_bytes:
                        raise HTTPException(413, "Choose a file smaller than 20 MB.")
                    stream.write(chunk)
            if size == 0:
                raise HTTPException(422, "The file is empty.")
            try:
                image_size = await run_in_threadpool(prepare_preview, source, directory / "preview.png", preprocessing)
            except ValueError as error:
                raise HTTPException(422, str(error)) from error
            metadata = {"job_id": job_id, "image_size": image_size, "file_name": Path(file.filename).name,
                        "file_type": file.content_type or "application/octet-stream",
                        "image_url": str(request.url_for("preview", job_id=job_id)), "preprocessing": preprocessing}
            dump_json(directory / "request.json", metadata)
            dump_json(directory / "status.json", {"job_id": job_id, "status": "queued", "stage": "ocr"})
            jobs.submit(directory, metadata)
            submitted = True
            return {"job_id": job_id}
        finally:
            await file.close()
            if not submitted:
                jobs.slots.release()
                # Only these fixed files in our newly created job are removed.
                for name in ("original" + suffix, "preview.png", "request.json", "status.json"):
                    (directory / name).unlink(missing_ok=True)
                if directory.exists():
                    directory.rmdir()

    @app.get("/receipt-jobs/{job_id}")
    def status(job_id: str, request: Request):
        return request.app.state.jobs.read(job_id)

    @app.delete("/receipt-jobs/{job_id}", status_code=202)
    def cancel(job_id: str, request: Request):
        jobs = request.app.state.jobs
        current = jobs.read(job_id)
        event = jobs.events.get(job_id)
        if event and current["status"] not in TERMINAL:
            event.set()
            return {"status": "cancelling"}
        return {"status": current["status"]}

    @app.get("/receipt-jobs/{job_id}/preview", name="preview")
    def preview(job_id: str, request: Request):
        path = request.app.state.jobs.directory(job_id) / "preview.png"
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})

    return app


app = create_app()
