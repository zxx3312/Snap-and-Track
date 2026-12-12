// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import ReviewPage from './ReviewPage';
import BackendOutput from './BackendOutput';
import { makeDemo } from './demo';
import {
  discrepancies,
  exportCsv,
  saveCorrections,
  summarize,
  trendData,
  validationErrors,
} from './domain';
import { validateModelReceipt } from './api';
import type { Receipt, RecognitionCandidate } from './types';
import InsightsPage from './InsightsPage';
import HistoryPage from './HistoryPage';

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
  vi.unstubAllGlobals();
});

it('shows the original price candidates, null rows and unedited JSON only on request', async () => {
  const user = userEvent.setup();
  const receipt = example();
  receipt.recognition_candidates![0] = {
    ...receipt.recognition_candidates![0],
    text: '$15.29',
    label: 'ITEM_PRICE_UNSPECIFIED',
    amount_cents: 1529,
    confidence: 0.99237,
  };
  receipt.field_sources = {};
  receipt.items[0].price_cents = null;
  const job = { job_id: receipt.receipt_id, status: 'complete', receipt, stage: 'classification' };
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify(job)));
  vi.stubGlobal('fetch', fetch);
  const { container } = render(<BackendOutput id={receipt.receipt_id} />);
  expect(fetch).not.toHaveBeenCalled();
  await user.click(screen.getByText('Backend output'));
  expect(await screen.findByText('Unpaired')).toBeTruthy();
  expect(screen.getByText('99.24% field score')).toBeTruthy();
  expect(screen.getByText('null')).toBeTruthy();
  expect(fetch.mock.calls[0][0]).toMatch(new RegExp('/receipt-jobs/' + receipt.receipt_id + '$'));
  const view = screen.getByLabelText('Backend output view');
  for (const [key, expected] of [
    ['items', receipt.items],
    ['fields', receipt.raw_fields],
    ['ocr', receipt.raw_ocr],
    ['full', job],
  ] as const) {
    await user.selectOptions(view, key);
    expect(JSON.parse(container.querySelector('pre')!.textContent!)).toEqual(expected);
  }
  expect(fetch).toHaveBeenCalledTimes(1);
});

it('refuses to show another receipt as the requested original', async () => {
  const user = userEvent.setup();
  const response = { job_id: 'other', status: 'complete', receipt: example() };
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify(response))));
  render(<BackendOutput id="requested" />);
  await user.click(screen.getByText('Backend output'));
  expect((await screen.findByRole('alert')).textContent).toContain('Original output unavailable');
  expect(screen.queryByLabelText('Backend output view')).toBeNull();
});

it('distinguishes missing amounts from zero and fills a selected price without its tax flags', async () => {
  const user = userEvent.setup();
  const before = example();
  before.items = [
    {
      ...before.items[0],
      price_cents: null,
      review_reasons: ['No unambiguous line amount was found. Enter the amount from the receipt.'],
    },
  ];
  before.recognition_candidates![0] = {
    ...before.recognition_candidates![0],
    text: '$1.89',
    label: 'ITEM_PRICE_UNSPECIFIED',
    line_text: '$1.89 t F',
    amount_cents: 189,
  };
  before.field_sources = {};
  const save = vi.fn().mockResolvedValue(undefined);
  render(<ReviewPage receipt={before} onSave={save} onBack={vi.fn()} onDirty={vi.fn()} />);
  const amount = screen.getByRole('textbox', {
    name: `Amount for ${before.items[0].name}`,
  }) as HTMLInputElement;
  expect(amount.value).toBe('');
  expect(amount.placeholder).toBe('Missing');
  expect(screen.getByText('0 of 1 item price filled')).toBeTruthy();
  await user.click(screen.getByRole('button', { name: 'Find missing price' }));
  expect(document.activeElement).toBe(amount);
  expect(screen.getByText('Sum of known amounts')).toBeTruthy();
  await user.selectOptions(
    screen.getByRole('combobox', { name: 'Recognition candidate' }),
    'field-0',
  );
  await user.selectOptions(
    screen.getByRole('combobox', { name: 'Apply to' }),
    `amount/${before.items[0].item_id}`,
  );
  expect((screen.getByRole('textbox', { name: 'Value to use' }) as HTMLInputElement).value).toBe(
    '1.89',
  );
  await user.click(screen.getByRole('button', { name: 'Use this value' }));
  expect(amount.value).toBe('1.89');
  expect(screen.getByText('1 of 1 item price filled')).toBeTruthy();
  expect(amount.placeholder).toBe('');
  expect(screen.queryByText(/No unambiguous line amount/)).toBeNull();
  await user.click(screen.getByRole('button', { name: 'Save draft' }));
  const saved = save.mock.calls[0][0] as Receipt;
  expect(saved.items[0].price_cents).toBe(189);
  expect(saved.items[0].source_ids).toContain('field-0');
  expect(saved.recognition_candidates).toEqual(before.recognition_candidates);
});

