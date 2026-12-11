import 'fake-indexeddb/auto';
import { expect, it } from 'vitest';
import { makeDemo } from './demo';
import { repository } from './storage';

it('round-trips receipt blobs and edits, and removes only the selected record', async () => {
  const first = makeDemo();
  first.file_blob = new Blob(['synthetic receipt'], { type: 'image/png' });
  first.preview_blob = new Blob(['converted preview'], { type: 'image/png' });
  const second = makeDemo(1);
  await repository.save(first);
  await repository.save(second);
  first.items[0].final_category = 'C02';
  await repository.save(first);
  const records = await repository.list();
  const saved = records.find((r) => r.receipt_id === first.receipt_id)!;
  expect(saved.items[0].final_category).toBe('C02');
  expect(saved.items[0].predicted_category).toBe('C01');
  expect(await saved.file_blob?.text()).toBe('synthetic receipt');
  expect(await saved.preview_blob?.text()).toBe('converted preview');
  await repository.remove(first.receipt_id);
  const remaining = await repository.list();
  expect(remaining.some((r) => r.receipt_id === first.receipt_id)).toBe(false);
  expect(remaining.some((r) => r.receipt_id === second.receipt_id)).toBe(true);
});
