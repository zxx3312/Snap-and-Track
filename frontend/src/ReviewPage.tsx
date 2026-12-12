import { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowLeft,
  Check,
  CheckCircle2,
  ChevronDown,
  Plus,
  Save,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react';
import { category } from './categories';
import { CategorySelect, MoneyInput, ReceiptViewer } from './components';
import RecognitionInspector, { amountLabels } from './RecognitionInspector';
import type { CandidateAssignment } from './RecognitionInspector';
import {
  discrepancies,
  itemSum,
  money,
  needsReview,
  newItem,
  saveCorrections,
  validationErrors,
} from './domain';
import type { Receipt, ReceiptField, ReceiptItem } from './types';

export default function ReviewPage({
  receipt,
  onSave,
  onBack,
  onDirty,
}: {
  receipt: Receipt;
  onSave: (r: Receipt, confirmed: boolean) => Promise<void>;
  onBack: () => void;
  onDirty: (v: boolean) => void;
}) {
  const [draft, setDraft] = useState(receipt),
    [selected, setSelected] = useState(''),
    [rawSelected, setRawSelected] = useState(''),
    [priority, setPriority] = useState(true),
    [errors, setErrors] = useState<string[]>([]),
    [saving, setSaving] = useState(false);
  const editor = useRef<HTMLDivElement>(null);
  useEffect(() => {
    setDraft(receipt);
    setSelected('');
    setRawSelected('');
    onDirty(false);
  }, [receipt, onDirty]);
  function update(patch: Partial<Receipt>) {
    setDraft((r) => ({
      ...r,
      ...patch,
      confirmed: false,
      discrepancy_acknowledged: patch.discrepancy_acknowledged ?? false,
    }));
    onDirty(true);
    setErrors([]);
  }
  function updateItem(id: string, patch: Partial<ReceiptItem>) {
    update({ items: draft.items.map((i) => (i.item_id === id ? { ...i, ...patch } : i)) });
  }
  const warnings = discrepancies(draft);
  const reviewCount = draft.items.filter(needsReview).length;
  const items = priority
    ? [...draft.items].sort((a, b) => Number(needsReview(b)) - Number(needsReview(a)))
    : draft.items;
  function selectFromImage(id: string) {
    setSelected(id);
    setRawSelected('');
    const rowId = id.endsWith(':amount') ? id.slice(0, -7) : id;
    const row = editor.current?.querySelector<HTMLElement>(`[data-row-id="${CSS.escape(rowId)}"]`);
    row?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    row
      ?.querySelector<HTMLInputElement>(id.endsWith(':amount') ? '.item-price input' : 'input')
      ?.focus({ preventScroll: true });
  }
  function selectRaw(id: string) {
    setRawSelected(id);
    const field = Object.entries(draft.field_sources ?? {}).find(([, ids]) => ids?.includes(id));
    const item = draft.items.find((i) => i.source_ids?.includes(id));
    if (field) setSelected(field[0]);
    else if (item) {
      const c = draft.recognition_candidates?.find((v) => v.candidate_id === id);
      setSelected(
        item.item_id + (c?.amount_cents !== null && c?.amount_cents !== undefined ? ':amount' : ''),
      );
    }
  }
  function applyCandidate({ target, value, box, candidate }: CandidateAssignment) {
    if (target === 'new-item') {
      const item = {
        ...newItem(),
        name: String(value),
        original_name: candidate.text,
        box,
        source_ids: [candidate.candidate_id],
      };
      update({ items: [...draft.items, item] });
      setSelected(item.item_id);
    } else if (target.startsWith('name/')) {
      const id = target.slice(5);
      updateItem(id, { name: String(value), box });
      setSelected(id);
    } else if (target.startsWith('amount/')) {
      const id = target.slice(7);
      updateItem(id, { price_cents: Number(value), amount_box: box });
      setSelected(`${id}:amount`);
    } else {
      update({
        [target]: value,
        field_boxes: { ...draft.field_boxes, [target as ReceiptField]: box },
      });
      setSelected(target);
    }
  }
  async function save(confirmed: boolean) {
    const issues = confirmed ? validationErrors(draft) : [];
    if (issues.length) {
      setErrors(issues);
      return;
    }
    setSaving(true);
    try {
      await onSave(saveCorrections(receipt, { ...draft, confirmed }), confirmed);
    } catch (error) {
      setErrors([error instanceof Error ? error.message : 'Could not save. Please try again.']);
    } finally {
      setSaving(false);
    }
  }
  return (
    <div className="page review-page">
      <button className="text-button back-button" onClick={onBack}>
        <ArrowLeft size={16} /> Back to receipts
      </button>
      <div className="section-title page-title">
        <div>
          <div className="eyebrow">A QUICK DOUBLE-CHECK</div>
          <h1>Make it yours.</h1>
          <p>Check the details, adjust what needs a little help, and save.</p>
        </div>
        <span className="tag">
          {receipt.source === 'demo'
            ? 'Synthetic sample'
            : receipt.source === 'manual'
              ? 'Manual entry'
              : 'Model prediction'}
        </span>
      </div>
      {receipt.source === 'manual' && (
        <div className="notice">
          <AlertCircle size={18} />
          <span>
            Automatic recognition is not connected. Your original is attached; enter the details
            below. No predictions have been generated.
          </span>
        </div>
      )}
      {receipt.category_schema_version === 'receipt-12-v2' && (
        <div className="notice">
          <AlertCircle size={18} />
          <span>
            This saved receipt uses the earlier categories. Its labels and totals are preserved;
            Insights lists these categories separately.
          </span>
        </div>
      )}
      {receipt.warnings && receipt.warnings.length > 0 && (
        <div className="notice inference-notice">
          <AlertCircle size={18} />
          <div>
            <strong>Check the recognition result</strong>
            <ul>
              {receipt.warnings.map((warning, index) => (
                <li key={index}>{warning}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
      <div className="review-layout">
        <ReceiptViewer
          receipt={draft}
          selected={selected}
          onSelect={selectFromImage}
          rawSelected={rawSelected}
          onRawSelect={selectRaw}
        />
        <div className="editor" ref={editor}>
          <RecognitionInspector
            receipt={draft}
            candidateId={rawSelected}
            selected={selected}
            onSelect={selectRaw}
            onApply={applyCandidate}
          />
          <section className="panel receipt-details">
            <div className="panel-heading">
              <h2>Receipt details</h2>
              <span className="muted">USD</span>
            </div>
            <div className="detail-fields">
              <label
                data-row-id="store"
                className={selected === 'store' ? 'field-selected' : ''}
                onFocus={() => setSelected('store')}
              >
                Store name
                <input
                  value={draft.store}
                  placeholder="Store name"
                  onChange={(e) => update({ store: e.target.value })}
                />
              </label>
              <label
                data-row-id="date"
                className={selected === 'date' ? 'field-selected' : ''}
                onFocus={() => setSelected('date')}
              >
                Receipt date
                <input
                  type="date"
                  min="2000-01-01"
                  max="2100-12-31"
                  value={draft.date}
                  onChange={(e) => update({ date: e.target.value })}
                />
              </label>
            </div>
            <div className="amount-fields">
              {(Object.keys(amountLabels) as (keyof typeof amountLabels)[]).map((field) => (
                <label
                  key={field}
                  data-row-id={field}
                  onFocus={() => setSelected(field)}
                  className={selected === field ? 'field-selected' : ''}
                >
                  {amountLabels[field]}
                  <MoneyInput
                    label={field.replace('_cents', '')}
                    value={draft[field] === undefined ? 0 : draft[field]}
                    onChange={(v) => update({ [field]: v })}
                  />
                </label>
              ))}
            </div>
            <label className="checkbox-label discount-setting">
              <input
                type="checkbox"
                checked={draft.discount_in_subtotal ?? false}
                onChange={(e) => update({ discount_in_subtotal: e.target.checked })}
              />
              Subtotal already includes the discount
            </label>
            <p className="score-note">
              Enter discounts as a positive amount. Tips and service fees are included in the total,
              not category spending.
            </p>
          </section>
          <section className="panel items-panel">
            <div className="panel-heading">
              <h2>
                Items <span className="count-pill">{draft.items.length}</span>
              </h2>
              <label className="sort-label">
                <input
                  type="checkbox"
                  checked={priority}
                  onChange={(e) => setPriority(e.target.checked)}
                />
                <SlidersHorizontal size={14} /> Review first
              </label>
            </div>
            {reviewCount > 0 && (
              <div className="review-hint">
                <AlertCircle size={16} />
                <span>
                  {reviewCount} {reviewCount === 1 ? 'item could' : 'items could'} use a closer
                  look.
                </span>
              </div>
            )}
            <div className="item-column-labels">
              <span>ITEM & CATEGORY</span>
              <span>AMOUNT</span>
            </div>
            <div className="item-list">
              {items.map((item, index) => (
                <div
                  key={item.item_id}
                  data-row-id={item.item_id}
                  className={
                    'item-row ' +
                    (needsReview(item) ? 'needs-review ' : '') +
                    (selected === item.item_id ? 'row-selected' : '')
                  }
                  onFocus={() => setSelected(item.item_id)}
                  onClick={() => setSelected(item.item_id)}
                >
                  <span className="item-number">{String(index + 1).padStart(2, '0')}</span>
                  <div className="item-main">
                    <input
                      aria-label={`Item name ${index + 1}`}
                      className="item-name-input"
                      value={item.name}
                      placeholder="Item name"
                      onChange={(e) => updateItem(item.item_id, { name: e.target.value })}
                    />
                    <div className="item-classification">
                      <CategorySelect
                        schema={draft.category_schema_version}
                        value={item.final_category}
                        label={`Category for ${item.name || 'new item'}`}
                        onChange={(v) => updateItem(item.item_id, { final_category: v })}
                      />
                      <span
                        className={'confidence ' + (needsReview(item) ? 'low' : '')}
                        title="Model score, not a calibrated probability of correctness"
                      >
                        {item.confidence === null
                          ? 'Unscored'
                          : `${Math.round(item.confidence * 100)}%`}
                      </span>
                    </div>
                    {item.final_category !==
                      (item.postprocessing?.category ?? item.predicted_category) &&
                      (item.postprocessing?.category ?? item.predicted_category) && (
                        <small className="changed-label">
                          <Check size={11} /> Changed from{' '}
                          {category(item.postprocessing?.category ?? item.predicted_category)?.name}
                        </small>
                      )}
                    {item.postprocessing && (
                      <small className="item-review-note">
                        Model: {category(item.predicted_category)?.name}. Context suggestion:{' '}
                        {category(item.postprocessing.category)?.name}
                        {' · '}adjusted score {Math.round(item.postprocessing.score * 100)}% (not
                        calibrated)
                        {Object.entries(item.postprocessing.evidence)
                          .map(([key, value]) => ` · ${key.replaceAll('_', ' ')}: ${value}`)
                          .join('')}
                      </small>
                    )}
                    {item.model_prediction && !item.predicted_category && (
                      <small className="item-review-note">
                        Original model suggestion: {item.model_prediction.category} · earlier
                        category definitions
                      </small>
                    )}
                    {item.review_reasons?.map((reason, i) => (
                      <small className="item-review-note" key={i}>
                        {reason}
                      </small>
                    ))}
                    {!!item.options?.length && (
                      <small className="item-review-note">
                        Options: {item.options.map((option) => option.text).join(' · ')}
                      </small>
                    )}
                  </div>
                  <div
                    className="item-price"
                    onFocus={(e) => {
                      e.stopPropagation();
                      setSelected(`${item.item_id}:amount`);
                    }}
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelected(`${item.item_id}:amount`);
                    }}
                  >
                    <MoneyInput
                      label={`Amount for ${item.name || 'new item'}`}
                      value={item.price_cents}
                      onChange={(v) => updateItem(item.item_id, { price_cents: v })}
                    />
                    <button
                      className="icon-button delete-item"
                      aria-label={`Delete ${item.name || 'item'}`}
                      onClick={() =>
                        update({ items: draft.items.filter((i) => i.item_id !== item.item_id) })
                      }
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
            <button
              className="add-item"
              onClick={() => {
                const item = newItem();
                update({ items: [...draft.items, item] });
                setSelected(item.item_id);
              }}
            >
              <Plus size={16} /> Add an item
            </button>
            <div className="items-summary">
              <span>Sum of item amounts</span>
              <strong>{money(itemSum(draft))}</strong>
            </div>
            <p className="score-note">
              Scores below 70% and unscored items are highlighted. Always check the original.
            </p>
          </section>
          {!!draft.omitted_candidates?.length && (
            <details className="panel omitted-text">
              <summary>Other detected text ({draft.omitted_candidates.length})</summary>
              <p>Service information and preparation options stay here for review.</p>
              {draft.omitted_candidates.map((candidate, index) => {
                const restored = draft.items.some(
                  (i) =>
                    i.original_name === candidate.text &&
                    i.source_ids?.some((id) => candidate.source_ids?.includes(id)),
                );
                return (
                  <div className="omitted-row" key={index}>
                    <div>
                      <strong>{candidate.text}</strong>
                      <small>{candidate.reason}</small>
                    </div>
                    <button
                      className="text-button"
                      disabled={restored}
                      onClick={() => {
                        const item = {
                          ...newItem(),
                          name: candidate.text,
                          original_name: candidate.text,
                          box: candidate.box,
                          source_ids: candidate.source_ids,
                        };
                        update({ items: [...draft.items, item] });
                        setSelected(item.item_id);
                      }}
                    >
                      {restored ? 'Added to items' : 'Restore as item'}
                    </button>
                  </div>
                );
              })}
            </details>
          )}
          {warnings.length ? (
            <div className="amount-warning">
              <AlertCircle size={18} />
              <div>
                <strong>Let’s check the amounts.</strong>
                {warnings.map((w) => (
                  <p key={w}>{w}</p>
                ))}
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={draft.discrepancy_acknowledged}
                    onChange={(e) => update({ discrepancy_acknowledged: e.target.checked })}
                  />{' '}
                  I checked the original and accept this difference.
                </label>
              </div>
            </div>
          ) : (
            draft.items.length > 0 &&
            draft.subtotal_cents !== null &&
            draft.items.every((i) => i.price_cents !== null) && (
              <div className="amount-success">
                <CheckCircle2 size={16} /> Item amounts
                {draft.discount_in_subtotal ? ' minus discount' : ''} match the subtotal.
              </div>
            )
          )}
          {errors.length > 0 && (
            <div className="error-message" role="alert">
              {errors.map((error) => (
                <p key={error}>{error}</p>
              ))}
            </div>
          )}
          <div className="save-bar">
            <button className="button secondary" disabled={saving} onClick={() => save(false)}>
              <Save size={16} /> Save draft
            </button>
            <button className="button primary" disabled={saving} onClick={() => save(true)}>
              <Check size={17} />
              {saving ? 'Saving…' : 'Confirm & save'}
            </button>
          </div>
          <p className="save-note">
            Confirmed receipts appear in Insights. Your original predictions are kept.
          </p>
        </div>
      </div>
    </div>
  );
}
