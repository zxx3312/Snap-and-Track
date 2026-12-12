import { reportingCategories, isCategoryFor } from './categories';
import type { CategoryId, Receipt, ReceiptItem } from './types';

export const money = (cents: number | null) =>
  cents === null
    ? '—'
    : new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);
export const localDate = (d = new Date()) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
export const displayDate = (value: string) =>
  validDate(value)
    ? new Date(value + 'T12:00:00').toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      })
    : 'Date missing';
export function validDate(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const d = new Date(value + 'T12:00:00');
  return !Number.isNaN(d.getTime()) && localDate(d) === value;
}
export function parseMoney(value: string): number | null {
  if (!/^\d+(\.\d{0,2})?$/.test(value.trim())) return null;
  const cents = Math.round(Number(value) * 100);
  return Number.isSafeInteger(cents) ? cents : null;
}
export const reviewNotes = (item: ReceiptItem) =>
  (item.review_reasons ?? []).filter(
    (reason) => item.price_cents === null || !reason.startsWith('No unambiguous line amount'),
  );
export const needsReview = (item: ReceiptItem) =>
  item.confidence === null ||
  item.confidence < 0.7 ||
  item.final_category === null ||
  item.price_cents === null ||
  reviewNotes(item).length > 0;
export const itemSum = (r: Receipt) => r.items.reduce((sum, i) => sum + (i.price_cents ?? 0), 0);
export const amountPaid = (r: Receipt) =>
  r.payment_cents === undefined ? r.total_cents : r.payment_cents;

