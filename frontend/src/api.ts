import { isCategory } from './categories';
import type { Receipt, Stage } from './types';

export const apiBase = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');
export const stages: { id: Stage; label: string }[] = [
  { id: 'ocr', label: 'Read text' },
  { id: 'fields', label: 'Find fields' },
  { id: 'pairing', label: 'Match amounts' },
  { id: 'classification', label: 'Categorize' },
];
export function validateModelReceipt(value: unknown): Receipt {
  const r = value as Receipt;
  const amount = (x: unknown) => x === null || (Number.isSafeInteger(x) && (x as number) >= 0);
  const box = (b: unknown) =>
    b === null ||
    (Array.isArray(b) &&
      b.length === 4 &&
      b.every(Number.isFinite) &&
      b[0] >= 0 &&
      b[1] >= 0 &&
      b[2] > b[0] &&
      b[3] > b[1] &&
      b[2] <= r.image_width &&
      b[3] <= r.image_height);
  if (
    !r ||
    r.schema_version !== 1 ||
    r.category_schema_version !== 'receipt-12-v2' ||
    r.currency !== 'USD'
  )
    throw new Error('The server returned an unsupported receipt or category version.');
  if (
    typeof r.receipt_id !== 'string' ||
    !r.receipt_id ||
    typeof r.image_url !== 'string' ||
    !/^https?:\/\//.test(r.image_url) ||
    !Number.isFinite(r.image_width) ||
    r.image_width <= 0 ||
    !Number.isFinite(r.image_height) ||
    r.image_height <= 0 ||
    typeof r.store !== 'string' ||
    typeof r.date !== 'string' ||
    ![r.subtotal_cents, r.tax_cents, r.total_cents].every(amount) ||
    !Array.isArray(r.items) ||
    !r.field_boxes ||
    typeof r.field_boxes !== 'object'
  )
    throw new Error('The server returned incomplete receipt data.');
  const ids = new Set<string>();
  for (const i of r.items) {
    if (
      !i ||
      typeof i.item_id !== 'string' ||
      !i.item_id ||
      ids.has(i.item_id) ||
      typeof i.name !== 'string' ||
      typeof i.original_name !== 'string' ||
      !amount(i.price_cents) ||
      !box(i.box) ||
      !(i.predicted_category === null || isCategory(i.predicted_category)) ||
      !(i.final_category === null || isCategory(i.final_category)) ||
      !(
        i.confidence === null ||
        (Number.isFinite(i.confidence) && i.confidence >= 0 && i.confidence <= 1)
      )
    )
      throw new Error('The server returned an invalid item.');
    ids.add(i.item_id);
  }
  if (!Object.values(r.field_boxes).every(box))
    throw new Error('The server returned invalid image coordinates.');
  const at = new Date().toISOString();
  return {
    ...r,
    source: 'model',
    confirmed: false,
    discrepancy_acknowledged: false,
    corrections: [],
    created_at: at,
    updated_at: at,
  };
}
export async function recognize(
  file: File,
  onStage: (stage: Stage) => void,
  signal: AbortSignal,
): Promise<Receipt> {
  const timeout = AbortSignal.timeout(300000);
  const combined = AbortSignal.any([signal, timeout]);
  async function request(path: string, init: RequestInit = {}) {
    const response = await fetch(apiBase + path, { ...init, signal: combined });
    if (!response.ok)
      throw new Error(`Recognition service returned ${response.status}. Please try again.`);
    return response.json();
  }
  const form = new FormData();
  form.append('file', file);
  const job = await request('/receipt-jobs', { method: 'POST', body: form });
  if (typeof job.job_id !== 'string' || !job.job_id)
    throw new Error('The server did not return a job ID.');
  while (true) {
    combined.throwIfAborted();
    const status = await request('/receipt-jobs/' + encodeURIComponent(job.job_id));
    if (stages.some((s) => s.id === status.stage)) onStage(status.stage);
    if (status.status === 'failed')
      throw new Error(
        typeof status.error === 'string'
          ? status.error
          : 'Recognition failed. Try a clearer image.',
      );
    if (status.status === 'complete')
      return {
        ...validateModelReceipt(status.receipt),
        file_blob: file,
        file_name: file.name,
        file_type: file.type,
      };
    if (!['queued', 'running'].includes(status.status))
      throw new Error('The server returned an unknown job status.');
    await new Promise<void>((resolve, reject) => {
      const abort = () => {
        clearTimeout(timer);
        reject(combined.reason);
      };
      const timer = setTimeout(() => {
        combined.removeEventListener('abort', abort);
        resolve();
      }, 1500);
      combined.addEventListener('abort', abort, { once: true });
    });
  }
}
