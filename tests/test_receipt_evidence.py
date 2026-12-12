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


def test_menu_code_wrapped_name_and_split_payment_keep_the_printed_amounts():
    tokens = [
        dict(t(0, 'CTISN', 'MERCHANT', 40, 10), ocr_score=.38),
        dict(t(1, 'Northern Cuisine', 'MERCHANT', 40, 45), ocr_score=.96),
        t(2, 'E11', 'QUANTITY', 40, 100, 80, 2), t(3, 'Wok Fried Beef', 'ITEM_NAME', 100, 100, 300, 2),
        t(4, '&', 'ITEM_PRICE_UNSPECIFIED', 310, 100, 325, 2),
        t(5, '$', 'ITEM_PRICE_UNSPECIFIED', 700, 100, 710, 2),
        t(6, '18.95', 'ITEM_PRICE_UNSPECIFIED', 725, 100, 820, 2),
        t(7, 'Chili', 'ITEM_NAME', 40, 124), t(8, 'E11', 'ITEM_NAME', 40, 150),
        t(9, 'B1. Soup', 'ITEM_NAME', 40, 200), t(10, '$1.05', 'ITEM_PRICE_UNSPECIFIED', 725, 200),
        t(11, 'B1', 'ITEM_NAME', 40, 228),
        t(12, 'Subtotal', 'O', 40, 300), t(13, '$20.00', 'SUBTOTAL', 725, 300),
        t(14, 'Tax', 'O', 40, 330), t(15, '$1.00', 'TAX', 725, 330),
        t(16, 'Gratuity Fee', 'O', 40, 360), t(17, '$3.00', 'TIP', 725, 360),
        t(18, 'Bill Total', 'O', 40, 390), t(19, '$24.00', 'TOTAL', 725, 390),
        t(20, 'Split by Amount', 'O', 40, 420), t(21, '$12.00', 'TOTAL', 725, 420),
        t(22, 'Tips', 'O', 40, 450), t(23, '$2.00', 'TIP', 725, 450),
        t(24, 'Payment Total', 'O', 40, 480), t(25, '$14.00', 'TOTAL', 725, 480),
    ]
    r = run(tokens)
    assert r['store'] == 'Northern Cuisine'
    assert [(i['name'], i['price_cents']) for i in r['items']] == [('Wok Fried Beef & Chili', 1895), ('Soup', 105)]
    assert r['items'][0]['amount_box'] == [725, 100, 820, 120]
    assert 'field-7' in r['items'][0]['source_ids']
    assert r['service_charge_cents'] == 300 and r['tip_cents'] == 0
    assert r['total_cents'] == 2400 and r['payment_cents'] == 1400
    assert 'field-25' in r['field_sources']['payment_cents']
    assert run(tokens[:24])['payment_cents'] is None
    assert 'payment_cents' not in run(tokens[:20])


def test_wrapped_menu_requires_reconciliation_and_quantity_column():
    tokens = [t(1, '1', 'QUANTITY', 50, 100), t(2, 'Pan Fried', 'ITEM_NAME', 200, 100),
              t(3, '$12.09', 'ITEM_PRICE_UNSPECIFIED', 700, 100),
              t(4, 'Shrimp & Eggs', 'ITEM_NAME', 200, 124),
              t(5, '1', 'QUANTITY', 50, 180), t(6, 'Beef', 'ITEM_NAME', 200, 180),
              t(7, '$15.09', 'ITEM_PRICE_UNSPECIFIED', 700, 180),
              t(8, 'Subtotal', 'O', 200, 240), t(9, '$27.18', 'SUBTOTAL', 700, 240)]
    assert [i['name'] for i in run(tokens)['items']] == ['Pan Fried Shrimp & Eggs', 'Beef']
    assert len(run(tokens[:-2])['items']) == 3
    assert len(run(tokens[1:])['items']) == 3


def test_barcode_and_attached_register_flag_do_not_hide_the_price_or_strip_product_names():
    tokens = [t(0, 'A1 Steak Sauce', 'ITEM_NAME', 40, 100), t(1, '078742285440', 'UNIT_PRICE', 320, 100),
              t(2, 'F', 'QUANTITY', 500, 100), t(3, '1.48R', 'ITEM_PRICE_UNSPECIFIED', 720, 100)]
    r = run(tokens)
    assert [(i['name'], i['price_cents']) for i in r['items']] == [('A1 Steak Sauce', 148)]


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


