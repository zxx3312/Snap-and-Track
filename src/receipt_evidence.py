"""Receipt evidence and conservative, auditable metadata proposals.

Raw OCR and field predictions are never rewritten by these rules. Coordinates
refer to the inference preview; normalized LayoutLMv3 boxes remain in raw_fields.
"""
from collections import defaultdict
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
import re
from statistics import median

from receipt_ocr import field_spans


def money(text):
    match = re.fullmatch(r"\s*\$?\s*((?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2})\s*", text)
    return int(Decimal(match[1].replace(",", "")) * 100) if match else None


def receipt_date(text):
    """US/ISO dates, including a year touching an OCR time. No date invention."""
    dates = set()
    # Consume exactly a four-digit year before an attached time, not the time.
    patterns = [(r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", True),
                (r"(?<!\d)(\d{1,2})[-/](\d{1,2})[-/]((?:19|20|21)\d{2}|\d{2}(?!\d))", False)]
    for pattern, iso in patterns:
        for a, b, c in re.findall(pattern, text):
            year, month, day = (int(a), int(b), int(c)) if iso else (int(c), int(a), int(b))
            if year < 100:
                year += 2000 if year < 69 else 1900
            try:
                dates.add(datetime(year, month, day).date().isoformat())
            except ValueError:
                pass
    months = {name: index for index, names in enumerate((
        ("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"),
        ("may",), ("jun", "june"), ("jul", "july"), ("aug", "august"),
        ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"), ("dec", "december")), 1)
        for name in names}
    pattern = r"\b(" + "|".join(sorted(months, key=len, reverse=True)) + r")\.?\s*(\d{1,2})(?:st|nd|rd|th)?\s*,?\s*((?:19|20|21)\d{2})"
    for month, day, year in re.findall(pattern, text, re.I):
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
    return overlap >= .5 * min(a[3] - a[1], b[3] - b[1])


def row_box(span):
    return span.get("row_box", span["box"])


def aligned(a, b):
    return same_row(row_box(a), row_box(b))


def price_row(name, price):
    a, b = row_box(name), row_box(price)
    height = max(a[3] - a[1], b[3] - b[1])
    return same_row(a, b) or (sum(b[1::2]) > sum(a[1::2]) and -.25 * height <= b[1] - a[3] <= .75 * height)


def evidence(tokens, image_size, ocr=None):
    width, height = image_size
    def pixels(b):
        return [max(0, b[0] * width / 1000), max(0, b[1] * height / 1000),
                min(width, b[2] * width / 1000), min(height, b[3] * height / 1000)]
    grouped = defaultdict(list)
    for token in tokens:
        grouped[token["line_id"]].append(token)
    lines = []
    ocr_lines = {line["line_id"]: line for line in (ocr or {}).get("lines", [])}
    for line_id, words in grouped.items():
        words = sorted(words, key=lambda w: w["box"][0])
        original = ocr_lines.get(line_id)
        lines.append({"line_id": line_id, "text": original["text"] if original else " ".join(w["text"] for w in words),
                      "box": original["box"] if original else union([pixels(w["box"]) for w in words]),
                      "word_ids": [w["word_id"] for w in words], "words": words})
    for line_id, original in ocr_lines.items():
        if line_id not in grouped:
            lines.append({**original, "word_ids": [], "words": []})
    lines.sort(key=lambda line: line["box"][1])
    slopes = []
    for line in lines:
        words = line["words"]
        if len(words) >= 2:
            a, b = pixels(words[0]["box"]), pixels(words[-1]["box"])
            dx = (b[0] + b[2] - a[0] - a[2]) / 2
            if dx > width * .12:
                slope = (b[1] + b[3] - a[1] - a[3]) / (2 * dx)
                if abs(slope) < .2:
                    slopes.append(slope)
    slope = median(slopes) if len(slopes) >= 3 else 0
    def add_geometry(span):
        b = span["box"]
        offset = slope * (b[0] + b[2]) / 2
        span["row_box"] = [b[0], b[1] - offset, b[2], b[3] - offset]
        span["source_ids"] = [f"field-{i}" for i in span["word_ids"]] + [f"ocr-{span['line_id']}"]
        return span
    spans = field_spans(tokens)
    for span in spans:
        span["box"] = pixels(span["box_normalized"])
        add_geometry(span)
    for line in lines:
        add_geometry(line)
        line["word_evidence"] = [add_geometry({"text": w["text"], "label": w["label"],
                                               "box": pixels(w["box"]), "word_ids": [w["word_id"]],
                                               "line_id": line["line_id"]}) for w in line["words"]]
    line_map = {line["line_id"]: line for line in lines}
    candidates = []
    for token in tokens:
        line = line_map[token["line_id"]]
        candidates.append({"candidate_id": f"field-{token['word_id']}", "source": "layoutlmv3",
                           "text": token["text"], "label": token["label"], "box": pixels(token["box"]),
                           "line_id": token["line_id"], "line_text": line["text"], "line_box": line["box"],
                           "confidence": token["confidence"], "ocr_confidence": token.get("ocr_score"),
                           "amount_cents": money(token["text"]), "date_value": receipt_date(line["text"])})
    for line in lines:
        original = ocr_lines.get(line["line_id"], {})
        candidates.append({"candidate_id": f"ocr-{line['line_id']}", "source": "ocr", "text": line["text"],
                           "label": "OCR", "box": line["box"], "line_id": line["line_id"],
                           "line_text": line["text"], "line_box": line["box"], "confidence": None,
                           "ocr_confidence": original.get("recognition_score"), "amount_cents": money(line["text"]),
                           "date_value": receipt_date(line["text"])})
    return spans, lines, candidates


CONTACT = re.compile(r"@|https?://|www\.|\b[\w-]+\.(?:com|edu|org|net|gov|io)\b|\d{3}[-.)\s]+\d{3}[-\s]+\d{4}", re.I)
PLATFORM = re.compile(r"\bpowered\s*by\b|^\s*(?:chowbus|square|toast|clover|doordash|ubereats|grubhub|paypal|stripe)\s*$", re.I)
STAFF = re.compile(r"\b(?:store\s+(?:director|manager)|cashier|served\s+by)\b|\bserver\s*[:#]|^(?:dine[ -]?in|walk[ -]?in|take[ -]?out|store\s*#)\b", re.I)


def merchant(spans, lines, fields, sources, warnings):
    line_map = {line["line_id"]: line for line in lines}
    candidates = [s for s in spans if s["label"] == "MERCHANT" and not CONTACT.search(s["text"])
                  and not PLATFORM.search(line_map[s["line_id"]]["text"])
                  and not STAFF.search(line_map[s["line_id"]]["text"])]
    if not candidates:
        warnings.append("Store name was not identified. Enter it if known; the receipt can also be saved without a store name.")
        return ""
    candidates.sort(key=lambda s: (s["box"][1], s["box"][0]))
    first_content = min((s["box"][1] for s in spans if s["label"] in {"DATE", "ITEM_NAME"}), default=float("inf"))
    # Decorative logos often produce short, noisy fragments above a legible
    # printed header. Only prefer a stronger reading within the header itself.
    def line_score(span):
        words = line_map[span["line_id"]]["words"]
        return min((w.get("ocr_score") if w.get("ocr_score") is not None else 1 for w in words), default=1)
    clear = [s for s in candidates if s["box"][1] < first_content and line_score(s) >= .85
             and re.search(r"[^\W\d_]", s["text"])]
    if clear and line_score(candidates[0]) < .7:
        candidates = candidates[candidates.index(clear[0]):]
    top = candidates[0]
    chosen = [top]
    for candidate in candidates[1:]:
        last = chosen[-1]
        h = max(last["box"][3] - last["box"][1], candidate["box"][3] - candidate["box"][1])
        if (candidate["box"][1] < first_content and candidate["box"][1] - last["box"][3] <= .9 * h
                and candidate["box"][0] < last["box"][2] and candidate["box"][2] > last["box"][0]):
            chosen.append(candidate)
        else:
            break
    fields["store"] = union([s["box"] for s in chosen])
    sources["store"] = list(dict.fromkeys(i for s in chosen for i in s["source_ids"]))
    if len(chosen) < len(candidates):
        warnings.append("The top merchant heading was selected. Other merchant candidates remain in the recognition view.")
    return " ".join(s["text"] for s in chosen)


def date_field(spans, lines, fields, sources, warnings):
    # Prefer transaction-date lines to reprint/footer timestamps.
    choices = [(receipt_date(line["text"]), line) for line in lines
               if not re.search(r"\b(?:reprint|printed|expires?|valid\s+until)\b", line["text"], re.I)]
    choices = [(value, line) for value, line in choices if value]
    labelled = [(value, line) for value, line in choices
                if any(s["label"] == "DATE" and s["line_id"] == line["line_id"] for s in spans)]
    choices = labelled or choices
    if len({v for v, _ in choices}) == 1:
        value, line = choices[0]
        fields["date"], sources["date"] = line["box"], line["source_ids"]
        return value
    if choices:
        warnings.append("Multiple transaction dates were found. Choose the correct date from the original text.")
    return ""


def amount_kind(text):
    text = re.sub(r"\s+", " ", text.strip().lower())
    if re.match(r"^total\s+(?:number|items?|qty|quantity|savings?|saved|points)\b", text):
        return None
    if re.match(r"^(?:suggested|recommended|tips?\s+suggest|save |you saved|change|cash|card|visa|auth)", text):
        return None
    if re.match(r"^(?:\d+(?:\.\d+)?\s*%\s*)?(?:auto(?:matic)?\s*)?grat\w*", text):
        return "service_charge_cents" if re.search(r"%|party|auto|\bfee\b", text) else "tip_cents"
    for field, pattern in (
        ("subtotal_cents", r"^sub\s*total\b"),
        ("service_charge_cents", r"^(?:service\s*(?:charge|fee)|delivery\s*fee|surcharge)\b"),
        ("discount_cents", r"^(?:(?:receipt|order)\s+)?(?:discount|coupon)\b"),
        ("tip_cents", r"^tips?\b"),
        ("tax_cents", r"^(?:(?:sales|state|local)\s+)?tax\b"),
        ("total_cents", r"^(?:(?:payment|grand|order|bill)\s+)?tota[l1]\b|^(?:amount|balance)\s+due\b"),
    ):
        if re.search(pattern, text):
            return field
    return None


def amount_fields(spans, lines, fields, sources, warnings):
    labels = {"SUBTOTAL": "subtotal_cents", "TAX": "tax_cents", "TOTAL": "total_cents",
              "TIP": "tip_cents", "SERVICE_CHARGE": "service_charge_cents",
              "RECEIPT_DISCOUNT_UNSPECIFIED": "discount_cents"}
    anchors = [(amount_kind(line["text"]), line) for line in lines]
    anchors = [(kind, line) for kind, line in anchors if kind]
    # On shared checks the menu and tax describe the full bill. The separately
    # printed payment (including any personal tip) is the amount to track.
    bill = next((l for k, l in anchors if re.match(r"^bill\s+total\b", l["text"].strip(), re.I)), None)
    split = next((l for l in lines if re.match(r"^split\b", l["text"].strip(), re.I)
                  and bill and l["box"][1] > bill["box"][1]), None)
    if split:
        anchors = [(k, l) for k, l in anchors if l["box"][1] < split["box"][1]] + [
            ("payment_cents", l) for l in lines if l["box"][1] >= split["box"][1]
            and re.match(r"^payment\s+total\b", l["text"].strip(), re.I)]
    # Single amount tokens are usable even when labelled O or ITEM_PRICE.
    amounts = []
    for line in lines:
        for word in line["word_evidence"]:
            attached = re.search(r"(?<!-)(\$\d[\d,]*\.\d{2})\s*$", word["text"]) if amount_kind(line["text"]) else None
            if attached or (re.fullmatch(r"-?\$?\s*-?[\d,.]+", word["text"]) and ("$" in word["text"] or "." in word["text"])):
                match = next((s for s in spans if s["word_ids"] == word["word_ids"]), None)
                if match is None:
                    match = word
                if attached and attached[1] != match["text"]:
                    # The amount and label share one OCR word. Retain its whole
                    # measured box and the raw token; do not invent digit boxes.
                    match = {**match, "text": attached[1]}
                amounts.append(match)
    # Unlabelled synthetic/offline fixtures may already provide whole amount spans.
    for span in spans:
        if span["label"] in labels and not any(span["word_ids"] == p["word_ids"] for p in amounts):
            amounts.append(span)
    proposals = defaultdict(list)
    reserved = set()
    for kind, anchor in anchors:
        candidates = []
        for amount in amounts:
            a, b = row_box(anchor), row_box(amount)
            if amount["line_id"] == anchor["line_id"]:
                distance = 0
            elif b[0] >= a[2] - 2:
                distance = abs((a[1] + a[3] - b[1] - b[3]) / 2) / max(a[3] - a[1], b[3] - b[1])
            else:
                continue
            if distance <= .8:
                candidates.append((distance, amount))
        candidates.sort(key=lambda entry: entry[0])
        if candidates and (len(candidates) == 1 or candidates[1][0] - candidates[0][0] > .2):
            amount = candidates[0][1]
            key = tuple(amount["word_ids"])
            if key not in reserved:
                proposals[kind].append(amount)
                reserved.add(key)
    anchored_kinds = set(proposals)
    for span in spans:
        kind = labels.get(span["label"])
        if split and (aligned(span, split) or row_box(span)[1] > row_box(split)[1]):
            reserved.add(tuple(span["word_ids"]))
            continue
        if kind == "tip_cents" and any(re.search(r"(?:tip.*suggest|suggest.*tip)", l["text"], re.I)
                                        and l["box"][1] <= span["box"][1] for l in lines):
            continue
        if kind and tuple(span["word_ids"]) not in reserved and kind not in anchored_kinds:
            # Do not fall back to a model-labelled price on a different summary row.
            if not any(aligned(span, line) and amount_kind(line["text"]) for line in lines):
                proposals[kind].append(span)
    values, malformed = {}, {}
    for kind in [*labels.values(), *(["payment_cents"] if split else [])]:
        choices = proposals[kind]
        parsed = [(money(s["text"].lstrip("-$ ")) if kind == "discount_cents" else money(s["text"]), s) for s in choices]
        valid = [(value, s) for value, s in parsed if value is not None]
        if len({value for value, _ in valid}) == 1 and len(valid) == len(choices):
            values[kind], chosen = valid[0]
            fields[kind], sources[kind] = chosen["box"], chosen["source_ids"]
        else:
            present = bool(choices) or any(k == kind for k, _ in anchors)
            values[kind] = None if present or kind in {"subtotal_cents", "tax_cents", "total_cents", "payment_cents"} else 0
            if present:
                warnings.append(f"Check {kind.replace('_cents', '').replace('_', ' ')}: its amount is missing, malformed or conflicting.")
            if len(choices) == 1 and re.fullmatch(r"\$\d{2,5}", choices[0]["text"]):
                malformed[kind] = choices[0]
    # A missing decimal is only proposed when every other summary component is
    # known and exactly one interpretation balances the printed payment total.
    components = {"subtotal_cents": 1, "tax_cents": 1, "tip_cents": 1, "service_charge_cents": 1, "discount_cents": -1}
    unknown = [k for k in components if values[k] is None]
    if len(unknown) == 1 and unknown[0] in malformed and values["total_cents"] is not None:
        kind = unknown[0]
        chosen = malformed[kind]
        proposed = int(chosen["text"].lstrip("$"))
        rest = sum(sign * values[k] for k, sign in components.items() if k != kind)
        if rest + components[kind] * proposed == values["total_cents"]:
            values[kind] = proposed
            fields[kind], sources[kind] = chosen["box"], chosen["source_ids"]
            warnings.remove(f"Check {kind.replace('_cents', '').replace('_', ' ')}: its amount is missing, malformed or conflicting.")
            warnings.append(f"A decimal point was proposed for {kind.replace('_cents', '').replace('_', ' ')} ({chosen['text']}) because it balances the printed total. Verify the image.")
    discount_in_subtotal = False
    if all(values[k] is not None for k in [*components, "total_cents"]) and values["discount_cents"]:
        before_discount = sum(values[k] for k in components if k != "discount_cents")
        discount_in_subtotal = before_discount == values["total_cents"]
    return values, reserved, discount_in_subtotal


def raw_payload(tokens, ocr, candidates):
    return {"raw_fields": deepcopy(tokens), "raw_ocr": deepcopy(ocr), "recognition_candidates": candidates}
