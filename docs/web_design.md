# Snap-and-Track web design: ideas and steps

This document explains which problem the web page solves, why the screens are divided this way, which components each screen has, and the suggested order of implementation.

## 1. Starting points

The goal of the web page in one sentence: **the user photographs a receipt, gets an editable bill sorted by category, and can see where their money goes.**

The design is based on three facts:

1. **The pipeline is already fixed.** The backend has four steps: OCR → LayoutLMv3 field recognition → pairing items with amounts → DistilBERT classification into 12 categories. The web page only presents the input and output of this pipeline and needs no extra business logic.
2. **The models make mistakes, and quite a few.** The final classifier (v12) has 75.3% accuracy on 452 real receipt items, so about one item in four is wrong. The page cannot just show results; it must let users find and fix errors quickly. This makes the result page the center of the whole web app.
3. **The project name has two halves.** "Snap" is recognition and "Track" is statistics. With recognition but no statistics, the project is only a recognizer, so the statistics page cannot be left out.

This leads to three design principles:

- **Each screen does one thing**, so users know the next step without learning anything.
- **Results can be checked and changed**: the image and the recognized results are shown side by side, and uncertain places are marked.
- **Show honestly what the model can do**: confidence and known weak points are shown, and predictions are not presented as facts.

## 2. User flow

```text
Upload receipt ──> Wait for processing ──> Check and edit results ──> Save ──> View statistics
                                              │
                                              └──> History (can be edited again)
```

The main path has only four steps. History and the model page are side branches, not part of the main path.

## 3. Screens and components

There are 5 screens. The first 4 are for users and the 5th is for the course presentation.

### 3.1 Upload page (home)

The user does one thing: hand in a receipt.

| Component | Description |
| --- | --- |
| Upload area | Drag in or choose a file; on a phone it opens the camera directly. Supports JPG, PNG, HEIC and PDF |
| Sample receipt button | Two or three built-in samples, so a demo does not need a live photo |
| Progress bar | Shows "OCR → field recognition → item classification" step by step, so waiting users get feedback |
| Recent records | Thumbnail, store name, date and total of the latest receipts; click to open the result page |

### 3.2 Result page (most important)

Two columns: the receipt image on the left and the editable results on the right.

**Left column: receipt image**

| Component | Description |
| --- | --- |
| Image viewer | Can be zoomed and dragged |
| Recognition box overlay | Draws the position box of each field on the image, like the existing `field_boxes.png` |
| Two-way highlighting | Clicking a box in the image highlights the matching row on the right; clicking a row highlights the matching box |

**Right column: recognized results**

| Component | Description |
| --- | --- |
| Receipt information | Store name, date, subtotal, tax and total, all editable |
| Item table | Each row: item name (original OCR text, editable), amount, category dropdown, confidence mark |
| Low confidence notice | Rows with low confidence are marked yellow and placed first, so users check them first |
| Amount check notice | Whether the sum of the item amounts matches the receipt subtotal; shows a notice if not |
| Row actions | Add and delete item rows |
| Confirm and save button | After saving, go to statistics or history |

The category dropdown selects the model's prediction by default. Categories changed by the user are stored separately and can serve as later training data.

### 3.3 Spending statistics page

| Component | Description |
| --- | --- |
| Time range | This week, this month, custom |
| Summary cards | Total spending, number of receipts, category with the most spending |
| Category share chart | Share of spending in the 12 categories. With this many categories, use a horizontal bar chart, not a pie chart |
| Trend chart | Spending by week or month, can be filtered by category |
| Detail table | Click a category to list all its items and the receipts they belong to |

### 3.4 History page

| Component | Description |
| --- | --- |
| Receipt list | Thumbnail, store name, date, total, number of items, whether a person confirmed it |
| Search and filter | By store name, date and category |
| Actions | View, edit again, delete, export CSV |

### 3.5 Model page

| Component | Description |
| --- | --- |
| Flow chart | What each of the four steps does |
| Metrics | Field F1 of LayoutLMv3; accuracy of the classifier on real receipts, results per category, confusion matrix |
| Version comparison | Baseline v5 → added data v11 → added store name v12, accuracy on real receipts 69.2% → 73.5% → 75.3%; see [experiment_summary.md](experiment_summary.md) |
| Known limitations | Bread and grains (N06), desserts (N07), packaged food (N08) and condiments (N10) are weaker |

