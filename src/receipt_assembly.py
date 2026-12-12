"""Conservative field assembly and geometric item/amount pairing for the web app.

These rules produce editable predictions, not ground truth. In particular a
WildReceipt unspecified price is never silently treated as a final line amount.
"""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import re

from receipt_ocr import field_spans

APP_SCHEMA = "receipt-12-v4"
PREVIOUS_SCHEMA = "receipt-12-v2"
LEGACY_SCHEMA = "receipt-12-v1.1"
CATEGORIES = {f"N{i:02d}" for i in range(1, 13)}
LEGACY_MAP = {"C01": "N01", "C02": "N02", "C03": "N03", "C04": "N04", "C05": "N05",
              "C08": "N09", "C09": "N10", "C10": "N11", "C11": "N11", "C12": "N12"}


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
    months = {name: index for index, names in enumerate((
        ("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"),
        ("may",), ("jun", "june"), ("jul", "july"), ("aug", "august"),
        ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"), ("dec", "december")), 1)
        for name in names}
    pattern = r"\b(" + "|".join(months) + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?[,]?\s+(\d{4})\b"
    for month, day, year in re.findall(pattern, text, flags=re.I):
        try:
            dates.add(datetime(int(year), months[month.lower()], int(day)).date().isoformat())
        except ValueError:
            pass
    return next(iter(dates)) if len(dates) == 1 else ""


def union(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def same_row(a, b):
    overlap = min(a[3], b[3]) - max(a[1], b[1])
    return overlap >= 0.5 * min(a[3] - a[1], b[3] - b[1])


def price_row(name, price):
    """Same row or immediately following text row, with a bounded gap."""
    a, b = name["box"], price["box"]
    height = max(a[3] - a[1], b[3] - b[1])
    return same_row(a, b) or (sum(b[1::2]) > sum(a[1::2]) and -.25 * height <= b[1] - a[3] <= .75 * height)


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
        if label == "MERCHANT":
            noncontact = [(v, s) for v, s in choices if not re.search(r"@|https?://|www\.|\b[\w-]+\.(?:com|edu|org|net|gov|io)\b", v, re.I)]
            if noncontact:
                choices = noncontact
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
    # A taxability flag is excluded only if an item and price flank it.
    all_price_fields = [s for s in spans if s["label"] in {"LINE_AMOUNT", "ITEM_NET_AMOUNT", "ITEM_PRICE_UNSPECIFIED"}]
    omitted = []
    for name in names:
        if (name["text"].upper() in {"NF", "F", "T", "TF", "FT"}
                and any(other is not name and len(other["text"]) > 2 and other["box"][2] < name["box"][0]
                        and same_row(other["box"], name["box"]) for other in names)
                and any(p["box"][0] > name["box"][2] and same_row(p["box"], name["box"]) for p in all_price_fields)):
            omitted.append({**name, "reason": "Likely taxability flag between an item and its amount."})
    names = [n for n in names if not any(n["box"] == o["box"] for o in omitted)]
    # Only unique bidirectional matches are accepted; never reuse one amount.
    candidates = [[j for j, p in enumerate(prices)
                   if p["box"][0] >= n["box"][2] - 2 and price_row(n, p)
                   and (same_row(n["box"], p["box"]) or not any(
                       other is not n and same_row(other["box"], p["box"])
                       and p["box"][0] >= other["box"][2] - 2 for other in names))] for n in names]
    items, used = [], set()
    for index, (name, row) in enumerate(zip(names, candidates)):
        reasons, price = [], None
        explicit = [j for j in row if prices[j]["label"] in {"LINE_AMOUNT", "ITEM_NET_AMOUNT"}]
        selected = explicit if explicit else row
        if len(selected) == 1 and sum(selected[0] in r for r in candidates) == 1:
            p = prices[selected[0]]
            ambiguous = p["label"] == "ITEM_PRICE_UNSPECIFIED"
            has_modifiers = any(s["label"] in {"QUANTITY", "UNIT_PRICE", "ITEM_DISCOUNT_UNSPECIFIED"}
                                and (same_row(s["box"], name["box"]) or (
                                    not same_row(name["box"], p["box"]) and same_row(s["box"], p["box"]))) for s in spans)
            # A separate left unit-price candidate agreeing with the printed
            # right-column amount permits a proposal without multiplying qty.
            agreeing_unit = any(q is not p and q["box"][2] <= name["box"][2]
                                and same_row(q["box"], p["box"]) and money(q["text"]) == money(p["text"])
                                for q in prices)
            has_discount = any(s["label"] == "ITEM_DISCOUNT_UNSPECIFIED" and price_row(name, s) for s in spans)
            if not ambiguous or ((not has_modifiers or agreeing_unit) and not has_discount):
                price = money(p["text"])
                used.add(selected[0])
                if ambiguous:
                    reasons.append("Check this amount: the field model did not distinguish a unit price from a line total.")
                if not same_row(name["box"], p["box"]):
                    reasons.append("The amount was matched from the following row. Check it against the image.")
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
    if omitted:
        warnings.append(f"{len(omitted)} likely taxability flag(s) were excluded from the item list. Check for missing items.")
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
                discrepancy_acknowledged=False, field_boxes=fields, items=items, warnings=warnings, omitted_candidates=omitted,
                corrections=[], created_at=at, updated_at=at)


def apply_classifications(receipt, predictions, schema, adjusted=None):
    if schema not in {APP_SCHEMA, PREVIOUS_SCHEMA, LEGACY_SCHEMA}:
        raise ValueError("Unsupported classifier category schema; configure the model's actual training schema.")
    if len(predictions) != len(receipt["items"]):
        raise ValueError("Classifier returned the wrong number of predictions.")
    if adjusted is not None and (schema != APP_SCHEMA or len(adjusted) != len(predictions)):
        raise ValueError("Post-processing results do not match the classifier schema or items.")
    valid_categories = CATEGORIES if schema == APP_SCHEMA else {f"C{i:02d}" for i in range(1, 13)}
    for index, (item, prediction) in enumerate(zip(receipt["items"], predictions)):
        category, score = prediction["category"], prediction["confidence"]
        if category not in valid_categories or not 0 <= score <= 1:
            raise ValueError("Classifier returned an invalid category or score.")
        # Preserve the actual model output even where there is no unique mapping.
        item["model_prediction"] = {**prediction, "category_schema_version": schema}
        item["confidence"] = score
        mapped = category if schema == APP_SCHEMA else LEGACY_MAP.get(category)
        if schema == LEGACY_SCHEMA and category == "C04":
            mapped = None
        if mapped is None:
            choices = {"C04": "Meat & seafood or Packaged foods", "C06": "Bread & grains or Sweets & desserts",
                       "C07": "Packaged foods or Prepared meals"}
            item["review_reasons"].append(f"Earlier category {category} has multiple matches. Choose {choices.get(category, 'a category')} using the receipt.")
        item["predicted_category"] = item["final_category"] = mapped
        if adjusted is not None:
            suggestion = adjusted[index]
            if suggestion["category"] not in CATEGORIES or not 0 <= suggestion["score"] <= 1:
                raise ValueError("Invalid post-processing result.")
            item["postprocessing"] = suggestion
            item["final_category"] = suggestion["category"]
            if suggestion["category"] != mapped:
                item["review_reasons"].append("Brand or receipt context changed the model suggestion. Check the category.")
    receipt["model_category_schema_version"] = schema
    if schema != APP_SCHEMA:
        receipt["warnings"].append("Using an earlier classifier. Suggestions are mapped to the current categories where possible; split categories need your selection. Original predictions are preserved. Brand and receipt context adjustments are unavailable with this model.")

