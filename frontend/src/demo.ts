import { localDate } from './domain';
import type { CategoryId, Receipt, ReceiptItem } from './types';

export const samples = [
  {
    id: 'market',
    store: 'Greenway Market',
    tag: 'The weekly grocery run',
    color: '#e7ecdb',
    items: [
      ['HONEYCRISP APPLES', 649, 'C01', 0.96],
      ['ORGANIC BABY SPINACH', 329, 'C02', 0.91],
      ['SOURDOUGH LOAF', 549, 'C06', 0.88],
      ['FREE RANGE EGGS', 479, 'C05', 0.93],
      ['OAT MILK ORIGINAL', 399, 'C05', 0.56],
      ['SEA SALT CRACKERS', 349, 'C06', 0.61],
      ['SPARKLING WATER', 599, 'C08', 0.95],
    ],
  },
  {
    id: 'cafe',
    store: 'Juniper Kitchen',
    tag: 'A lunch worth keeping',
    color: '#eee6d9',
    items: [
      ['CHICKEN RICE BOWL', 1295, 'C11', 0.66],
      ['ICED GREEN TEA', 425, 'C08', 0.89],
      ['SIDE GARDEN SALAD', 450, 'C02', 0.53],
    ],
  },
  {
    id: 'essentials',
    store: 'Everyday Goods',
    tag: 'A little bit of everything',
    color: '#e3e9ed',
    items: [
      ['OLIVE OIL 500ML', 899, 'C09', 0.94],
      ['FROZEN PEAS', 249, 'C03', 0.88],
      ['CANNED TUNA', 319, 'C07', 0.62],
      ['PAPER TOWELS', 699, 'C12', 0.97],
      ['ATLANTIC SALMON', 1399, 'C04', 0.91],
      ['ROAST CHICKEN', 1099, 'C10', 0.64],
    ],
  },
] as const;

const escapeXml = (text: string) =>
  text.replace(
    /[<>&"']/g,
    (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&apos;' })[c]!,
  );
export function receiptSvg(r: Receipt) {
  const text = (x: number, y: number, value: string, size = 15, extra = '') =>
    `<text x="${x}" y="${y}" font-size="${size}" ${extra}>${escapeXml(value)}</text>`;
  const subtotalY = 230 + r.items.length * 42;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="440" height="${r.image_height}" viewBox="0 0 440 ${r.image_height}"><defs><pattern id="paper" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".35" fill="#e6e4dd"/></pattern></defs><rect width="440" height="100%" fill="#fffcf3"/><rect width="440" height="100%" fill="url(#paper)"/><g font-family="monospace" fill="#3a4039">${text(220, 66, r.store.toUpperCase(), 23, 'text-anchor="middle" font-weight="bold"')}${text(220, 93, '123 SAMPLE STREET', 12, 'text-anchor="middle"')}${text(220, 114, 'SYNTHETIC DEMO · NOT A REAL RECEIPT', 11, 'text-anchor="middle"')}${text(35, 154, r.date, 13)}${text(405, 154, '# 00482', 13, 'text-anchor="end"')}<path d="M32 177H408" stroke="#777" stroke-dasharray="4 3"/>${r.items.map((i, index) => text(35, 211 + index * 42, i.original_name, 14) + text(405, 211 + index * 42, ((i.price_cents ?? 0) / 100).toFixed(2), 15, 'text-anchor="end"')).join('')}<path d="M32 ${subtotalY - 18}H408" stroke="#777" stroke-dasharray="4 3"/>${text(35, subtotalY + 12, 'SUBTOTAL')}${text(405, subtotalY + 12, ((r.subtotal_cents ?? 0) / 100).toFixed(2), 15, 'text-anchor="end"')}${text(35, subtotalY + 44, 'TAX')}${text(405, subtotalY + 44, ((r.tax_cents ?? 0) / 100).toFixed(2), 15, 'text-anchor="end"')}${text(35, subtotalY + 87, 'TOTAL', 21, 'font-weight="bold"')}${text(405, subtotalY + 87, ((r.total_cents ?? 0) / 100).toFixed(2), 21, 'text-anchor="end" font-weight="bold"')}${text(220, subtotalY + 140, 'THANK YOU & SEE YOU SOON', 12, 'text-anchor="middle"')}<g stroke="#3a4039">${Array.from({ length: 65 }, (_, i) => `<path d="M${89 + i * 4} ${subtotalY + 163}v36" stroke-width="${i % 3 === 0 ? 3 : 1}"/>`).join('')}</g></g></svg>`;
  return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
}
export function makeDemo(index = 0, daysAgo = 0, confirmed = false, id?: string): Receipt {
  const sample = samples[index];
  const date = new Date();
  date.setDate(date.getDate() - daysAgo);
  const items: ReceiptItem[] = sample.items.map(([name, price, cat, score], i) => ({
    item_id: crypto.randomUUID(),
    name,
    original_name: name,
    price_cents: price,
    box: [29, 192 + i * 42, 410, 218 + i * 42],
    predicted_category: cat as CategoryId,
    final_category: cat as CategoryId,
    confidence: score,
  }));
  const subtotal = items.reduce((s, i) => s + (i.price_cents ?? 0), 0);
  const at = new Date().toISOString();
  const y = 230 + items.length * 42;
  const r: Receipt = {
    schema_version: 1,
    category_schema_version: 'receipt-12-v2',
    receipt_id: id ?? crypto.randomUUID(),
    source: 'demo',
    image_url: '',
    image_width: 440,
    image_height: y + 230,
    file_name: sample.id + '-sample.svg',
    file_type: 'image/svg+xml',
    store: sample.store,
    date: localDate(date),
    currency: 'USD',
    subtotal_cents: subtotal,
    tax_cents: Math.round(subtotal * 0.06),
    total_cents: subtotal + Math.round(subtotal * 0.06),
    confirmed,
    discrepancy_acknowledged: false,
    field_boxes: {
      store: [26, 43, 414, 74],
      date: [29, 138, 180, 160],
      subtotal_cents: [29, y - 7, 412, y + 20],
      tax_cents: [29, y + 27, 412, y + 52],
      total_cents: [29, y + 66, 412, y + 96],
    },
    items,
    corrections: [],
    created_at: at,
    updated_at: at,
  };
  r.image_url = receiptSvg(r);
  return r;
}
export const starterDemos = () => [
  makeDemo(0, 0, false, 'demo-review'),
  makeDemo(1, 1, true, 'demo-lunch'),
  makeDemo(2, 3, true, 'demo-essentials'),
  makeDemo(0, 5, true, 'demo-market'),
  makeDemo(1, 8, true, 'demo-lunch-2'),
  makeDemo(2, 12, true, 'demo-essentials-2'),
];
