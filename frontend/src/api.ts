import { isCategory, isCategoryFor } from './categories';
import type { Preprocessing, Receipt, Stage } from './types';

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
    !['receipt-12-v2', 'receipt-12-v4'].includes(r.category_schema_version) ||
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
      !(
        i.predicted_category === null ||
        isCategoryFor(i.predicted_category, r.category_schema_version)
      ) ||
      !(i.final_category === null || isCategoryFor(i.final_category, r.category_schema_version)) ||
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
  if (
    [r.tip_cents, r.service_charge_cents, r.discount_cents, r.payment_cents].some(
      (x) => x !== undefined && !amount(x),
    ) ||
    (r.discount_in_subtotal !== undefined && typeof r.discount_in_subtotal !== 'boolean')
  )
    throw new Error('The server returned invalid receipt adjustments.');
  if (r.recognition_candidates !== undefined) {
    const evidenceIds = new Set<string>();
    const score = (x: unknown) =>
      x === null || (typeof x === 'number' && Number.isFinite(x) && x >= 0 && x <= 1);
    if (!Array.isArray(r.recognition_candidates)) throw new Error('Invalid recognition evidence.');
    for (const c of r.recognition_candidates) {
      if (
        !c ||
        typeof c.candidate_id !== 'string' ||
        !c.candidate_id ||
        evidenceIds.has(c.candidate_id) ||
        !['ocr', 'layoutlmv3'].includes(c.source) ||
        typeof c.text !== 'string' ||
        typeof c.label !== 'string' ||
        !c.box ||
        !box(c.box) ||
        !c.line_box ||
        !box(c.line_box) ||
        typeof c.line_text !== 'string' ||
        !Number.isInteger(c.line_id) ||
        !score(c.confidence) ||
        !score(c.ocr_confidence) ||
        !amount(c.amount_cents) ||
        typeof c.date_value !== 'string'
      )
        throw new Error('Invalid recognition evidence.');
      evidenceIds.add(c.candidate_id);
    }
  }
  const sourceIds = (v: unknown) =>
    v === undefined || (Array.isArray(v) && v.every((id) => typeof id === 'string'));
  const detected = (v: unknown) =>
    v === undefined ||
    (Array.isArray(v) &&
      v.every(
        (entry) =>
          entry &&
          typeof entry.text === 'string' &&
          entry.box !== null &&
          box(entry.box) &&
          sourceIds(entry.source_ids) &&
          (entry.reason === undefined || typeof entry.reason === 'string'),
      ));
  if (
    (r.raw_fields !== undefined && !Array.isArray(r.raw_fields)) ||
    !detected(r.omitted_candidates) ||
    r.items.some(
      (i) =>
        !sourceIds(i.source_ids) ||
        !detected(i.options) ||
        (i.amount_box !== undefined && !box(i.amount_box)),
    ) ||
    (r.field_sources !== undefined &&
      (!r.field_sources ||
        typeof r.field_sources !== 'object' ||
        Array.isArray(r.field_sources) ||
        !Object.values(r.field_sources).every(sourceIds)))
  )
    throw new Error('Invalid recognition evidence.');
  const messages = (v: unknown) =>
    v === undefined || (Array.isArray(v) && v.every((x) => typeof x === 'string'));
  if (!messages(r.warnings) || r.items.some((i) => !messages(i.review_reasons)))
    throw new Error('The server returned invalid review notes.');
  for (const item of r.items) {
    const adjusted = item.postprocessing;
    if (
      adjusted !== undefined &&
      (!adjusted ||
        r.category_schema_version !== 'receipt-12-v4' ||
        !isCategoryFor(adjusted.category, r.category_schema_version) ||
        !Number.isFinite(adjusted.score) ||
        adjusted.score < 0 ||
        adjusted.score > 1 ||
        typeof adjusted.method !== 'string' ||
        !adjusted.evidence ||
        typeof adjusted.evidence !== 'object' ||
        Array.isArray(adjusted.evidence) ||
        !Object.values(adjusted.evidence).every((v) => typeof v === 'string'))
    )
      throw new Error('The server returned invalid context adjustments.');
    const p = item.model_prediction;
    if (
      p !== undefined &&
      (!p ||
        !isCategory(p.category) ||
        typeof p.category_schema_version !== 'string' ||
        !Number.isFinite(p.confidence) ||
        p.confidence < 0 ||
        p.confidence > 1)
    )
      throw new Error('The server returned invalid original predictions.');
  }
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
// The saved browser draft may already contain edits. Read the immutable job
// result on demand instead of presenting those edits as model predictions.
export async function originalJob(id: string, signal: AbortSignal) {
  const response = await fetch(apiBase + '/receipt-jobs/' + encodeURIComponent(id), { signal });
  if (!response.ok) throw new Error('Could not load the original job.');
  const job = await response.json();
  if (job.job_id !== id || job.status !== 'complete' || job.receipt?.receipt_id !== id)
    throw new Error('No matching completed job.');
  validateModelReceipt(job.receipt);
  return job as { job_id: string; status: 'complete'; receipt: Receipt };
}

