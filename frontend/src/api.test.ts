// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { makeDemo } from './demo';

beforeEach(() => {
  vi.resetModules();
  vi.stubEnv('VITE_API_BASE_URL', 'http://127.0.0.1:8000');
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.useRealTimers();
});
const json = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
const input = () => new File(['receipt'], 'receipt.pdf', { type: 'application/pdf' });
const prediction = () => ({
  ...makeDemo(0),
  image_url: 'http://127.0.0.1:8000/receipt-jobs/test/preview',
  warnings: ['Check the paired amounts.'],
});

describe('recognition service integration', () => {
  it('polls real stages and persists the converted preview with the original file', async () => {
    vi.useFakeTimers();
    const receipt = prediction();
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(json({ job_id: 'test' }, 202))
      .mockResolvedValueOnce(json({ status: 'running', stage: 'fields' }))
      .mockResolvedValueOnce(json({ status: 'complete', stage: 'classification', receipt }))
      .mockResolvedValueOnce(
        new Response('png-image', { headers: { 'Content-Type': 'image/png' } }),
      );
    vi.stubGlobal('fetch', fetch);
    const { recognize } = await import('./api');
    const stage = vi.fn(),
      original = input();
    const pending = recognize(original, stage, new AbortController().signal);
    await vi.advanceTimersByTimeAsync(1500);
    const saved = await pending;
    expect(saved.source).toBe('model');
    expect(saved.confirmed).toBe(false);
    expect(saved.preview_blob?.size).toBe(9);
    expect(saved.file_blob).toBe(original);
    expect(saved.warnings).toEqual(receipt.warnings);
    expect(stage.mock.calls.map((args) => args[0])).toEqual(['fields', 'classification']);
    expect(fetch.mock.calls[0][0]).toBe('http://127.0.0.1:8000/receipt-jobs');
    expect(fetch.mock.calls[0][1].body.get('file')).toBe(original);
  });

  it('shows the backend explanation for unsupported PDFs', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(json({ detail: 'Upload a one-page PDF.' }, 422)),
    );
    const { recognize } = await import('./api');
    await expect(recognize(input(), vi.fn(), new AbortController().signal)).rejects.toThrow(
      'one-page PDF',
    );
  });

  it('shows a failed model job and never saves a sample instead', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValueOnce(json({ job_id: 'test' }))
        .mockResolvedValueOnce(
          json({ status: 'failed', stage: 'fields', error: 'Layout model is missing.' }),
        ),
    );
    const { recognize } = await import('./api');
    await expect(recognize(input(), vi.fn(), new AbortController().signal)).rejects.toThrow(
      'Layout model is missing',
    );
  });

  it('requests cancellation of a known server job when the user cancels waiting', async () => {
    vi.useFakeTimers();
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(json({ job_id: 'test' }))
      .mockResolvedValueOnce(json({ status: 'running', stage: 'ocr' }))
      .mockResolvedValueOnce(json({ status: 'cancelling' }));
    vi.stubGlobal('fetch', fetch);
    const { recognize } = await import('./api');
    const controller = new AbortController();
    const pending = recognize(input(), vi.fn(), controller.signal);
    const rejected = expect(pending).rejects.toMatchObject({ name: 'AbortError' });
    await vi.advanceTimersByTimeAsync(0);
    controller.abort();
    await rejected;
    expect(fetch.mock.calls.at(-1)?.[1].method).toBe('DELETE');
  });

  it('retains legacy model output but rejects invalid review metadata', async () => {
    const { validateModelReceipt } = await import('./api');
    const r = prediction();
    r.items[0] = {
      ...r.items[0],
      predicted_category: null,
      final_category: null,
      model_prediction: {
        category: 'C04',
        confidence: 0.8,
        category_schema_version: 'receipt-12-v1.1',
      },
      review_reasons: ['Choose the appropriate category.'],
    };
    expect(validateModelReceipt(r).items[0].model_prediction?.category).toBe('C04');
    expect(() => validateModelReceipt({ ...r, warnings: [null] })).toThrow('review notes');
  });
});
