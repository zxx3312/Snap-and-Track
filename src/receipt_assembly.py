"""Conservative field assembly and geometric item/amount pairing for the web app.

These rules produce editable predictions, not ground truth. In particular a
WildReceipt unspecified price is never silently treated as a final line amount.
"""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import re

from receipt_ocr import field_spans

APP_SCHEMA = "receipt-12-v2"
LEGACY_SCHEMA = "receipt-12-v1.1"
CATEGORIES = {f"C{i:02d}" for i in range(1, 13)}


def money(text):
    """Read one explicit nonnegative dollar amount, without guessing OCR digits."""
    match = re.fullmatch(r"\s*\$?\s*((?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2})\s*", text)
    return int(Decimal(match[1].replace(",", "")) * 100) if match else None


def receipt_date(text):
    # The app currently handles US receipts. No current-date fallback.
    matches = re.findall(r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b", text)
    dates = set()
    for match in matches:
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y", "%m-%d-%y"):
            try:
                dates.add(datetime.strptime(match, fmt).date().isoformat())
                break
            except ValueError:
                pass
    return next(iter(dates)) if len(dates) == 1 else ""


def union(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def same_row(a, b):
    overlap = min(a[3], b[3]) - max(a[1], b[1])
    return overlap >= 0.5 * min(a[3] - a[1], b[3] - b[1])


def assemble(tokens, image_size, receipt_id, image_url, file_name, file_type):
    width, height = image_size
    spans = field_spans(tokens)
    for span in spans:
        b = span["box_normalized"]
        span["box"] = [max(0, b[0] * width / 1000), max(0, b[1] * height / 1000),
                       min(width, b[2] * width / 1000), min(height, b[3] * height / 1000)]
    warnings, fields = [], {}

    def one_field(label, parser, empty):
        choices = [(parser(s["text"]), s) for s in spans if s["label"] == label]
        choices = [(v, s) for v, s in choices if v is not None and v != ""]
        if len({v for v, _ in choices}) == 1:
            value, span = choices[0]
            fields[{"MERCHANT": "store", "DATE": "date"}.get(label, label.lower() + "_cents")] = span["box"]
            return value
        if choices:
            warnings.append(f"Multiple {label.lower()} candidates were found. Please enter the correct value.")
        return empty

    store = one_field("MERCHANT", lambda s: s.strip(), "")
    date = one_field("DATE", receipt_date, "")
    subtotal = one_field("SUBTOTAL", money, None)
    tax = one_field("TAX", money, None)
    total = one_field("TOTAL", money, None)
    by_line = defaultdict(list)
    for span in spans:
        if span["label"] == "ITEM_NAME":
            by_line[span["line_id"]].append(span)
    names = []
    for pieces in by_line.values():
        pieces.sort(key=lambda s: s["box"][0])
        names.append({"text": " ".join(p["text"] for p in pieces),
                      "box": union([p["box"] for p in pieces]),
                      "needs_review": any(p["needs_review"] or p["minimum_field_score"] < .7 for p in pieces)})
    names.sort(key=lambda s: (s["box"][1], s["box"][0]))
    prices = [s for s in spans if s["label"] in {"LINE_AMOUNT", "ITEM_NET_AMOUNT", "ITEM_PRICE_UNSPECIFIED"}
              and money(s["text"]) is not None]
    # Only unique bidirectional matches are accepted; never reuse one amount.
    candidates = [[j for j, p in enumerate(prices)
                   if p["box"][0] >= n["box"][2] - 2 and same_row(p["box"], n["box"])] for n in names]
    items, used = [], set()
    for index, (name, row) in enumerate(zip(names, candidates)):
        reasons, price = [], None
        explicit = [j for j in row if prices[j]["label"] in {"LINE_AMOUNT", "ITEM_NET_AMOUNT"}]
        selected = explicit if explicit else row
        if len(selected) == 1 and sum(selected[0] in r for r in candidates) == 1:
            p = prices[selected[0]]
            ambiguous = p["label"] == "ITEM_PRICE_UNSPECIFIED"
            has_modifiers = any(s["label"] in {"QUANTITY", "UNIT_PRICE", "ITEM_DISCOUNT_UNSPECIFIED"}
                                and same_row(s["box"], name["box"]) for s in spans)
            if not ambiguous or not has_modifiers:
                price = money(p["text"])
                used.add(selected[0])
                if ambiguous:
                    reasons.append("Check this amount: the field model did not distinguish a unit price from a line total.")
                if p["needs_review"] or p["minimum_field_score"] < .7:
                    reasons.append("The amount field needs review.")
        if price is None:
            reasons.append("No unambiguous line amount was found. Enter the amount from the receipt.")
        if name["needs_review"]:
            reasons.append("The item text or its position needs review.")
        items.append({"item_id": f"{receipt_id}-item-{index + 1}", "original_name": name["text"],
                      "name": name["text"], "price_cents": price, "box": name["box"],
                      "predicted_category": None, "final_category": None, "confidence": None,
                      "review_reasons": reasons})
    if len(used) < len(prices):
        warnings.append("Some amount candidates could not be paired with an item. Check for missing items or amounts.")
    if not items:
        warnings.append("No item names were identified. You can add them manually from the image.")
    if any(s["label"] in {"TIP", "SERVICE_CHARGE", "OTHER_CHARGE", "RECEIPT_DISCOUNT_UNSPECIFIED", "SUBITEM_AMOUNT"}
           for s in spans):
        warnings.append("The receipt may include discounts, fees, tips or subitems. Check the total and item amounts.")
    at = datetime.now(timezone.utc).isoformat()
    return dict(schema_version=1, category_schema_version=APP_SCHEMA, receipt_id=receipt_id,
                source="model", image_url=image_url, image_width=width, image_height=height,
                file_name=file_name, file_type=file_type, store=store, date=date, currency="USD",
                subtotal_cents=subtotal, tax_cents=tax, total_cents=total, confirmed=False,
                discrepancy_acknowledged=False, field_boxes=fields, items=items, warnings=warnings,
                corrections=[], created_at=at, updated_at=at)


def apply_classifications(receipt, predictions, schema):
    if schema not in {APP_SCHEMA, LEGACY_SCHEMA}:
        raise ValueError("Unsupported classifier category schema; configure the model's actual training schema.")
    if len(predictions) != len(receipt["items"]):
        raise ValueError("Classifier returned the wrong number of predictions.")
    for item, prediction in zip(receipt["items"], predictions):
        category, score = prediction["category"], prediction["confidence"]
        if category not in CATEGORIES or not 0 <= score <= 1:
            raise ValueError("Classifier returned an invalid category or score.")
        # Preserve the actual model output even where there is no unique mapping.
        item["model_prediction"] = {**prediction, "category_schema_version": schema}
        item["confidence"] = score
        if schema == LEGACY_SCHEMA and category == "C04":
            item["review_reasons"].append("The model's C04 includes canned fish; choose C04 or C07 using the receipt.")
        else:
            item["predicted_category"] = item["final_category"] = category
    receipt["model_category_schema_version"] = schema
    if schema == LEGACY_SCHEMA:
        receipt["warnings"].append("This classifier uses the earlier category definitions. Suggestions need review, especially packaged foods and drinks. Original model predictions are preserved; ambiguous C04 suggestions are left unselected.")