export async function recognize(
  file: File,
  onStage: (stage: Stage) => void,
  signal: AbortSignal,
  preprocessing: Preprocessing = 'original',
): Promise<Receipt> {
  const timeout = AbortSignal.timeout(300000);
  const combined = AbortSignal.any([signal, timeout]);
  let jobId = '';
  async function request(path: string, init: RequestInit = {}) {
    let response: Response;
    try {
      response = await fetch(apiBase + path, { ...init, signal: combined });
    } catch (error) {
      if (combined.aborted) throw combined.reason;
      throw new Error('Could not reach the recognition service. Start the backend and try again.', {
        cause: error,
      });
    }
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(
        typeof body?.detail === 'string'
          ? body.detail
          : `Recognition service returned ${response.status}. Please try again.`,
      );
    }
    return response.json();
  }
  const form = new FormData();
  form.append('file', file);
  form.append('preprocessing', preprocessing);
  try {
    const job = await request('/receipt-jobs', { method: 'POST', body: form });
    if (typeof job.job_id !== 'string' || !job.job_id)
      throw new Error('The server did not return a job ID.');
    jobId = job.job_id;
    while (true) {
      combined.throwIfAborted();
      const status = await request('/receipt-jobs/' + encodeURIComponent(job.job_id));
      if (stages.some((s) => s.id === status.stage)) onStage(status.stage);
      if (status.status === 'failed' || status.status === 'cancelled')
        throw new Error(
          typeof status.error === 'string'
            ? status.error
            : 'Recognition failed. Try a clearer image.',
        );
      if (status.status === 'complete') {
        const receipt = validateModelReceipt(status.receipt);
        if (new URL(receipt.image_url).origin !== new URL(apiBase, location.href).origin)
          throw new Error('The preview must come from the configured recognition service.');
        const response = await fetch(receipt.image_url, { signal: combined });
        if (!response.ok) throw new Error('Could not save the receipt preview. Please try again.');
        const preview = await response.blob();
        if (preview.type !== 'image/png' || preview.size === 0)
          throw new Error('The service returned an invalid receipt preview.');
        return {
          ...receipt,
          preview_blob: preview,
          file_blob: file,
          file_name: file.name,
          file_type: file.type,
        };
      }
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
        if (combined.aborted) abort();
      });
    }
  } catch (error) {
    if (combined.aborted && jobId) {
      // Cancellation is cooperative: a running model call finishes first.
      await fetch(apiBase + '/receipt-jobs/' + encodeURIComponent(jobId), {
        method: 'DELETE',
        signal: AbortSignal.timeout(5000),
      }).catch(() => undefined);
    }
    throw error;
  }
}
