"""Interpret printed item rows without modifying the OCR or model output."""
import re

from receipt_evidence import aligned, money, price_row, row_box, union


PRICE_LABELS = {"LINE_AMOUNT", "ITEM_NET_AMOUNT", "ITEM_PRICE_UNSPECIFIED"}
FLAG = r"(?:NF|TF|FT|FA|IF|ZZ|[TFBNRXMY])"
POS_FLAG = re.compile(rf"{FLAG}(?:\s+{FLAG})*", re.I)
BARCODE = re.compile(r"\d{8,14}")
MENU_PREFIX = re.compile(r"^([A-Z]{1,2}\d{1,3})[.:-]?\s+(?=\S)", re.I)
WEIGHT_UNIT = r"(?:[li1]bs?|kg|oz|g)"
WEIGHT = re.compile(rf"\d+(?:\.\d+)?\s*{WEIGHT_UNIT}\b", re.I)
RATE = re.compile(rf"@?\s*\$?\s*\d+\.\d{{2}}\s*/\s*{WEIGHT_UNIT}", re.I)


def printed_prices(spans, line_map):
    """Keep the measured digits when punctuation/flags share the price label."""
    result = []
    for span in spans:
        if span["label"] not in PRICE_LABELS:
            continue
        if money(span["text"]) is not None and len(span["word_ids"]) == 1:
            result.append(span)
            continue
        # Adjacent prices with the same model label can form a single span.
        # Only split independently boxed amounts, never infer digit positions.
        parts = [w for w in line_map[span["line_id"]]["word_evidence"]
                 if w["word_ids"][0] in span["word_ids"]]
        if parts and POS_FLAG.fullmatch(parts[-1]["text"]):
            parts.pop()
        words = [w for w in parts if money(w["text"]) is not None]
        if len(words) == len(parts) and len(words) > 1:
            result.extend({**span, **w} for w in words)
            continue
        # E.g. "& $ 18.95" at the end of a dish name, or "3.36 N".
        text = span["text"]
        if re.fullmatch(rf"\$?\s*\d+,\d{{2}}\s*(?:{FLAG})?", text, re.I):
            text = text.replace(",", ".")
            span = {**span, "needs_review": True, "decimal_comma": True}
            words = [w for w in parts if money(w["text"].replace(",", ".")) is not None]
        match = re.fullmatch(r"(&\s*)?(\$?\s*\d[\d,]*\.\d{2})\s*([A-Za-z ]*)", text)
        if not match or (match[3] and not POS_FLAG.fullmatch(match[3])) or money(match[2]) is None:
            result.append(span)
            continue
        price = {**span, "text": match[2].strip(), "connector": bool(match[1])}
        if len(words) == 1:
            price.update(box=words[0]["box"], row_box=row_box(words[0]))
        result.append(price)
    return result


def pos_marker(span, price):
    """Require a price on the same row and a flag in a plausible POS column."""
    text = span["text"].strip()
    if not aligned(span, price):
        return False
    if BARCODE.fullmatch(text):
        return span["box"][2] <= price["box"][0]
    if not POS_FLAG.fullmatch(text):
        return False
    return (span["box"][0] >= price["box"][2] - 2 or
            (span["box"][2] <= price["box"][0] and text.upper() in {"F", "T", "NF", "TF", "FT", "IF"}))


def paired_rows(names, prices):
    """Prefer overlapping rows and reject ties, including two names side by side."""
    candidates = [[] for _ in names]
    pending = []
    for j, price in enumerate(prices):
        b = row_box(price)
        direct, following = [], []
        for i, name in enumerate(names):
            a = row_box(name)
            if b[0] < a[2] - 2 or not price_row(name, price):
                continue
            if aligned(name, price):
                direct.append((abs(a[1]+a[3]-b[1]-b[3]) / 2, i))
            else:
                following.append(i)
        if direct:
            direct.sort()
            # A tall OCR box can overlap the next line. Equal or close
            # distances stay ambiguous instead of borrowing the price.
            if len(direct) == 1 or direct[1][0] - direct[0][0] > .2 * (b[3]-b[1]):
                candidates[direct[0][1]].append(j)
        elif following:
            pending.append((j, following))
    # Resolve all direct matches first. A priced previous item must not compete
    # with the item immediately above a separate weight/rate/amount line.
    unpriced = {i for i, row in enumerate(candidates) if not row}
    for j, following in pending:
        available = unpriced.intersection(following)
        if len(available) == 1:
            candidates[available.pop()].append(j)
    return candidates