it('groups priced rows including zero above missing rows, without changing the saved item order', async () => {
  const user = userEvent.setup();
  const r = example();
  r.items = [
    { ...r.items[0], item_id: 'a', name: 'Soup', price_cents: null, confidence: 0.95 },
    { ...r.items[0], item_id: 'b', name: 'Water', price_cents: 0, confidence: 0.98 },
    { ...r.items[0], item_id: 'c', name: 'Rice', price_cents: null, confidence: 0.25 },
    { ...r.items[0], item_id: 'd', name: 'Salad', price_cents: 599, confidence: 0.4 },
  ];
  const save = vi.fn().mockResolvedValue(undefined);
  render(<ReviewPage receipt={r} onSave={save} onBack={vi.fn()} onDirty={vi.fn()} />);
  const names = () =>
    screen.getAllByLabelText(/^Item name \d/).map((el) => (el as HTMLInputElement).value);
  expect(names()).toEqual(['Salad', 'Water', 'Rice', 'Soup']);
  expect(screen.getByRole('heading', { name: 'Priced items 2' })).toBeTruthy();
  expect(screen.getByRole('heading', { name: 'Missing prices 2' })).toBeTruthy();
  await user.click(screen.getByRole('button', { name: 'Find missing price' }));
  expect(document.activeElement).toBe(screen.getByLabelText('Amount for Rice'));
  await user.click(screen.getByRole('checkbox', { name: 'Review first' }));
  expect(names()).toEqual(['Water', 'Salad', 'Soup', 'Rice']);
  await user.type(screen.getByLabelText('Amount for Soup'), '4.25');
  expect(names()).toEqual(['Water', 'Salad', 'Soup', 'Rice']);
  await user.tab();
  expect(names()).toEqual(['Soup', 'Water', 'Salad', 'Rice']);
  expect(screen.getByRole('heading', { name: 'Missing prices 1' })).toBeTruthy();
  await user.clear(screen.getByLabelText('Amount for Water'));
  await user.tab();
  expect(names()).toEqual(['Soup', 'Salad', 'Water', 'Rice']);
  await user.click(screen.getByRole('button', { name: 'Save draft' }));
  const saved = save.mock.calls[0][0] as Receipt;
  expect(saved.items.map((item) => [item.name, item.price_cents])).toEqual([
    ['Soup', 425],
    ['Water', null],
    ['Rice', null],
    ['Salad', 599],
  ]);
});

it('keeps printed prices and the full bill in review and tracks only the split payment', async () => {
  const user = userEvent.setup();
  const r = example();
  r.items = [1995, 1995, 1595, 1495, 1895, 2095, 1895].map((price_cents, index) => ({
    ...r.items[0],
    name: 'Dish ' + (index + 1),
    item_id: 'item-' + index,
    price_cents,
    final_category: 'N11',
  }));
  Object.assign(r, {
    date: '2026-11-01',
    subtotal_cents: 12965,
    tax_cents: 1524,
    service_charge_cents: 2334,
    total_cents: 16823,
    payment_cents: 2403,
  });
  const save = vi.fn().mockResolvedValue(undefined);
  render(<ReviewPage receipt={r} onSave={save} onBack={vi.fn()} onDirty={vi.fn()} />);
  expect(
    screen
      .getAllByRole('textbox', { name: /^Amount for Dish/ })
      .map((el) => (el as HTMLInputElement).value),
  ).toEqual(['19.95', '19.95', '15.95', '14.95', '18.95', '20.95', '18.95']);
  expect(screen.queryByPlaceholderText('Missing')).toBeNull();
  expect(screen.getByText('7 of 7 item prices filled')).toBeTruthy();
  expect((screen.getByLabelText('Amount paid') as HTMLInputElement).value).toBe('24.03');
  expect(screen.getByText(/Item amounts match the subtotal/)).toBeTruthy();
  await user.click(screen.getByRole('button', { name: 'Confirm & save' }));
  const saved = save.mock.calls[0][0] as Receipt;
  expect(saved.confirmed).toBe(true);
  const summary = summarize([saved], r.date, r.date);
  expect(summary.total).toBe(2403);
  expect(summary.itemTotal).toBe(Math.round((12965 * 2403) / 16823));
  expect(trendData([saved], r.date, r.date, 'month', '')[0].value).toBe(2403);
  expect(trendData([saved], r.date, r.date, 'month', 'N11')[0].value).toBe(summary.itemTotal);
  expect(exportCsv([saved])).toContain('"168.23"');
  expect(exportCsv([saved])).toContain('"24.03","true"');
  expect(saveCorrections(saved, { ...saved, payment_cents: 2550 }).corrections.at(-1)?.field).toBe(
    'payment_cents',
  );
  expect(validationErrors({ ...saved, payment_cents: null }).join(' ')).toContain(
    'amount you paid',
  );
  expect(summarize([{ ...saved, payment_cents: 0 }], r.date, r.date).total).toBe(0);
  expect(() => validateModelReceipt({ ...r, payment_cents: -1 })).toThrow('adjustments');
});

