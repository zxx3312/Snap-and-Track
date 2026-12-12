import 'fake-indexeddb/auto';
import { expect, it } from 'vitest';
import { makeDemo } from './demo';
import { repository } from './storage';

it('round-trips receipt blobs and edits, and removes only the selected record', async () => {
  const first = makeDemo();
  first.file_blob = new Blob(['synthetic receipt'], { type: 'image/png' });
  first.preview_blob = new Blob(['converted preview'], { type: 'image/png' });
  first.raw_fields = [
    { text: 'Tax', label: 'O' },
    { text: '$288', label: 'SUBTOTAL' },
  ];
  first.raw_ocr = { lines: [{ text: 'Tax' }, { text: '$288' }] };
  first.tip_cents = 240;
  first.service_charge_cents = 288;
  const second = makeDemo(1);
  await repository.save(first);
  await repository.save(second);
  first.items[0].final_category = 'N02';
  await repository.save(first);
  const records = await repository.list();
  const saved = records.find((r) => r.receipt_id === first.receipt_id)!;
  expect(saved.items[0].final_category).toBe('N02');
  expect(saved.items[0].predicted_category).toBe('N01');
  expect(await saved.file_blob?.text()).toBe('synthetic receipt');
  expect(await saved.preview_blob?.text()).toBe('converted preview');
  expect(saved.raw_fields).toEqual(first.raw_fields);
  expect(saved.raw_ocr).toEqual(first.raw_ocr);
  expect(saved.tip_cents).toBe(240);
  expect(saved.service_charge_cents).toBe(288);
  await repository.remove(first.receipt_id);
  const remaining = await repository.list();
  expect(remaining.some((r) => r.receipt_id === first.receipt_id)).toBe(false);
  expect(remaining.some((r) => r.receipt_id === second.receipt_id)).toBe(true);
});
