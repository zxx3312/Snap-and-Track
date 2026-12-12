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
export const needsReview = (item: ReceiptItem) =>
  item.confidence === null ||
  item.confidence < 0.7 ||
  item.final_category === null ||
  item.price_cents === null ||
  Boolean(item.review_reasons?.length);
export const itemSum = (r: Receipt) => r.items.reduce((sum, i) => sum + (i.price_cents ?? 0), 0);
export function discrepancies(r: Receipt) {
  const messages: string[] = [];
  if (
    r.subtotal_cents !== null &&
    r.items.every((i) => i.price_cents !== null) &&
    itemSum(r) !== r.subtotal_cents
  )
    messages.push(
      `Items add up to ${money(itemSum(r))}; the subtotal is ${money(r.subtotal_cents)}.`,
    );
  if (
    r.subtotal_cents !== null &&
    r.tax_cents !== null &&
    r.total_cents !== null &&
    r.subtotal_cents + r.tax_cents !== r.total_cents
  )
    messages.push(
      `Subtotal + tax is ${money(r.subtotal_cents + r.tax_cents)}; the total is ${money(r.total_cents)}.`,
    );
  return messages;
}
export function validationErrors(r: Receipt) {
  const messages: string[] = [];
  if (!r.store.trim()) messages.push('Add a store name.');
  if (!validDate(r.date)) messages.push('Add a valid receipt date.');
  if (
    [r.subtotal_cents, r.tax_cents, r.total_cents].some(
      (x) => x === null || !Number.isSafeInteger(x) || x < 0,
    )
  )
    messages.push('Enter a subtotal, tax and total (use 0 for no tax).');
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
  for (const field of ['store', 'date', 'subtotal_cents', 'tax_cents', 'total_cents'] as const) {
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
  const amounts = reportingCategories(included).map((c) => ({
    ...c,
    amount: included.reduce(
      (sum, r) =>
        sum +
        r.items
          .filter((i) => i.final_category === c.id)
          .reduce((s, i) => s + (i.price_cents ?? 0), 0),
      0,
    ),
  }));
  return {
    included,
    amounts,
    total: included.reduce((s, r) => s + (r.total_cents ?? 0), 0),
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
            ? r.items
                .filter((i) => i.final_category === selected)
                .reduce((s, i) => s + (i.price_cents ?? 0), 0)
            : (r.total_cents ?? 0)),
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
    confirmed: false,
    discrepancy_acknowledged: false,
    field_boxes: {},
    items: [],
    corrections: [],
    created_at: at,
    updated_at: at,
  };
}
