"""Conservative field assembly and geometric item/amount pairing for the web app.

These rules produce editable predictions, not ground truth. In particular a
WildReceipt unspecified price is never silently treated as a final line amount.
"""
from collections import defaultdict
from datetime import datetime, timezone
import re

from receipt_evidence import (money, receipt_date, union, same_row, aligned, price_row, row_box,
                              evidence, merchant, date_field, amount_fields, raw_payload)
from receipt_rows import (POS_FLAG, join_weighted_names, menu_rows, paired_rows, pos_marker,
                          printed_prices, rightmost_price, weighted_charge, wrapped_dishes)

APP_SCHEMA = "receipt-12-v4"
PREVIOUS_SCHEMA = "receipt-12-v2"
LEGACY_SCHEMA = "receipt-12-v1.1"
CATEGORIES = {f"N{i:02d}" for i in range(1, 13)}
LEGACY_MAP = {"C01": "N01", "C02": "N02", "C03": "N03", "C04": "N04", "C05": "N05",
              "C08": "N09", "C09": "N10", "C10": "N11", "C11": "N11", "C12": "N12"}
PRODUCT_CODE = re.compile(r"^(?:plu|upc|sku|ean|barcode|item\s*(?:no\.?|number|#))\s*[#:]?\s*\d*\s*$", re.I)
PRICE_NOTE = re.compile(r"^(?:original\s+price|regular\s+price|was\s*(?:\$|\d)|price\s+reduction|you\s+saved|savings?\b)", re.I)
DEPARTMENT = re.compile(r"^(?:dairy|grocery|groceries|lunch\s*meat|produce|bakery|deli|frozen(?:\s+foods)?|meat|seafood|beverages|general\s+merchandise)$", re.I)


