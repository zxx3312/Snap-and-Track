# Snap & Track frontend

An English, single-user receipt workspace built with React, TypeScript and Vite. Includes Upload, Review, Spending Insights and History. There is no model introduction page.

## Run locally

Node.js 22.12+ or 24 recommended. From the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open the localhost URL printed by Vite. To verify and build:

```powershell
npm test
npm run build
npm run preview
```

The production output is `frontend/dist/`. Routes use URL hashes, so static hosting needs no route rewrites. The app uses system fonts if optional Google Fonts cannot load.

## What works now

- A separate sample workspace with synthetic receipts; three examples show a clearly labeled simulated processing flow.
- With the inference backend configured, real JPG / PNG / HEIC / single-page PDF uploads run through OCR, fields, amount pairing and classification. Without it, uploads support manual entry (JPG/PNG previews; other originals remain downloadable). No synthetic predictions are attached to personal uploads.
- Editable metadata, tips, service fees, discounts and item rows; all 12 categories, low-score prioritization, zoom/pan, amount reconciliation, drafts, confirmation and unsaved-edit protection.
- Three image layers: every LayoutLMv3 token (including O), every OCR line, and editable receipt fields. Filter by label, inspect raw scores/text, select a target and use a candidate value. The full OCR line can be used for a name or date. Raw predictions are never overwritten. Service text/free options remain recoverable under Other detected text.
- Original, contrast, white-margin and enlargement options on real uploads. The preview and all image boxes use the selected canvas. The original file remains downloadable.
- **Review items** jumps to the prices. **Find missing price** focuses an empty amount. If the original file is available and the API is connected, **Try recognition again → Reprocess original** creates a new draft. Refreshing or reopening an older receipt preserves its saved data.
- **Priced items** appear above **Missing prices**. A zero price counts as filled. Moving focus away from the price updates its group. **Review first** prioritizes rows within each group.
- **Backend output** reads the original completed job on demand. **Price comparison** shows field scores and item assignments alongside the original item rows. Select **Items JSON**, **OCR JSON**, **LayoutLMv3 JSON**, or **Full API response** to inspect the data before edits. This view requires the local service and the saved job, and may contain private receipt details.
- A split bill shows the full menu and bill total for reconciliation. **Amount paid** drives confirmed spending. Item and category shares are proportional estimates. The CSV includes the bill, payment and unscaled item prices.
- Confirmed-only totals, category bars, weekly/monthly trends, date ranges, item drill-down, searchable history, deletion and filtered CSV export.
- IndexedDB persists receipts, complete raw recognition evidence, original file blobs and prepared previews. Edits preserve model predictions and append correction history. This is browser-local storage, not a server backup. CSV preserves original and final item values; it does not include images or the full correction event history.

## Connecting recognition

Copy `.env.example` to `.env.local`, set `VITE_API_BASE_URL` to your service URL, then restart Vite. This enables file submission and polling through `src/api.ts`:

The local backend is included; see [backend setup](../docs/backend.md). The default address in `.env.example` is `http://127.0.0.1:8000`. Clear it for manual-only mode.

```text
POST /receipt-jobs       multipart file + optional preprocessing -> { job_id: string }
GET  /receipt-jobs/:id   -> { status, stage, receipt?, error? }
DELETE /receipt-jobs/:id -> cooperative cancellation
```

`status`: `queued | running | complete | failed | cancelled`; `stage`: `ocr | fields | pairing | classification`. A completed job returns a `Receipt` matching `src/types.ts`: app category version `receipt-12-v4`, integer cents, an absolute HTTP(S) preview URL on the API origin, dimensions and pixel boxes. Missing amounts, categories, scores and item boxes use `null`. The PNG preview is downloaded and saved in IndexedDB for use after the backend stops. Only USD and one receipt per job are supported; multi-page PDFs are rejected. The upload page checks service readiness and identifies earlier-classifier compatibility mode.

The Python API provides these endpoints and conservative geometric item/amount pairing. Saving, listing and deleting edited receipts remain local in both modes. Cancelling aborts client requests and requests server cancellation when the job ID is known; a running model call finishes before cancellation takes effect. Recognition failures are shown explicitly, without substituting sample predictions.

New receipts follow the classification branch's N01–N12 taxonomy, including canned fish in N08 and all prepared meals in N11. Original model predictions remain separate from brand/context adjustments and user edits. The backend can detect N-labelled v5, v7 and v12_s443 exports. The legacy v1.1 fallback uses conservative mapping and needs manual selection for ambiguous C04/C06/C07 predictions. Existing C-labelled history retains its earlier groups in statistics. See [backend details](../docs/backend.md) and [frontend requirements](../docs/frontend_requirements.md).

## Statistics

The total-spent card and unfiltered trend include receipt tax. Category bars, category-filtered trends and item details use item amounts before tax. Only confirmed receipts count. Sample and personal workspaces never share totals. Currency and dates are displayed as USD and local calendar dates.
