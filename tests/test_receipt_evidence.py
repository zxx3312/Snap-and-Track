"""Regression cases for text/geometry evidence, independent of model downloads."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from receipt_assembly import assemble, receipt_date
from receipt_preprocessing import prepare_image


def t(i, text, label, x, y, right=None, line=None):
    return dict(word_id=i, ocr_region_id=i, text=text, label=label, box=[x, y, right or x + 100, y + 20],
                confidence=.9, ocr_score=.85, line_id=i if line is None else line)


def run(tokens):
    return assemble(tokens, [1000, 1000], 'test', 'http://localhost/preview', 'receipt.jpg', 'image/jpeg')


@pytest.mark.parametrize('text,expected', [
    ('Sep 13,2026121635PM', '2026-09-13'), ('Sep13,2026-01:11-31PM', '2026-09-13'),
    ('NOV20,2026 4:39P', '2026-11-20'), ('09/13/202612:16PM', '2026-09-13'),
    ('September 31,2026', ''), ('Nov20,2026 and Nov21,2026', ''),
])
def test_ocr_date_spacing(text, expected):
    assert receipt_date(text) == expected


def test_multiline_header_beats_footer_and_reprint():
    result = run([t(0, 'Square Cafe', 'MERCHANT', 100, 30, 600),
                  t(1, '(Downtown)', 'MERCHANT', 200, 55, 500),
                  t(2, 'Sep13,2026121635PM', 'DATE', 100, 150, 600),
                  t(3, 'Other branding', 'MERCHANT', 200, 850, 500),
                  t(4, 'powered by chowbus', 'MERCHANT', 100, 900, 600),
                  t(5, 'REPRINT:Sep14,2026', 'DATE', 100, 950, 600)])
    assert result['store'] == 'Square Cafe (Downtown)'
    assert result['date'] == '2026-09-13'
    assert result['field_boxes']['store'] == [100, 30, 600, 75]
    assert len(result['raw_fields']) == 6


def test_all_raw_fields_include_o_and_are_immutable_snapshots():
    tokens = [t(0, 'powered', 'O', 50, 100), t(1, '$288', 'SUBTOTAL', 750, 600)]
    original = deepcopy(tokens)
    result = run(tokens)
    assert result['raw_fields'] == tokens == original
    assert len([c for c in result['recognition_candidates'] if c['source'] == 'layoutlmv3']) == 2
    result['raw_fields'][0]['text'] = 'edited snapshot'
    assert tokens == original
    assert any(c['label'] == 'O' for c in result['recognition_candidates'])


def summary_tokens():
    return [t(0, 'Subtotal', 'O', 40, 500, 200), t(1, '$15.99', 'ITEM_PRICE_UNSPECIFIED', 800, 500),
            t(2, 'Tax', 'O', 40, 540), t(3, '$1.88', 'TAX', 800, 540),
            t(4, '18% Gratuny for Party', 'O', 40, 580, 400), t(5, '$288', 'SUBTOTAL', 800, 580),
            t(6, 'Tips', 'O', 40, 620), t(7, '$2.40', 'TAX', 800, 620),
            t(8, 'Payment Total', 'O', 40, 660, 300), t(9, '$23.15', 'TOTAL', 800, 660)]


def test_summary_words_override_wrong_labels_and_decimal_needs_exact_reconciliation():
    tokens = summary_tokens()
    result = run(tokens)
    assert [result[k] for k in ('subtotal_cents', 'tax_cents', 'tip_cents', 'service_charge_cents', 'total_cents')] == [1599, 188, 240, 288, 2315]
    assert any('decimal point' in warning for warning in result['warnings'])
    assert result['raw_fields'][5]['text'] == '$288'
    tokens[-1]['text'] = '$99.99'
    assert run(tokens)['service_charge_cents'] is None


def test_ambiguous_tax_values_stay_unknown_and_discount_is_not_double_counted():
    result = run([t(0, '$1.00', 'TAX', 800, 400), t(1, '$2.00', 'TAX', 800, 500)])
    assert result['tax_cents'] is None
    tokens = [t(0, 'Subtotal', 'O', 40, 400), t(1, '$10.00', 'SUBTOTAL', 800, 400),
              t(2, 'Tax', 'O', 40, 450), t(3, '$1.00', 'TAX', 800, 450),
              t(4, 'Discount', 'O', 40, 500), t(5, '-$2.00', 'O', 800, 500),
              t(6, 'Total', 'O', 40, 550), t(7, '$9.00', 'TOTAL', 800, 550)]
    result = run(tokens)
    assert result['discount_cents'] == 200 and result['discount_in_subtotal'] is False
    tokens[-1]['text'] = '$11.00'
    assert run(tokens)['discount_in_subtotal'] is True


def test_service_and_free_options_remain_recoverable_but_paid_options_are_items():
    tokens = [t(0, 'DINE IN', 'ITEM_NAME', 50, 100, 200),
              t(1, 'Noodle bowl', 'ITEM_NAME', 100, 200, 400), t(2, '$8.00', 'LINE_AMOUNT', 800, 200),
              t(3, 'Very spicy', 'ITEM_NAME', 180, 230, 400), t(4, '$0.00', 'ITEM_PRICE_UNSPECIFIED', 800, 230),
              t(5, 'Mixed', 'ITEM_NAME', 180, 260, 400), t(6, '$2.00', 'LINE_AMOUNT', 800, 260)]
    result = run(tokens)
    assert [i['name'] for i in result['items']] == ['Noodle bowl', 'Mixed']
    assert result['items'][0]['options'][0]['text'] == 'Very spicy'
    assert [c['text'] for c in result['omitted_candidates']] == ['DINE IN', 'Very spicy']
    assert len(result['raw_fields']) == len(tokens)


def test_preprocessing_is_explicit_bounded_and_does_not_mutate_original():
    original = Image.new('RGB', (500, 1000), (110, 120, 130))
    before = original.tobytes()
    assert prepare_image(original).size == (500, 1000)
    assert prepare_image(original, 'upscale').size == (1000, 2000)
    assert prepare_image(original, 'padded').size == (650, 1150)
    assert prepare_image(original, 'contrast').size == original.size
    assert original.tobytes() == before
    with pytest.raises(ValueError):
        prepare_image(original, 'unknown')


def test_staff_name_above_table_and_unpriced_footer_are_not_purchases():
    result = run([t(0, 'Server name', 'ITEM_NAME', 50, 100), t(1, 'Table: 6', 'O', 50, 140),
                  t(2, 'Noodle bowl', 'ITEM_NAME', 100, 200, 400), t(3, '$8.00', 'LINE_AMOUNT', 800, 200),
                  t(4, '$8.00', 'TOTAL', 800, 500), t(5, 'Download our app', 'ITEM_NAME', 50, 700, 400)])
    assert [i['name'] for i in result['items']] == ['Noodle bowl']
    assert [c['kind'] for c in result['omitted_candidates']] == ['service', 'footer']


def test_summary_amount_attached_to_its_label_retains_original_token():
    tokens = [t(0, 'Order', 'O', 40, 400, 140, line=0), t(1, 'Total$3.95', 'O', 160, 400, 400, line=0)]
    result = run(tokens)
    assert result['total_cents'] == 395
    assert result['raw_fields'][1]['text'] == 'Total$3.95'
    assert result['field_boxes']['total_cents'] == [160, 400, 400, 420]
    tokens[1]['text'] = 'Tota1$3.95'
    assert run(tokens)['total_cents'] == 395
    tokens[1]['text'] = 'Total-$3.95'
    assert run(tokens)['total_cents'] is None


def test_quantity_one_allows_reviewable_price_but_other_quantities_do_not():
    tokens = [t(0, 'Noodle bowl', 'ITEM_NAME', 100, 200, 400), t(1, '$8.00', 'ITEM_PRICE_UNSPECIFIED', 800, 200),
              t(2, '1', 'QUANTITY', 30, 200, 50)]
    result = run(tokens)
    assert result['items'][0]['price_cents'] == 800
    assert any('quantity was read as 1' in reason for reason in result['items'][0]['review_reasons'])
    tokens[2]['text'] = '7'
    assert run(tokens)['items'][0]['price_cents'] is None