@pytest.mark.parametrize('quantity', ['1', '7', '1.02 Ib', '2 kg'])
def test_left_quantity_never_multiplies_or_blocks_printed_charge(quantity):
    tokens = [t(0, 'Noodle bowl', 'ITEM_NAME', 100, 200, 400), t(1, '$8.00', 'ITEM_PRICE_UNSPECIFIED', 800, 200),
              t(2, quantity, 'QUANTITY', 30, 200, 90)]
    result = run(tokens)
    assert result['items'][0]['price_cents'] == 800
    assert any('unit price' in reason for reason in result['items'][0]['review_reasons'])


def test_weighted_dish_keeps_wrapped_name_and_free_option_with_right_hand_charge():
    tokens = [t(0, '1.02 Ib', 'QUANTITY', 100, 200, 190),
              t(1, 'Classica Herbal Beef', 'ITEM_NAME', 210, 200, 520),
              t(2, '$15.29', 'ITEM_PRICE_UNSPECIFIED', 800, 198),
              t(3, 'Bone Broth', 'ITEM_NAME', 100, 223),
              t(4, '@$14.99/1b', 'QUANTITY', 100, 245),
              t(5, 'Mild Spicy', 'ITEM_NAME', 165, 268),
              t(6, '$0.00', 'ITEM_PRICE_UNSPECIFIED', 800, 268),
              t(7, 'Soda', 'ITEM_NAME', 100, 293),
              t(8, '$2.00', 'ITEM_PRICE_UNSPECIFIED', 800, 293)]
    result = run(tokens)
    assert [(i['name'], i['price_cents']) for i in result['items']] == [
        ('Classica Herbal Beef Bone Broth', 1529), ('Soda', 200)]
    assert result['items'][0]['options'][0]['text'] == 'Mild Spicy'
    assert result['items'][0]['amount_box'] == tokens[2]['box']


@pytest.mark.parametrize('below', [False, True])
def test_rightmost_charge_in_merged_price_span_keeps_only_its_own_box_and_source(below):
    y = 216 if below else 200
    tokens = [t(0, 'KIWI', 'ITEM_NAME', 100, 184), t(1, '2.62', 'LINE_AMOUNT', 800, 184),
              t(2, 'BANANAS', 'ITEM_NAME', 100, 200),
              t(3, '1.36 lb @', 'QUANTITY', 300, y, 440),
              t(4, '0.73', 'ITEM_PRICE_UNSPECIFIED', 520, y, 620, 4),
              t(5, '0.99', 'ITEM_PRICE_UNSPECIFIED', 800, y, 870, 4),
              t(6, 'Y', 'ITEM_PRICE_UNSPECIFIED', 880, y, 900, 4)]
    original = deepcopy(tokens)
    r = run(tokens)
    assert [i['price_cents'] for i in r['items']] == [262, 99]
    item = r['items'][1]
    assert item['amount_box'] == tokens[5]['box']
    assert 'field-5' in item['source_ids'] and 'field-4' not in item['source_ids']
    assert tokens == r['raw_fields'] == original


def test_following_weight_line_distinguishes_per_pound_rate_from_charge():
    tokens = [t(0, 'BANANAS', 'ITEM_NAME', 100, 200),
              t(1, '1.28 lb @', 'QUANTITY', 100, 223),
              t(2, '$0.69', 'ITEM_PRICE_UNSPECIFIED', 450, 223)]
    assert run(tokens)['items'][0]['price_cents'] is None
    tokens[2]['text'] = '$0.69/lb'
    tokens.append(t(3, '$0.88', 'ITEM_PRICE_UNSPECIFIED', 800, 223))
    assert run(tokens)['items'][0]['price_cents'] == 88


def test_dont_pick_overlapping_price_boxes_or_a_standalone_unit_price():
    tokens = [t(0, 'APPLES', 'ITEM_NAME', 100, 200), t(1, '$2.00', 'UNIT_PRICE', 400, 200)]
    assert run(tokens)['items'][0]['price_cents'] is None
    tokens.extend([t(2, '$3.40', 'ITEM_PRICE_UNSPECIFIED', 800, 200),
                   t(3, '$3.48', 'ITEM_PRICE_UNSPECIFIED', 805, 200)])
    assert run(tokens)['items'][0]['price_cents'] is None