def weighted_charge(row, prices, spans):
    """Identify a charge column after a weight breakdown below an item."""
    if not row:
        return False
    last = max((prices[j] for j in row), key=lambda p: p["box"][2])
    left = [s for s in spans if s["box"][2] <= last["box"][0] and aligned(s, last)]
    weights = [s for s in left if s["label"] == "QUANTITY" and WEIGHT.search(s["text"])]
    if not weights:
        return False
    # A lone "2 lb @ $5.00" may only show the per-pound rate.
    return (len(row) > 1 or any(WEIGHT.fullmatch(w["text"]) for w in weights)
            or any(RATE.search(s["text"]) or (s["label"] == "UNIT_PRICE"
                                               and money(s["text"]) is not None) for s in left))


def rightmost_price(name, row, prices, weighted=False):
    """Use the last distinct amount column on the item's own printed row."""
    if not row:
        return None
    if len(row) == 1:
        return row[0]
    if not weighted and not aligned(name, prices[row[0]]):
        explicit = [j for j in row if prices[j]["label"] in {"LINE_AMOUNT", "ITEM_NET_AMOUNT"}]
        return explicit[0] if len(explicit) == 1 else None
    last = max(row, key=lambda j: prices[j]["box"][2])
    if all(j == last or (prices[j]["box"][2] <= prices[last]["box"][0]
                         and aligned(prices[j], prices[last])) for j in row):
        return last
    return None


def join_weighted_names(names, prices, spans, lines):
    """Keep a wrapped description between a weighted item and its printed rate."""
    weights = [s for s in spans if s["label"] == "QUANTITY" and WEIGHT.fullmatch(s["text"])]
    rates = [line for line in lines if RATE.fullmatch(line["text"].strip())]
    if not weights or not rates:
        return names
    # OCR can also split off the last word of the first row ("... Spicy").
    for w in weights:
        parts = sorted((n for n in names if aligned(n, w) and n["box"][0] >= w["box"][2]),
                       key=lambda n: n["box"][0])
        if len(parts) == 2 and parts[1]["text"].lower() in {"spicy", "mild", "hot"}:
            main, tail = parts
            if 0 <= tail["box"][0] - main["box"][2] <= 2 * (w["box"][3] - w["box"][1]):
                main["text"] += " " + tail["text"]
                main["box"] = union([main["box"], tail["box"]])
                main["source_ids"].extend(tail["source_ids"])
                main["needs_review"] |= tail["needs_review"]
                names.remove(tail)
    result = []
    for name in names:
        if result and not re.search(r"[\d$]", name["text"]):
            parent = result[-1]
            a, b = row_box(parent), row_box(name)
            h = a[3] - a[1]
            if (.55*h < b[1] - a[1] < 1.8*h
                    and any(aligned(parent, p) and p["box"][0] >= a[2] - 2 for p in prices)
                    and not any(aligned(name, p) for p in prices)
                    and any(aligned(parent, w) and w["box"][2] <= a[0]
                            and abs(w["box"][0] - b[0]) < .6*h for w in weights)
                    and any(.55*h < row_box(r)[1] - b[1] < 1.8*h
                            and abs(r["box"][0] - b[0]) < .6*h for r in rates)):
                parent["text"] += " " + name["text"]
                parent["display_box"] = union([parent.get("display_box", parent["box"]), name["box"]])
                parent["source_ids"].extend(name["source_ids"])
                parent.setdefault("options", []).extend(name.get("options", []))
                parent["needs_review"] |= name["needs_review"]
                continue
        result.append(name)
    return result