it('includes a newly confirmed older split bill even with receipts this month', () => {
  const old = { ...makeDemo(0, 0, true), date: '2020-11-01', payment_cents: 200, store: '' };
  const recent = makeDemo(1, 0, true);
  render(
    <InsightsPage
      receipts={[old, recent]}
      confirmedDate={old.date}
      onOpen={vi.fn()}
      onUpload={vi.fn()}
    />,
  );
  expect(screen.getByText(/Showing all confirmed receipts/)).toBeTruthy();
  expect(screen.getByText(/Split bills count only your payment/)).toBeTruthy();
  expect(screen.getAllByText('Unknown store').length).toBe(old.items.length);
});

it('exports the filtered history including both the bill and the personal payment', async () => {
  const split = { ...example(), store: 'Test Cafe', total_cents: 16823, payment_cents: 2403 };
  const other = { ...example(), store: 'Other Market' };
  render(
    <HistoryPage
      receipts={[other, split]}
      onOpen={vi.fn()}
      onDelete={vi.fn()}
      onUpload={vi.fn()}
    />,
  );
  fireEvent.change(screen.getByLabelText('Search by store'), { target: { value: 'cafe' } });
  expect(screen.getByText('1 of 2 receipts')).toBeTruthy();
  const create = vi.fn((_file: Blob) => 'blob:history');
  const revoke = vi.fn();
  let download = '';
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
    this: HTMLAnchorElement,
  ) {
    download = this.download;
  });
  vi.useFakeTimers();
  vi.stubGlobal(
    'URL',
    class extends URL {
      static createObjectURL = create;
      static revokeObjectURL = revoke;
    },
  );
  try {
    fireEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    expect(download).toBe('snap-and-track-receipts.csv');
    vi.advanceTimersByTime(1000);
    expect(revoke).toHaveBeenCalledWith('blob:history');
  } finally {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
  const csv = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsText(create.mock.calls[0][0]);
  });
  expect(csv).toContain('"Test Cafe"');
  expect(csv).not.toContain('"Other Market"');
  expect(csv).toContain('"168.23"');
  expect(csv).toContain('"24.03","true"');
});

it('allows confirmation without inventing a missing merchant and offers explicit reprocessing', async () => {
  const user = userEvent.setup();
  const before = example();
  before.store = '';
  expect(validationErrors(before)).toEqual([]);
  const retry = vi.fn();
  render(
    <ReviewPage
      receipt={before}
      onSave={vi.fn()}
      onBack={vi.fn()}
      onDirty={vi.fn()}
      onReprocess={retry}
    />,
  );
  await user.click(screen.getByText('Try recognition again'));
  await user.selectOptions(screen.getByRole('combobox', { name: 'Image preparation' }), 'contrast');
  await user.click(screen.getByRole('button', { name: 'Reprocess original' }));
  expect(retry).toHaveBeenCalledWith('contrast');
  expect(before.store).toBe('');
});

it('shows older confirmed receipts immediately and supports date and category filtering', async () => {
  const user = userEvent.setup();
  const old = makeDemo(0, 0, true);
  old.date = '2020-10-13';
  render(<InsightsPage receipts={[old]} onOpen={vi.fn()} onUpload={vi.fn()} />);
  expect(screen.getByText(/Showing all confirmed receipts/)).toBeTruthy();
  expect(screen.getByRole('heading', { name: 'Where it went' })).toBeTruthy();
  await user.click(screen.getByRole('button', { name: 'This month' }));
  expect(screen.getByRole('heading', { name: 'A little tracking goes a long way.' })).toBeTruthy();
  await user.click(screen.getByRole('button', { name: 'All time' }));
  expect(screen.getByRole('heading', { name: 'Where it went' })).toBeTruthy();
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
