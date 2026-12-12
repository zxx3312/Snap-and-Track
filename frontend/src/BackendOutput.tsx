import { useEffect, useState } from 'react';
import { originalJob } from './api';
import { money } from './domain';
import type { Receipt, RecognitionCandidate } from './types';

const priceLabels = ['ITEM_PRICE_UNSPECIFIED', 'LINE_AMOUNT', 'ITEM_NET_AMOUNT', 'UNIT_PRICE'];

function assignment(r: Receipt, c: RecognitionCandidate) {
  const summary = Object.entries(r.field_sources ?? {}).find(([, ids]) =>
    ids?.includes(c.candidate_id),
  );
  if (summary) return summary[0];
  const row = r.items.find((i) => i.price_cents !== null && i.source_ids?.includes(c.candidate_id));
  if (row && (priceLabels.includes(c.label) || c.amount_cents === row.price_cents)) return row.name;
  if (priceLabels.includes(c.label)) return <strong className="unpaired">Unpaired</strong>;
  return '—';
}

function PriceComparison({ receipt }: { receipt: Receipt }) {
  const fields =
    receipt.recognition_candidates?.filter(
      (c) =>
        c.source === 'layoutlmv3' &&
        (priceLabels.includes(c.label) ||
          c.label === 'QUANTITY' ||
          c.amount_cents !== null ||
          /\$\d/.test(c.text)),
    ) ?? [];
  return (
    <>
      {fields.length > 0 && (
        <div className="table-scroll">
          <table className="job-fields">
            <caption>Prices and quantities</caption>
            <thead>
              <tr>
                <th>OCR text</th>
                <th>LayoutLMv3 field</th>
                <th>Assigned to</th>
              </tr>
            </thead>
            <tbody>
              {fields.map((c) => (
                <tr key={c.candidate_id}>
                  <td>
                    {c.text}
                    <small>{c.candidate_id}</small>
                  </td>
                  <td>
                    <code>{c.label}</code>
                    {c.confidence !== null && (
                      <small>{(c.confidence * 100).toFixed(2)}% field score</small>
                    )}
                  </td>
                  <td>{assignment(receipt, c)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="table-scroll">
        <table className="job-items">
          <caption>Original item rows</caption>
          <thead>
            <tr>
              <th>Item</th>
              <th>price_cents</th>
              <th>Amount</th>
              <th>Category</th>
            </tr>
          </thead>
          <tbody>
            {receipt.items.map((item) => (
              <tr key={item.item_id}>
                <td>{item.name}</td>
                <td>{item.price_cents ?? <strong className="unpaired">null</strong>}</td>
                <td>{money(item.price_cents)}</td>
                <td>{item.final_category ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Field scores describe labels. A price candidate can be a unit price or a line total.
        Unpaired fields have no linked item amount.
      </p>
    </>
  );
}

function JobResult({ id }: { id: string }) {
  const [job, setJob] = useState<Awaited<ReturnType<typeof originalJob>>>();
  const [failed, setFailed] = useState(false);
  const [view, setView] = useState('prices');
  useEffect(() => {
    const controller = new AbortController();
    originalJob(id, AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]))
      .then((result) => {
        if (!controller.signal.aborted) setJob(result);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });
    return () => controller.abort();
  }, [id]);
  if (failed)
    return (
      <p role="alert">
        Original output unavailable. Check the backend and reopen this panel. Your draft is
        unchanged.
      </p>
    );
  if (!job) return <p role="status">Loading original output…</p>;
  const r = job.receipt;
  const sections = [
    { key: 'items', label: 'Items JSON', data: r.items },
    { key: 'ocr', label: 'OCR JSON', data: r.raw_ocr },
    { key: 'fields', label: 'LayoutLMv3 JSON', data: r.raw_fields },
    { key: 'full', label: 'Full API response', data: job },
  ].filter((s) => s.data !== undefined);
  return (
    <>
      <p>
        Read-only result for {r.file_name} before any browser edits. Changing this view leaves your
        draft untouched.
      </p>
      <select
        aria-label="Backend output view"
        value={view}
        onChange={(e) => setView(e.target.value)}
      >
        <option value="prices">Price comparison</option>
        {sections.map((s) => (
          <option key={s.key} value={s.key}>
            {s.label}
          </option>
        ))}
      </select>
      {view === 'prices' ? (
        <PriceComparison receipt={r} />
      ) : (
        <pre tabIndex={0}>
          {JSON.stringify(sections.find((s) => s.key === view)?.data, null, 2)}
        </pre>
      )}
    </>
  );
}

export default function BackendOutput({ id }: { id: string }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="panel backend-output" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Backend output</summary>
      {open && <JobResult key={id} id={id} />}
    </details>
  );
}