// Estimate the pre-tax share on a split check. Round running totals so that
// adding the displayed rows gives the same cents as prorating the subtotal.
export function spendingItems(r: Receipt) {
  const ratio =
    r.payment_cents === undefined ? 1 : r.total_cents ? (r.payment_cents ?? 0) / r.total_cents : 0;
  let running = 0;
  return r.items.map((item) => {
    const before = Math.round(running * ratio);
    running += item.price_cents ?? 0;
    return { item, amount: Math.round(running * ratio) - before };
  });
}
export function discrepancies(r: Receipt) {
  const messages: string[] = [];
  if (r.payment_cents != null && r.total_cents !== null && r.payment_cents > r.total_cents)
    messages.push('Your payment exceeds the bill total. Check the split amount and any extra tip.');
  const discount = r.discount_cents ?? 0;
  const expectedSubtotal = itemSum(r) - (r.discount_in_subtotal ? discount : 0);
  if (
    r.subtotal_cents !== null &&
    r.items.every((i) => i.price_cents !== null) &&
    expectedSubtotal !== r.subtotal_cents
  )
    messages.push(
      `Items${r.discount_in_subtotal ? ' minus discount' : ''} add up to ${money(expectedSubtotal)}; the subtotal is ${money(r.subtotal_cents)}.`,
    );
  if (
    r.subtotal_cents !== null &&
    r.tax_cents !== null &&
    r.total_cents !== null &&
    r.tip_cents !== null &&
    r.service_charge_cents !== null &&
    r.discount_cents !== null &&
    r.subtotal_cents +
      r.tax_cents +
      (r.tip_cents ?? 0) +
      (r.service_charge_cents ?? 0) -
      (r.discount_in_subtotal ? 0 : discount) !==
      r.total_cents
  )
    messages.push(
      `Subtotal + tax + tip + service fee${r.discount_in_subtotal ? '' : ' − discount'} is ${money(r.subtotal_cents + r.tax_cents + (r.tip_cents ?? 0) + (r.service_charge_cents ?? 0) - (r.discount_in_subtotal ? 0 : discount))}; the total is ${money(r.total_cents)}.`,
    );
  return messages;
}
export function validationErrors(r: Receipt) {
  const messages: string[] = [];
  if (!validDate(r.date)) messages.push('Add a valid receipt date.');
  if (
    r.payment_cents !== undefined &&
    (r.payment_cents === null || !Number.isSafeInteger(r.payment_cents) || r.payment_cents < 0)
  )
    messages.push('Enter the amount you paid on this split bill.');
  if (
    [r.subtotal_cents, r.tax_cents, r.total_cents].some(
      (x) => x === null || !Number.isSafeInteger(x) || x < 0,
    )
  )
    messages.push('Enter a subtotal, tax and total (use 0 for no tax).');
  if (
    [r.tip_cents, r.service_charge_cents, r.discount_cents].some(
      (x) => x !== undefined && (x === null || !Number.isSafeInteger(x) || x < 0),
    )
  )
    messages.push('Enter a valid tip, service fee and discount (use 0 when absent).');
  if (!r.items.length) messages.push('Add at least one item.');
  if (
    r.items.some(
      (i) =>
        !i.name.trim() ||
        i.price_cents === null ||
        !Number.isSafeInteger(i.price_cents) ||
        i.price_cents < 0 ||
        !isCategoryFor(i.final_category, r.category_schema_version),
    )
  )
    messages.push('Every item needs a name, valid amount and category.');
  if (discrepancies(r).length && !r.discrepancy_acknowledged)
    messages.push('Review and acknowledge the amount difference.');
  return messages;
}
export function saveCorrections(before: Receipt, after: Receipt): Receipt {
  const at = new Date().toISOString();
  const changes = [...before.corrections];
  for (const field of [
    'store',
    'date',
    'subtotal_cents',
    'tax_cents',
    'total_cents',
    'payment_cents',
    'tip_cents',
    'service_charge_cents',
    'discount_cents',
    'discount_in_subtotal',
  ] as const) {
    if (before[field] !== after[field])
      changes.push({ at, item_id: null, field, before: before[field], after: after[field] });
  }
  for (const item of after.items) {
    const previous = before.items.find((i) => i.item_id === item.item_id);
    if (!previous)
      changes.push({ at, item_id: item.item_id, field: 'added', before: null, after: item });
    else
      for (const field of ['name', 'price_cents', 'final_category'] as const) {
        if (previous[field] !== item[field])
          changes.push({
            at,
            item_id: item.item_id,
            field,
            before: previous[field],
            after: item[field],
          });
      }
  }
  for (const item of before.items)
    if (!after.items.some((i) => i.item_id === item.item_id))
      changes.push({ at, item_id: item.item_id, field: 'deleted', before: item, after: null });
  return { ...after, corrections: changes, updated_at: at };
}
export function dateRange(preset: 'week' | 'month', today = new Date()) {
  const start = new Date(today);
  if (preset === 'month') start.setDate(1);
  else start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
  return { start: localDate(start), end: localDate(today) };
}
export function summarize(receipts: Receipt[], start: string, end: string) {
  const included = receipts.filter(
    (r) => r.confirmed && validDate(r.date) && r.date >= start && r.date <= end,
  );
  const detail = included.flatMap((receipt) =>
    spendingItems(receipt).map((entry) => ({ receipt, ...entry })),
  );
  const amounts = reportingCategories(included).map((c) => ({
    ...c,
    amount: detail.reduce(
      (sum, { item, amount }) => sum + (item.final_category === c.id ? amount : 0),
      0,
    ),
  }));
  return {
    included,
    detail,
    amounts,
    total: included.reduce((s, r) => s + (amountPaid(r) ?? 0), 0),
    itemTotal: amounts.reduce((s, c) => s + c.amount, 0),
  };
}
export function trendData(
  receipts: Receipt[],
  start: string,
  end: string,
  interval: 'week' | 'month',
  selected: CategoryId | '',
) {
  if (!validDate(start) || !validDate(end) || start > end) return [];
  const bucket = (value: string) =>
    interval === 'month'
      ? value.slice(0, 7)
      : dateRange('week', new Date(value + 'T12:00:00')).start;
  const map = new Map<string, number>();
  const cursor = new Date(start + 'T12:00:00');
  const last = new Date(end + 'T12:00:00');
  // Date input is restricted to 2000–2100; guard malformed remote ranges too.
  for (let n = 0; cursor <= last && n < 37000; n++, cursor.setDate(cursor.getDate() + 1))
    map.set(bucket(localDate(cursor)), 0);
  for (const r of receipts)
    if (r.confirmed && r.date >= start && r.date <= end) {
      const key = bucket(r.date);
      map.set(
        key,
        (map.get(key) ?? 0) +
          (selected
            ? spendingItems(r)
                .filter(({ item }) => item.final_category === selected)
                .reduce((s, { amount }) => s + amount, 0)
            : (amountPaid(r) ?? 0)),
      );
    }
  return [...map].map(([label, value]) => ({ label, value }));
}
function csvCell(value: unknown) {
  let text = String(value ?? '');
  if (/^[\s]*[=+\-@]/.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}
export function exportCsv(receipts: Receipt[]) {
  const rows: unknown[][] = [
    [
      'receipt_id',
      'source',
      'store',
      'date',
      'currency',
      'confirmed',
      'receipt_total',
      'receipt_tip',
      'receipt_service_fee',
      'receipt_discount',
      'discount_in_subtotal',
      'item_id',
      'original_name',
      'name',
      'amount',
      'predicted_category',
      'final_category',
      'confidence',
      'model_category',
      'model_category_schema',
      'category_schema',
      'adjusted_category',
      'adjusted_score',
      'adjustment_evidence',
      'amount_paid',
      'split_bill',
    ],
  ];
  for (const r of receipts)
    for (const i of r.items.length ? r.items : [null])
      rows.push([
        r.receipt_id,
        r.source,
        r.store,
        r.date,
        r.currency,
        r.confirmed,
        r.total_cents === null ? '' : (r.total_cents / 100).toFixed(2),
        r.tip_cents === null ? '' : ((r.tip_cents ?? 0) / 100).toFixed(2),
        r.service_charge_cents === null ? '' : ((r.service_charge_cents ?? 0) / 100).toFixed(2),
        r.discount_cents === null ? '' : ((r.discount_cents ?? 0) / 100).toFixed(2),
        r.discount_in_subtotal ?? false,
        i?.item_id,
        i?.original_name,
        i?.name,
        i?.price_cents == null ? '' : (i.price_cents / 100).toFixed(2),
        i?.predicted_category,
        i?.final_category,
        i?.confidence,
        i?.model_prediction?.category ?? i?.predicted_category,
        i?.model_prediction?.category_schema_version ?? r.category_schema_version,
        r.category_schema_version,
        i?.postprocessing?.category,
        i?.postprocessing?.score,
        i?.postprocessing ? JSON.stringify(i.postprocessing.evidence) : '',
        amountPaid(r) === null ? '' : (amountPaid(r)! / 100).toFixed(2),
        r.payment_cents !== undefined,
      ]);
  return '\uFEFF' + rows.map((row) => row.map(csvCell).join(',')).join('\r\n');
}
export function newItem(): ReceiptItem {
  return {
    item_id: crypto.randomUUID(),
    original_name: '',
    name: '',
    price_cents: null,
    box: null,
    predicted_category: null,
    final_category: null,
    confidence: null,
  };
}
export function blankReceipt(file: File): Receipt {
  const at = new Date().toISOString();
  return {
    schema_version: 1,
    category_schema_version: 'receipt-12-v4',
    receipt_id: crypto.randomUUID(),
    source: 'manual',
    image_url: '',
    image_width: 0,
    image_height: 0,
    file_name: file.name,
    file_type: file.type,
    file_blob: file,
    store: '',
    date: '',
    currency: 'USD',
    subtotal_cents: null,
    tax_cents: null,
    total_cents: null,
    tip_cents: 0,
    service_charge_cents: 0,
    discount_cents: 0,
    discount_in_subtotal: false,
    confirmed: false,
    discrepancy_acknowledged: false,
    field_boxes: {},
    items: [],
    corrections: [],
    created_at: at,
    updated_at: at,
  };
}