def menu_rows(names, prices, lines, omitted):
    """Join a printed menu description up to its repeated code/translation.

    Keep the first row for price matching, and the union for highlighting.
    A continuation must have no price of its own. If a repeat is absent or
    another numbered line intervenes, leave unpriced names available for review.
    """
    by_line = {line["line_id"]: line for line in lines}
    by_name = {n["line_id"]: n for n in names}
    removed = set()
    for name in names:
        line = by_line[name["line_id"]]
        prefix = MENU_PREFIX.match(line["text"].strip())
        if not prefix:
            continue
        row_prices = [p for p in prices if aligned(name, p) and p["box"][0] >= name["box"][2] - 2]
        if len(row_prices) != 1:
            continue
        code = prefix[1].upper()
        name["menu_code"] = code
        height = line["box"][3] - line["box"][1]
        pending = []
        for other in lines:
            gap = row_box(other)[1] - row_box(line)[1]
            if not .55 * height < gap <= 3.5 * height or abs(other["box"][0] - line["box"][0]) > .8 * height:
                continue
            text = other["text"].strip()
            if any(aligned(other, p) for p in prices) or MENU_PREFIX.match(text):
                break
            # A Chinese echo can be reduced by English OCR to "E24F" or "F28".
            compact = re.sub(r"[^A-Z0-9]", "", text.upper()).replace("O", "0")
            if compact.startswith(code.replace("O", "0")) and len(compact) <= len(code) + 2:
                name["text"] = re.sub(r"\s+\.", ".", MENU_PREFIX.sub("", name["text"]))
                if row_prices[0].get("connector"):
                    name["text"] += " &"
                if other["line_id"] in by_name:
                    removed.add(other["line_id"])
                omitted.append({"text": text, "kind": "menu-code", "box": other["box"],
                                "source_ids": other["source_ids"],
                                "reason": "Repeated menu code below a priced dish."})
                for part in pending:
                    name["text"] += " " + part["text"].strip()
                    name["display_box"] = union([name.get("display_box", name["box"]), part["box"]])
                    name["source_ids"].extend(part["source_ids"])
                    removed.add(part["line_id"])
                break
            if not any(w["label"] in {"ITEM_NAME", "SUBITEM_NAME"} for w in other["words"]):
                break
            pending.append(other)
    return [n for n in names if n["line_id"] not in removed]


def wrapped_dishes(names, prices, spans, subtotal, omitted):
    """Wrap unnumbered descriptions only on a reconciled, quantity-led menu."""
    if not subtotal or len(prices) < 2 or sum(money(p["text"]) for p in prices) != subtotal:
        return names
    quantities = [s for s in spans if s["label"] == "QUANTITY" and s["text"] == "1"]
    starts = [n for n in names if any(aligned(n, p) and n["box"][2] <= p["box"][0] for p in prices)]
    numbered = sum(any(aligned(q, n) and q["box"][2] < n["box"][0] for q in quantities) for n in starts)
    if len(starts) != len(prices) or numbered < .75 * len(starts):
        return names
    result = []
    parent = None
    for name in names:
        if name in starts:
            parent = name
        elif parent:
            h = parent["box"][3] - parent["box"][1]
            gap = row_box(name)[1] - row_box(parent)[1]
            if (abs(name["box"][0] - parent["box"][0]) <= .4 * h and .6*h < gap < 3.5*h
                    and not any(aligned(name, p) for p in prices + quantities)
                    and not re.search(r"[\d$]", name["text"])):
                if len(name["text"]) > 1:
                    parent["text"] += " " + name["text"]
                    parent["display_box"] = union([parent.get("display_box", parent["box"]), name["box"]])
                    parent["source_ids"].extend(name["source_ids"])
                else:
                    omitted.append({**name, "kind": "fragment", "reason": "Single character below a priced dish."})
                continue
            parent = None
        result.append(name)
    return result