def test_right_column_comma_and_register_marker_preserve_original_ocr():
    tokens = [t(0, 'CUT OKRA', 'ITEM_NAME', 100, 200), t(1, 'IF', 'ITEM_NAME', 520, 200),
              t(2, '1,54', 'ITEM_PRICE_UNSPECIFIED', 800, 200, 865, 2),
              t(3, 'R', 'ITEM_PRICE_UNSPECIFIED', 880, 200, 890, 2)]
    result = run(tokens)
    assert [i['price_cents'] for i in result['items']] == [154]
    assert any('decimal point' in r for r in result['items'][0]['review_reasons'])
    assert result['raw_fields'][2]['text'] == '1,54'


def test_grocery_tax_flags_and_non_item_lines_do_not_block_printed_prices():
    # LayoutLMv3 often calls POS flags QUANTITY, and headings/PLU ITEM_NAME.
    tokens = []
    for row, (heading, name, amount) in enumerate([
        ('Dairy', 'GRADE A MED 18PK EG', '$1.89'),
        ('Grocery', 'OLD ORCHARD 20% APPL', '$2.49'),
        ('Lunchmeat', 'ECKRICH SMK SAUS', '$1.50'),
        ('Produce', 'PEPPERS-GREEN', '$0.99'),
    ]):
        y, i = 100 + row * 140, len(tokens)
        tokens.extend([t(i, heading, 'ITEM_NAME', 40, y, 180),
                       t(i+1, 'Plu#', 'ITEM_NAME', 60, y+20, 140, line=i+1),
                       t(i+2, '123456789', 'O', 150, y+20, 300, line=i+1),
                       t(i+3, name, 'ITEM_NAME', 60, y+80, 500),
                       t(i+4, amount, 'ITEM_PRICE_UNSPECIFIED', 700, y+80, 800, line=i+4),
                       t(i+5, 't F', 'QUANTITY', 810, y+80, 870, line=i+4)])
    tokens += [t(24, 'PRICE REDUCTION', 'ITEM_NAME', 40, 425, 300),
               t(25, 'ORIGINAL PRICE', 'O', 40, 445, 300, line=25),
               t(26, '$3.99', 'ITEM_PRICE_UNSPECIFIED', 320, 445, 420, line=25),
               t(27, '$6.87', 'SUBTOTAL', 700, 700), t(28, '$0.23', 'TAX', 700, 740),
               t(29, '$7.10', 'TOTAL', 700, 780)]
    original = deepcopy(tokens)
    result = run(tokens)
    assert [i['price_cents'] for i in result['items']] == [189, 249, 150, 99]
    assert sum(i['price_cents'] for i in result['items']) == result['subtotal_cents'] == 687
    assert len(result['omitted_candidates']) == 9
    assert tokens == result['raw_fields'] == original
    assert all(i['amount_box'] and i['source_ids'] for i in result['items'])


@pytest.mark.parametrize('flag', ['T', 't F', 'NF', 'TF'])
def test_tax_flags_are_not_quantities_but_numeric_quantities_still_block(flag):
    tokens = [t(0, 'BREAD', 'ITEM_NAME', 100, 200, 400),
              t(1, '$2.00', 'ITEM_PRICE_UNSPECIFIED', 700, 200, 800),
              t(2, flag, 'QUANTITY', 820, 200, 900)]
    assert run(tokens)['items'][0]['price_cents'] == 200
    tokens[2]['text'] = '2'
    assert run(tokens)['items'][0]['price_cents'] is None


def test_staff_is_not_merchant_and_item_count_is_not_money_total():
    tokens = [t(0, 'Store Director:', 'O', 40, 20, 200, line=0),
              t(1, 'Alex Example', 'MERCHANT', 210, 20, 400, line=0),
              t(2, 'Total number of items sold = 4', 'O', 40, 700, 500)]
    result = run(tokens)
    assert result['store'] == '' and result['total_cents'] is None
    assert not any('total:' in w for w in result['warnings'])


def test_priced_department_named_product_is_not_removed():
    result = run([t(0, 'Produce', 'ITEM_NAME', 40, 100, 200),
                  t(1, '$2.00', 'LINE_AMOUNT', 700, 100),
                  t(2, 'PLU# 1234', 'ITEM_NAME', 40, 125, 300)])
    assert [(i['name'], i['price_cents']) for i in result['items']] == [('Produce', 200)]