def assemble(tokens, image_size, receipt_id, image_url, file_name, file_type, ocr=None):
    width, height = image_size
    spans, lines, raw_candidates = evidence(tokens, image_size, ocr)
    warnings, fields, sources = [], {}, {}
    store = merchant(spans, lines, fields, sources, warnings)
    date = date_field(spans, lines, fields, sources, warnings)
    amounts, reserved, discount_in_subtotal = amount_fields(spans, lines, fields, sources, warnings)
    line_map = {line["line_id"]: line for line in lines}
    code_lines = {line["line_id"] for line in lines if PRODUCT_CODE.fullmatch(line["text"].strip())
                  or re.fullmatch(r"\d{8,14}(?:\s+[FTN]{1,2})?", line["text"].strip(), re.I)
                  or re.match(r"^(?:ST|TC)#\s*\d", line["text"].strip(), re.I)}
    note_lines = {line["line_id"] for line in lines if PRICE_NOTE.search(line["text"].strip())}
    # Crossed-out/original prices belong to price notes, not a purchased item.
    for span in spans:
        if span["line_id"] in code_lines | note_lines:
            reserved.add(tuple(span["word_ids"]))
    by_line = defaultdict(list)
    for span in spans:
        if span["label"] == "ITEM_NAME":
            by_line[span["line_id"]].append(span)
    names = []
    for pieces in by_line.values():
        pieces.sort(key=lambda s: s["box"][0])
        names.append({"text": " ".join(p["text"] for p in pieces),
                      "line_id": pieces[0]["line_id"],
                      "box": union([p["box"] for p in pieces]),
                      "row_box": union([row_box(p) for p in pieces]),
                      "source_ids": list(dict.fromkeys(i for p in pieces for i in p["source_ids"])),
                      "needs_review": any(p["needs_review"] or p["minimum_field_score"] < .7 for p in pieces)})
    names.sort(key=lambda s: (s["box"][1], s["box"][0]))
    eligible = [s for s in spans if tuple(s["word_ids"]) not in reserved]
    all_price_fields = printed_prices(eligible, line_map)
    prices = [s for s in all_price_fields if money(s["text"]) is not None]
    omitted = []
    retained = []
    for name in names:
        line = line_map[name["line_id"]]
        h = name["box"][3] - name["box"][1]
        following_codes = any(other["line_id"] in code_lines and -.25*h <= other["box"][1] - name["box"][3] <= 2*h
                              for other in lines)
        has_amount = any(aligned(name, p) and p["box"][0] >= name["box"][2] - 2
                         and tuple(p["word_ids"]) not in reserved for p in prices)
        kind = ("product-code" if name["line_id"] in code_lines else
                "price-note" if name["line_id"] in note_lines else
                "department" if DEPARTMENT.fullmatch(line["text"].strip()) and following_codes and not has_amount else None)
        if kind:
            omitted.append({**name, "text": line["text"], "box": line["box"],
                            "source_ids": line["source_ids"], "kind": kind,
                            "reason": "Product code, department heading or original-price note; not a separate purchase."})
        else:
            name["text"] = re.sub(r"\s+\d{8,14}$", "", name["text"])
            retained.append(name)
    names = retained
    for name in names:
        if len(name["text"]) == 1 and any(
                len(other["text"]) > 2 and aligned(other, name)
                and name["box"][2] - name["box"][0] < .2 * (other["box"][3] - other["box"][1])
                and any(aligned(other, p) and aligned(name, p) for p in prices)
                for other in names):
            omitted.append({**name, "kind": "fragment", "reason": "Narrow OCR fragment beside a priced item."})
            continue
        if name["text"].upper() == "WT" and any(
                other["box"][0] > name["box"][2] and aligned(other, name) and
                any(aligned(other, p) and p["box"][0] >= other["box"][2] for p in prices)
                for other in names):
            omitted.append({**name, "kind": "weight", "reason": "Weight marker before a priced item."})
        if (POS_FLAG.fullmatch(name["text"])
                and any(other is not name and len(other["text"]) > 2 and other["box"][2] < name["box"][0]
                        and aligned(other, name) for other in names)
                and any(pos_marker(name, p) for p in all_price_fields)):
            omitted.append({**name, "kind": "tax-flag", "reason": "Likely taxability flag on a priced item row."})
    names = [n for n in names if not any(n["box"] == o["box"] for o in omitted)]
    # Restaurant context and zero-priced, indented modifiers are retained as
    # non-billable evidence. Positive-price options remain billable item rows.
    service = re.compile(r"^(?:(?:cust(?:ard)?\s+only\s+)?dine(?:[ -]?in)?|take[ -]?out|walk[ -]?in|carry[ -]?out|(?:stations?|register|table|guests?|seat|check|order|server|cashier)\b.*)$", re.I)
    service_lines = {line["line_id"] for line in lines if service.fullmatch(line["text"].strip())}
    flavor = re.compile(r"^(?:mild\s+spicy|(?:(?:very|extra|less|not|no)\s+)?(?:spicy|mild|medium|hot|mixed|ice|salt|sugar|sauce))$", re.I)
    first_priced = min((n["box"][1] for n in names if any(aligned(n, p) and p["box"][0] >= n["box"][2] - 2
                       and (money(p["text"]) or 0) > 0 and tuple(p["word_ids"]) not in reserved for p in all_price_fields)), default=None)
    header_end = max((line["box"][3] for line in lines if first_priced is not None
                      and line["box"][1] < first_priced and service.fullmatch(line["text"].strip())), default=0)
    total_end = fields.get("total_cents", [0, 0, 0, float("inf")])[3]
    kept = []
    for name in names:
        nearby = [p for p in all_price_fields if aligned(name, p) and p["box"][0] >= name["box"][2] - 2
                  and tuple(p["word_ids"]) not in reserved]
        payable = any((money(p["text"]) or 0) > 0 for p in nearby)
        reason, kind = None, None
        if (service.fullmatch(name["text"].strip()) or name["line_id"] in service_lines) and not payable:
            reason, kind = "Restaurant service information, not a purchased item.", "service"
        elif not payable and name["box"][1] < header_end:
            reason, kind = "Unpriced text above the table, seat or order heading; likely service information.", "service"
        elif name["box"][1] > total_end and (not payable or re.search(
                r"saved|savings|great buy|thank you|shopping at", line_map[name["line_id"]]["text"], re.I)):
            reason, kind = "Text below the payment total; likely payment or footer information.", "footer"
        elif kept and flavor.fullmatch(name["text"].strip()) and not payable:
            parent = kept[-1]
            gap = row_box(name)[1] - row_box(parent)[3]
            h = max(name["box"][3] - name["box"][1], parent["box"][3] - parent["box"][1])
            if name["box"][0] >= parent["box"][0] + .3 * h and 0 <= gap <= 3 * h:
                reason, kind = "Indented preparation option with no positive amount; kept with its item.", "option"
                parent.setdefault("options", []).append({"text": name["text"], "box": name["box"], "source_ids": name["source_ids"]})
        if reason:
            omitted.append({**name, "reason": reason, "kind": kind})
            for p in nearby:
                reserved.add(tuple(p["word_ids"]))
        else:
            kept.append(name)
    prices = [p for p in prices if tuple(p["word_ids"]) not in reserved]
    names = menu_rows(kept, prices, lines, omitted)
    names = join_weighted_names(names, prices, spans, lines)
    names = wrapped_dishes(names, prices, spans, amounts["subtotal_cents"], omitted)
    # Assign each price to at most one name before comparing its columns.
    candidates = paired_rows(names, prices)
    items, used = [], set()
    for index, (name, row) in enumerate(zip(names, candidates)):
        reasons, price, amount_box = [], None, None
        item_sources = list(name["source_ids"])
        weighted = bool(row) and not aligned(name, prices[row[0]]) and weighted_charge(row, prices, spans)
        selected = rightmost_price(name, row, prices, weighted)
        if selected is not None:
            p = prices[selected]
            ambiguous = p["label"] == "ITEM_PRICE_UNSPECIFIED"
            direct = aligned(name, p)
            # A weight, quantity or rate printed before the same-row amount
            # does not change what the register charged. Never multiply it.
            modifiers = [s for s in spans if s["label"] in {"QUANTITY", "UNIT_PRICE"}
                         and s["line_id"] not in code_lines | note_lines
                         and not ((direct or weighted) and s["box"][2] <= p["box"][0])
                         and not pos_marker(s, p)
                         and not (s["line_id"] == name["line_id"] and s["box"][0] >= name["box"][2]
                                  and re.fullmatch(r"\d+(?:\.\d+)?(?:ct|pk|lb|oz|ml|kg)", s["text"], re.I))
                         and not (s["label"] == "QUANTITY" and name.get("menu_code") and
                                  (s["text"].upper() == name["menu_code"] or
                                   (s["text"] in {"-", "F"} and s["box"][2] < name["box"][0])))
                         and (aligned(s, name) or (not direct and aligned(s, p)))]
            quantity_one = len(modifiers) == 1 and modifiers[0]["label"] == "QUANTITY" and re.fullmatch(r"1(?:\.0+)?\s*[@x]?", modifiers[0]["text"], re.I)
            has_modifiers = bool(modifiers) and not quantity_one
            # A separate left unit-price candidate agreeing with the printed
            # right-column amount permits a proposal without multiplying qty.
            agreeing_unit = not direct and any(q is not p and q["box"][2] <= name["box"][2]
                                               and aligned(q, p) and money(q["text"]) == money(p["text"])
                                               for q in prices)
            has_discount = any(s["label"] == "ITEM_DISCOUNT_UNSPECIFIED"
                               and (price_row(name, s) or aligned(s, p)) for s in spans)
            if not ambiguous or ((not has_modifiers or agreeing_unit) and not has_discount):
                price = money(p["text"])
                used.update(row if direct or weighted else [selected])
                amount_box = p["box"]
                item_sources.extend(p["source_ids"])
                if ambiguous:
                    reasons.append("Check that the printed amount is the line total, not a unit price.")
                if not direct:
                    reasons.append("The amount was matched from the following row. Check it against the image.")
                if p.get("decimal_comma"):
                    reasons.append("A comma was read as a decimal point. Check the printed amount.")
                elif p["needs_review"] or p["minimum_field_score"] < .7:
                    reasons.append("The amount field needs review.")
        if price is None:
            reasons.append("No unambiguous line amount was found. Enter the amount from the receipt.")
        if name["needs_review"]:
            reasons.append("The item text or its position needs review.")
        items.append({"item_id": f"{receipt_id}-item-{index + 1}", "original_name": name["text"],
                      "name": name["text"], "price_cents": price, "box": name.get("display_box", name["box"]),
                      "amount_box": amount_box, "source_ids": item_sources, "options": name.get("options", []),
                      "predicted_category": None, "final_category": None, "confidence": None,
                      "review_reasons": reasons})
    if len(used) < len(prices):
        warnings.append("Some amount candidates could not be paired with an item. Check for missing items or amounts.")
    if omitted:
        warnings.append(f"{len(omitted)} non-item text candidate(s) are listed under Other detected text. Restore any purchased items if needed.")
    if not items:
        warnings.append("No item names were identified. You can add them manually from the image.")
    if any(s["label"] in {"TIP", "SERVICE_CHARGE", "OTHER_CHARGE", "RECEIPT_DISCOUNT_UNSPECIFIED", "SUBITEM_AMOUNT"}
           for s in spans):
        warnings.append("The receipt may include discounts, fees, tips or subitems. Check the total and item amounts.")
    at = datetime.now(timezone.utc).isoformat()
    return dict(schema_version=1, category_schema_version=APP_SCHEMA, receipt_id=receipt_id,
                source="model", image_url=image_url, image_width=width, image_height=height,
                file_name=file_name, file_type=file_type, store=store, date=date, currency="USD",
                **amounts, discount_in_subtotal=discount_in_subtotal, confirmed=False,
                discrepancy_acknowledged=False, field_boxes=fields, field_sources=sources, items=items, warnings=warnings, omitted_candidates=omitted,
                **raw_payload(tokens, ocr, raw_candidates),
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

