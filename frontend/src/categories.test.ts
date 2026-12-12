import { expect, it } from 'vitest';
import { categoriesFor } from './categories';
import { validateModelReceipt } from './api';
import { makeDemo } from './demo';
import { exportCsv, summarize, validationErrors } from './domain';
import type { Receipt } from './types';

const oldReceipt = (): Receipt => {
  const r = makeDemo(0, 0, true);
  r.category_schema_version = 'receipt-12-v2';
  r.items = [
    {
      ...r.items[0],
      final_category: 'C06',
      predicted_category: 'C06',
      price_cents: r.subtotal_cents,
    },
  ];
  return r;
};
it('preserves legacy totals and displays old categories separately from the new split', () => {
  const old = oldReceipt();
  const current = makeDemo(0, 0, true);
  const summary = summarize([old, current], '2000-01-01', '2100-12-31');
  expect(summary.total).toBe(old.total_cents! + current.total_cents!);
  expect(summary.itemTotal).toBe(old.subtotal_cents! + current.subtotal_cents!);
  expect(summary.amounts.find((c) => c.id === 'C06')).toMatchObject({
    amount: old.subtotal_cents,
    name: 'Grains & bakery (earlier categories)',
  });
  expect(categoriesFor(old.category_schema_version)).toHaveLength(12);
  expect(validationErrors(old)).toEqual([]);
  expect(old.items[0].final_category).toBe('C06');
  expect(exportCsv([old])).toContain('receipt-12-v2');
});
it('rejects cross-schema labels and distinguishes raw, adjusted and final predictions', () => {
  const r = makeDemo();
  r.image_url = 'http://127.0.0.1:8000/preview';
  r.items[0].postprocessing = {
    category: 'N08',
    score: 0.92,
    evidence: { brand: 'test brand' },
    method: 'brand_and_context_v1_learned_keywords',
  };
  r.items[0].final_category = 'N08';
  const parsed = validateModelReceipt(r);
  expect(parsed.items[0].predicted_category).toBe('N01');
  expect(parsed.items[0].postprocessing?.category).toBe('N08');
  expect(parsed.items[0].confidence).toBe(0.96);
  expect(exportCsv([parsed])).toContain('adjusted_category');
  r.items[0].final_category = 'C08';
  expect(() => validateModelReceipt(r)).toThrow('invalid item');
  r.items[0].final_category = 'N08';
  r.items[0].postprocessing.score = NaN;
  expect(() => validateModelReceipt(r)).toThrow('context adjustments');
});
