import { describe, expect, it } from 'vitest';
import { makeDemo } from './demo';
import {
  dateRange,
  discrepancies,
  exportCsv,
  parseMoney,
  saveCorrections,
  summarize,
  trendData,
  validationErrors,
  validDate,
} from './domain';
import { validateModelReceipt } from './api';

describe('receipt review and money', () => {
  it('parses cents precisely and rejects malformed or over-precise amounts', () => {
    expect(parseMoney('1.98')).toBe(198);
    expect(parseMoney('0.10')).toBe(10);
    expect(parseMoney('0')).toBe(0);
    for (const invalid of ['', '1.999', '1e3', '-3', 'NaN', 'Infinity', '9,99'])
      expect(parseMoney(invalid)).toBeNull();
  });
  it('retains model output and records edits, additions and deletions', () => {
    const before = makeDemo();
    const after = structuredClone(before);
    after.items[0].final_category = 'C02';
    after.items[0].name = 'Corrected apples';
    after.items.pop();
    const saved = saveCorrections(before, after);
    expect(saved.items[0].predicted_category).toBe('C01');
    expect(saved.items[0].original_name).toBe('HONEYCRISP APPLES');
    expect(saved.corrections.map((c) => c.field)).toEqual(['name', 'final_category', 'deleted']);
    expect(before.corrections).toHaveLength(0);
    expect(saveCorrections(saved, saved).corrections).toHaveLength(3);
  });
  it('blocks incomplete confirmation and requires acknowledgement of discrepancies', () => {
    const r = makeDemo();
    expect(validationErrors(r)).toEqual([]);
    r.items[0].price_cents = null;
    expect(validationErrors(r).join(' ')).toContain('Every item');
    r.items[0].price_cents = 1;
    expect(discrepancies(r)).toHaveLength(1);
    expect(validationErrors(r).join(' ')).toContain('acknowledge');
    r.discrepancy_acknowledged = true;
    expect(validationErrors(r)).toEqual([]);
    r.tax_cents = null;
    expect(validationErrors(r).join(' ')).toContain('tax');
  });
  it('rejects rollover dates and starts the week on Monday across year boundaries', () => {
    expect(validDate('2026-02-30')).toBe(false);
    expect(validDate('2024-02-29')).toBe(true);
    expect(dateRange('week', new Date('2027-01-03T12:00:00'))).toEqual({
      start: '2026-12-28',
      end: '2027-01-03',
    });
  });
});
describe('statistics and export', () => {
  it('uses confirmed receipt totals and final item categories separately', () => {
    const confirmed = makeDemo(0, 0, true);
    confirmed.date = '2026-12-11';
    confirmed.items[0].final_category = 'C02';
    const draft = makeDemo();
    draft.date = '2026-12-11';
    const old = makeDemo(2, 0, true);
    old.date = '2026-11-30';
    const result = summarize([confirmed, draft, old], '2026-12-01', '2026-12-31');
    expect(result.included).toHaveLength(1);
    expect(result.total).toBe(confirmed.total_cents);
    expect(result.itemTotal).toBe(confirmed.subtotal_cents);
    expect(result.amounts.find((c) => c.id === 'C01')?.amount).toBe(0);
    expect(result.amounts.find((c) => c.id === 'C02')?.amount).toBe(978);
  });
  it('includes zero periods and switches the trend from receipt total to category amounts', () => {
    const r = makeDemo(0, 0, true);
    r.date = '2026-12-08';
    const trend = trendData([r], '2026-12-01', '2026-12-31', 'week', '');
    expect(trend).toHaveLength(5);
    expect(trend.reduce((s, d) => s + d.value, 0)).toBe(r.total_cents);
    expect(trendData([r], '2026-12-01', '2026-12-31', 'month', 'C01')[0].value).toBe(649);
    expect(trendData([r], '2026-12-31', '2026-12-01', 'week', '')).toEqual([]);
  });
  it('escapes CSV quotes and formulas, keeps correction columns and exports empty drafts', () => {
    const r = makeDemo();
    r.store = '=HYPERLINK("bad")';
    r.items[0].name = 'A, "quoted" item';
    const csv = exportCsv([r]);
    expect(csv).toContain('"\'=HYPERLINK(""bad"")"');
    expect(csv).toContain('"A, ""quoted"" item"');
    expect(csv).toContain('"predicted_category","final_category"');
    r.items = [];
    expect(exportCsv([r]).split('\r\n')).toHaveLength(2);
  });
});
describe('recognition response boundary', () => {
  const response = () => ({
    ...makeDemo(),
    image_url: 'https://example.test/preview.png',
    source: 'model',
  });
  it('requires the agreed category version and valid boxes', () => {
    expect(validateModelReceipt(response()).source).toBe('model');
    expect(() => validateModelReceipt({ ...response(), category_schema_version: 'v1.1' })).toThrow(
      'category version',
    );
    const r = response();
    r.items[0].box = [0, 0, 9999, 9999];
    expect(() => validateModelReceipt(r)).toThrow('invalid item');
  });
  it('rejects duplicate item IDs, non-finite amounts and malformed scores', () => {
    const r = response();
    r.items[1].item_id = r.items[0].item_id;
    expect(() => validateModelReceipt(r)).toThrow();
    expect(() => validateModelReceipt({ ...response(), total_cents: Infinity })).toThrow();
    const bad = response();
    bad.items[0].confidence = 2;
    expect(() => validateModelReceipt(bad)).toThrow();
  });
});
