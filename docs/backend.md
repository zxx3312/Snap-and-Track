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
| `SNAP_CLASSIFIER_MODEL` | An explicit path takes priority. Otherwise check `models/distilbert_items_v5_aug`, `distilbert_items_v7_aug`, then `distilbert_items_v12_s443` (directory or `.zip`) before falling back to `models/distilbert_items_v1_1.zip`. |
| `SNAP_CLASSIFIER_SCHEMA` | `auto`: inspect export labels; N01–N12 → `receipt-12-v4`, C01–C12 → conservative `receipt-12-v1.1` compatibility |
| `SNAP_MODEL_CACHE` | `models/web_cache`, verified safetensors/tokenizer extraction |
| `SNAP_DATA_DIR` | `runs/web`, uploaded files, previews, predictions and task state |
| `SNAP_DEVICE` | `auto`, or `cpu` / `cuda` for the two Transformer models |
| `SNAP_CORS_ORIGINS` | Localhost and 127.0.0.1 on Vite ports 5173 / 4173; comma-separated override |

Relative paths are resolved from the repository root. Model directories are also supported. Export ZIPs are read using a filename allowlist; embedded Python and pickle files are not executed. Transformers only load local model assets. PaddleOCR uses the existing `~/.paddlex/official_models` cache, downloading its public mobile OCR weights on first use if absent. The uploaded image is processed locally; it is not sent to a cloud inference API.

Example for a different classifier:

```powershell
$env:SNAP_CLASSIFIER_MODEL = "models/distilbert_items_v5_aug"
$env:SNAP_CLASSIFIER_SCHEMA = "auto"
```

Restart the backend after changing models. A current export must contain trained `model.safetensors`, `config.json` with explicit N01–N12 `id2label`, and its tokenizer files. ZIP exports with those files in one directory are supported. Setting a schema that contradicts the export's C/N labels produces a setup error. `receipt-12-v2` is only an explicit override for a C-labelled model actually trained with the previous frontend definitions. Schema versions are not accuracy claims.

New receipts use the [N01–N12 v4 definitions](label_scheme_v4.md). Use `GET /health` to check which local export was selected. The version in a filename alone does not establish its label schema or performance.

With an N-labelled export, the adapter preserves all 12 raw probabilities and runs the branch's `postprocess_items.adjust`: brand boost 30, restaurant meal boost 5, shop meal damp 0.3, with `store_keywords_learned.json` and the committed word-count/brand assets. Inputs are the raw extracted item strings, matching the evaluation scripts. `predicted_category` and `confidence` remain raw model outputs; `postprocessing` holds the adjusted suggestion, score and evidence; `final_category` initially uses that suggestion and is editable. Adjusted scores are explicitly not calibrated. Model hashes and processing times are retained in the receipt's inference metadata.

With the installed C-labelled v1.1 export, raw category, probabilities, score and schema remain in `model_prediction`. Safe mappings use the new N IDs (e.g. C08 → N09 drinks, C10/C11 → N11 prepared meals). C06 and C07 were split; v1.1 C04 also includes canned fish. These ambiguous predictions remain unselected, with a review explanation. Brand/context adjustment is skipped for C models, because its probabilities describe different categories. CSV includes raw, adjusted and user-selected categories with their schema.

Previously saved `receipt-12-v2` browser records are not rewritten or migrated. They keep their original 12-category editor and confirmation state. History and Insights show their earlier category labels separately from N categories, preserving totals without guessing how to split C06/C07. New synthetic samples use N categories.

## API and persistence

| Endpoint | Result |
| --- | --- |
| `POST /receipt-jobs` | Multipart `file`, optional `preprocessing` (`original`, `contrast`, `padded`, `upscale`); HTTP 202 `{ "job_id": "UUID" }` |
| `GET /receipt-jobs/{id}` | `status`, `stage`, optional `receipt` / `error` |
| `DELETE /receipt-jobs/{id}` | Cooperative cancellation request; does not delete saved files |
| `GET /receipt-jobs/{id}/preview` | The exact PNG canvas used for OCR and field coordinates |
| `GET /health` | Model path/configuration problems, load status and history storage location |

Status is `queued`, `running`, `complete`, `failed` or `cancelled`; stage is `ocr`, `fields`, `pairing` or `classification`. Cancellation takes effect between model calls, so a running call may finish first. The frontend polls every 1.5 seconds and stops after five minutes. Cancelling or timing out requests server cancellation when a job ID is known; an upload interrupted before its ID is received may still run on the server.

Completed and failed jobs survive a restart. Previously running/queued jobs become explicitly failed after a restart rather than polling forever. Job files are local inference artifacts, not the authoritative edited receipt history. They are retained under the ignored `runs/web/jobs/` directory; deleting a browser receipt does not delete these files. No automatic retention policy is applied.

