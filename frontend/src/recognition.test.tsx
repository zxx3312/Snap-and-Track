// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import ReviewPage from './ReviewPage';
import { makeDemo } from './demo';
import { discrepancies, exportCsv, saveCorrections, validationErrors } from './domain';
import { validateModelReceipt } from './api';
import type { Receipt, RecognitionCandidate } from './types';

function example(): Receipt {
  const r = makeDemo();
  r.source = 'model';
  r.image_url = 'http://localhost/preview';
  const c = (id: string, text: string, label: string, y: number): RecognitionCandidate => ({
    candidate_id: id,
    source: 'layoutlmv3',
    text,
    label,
    box: [20, y, 150, y + 15],
    line_id: y,
    line_text: text,
    line_box: [20, y, 150, y + 15],
    confidence: 0.8,
    ocr_confidence: 0.9,
    amount_cents: null,
    date_value: '',
  });
  r.recognition_candidates = [
    c('field-0', 'Better Market', 'MERCHANT', 20),
    c('field-1', '$288', 'SUBTOTAL', 100),
    c('field-2', 'powered by', 'O', 150),
  ];
  r.recognition_candidates.push({
    ...r.recognition_candidates[0],
    candidate_id: 'ocr-0',
    source: 'ocr',
    label: 'OCR',
    confidence: null,
  });
  r.field_sources = { store: ['field-0', 'ocr-0'] };
  r.raw_fields = [
    { text: '$288', label: 'SUBTOTAL' },
    { text: 'powered by', label: 'O' },
  ];
  r.raw_ocr = { lines: [{ text: '$288' }] };
  r.tip_cents = r.service_charge_cents = r.discount_cents = 0;
  r.omitted_candidates = [
    {
      text: 'Mixed',
      reason: 'Preparation option',
      box: [20, 200, 80, 220],
      source_ids: ['field-99'],
    },
  ];
  return r;
}

beforeEach(() => {
  HTMLElement.prototype.scrollIntoView = vi.fn();
  HTMLElement.prototype.scrollBy = vi.fn();
  Object.defineProperty(window, 'CSS', { configurable: true, value: { escape: (s: string) => s } });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

it('shows all predicted fields including O, switches layers, and fills an editable field without changing raw predictions', async () => {
  const user = userEvent.setup();
  const before = example();
  const save = vi.fn().mockResolvedValue(undefined);
  render(<ReviewPage receipt={before} onSave={save} onBack={vi.fn()} onDirty={vi.fn()} />);
  expect(screen.getAllByRole('button', { name: /^Select receipt field/ })).toHaveLength(3);
  await user.click(screen.getByRole('checkbox', { name: 'Include unassigned text (O)' }));
  expect(screen.getAllByRole('button', { name: /^Select receipt field/ })).toHaveLength(2);
  await user.selectOptions(screen.getByLabelText('Box layer'), 'ocr');
  expect(screen.getAllByRole('button', { name: /^Select receipt field/ })).toHaveLength(1);
  await user.click(screen.getByRole('button', { name: 'Select receipt field OCR: Better Market' }));
  await user.click(screen.getByRole('button', { name: 'Use this value' }));
  expect((screen.getByRole('textbox', { name: 'Store name' }) as HTMLInputElement).value).toBe(
    'Better Market',
  );
  await user.click(screen.getByRole('button', { name: 'Save draft' }));
  const saved = save.mock.calls[0][0] as Receipt;
  expect(saved.raw_fields).toEqual(before.raw_fields);
  expect(saved.raw_ocr).toEqual(before.raw_ocr);
  expect(saved.recognition_candidates).toEqual(before.recognition_candidates);
  expect(saved.corrections.some((c) => c.field === 'store' && c.after === 'Better Market')).toBe(
    true,
  );
});

it('requires inspection of a missing decimal and restores excluded text as an unscored item', async () => {
  const user = userEvent.setup();
  const before = example();
  const save = vi.fn().mockResolvedValue(undefined);
  render(<ReviewPage receipt={before} onSave={save} onBack={vi.fn()} onDirty={vi.fn()} />);
  await user.click(screen.getByRole('button', { name: 'Select receipt field SUBTOTAL: $288' }));
  await user.selectOptions(screen.getByLabelText('Apply to'), 'service_charge_cents');
  await user.click(screen.getByRole('button', { name: 'Use this value' }));
  expect(screen.getByRole('alert').textContent).toContain('no decimal point');
  await user.clear(screen.getByLabelText('Value to use'));
  await user.type(screen.getByLabelText('Value to use'), '2.88');
  await user.click(screen.getByRole('button', { name: 'Use this value' }));
  expect((screen.getByRole('textbox', { name: 'service_charge' }) as HTMLInputElement).value).toBe(
    '2.88',
  );
  await user.click(screen.getByText('Other detected text (1)'));
  await user.click(screen.getByRole('button', { name: 'Restore as item' }));
  await user.click(screen.getByRole('button', { name: 'Save draft' }));
  const saved = save.mock.calls[0][0] as Receipt;
  expect(saved.items.at(-1)?.name).toBe('Mixed');
  expect(saved.items.at(-1)?.confidence).toBeNull();
  expect(saved.service_charge_cents).toBe(288);
  expect(saved.omitted_candidates).toEqual(before.omitted_candidates);
});

it('accounts for tips, fees and both discount conventions in validation, correction history and CSV', () => {
  const before = makeDemo();
  const r = {
    ...before,
    tip_cents: 240,
    service_charge_cents: 288,
    discount_cents: 100,
    discount_in_subtotal: false,
  };
  r.total_cents = r.subtotal_cents! + r.tax_cents! + 240 + 288 - 100;
  expect(discrepancies(r)).toEqual([]);
  expect(validationErrors(r)).toEqual([]);
  r.discount_in_subtotal = true;
  r.subtotal_cents! -= 100;
  expect(discrepancies(r)).toEqual([]);
  expect(saveCorrections(before, r).corrections.map((c) => c.field)).toContain('tip_cents');
  expect(exportCsv([r])).toContain('"receipt_tip","receipt_service_fee","receipt_discount"');
  expect(validationErrors({ ...r, tip_cents: null }).join(' ')).toContain('valid tip');
  expect(() => validateModelReceipt({ ...example(), service_charge_cents: -1 })).toThrow(
    'adjustments',
  );
  const bad = example();
  bad.recognition_candidates![0].box = [0, 0, 99999, 99999];
  expect(() => validateModelReceipt(bad)).toThrow('recognition evidence');
});