## 4. The 12 categories

The category dropdown and the charts all use these 12 categories. The full names are long, so short names are suggested in the interface, with the full definition shown on hover. See [label_scheme_v4.md](label_scheme_v4.md) for the definitions and [backend_design.md](backend_design.md) for the English names.

| ID | Full name | Suggested short name |
| --- | --- | --- |
| N01 | Fresh fruit | Fruit |
| N02 | Fresh vegetables | Vegetables |
| N03 | Frozen vegetables | Frozen vegetables |
| N04 | Meat, poultry and seafood | Meat & seafood |
| N05 | Dairy, eggs and tofu | Dairy, eggs & tofu |
| N06 | Bread, cereal and grains | Bread & grains |
| N07 | Desserts, candy and ice cream | Desserts & candy |
| N08 | Instant noodles, pasta, canned food (including canned fish) and snacks | Packaged food |
| N09 | Drinks (including alcohol) | Drinks |
| N10 | Condiments, sauces and cooking oil | Condiments |
| N11 | Prepared food and meals | Prepared meals |
| N12 | Non-food | Non-food |

## 5. Implementation steps

The steps are ordered by dependency, and each one can be demonstrated on its own when finished.

### Step 1: confirm what the backend can provide

Before building the screens, confirm two things that decide how far the interface can go:

- **Whether pairing items with amounts is usable.** The `main` branch already has pairing code, but most items currently get no amount; see section 5 of [backend_design.md](backend_design.md). The amount column on the result page and the whole statistics page depend on it.
- **How long one receipt takes to process.** This decides whether users simply wait after uploading or a background job with polling is needed.

### Step 2: define the data structure of a receipt

The frontend and backend first agree on one JSON, and all later screens are built around it. It should include:

```json
{
  "receipt_id": "…",
  "image_url": "…",
  "store": "…",
  "date": "…",
  "subtotal": 0.0,
  "tax": 0.0,
  "total": 0.0,
  "confirmed": false,
  "items": [
    {
      "name": "GV BRD WHT",
      "price": 1.98,
      "box": [291, 270, 754, 302],
      "predicted_category": "N06",
      "confidence": 0.87,
      "final_category": "N06"
    }
  ]
}
```

`predicted_category` and `final_category` are stored separately: the first is the model output and the second is the result confirmed by the user. Rows where they differ are a record of model errors.

### Step 3: wrap the pipeline in one API endpoint

The backend provides an endpoint that takes an image and returns the JSON above, calling OCR, LayoutLMv3, pairing and the classifier in turn. Add four more endpoints for save, read, list and delete, used by the result and history pages.

### Step 4: build the upload page and the result page

With these two pages, the main flow from photo to categories can be demonstrated in full. Suggested order:

1. Upload and show the returned item table (without linking to the image yet).
2. Category dropdown, editing and saving.
3. Yellow marking and sorting for low confidence.
4. Recognition boxes on the image and two-way highlighting.

### Step 5: build the statistics page

This depends on saved receipt data. Build the summary cards and category share chart first, then the trend chart and detail table. During development, the existing 154 test receipt pages can be imported as demo data.

### Step 6: build the history page

List, filter, edit again, delete and export. Editing again reuses the result page.

### Step 7: build the model page

A static page, with content from the existing metrics and charts in `results/`.

### Step 8: try it with real receipts

Go through the whole flow with a few receipts that were not used in development and look at three things: whether the waiting time is acceptable, whether errors are easy to notice, and how many clicks it takes to change a category.

## 6. Priorities

If time is short, work in this order:

1. Result page
2. Upload page
3. Statistics page
4. History page
5. Model page

The first two pages form the smallest version that can be demonstrated; with the statistics page, both halves of the project name are covered.

## 7. Open questions

- How complete the pairing of items with amounts is (affects the amount column and the statistics page).
- Whether multiple users and login are needed. A course demo can do without them and use local storage for a single user.
- Deployment: whether the models run locally or on a server, and whether a GPU is needed.
- Interface language: the receipts are in English; should the interface be in Chinese or English?