The frontend saves both the original file and the converted PNG as Blobs in IndexedDB. It uses that local preview after recognition, including after the backend stops. Original predictions, model provenance and review notes are retained during edits. Browser data is scoped to its origin/profile and is not synced to other devices. Refreshing a saved review loads its existing values. With the API connected, use **Try recognition again → Reprocess original** to run the stored file through the current pipeline as a separate draft. Save any pending edits before retrying.

## What is inferred, and what needs review

- JPG / PNG / HEIC images are EXIF-corrected and converted to RGB. Only one-page PDFs are accepted; PDF pages render at 200 dpi. Uploads are limited to 20 MiB and decoded images to 40 megapixels. Empty, corrupt, unsupported, multi-frame and multi-page inputs produce errors.
- The OCR and LayoutLMv3 components are the existing project models. `raw_ocr` retains lines, word geometry, scores and rejected/unpositioned words; `raw_fields` retains every LayoutLMv3 token unchanged, including O. `recognition_candidates` supplies every predicted word and OCR line in preview pixels for the viewer. `field_sources` and item `source_ids` link proposals to evidence. The original upload remains downloadable. Old browser records without raw evidence are preserved; re-upload to generate the new result.
- Pairing first matches prices to names on the same printed row. A following row can supply a price to one remaining unpriced item within a bounded gap. Each amount belongs to at most one item. Following-row matches are flagged for review.
- The rightmost distinct amount on a matched item row takes precedence over earlier weights, quantities and rates. The app never multiplies a weight by a unit price. A separate weight breakdown can supply the rightmost charge, including when the rate and charge share a field label but have separate boxes. Overlapping alternatives and standalone unit prices stay unresolved. Unspecified prices and decimal commas interpreted as decimal points receive review notes. The original OCR and field tokens remain available for comparison.
- The pairing step checks register flags beside prices, barcodes, department headings, original-price notes and menu codes. A repeated dish code can identify a wrapped menu description. A quantity column and a reconciled subtotal provide additional evidence for unnumbered dishes. Near ties stay unresolved. Service headings, repeated codes and free options are available under **Other detected text**. Positive-price options remain items.
- A printed **Bill Total** followed by **Split** keeps the full bill in `total_cents` for reconciliation. Only those receipts include `payment_cents`, taken from **Payment Total** and left null when unreadable. Confirming requires the personal amount. Spending and history use that payment. For category estimates, the UI scales pre-tax item prices by payment divided by bill total, rounding cumulative sums to cents. This approximation cannot determine who ordered each dish. CSV retains printed prices and includes `receipt_total`, `amount_paid` and `split_bill`.
- Date parsing accepts numeric US/ISO dates and English month names, including `Sep 13,2026121635PM`; it takes the four-digit year before the attached time. Reprint/expiry timestamps are excluded, and competing transaction dates remain blank. Merchant selection prefers the top heading, merges adjacent overlapping heading lines, and excludes contact lines and payment-platform branding.
- Summary amounts use the words Subtotal, Tax, Tips, Gratuity, Service fee, Discount and Payment total plus row geometry (including an estimated text slope). Clear printed labels take precedence over a conflicting field-model label. Missing/conflicting amounts remain `null`; tax and transaction date are never invented. A single missing decimal in a currency token is proposed only when all other summary components are known and it exactly reconciles the printed total; this carries an explicit warning and retains the raw token.
- `tip_cents`, `service_charge_cents`, `discount_cents` are editable, nonnegative integer cents. No evidence of an optional charge means 0; a detected but unreadable charge means `null`. `discount_in_subtotal` records whether the printed subtotal already includes the discount, preventing double subtraction. Both discount conventions are checked against items and total. Fees/tips are not allocated to item categories. The fields and corrections persist in IndexedDB and the amounts appear in CSV.
- Image preparation is opt-in: original RGB, grayscale/autocontrast, white margin, or bounded enlargement. OCR and LayoutLMv3 always use the exact same prepared PNG that the viewer displays. Uploads remain unchanged. The selected mode is stored in request and inference metadata. See [development comparison](recognition_review.md); no variant consistently improved all three development examples.
- Scores are model outputs, not calibrated correctness probabilities. All results start unconfirmed. Confirmation uses the existing required-field and amount-discrepancy checks.

This is an integration and pairing baseline, not an end-to-end accuracy evaluation. Existing development receipts may be used to check connectivity but do not constitute an unseen final evaluation set.

## Checks

```powershell
.\.venv-backend\Scripts\python.exe -m pip install pytest httpx
.\.venv-backend\Scripts\python.exe -m pytest tests/test_receipt_api.py tests/test_receipt_categories.py tests/test_receipt_evidence.py -q -p no:cacheprovider
cd frontend
npm test
npm run build
```

The automated backend tests inject OCR/model outputs; they test assembly, pipeline wiring and the HTTP lifecycle without downloading weights. A real-model smoke check requires the actual files above and an uploaded development receipt. Keep any receipts and inference outputs in ignored `data/` or `runs/` paths.

API implementation references: [FastAPI file uploads](https://fastapi.tiangolo.com/tutorial/request-files/) and [CORS configuration](https://fastapi.tiangolo.com/tutorial/cors/).
