# Local inference backend

The English web app can submit a real receipt to PaddleOCR → LayoutLMv3 → geometric amount pairing → DistilBERT. Results are editable predictions. Confirming, correcting, deleting and browsing receipt history still use the browser's IndexedDB. No separate database server is required.

## Start

Run the following in PowerShell from the repository root. Use Python 3.11 or 3.12. If `.venv-backend` already exists with the dependencies installed, skip installation.

```powershell
python -m venv .venv-backend
.\.venv-backend\Scripts\python.exe -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv-backend\Scripts\python.exe -m pip install -r requirements-backend.txt
.\.venv-backend\Scripts\python.exe -m uvicorn receipt_api:app --app-dir src --host 127.0.0.1 --port 8000
```

This command uses CPU PyTorch. An existing compatible CUDA PyTorch installation can be used instead; `SNAP_DEVICE=auto` selects CUDA when available. PaddleOCR remains on CPU. There is no activation-script requirement.

In another terminal:

```powershell
cd frontend
Copy-Item .env.example .env.local
npm ci
npm run dev
```

If `.env.local` already contains other settings, edit it instead of replacing it. Set `VITE_API_BASE_URL=http://127.0.0.1:8000`. Restart Vite when changing this value. Leaving it empty keeps manual entry available without inference. Uploading in either workspace sends the real file to the configured service and opens the result under **My receipts**. The built-in samples remain explicitly simulated.

- API status: <http://127.0.0.1:8000/health>
- Interactive API documentation: <http://127.0.0.1:8000/docs>
- Frontend: <http://127.0.0.1:5173>

The service is intended for one local user and one process. Keep the loopback binding and one Uvicorn worker. A serial worker shares loaded models; up to eight jobs can be pending. First recognition includes model initialization; later jobs reuse the models. Public hosting, authentication and shared receipt storage are outside this version.

## Models and settings

The defaults use the trained files already kept outside Git:

| Environment variable | Default / purpose |
| --- | --- |
| `SNAP_LAYOUT_MODEL` | `models/layoutlmv3_receipts_v3_model.zip` |
| `SNAP_CLASSIFIER_MODEL` | `models/distilbert_items_v1_1.zip` |
| `SNAP_CLASSIFIER_SCHEMA` | `receipt-12-v1.1`, the local classifier's actual training definitions |
| `SNAP_MODEL_CACHE` | `models/web_cache`, verified safetensors/tokenizer extraction |
| `SNAP_DATA_DIR` | `runs/web`, uploaded files, previews, predictions and task state |
| `SNAP_DEVICE` | `auto`, or `cpu` / `cuda` for the two Transformer models |
| `SNAP_CORS_ORIGINS` | Localhost and 127.0.0.1 on Vite ports 5173 / 4173; comma-separated override |

Relative paths are resolved from the repository root. Model directories are also supported. Export ZIPs are read using a filename allowlist; embedded Python and pickle files are not executed. Transformers only load local model assets. PaddleOCR uses the existing `~/.paddlex/official_models` cache, downloading its public mobile OCR weights on first use if absent. The uploaded image is processed locally; it is not sent to a cloud inference API.

Example for a different classifier:

```powershell
$env:SNAP_CLASSIFIER_MODEL = "models/my_trained_classifier"
$env:SNAP_CLASSIFIER_SCHEMA = "receipt-12-v2"
```

Only select `receipt-12-v2` if that model was actually trained using the category definitions requested for this frontend. The marker is a taxonomy version, not a model release or an accuracy claim.

The bundled v1.1 classifier has different category boundaries. Its raw output is retained in `items[].model_prediction` with the training schema and score. Compatible category IDs are proposed for editing. Old C04 includes canned fish, which belongs in the app's C07, so old C04 predictions have **no automatic final category**; the user chooses. C07/C08 suggestions also need review because the new definitions cover more products. A receipt-level note identifies use of the earlier definitions. CSV includes the original model category and schema in addition to the app prediction and final category.

## API and persistence

| Endpoint | Result |
| --- | --- |
| `POST /receipt-jobs` | Multipart `file`; HTTP 202 `{ "job_id": "UUID" }` |
| `GET /receipt-jobs/{id}` | `status`, `stage`, optional `receipt` / `error` |
| `DELETE /receipt-jobs/{id}` | Cooperative cancellation request; does not delete saved files |
| `GET /receipt-jobs/{id}/preview` | The exact PNG canvas used for OCR and field coordinates |
| `GET /health` | Model path/configuration problems, load status and history storage location |

Status is `queued`, `running`, `complete`, `failed` or `cancelled`; stage is `ocr`, `fields`, `pairing` or `classification`. Cancellation takes effect between model calls, so a running call may finish first. The frontend polls every 1.5 seconds and stops after five minutes. Cancelling or timing out requests server cancellation when a job ID is known; an upload interrupted before its ID is received may still run on the server.

Completed and failed jobs survive a restart. Previously running/queued jobs become explicitly failed after a restart rather than polling forever. Job files are local inference artifacts, not the authoritative edited receipt history. They are retained under the ignored `runs/web/jobs/` directory; deleting a browser receipt does not delete these files. No automatic retention policy is applied.

The frontend saves both the original file and the converted PNG as Blobs in IndexedDB. It uses that local preview after recognition, including after the backend stops. Original predictions, model provenance and review notes are retained during edits. Browser data is scoped to its origin/profile and is not synced to other devices.

## What is inferred, and what needs review

- JPG / PNG / HEIC images are EXIF-corrected and converted to RGB. Only one-page PDFs are accepted; PDF pages render at 200 dpi. Uploads are limited to 20 MiB and decoded images to 40 megapixels. Empty, corrupt, unsupported, multi-frame and multi-page inputs produce errors.
- The OCR and LayoutLMv3 components are the existing project models. The web adapter converts normalized field boxes into coordinates of the exact preview image.
- Names and explicit line amounts are paired only when they are on the same visual row and have a unique association in both directions. Amounts are never reused across items. Unit-price multiplication and discount arithmetic are not guessed.
- An unspecified price is proposed only for a unique row without detected quantity/unit-price/discount modifiers, and it receives an explicit review note. Otherwise the amount stays `null`.
- Missing or conflicting metadata stays blank / `null`. Tax is not silently set to zero and the receipt date is not replaced with today's date. Empty OCR results open a manual-correction result with a warning.
- Scores are model outputs, not calibrated correctness probabilities. All results start unconfirmed. Confirmation uses the existing required-field and amount-discrepancy checks.

This is an integration and pairing baseline, not an end-to-end accuracy evaluation. Existing development receipts may be used to check connectivity but do not constitute an unseen final evaluation set.

## Checks

```powershell
.\.venv-backend\Scripts\python.exe -m pip install pytest httpx
.\.venv-backend\Scripts\python.exe -m pytest tests/test_receipt_api.py -q -p no:cacheprovider
cd frontend
npm test
npm run build
```

The automated backend tests inject OCR/model outputs; they test assembly, pipeline wiring and the HTTP lifecycle without downloading weights. A real-model smoke check requires the actual files above and an uploaded development receipt. Keep any receipts and inference outputs in ignored `data/` or `runs/` paths.

API implementation references: [FastAPI file uploads](https://fastapi.tiangolo.com/tutorial/request-files/) and [CORS configuration](https://fastapi.tiangolo.com/tutorial/cors/).
