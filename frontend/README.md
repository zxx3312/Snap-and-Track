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
- Your own JPG / PNG uploads open in a viewer with manual entry. HEIC and PDF originals are retained and downloadable; converted previews need the future recognition service. No synthetic predictions are attached to personal uploads.
- Editable metadata and item rows, all 12 categories, low-score prioritization, zoom/pan, field-to-row selection, amount reconciliation, drafts, confirmation, and unsaved-edit protection.
- Confirmed-only totals, category bars, weekly/monthly trends, date ranges, item drill-down, searchable history, deletion and filtered CSV export.
- IndexedDB persists receipts and original file blobs. Edits preserve model predictions and append correction history. This is browser-local storage, not a server backup. CSV preserves original and final item values; it does not include images or the full correction event history.

## Connecting recognition later

Copy `.env.example` to `.env.local`, set `VITE_API_BASE_URL` to your service URL, then restart Vite. This enables file submission and polling through `src/api.ts`:

```text
POST /receipt-jobs       multipart file -> { job_id: string }
GET  /receipt-jobs/:id   -> { status, stage, receipt?, error? }
```

`status`: `queued | running | complete | failed`; `stage`: `ocr | fields | pairing | classification`. A completed job must return a `Receipt` matching `src/types.ts`. It must include the category version `receipt-12-v2`, integer cents, an absolute HTTP(S) preview image URL, image dimensions and pixel boxes. Missing amounts, categories, scores and item boxes use `null`. Configure CORS for the frontend origin. Only USD and one receipt per job are supported; the service must reject multi-page PDFs until a page-selection/batch contract exists.

The current Python pipeline does **not** provide these HTTP endpoints or final item/amount pairing. The adapter defines the future boundary; it does not make that integration complete. Saving, listing and deleting remain local in both modes. Cancelling waiting aborts the client request, not the backend job.

Category definitions follow the latest requested taxonomy, including canned fish in C07. Align older model label definitions before connecting a classifier. The requirements and remaining backend dependencies are documented in [frontend_requirements.md](../docs/frontend_requirements.md).

## Statistics

The total-spent card and unfiltered trend include receipt tax. Category bars, category-filtered trends and item details use item amounts before tax. Only confirmed receipts count. Sample and personal workspaces never share totals. Currency and dates are displayed as USD and local calendar dates.
