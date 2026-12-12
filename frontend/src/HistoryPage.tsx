import { useState } from 'react';
import { ArrowUpRight, Download, Plus, Search, Trash2 } from 'lucide-react';
import { reportingCategories } from './categories';
import { Dialog, Empty, ReceiptThumb, Status } from './components';
import { amountPaid, displayDate, exportCsv, money } from './domain';
import type { Receipt } from './types';

export default function HistoryPage({
  receipts,
  onOpen,
  onDelete,
  onUpload,
}: {
  receipts: Receipt[];
  onOpen: (r: Receipt) => void;
  onDelete: (id: string) => Promise<void>;
  onUpload: () => void;
}) {
  const [search, setSearch] = useState(''),
    [category, setCategory] = useState(''),
    [status, setStatus] = useState(''),
    [start, setStart] = useState(''),
    [end, setEnd] = useState(''),
    [deleting, setDeleting] = useState<Receipt | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  const filtered = receipts
    .filter(
      (r) =>
        r.store.toLowerCase().includes(search.toLowerCase()) &&
        (!start || r.date >= start) &&
        (!end || r.date <= end) &&
        (!category || r.items.some((i) => i.final_category === category)) &&
        (!status || r.confirmed === (status === 'confirmed')),
    )
    .sort((a, b) => b.date.localeCompare(a.date) || b.updated_at.localeCompare(a.updated_at));
  const categories = reportingCategories(receipts);
  function download() {
    const u = URL.createObjectURL(
      new Blob([exportCsv(filtered)], { type: 'text/csv;charset=utf-8' }),
    );
    const a = document.createElement('a');
    a.href = u;
    a.download = 'snap-and-track-receipts.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(u), 1000);
  }
  async function remove() {
    if (!deleting) return;
    setBusy(true);
    try {
      await onDelete(deleting.receipt_id);
      setDeleting(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not delete.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="page history-page">
      <div className="section-title page-title">
        <div>
          <div className="eyebrow">ALL IN ONE PLACE</div>
          <h1>A record of the everyday.</h1>
          <p>Your receipts, ready whenever you need them.</p>
        </div>
        <button className="button primary" onClick={onUpload}>
          <Plus size={17} /> Add receipt
        </button>
      </div>
      <section className="panel history-panel">
        <div className="history-toolbar">
          <label className="search">
            <Search size={18} />
            <input
              aria-label="Search by store"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by store name…"
            />
          </label>
          <button className="button secondary" disabled={!filtered.length} onClick={download}>
            <Download size={16} /> Export CSV
          </button>
        </div>
        <div className="history-filters">
          <select
            aria-label="Filter by category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by status"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="confirmed">Confirmed</option>
            <option value="review">Needs review</option>
          </select>
          <label>
            From
            <input
              aria-label="History start date"
              type="date"
              value={start}
              onChange={(e) => setStart(e.target.value)}
            />
          </label>
          <label>
            To
            <input
              aria-label="History end date"
              type="date"
              value={end}
              onChange={(e) => setEnd(e.target.value)}
            />
          </label>
          <button
            className="text-button"
            onClick={() => {
              setSearch('');
              setCategory('');
              setStatus('');
              setStart('');
              setEnd('');
            }}
          >
            Reset
          </button>
        </div>
        {start && end && start > end && (
          <p className="error-text padded">The end date must be on or after the start date.</p>
        )}
        {filtered.length ? (
          <div className="table-scroll">
            <table className="history-table">
              <thead>
                <tr>
                  <th>Store</th>
                  <th>Date</th>
                  <th>Items</th>
                  <th>Status</th>
                  <th className="align-right">Amount paid</th>
                  <th>
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => (
                  <tr key={r.receipt_id}>
                    <td>
                      <button className="history-store" onClick={() => onOpen(r)}>
                        <ReceiptThumb receipt={r} />
                        <span>
                          <strong>{r.store || 'Untitled receipt'}</strong>
                          <small>{r.source === 'demo' ? 'Sample receipt' : r.file_name}</small>
                        </span>
                      </button>
                    </td>
                    <td className="muted">{displayDate(r.date)}</td>
                    <td>
                      {r.items.length}
                      <span className="item-count-unit">
                        {r.items.length === 1 ? ' item' : ' items'}
                      </span>
                    </td>
                    <td>
                      <Status confirmed={r.confirmed} />
                    </td>
                    <td className="align-right strong">
                      {r.payment_cents !== undefined && <small className="muted">Split · </small>}
                      {money(amountPaid(r))}
                    </td>
                    <td>
                      <div className="row-actions">
                        <button
                          className="icon-button"
                          aria-label={`Edit ${r.store || 'receipt'}`}
                          onClick={() => onOpen(r)}
                        >
                          <ArrowUpRight size={18} />
                        </button>
                        <button
                          className="icon-button danger"
                          aria-label={`Delete ${r.store || 'receipt'}`}
                          onClick={() => {
                            setError('');
                            setDeleting(r);
                          }}
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty
            title={
              receipts.length
                ? 'No receipts match just yet.'
                : 'Your receipt collection starts here.'
            }
            detail={
              receipts.length
                ? 'Try a different store, date or category.'
                : 'Upload your first receipt to start keeping track.'
            }
          />
        )}
        <div className="table-footer">
          <span>
            {filtered.length} of {receipts.length} receipts
          </span>
          <span>Stored in this browser</span>
        </div>
      </section>
      <p className="page-footnote">
        CSV exports include original names, predicted categories and your final categories.
      </p>
      {deleting && (
        <Dialog
          title="Delete this receipt?"
          onClose={() => {
            if (!busy) setDeleting(null);
          }}
        >
          <p>
            <strong>{deleting.store || 'Untitled receipt'}</strong> and its saved edits will be
            removed from this browser. Its amount will also be removed from Insights.
          </p>
          {error && (
            <p className="error-text" role="alert">
              {error}
            </p>
          )}
          <div className="dialog-actions">
            <button className="button secondary" disabled={busy} onClick={() => setDeleting(null)}>
              Keep receipt
            </button>
            <button className="button destructive" disabled={busy} onClick={remove}>
              {busy ? 'Deleting…' : 'Delete receipt'}
            </button>
          </div>
        </Dialog>
      )}
    </div>
  );
}
