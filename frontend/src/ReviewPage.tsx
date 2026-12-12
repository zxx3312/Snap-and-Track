import { Fragment, useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowLeft,
  Check,
  CheckCircle2,
  ChevronDown,
  Plus,
  RefreshCw,
  Save,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react';
import { category } from './categories';
import { apiBase } from './api';
import BackendOutput from './BackendOutput';
import { CategorySelect, MoneyInput, ReceiptViewer } from './components';
import RecognitionInspector, { amountFields } from './RecognitionInspector';
import type { CandidateAssignment } from './RecognitionInspector';
import {
  discrepancies,
  itemSum,
  money,
  needsReview,
  reviewNotes,
  newItem,
  saveCorrections,
  validationErrors,
} from './domain';
import type { Preprocessing, Receipt, ReceiptField, ReceiptItem } from './types';

export default function ReviewPage({
  receipt,
  onSave,
  onBack,
  onDirty,
  onReprocess,
}: {
  receipt: Receipt;
  onSave: (r: Receipt, confirmed: boolean) => Promise<void>;
  onBack: () => void;
  onDirty: (v: boolean) => void;
  onReprocess?: (preparation: Preprocessing) => void;
}) {
  const [draft, setDraft] = useState(receipt),
    [selected, setSelected] = useState(''),
    [rawSelected, setRawSelected] = useState(''),
    [priority, setPriority] = useState(true),
    [errors, setErrors] = useState<string[]>([]),
    [saving, setSaving] = useState(false);
  const [preparation, setPreparation] = useState<Preprocessing>('original');
  const [editingPrice, setEditingPrice] = useState<{ id: string; missing: boolean } | null>(null);
  const editor = useRef<HTMLDivElement>(null);
  const itemPanel = useRef<HTMLElement>(null);
  const reprocessPanel = useRef<HTMLDetailsElement>(null);
  const errorSummary = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (errors.length) errorSummary.current?.scrollIntoView?.({ block: 'center' });
  }, [errors]);
  useEffect(() => {
    setDraft(receipt);
    setSelected('');
    setRawSelected('');
    setEditingPrice(null);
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
  // Keep the original review order within each price group while editing.
  const initialReview = new Map(
    receipt.items.map((item) => [
      item.item_id,
      !item.final_category
        ? 3
        : item.confidence === null || item.confidence < 0.7
          ? 2
          : needsReview(item)
            ? 1
            : 0,
    ]),
  );
  const ordered = priority
    ? [...draft.items].sort(
        (a, b) => (initialReview.get(b.item_id) ?? 0) - (initialReview.get(a.item_id) ?? 0),
      )
    : draft.items;
  // Switch groups on blur, so the row stays put while entering a decimal.
  const priced: ReceiptItem[] = [];
  const missing: ReceiptItem[] = [];
  for (const item of ordered) {
    const isMissing =
      editingPrice?.id === item.item_id ? editingPrice.missing : item.price_cents === null;
    (isMissing ? missing : priced).push(item);
  }
  const items = [...priced, ...missing];
  const missingItems = items.filter((item) => item.price_cents === null);
  const filledCount = items.length - missingItems.length;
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
      updateItem(id, {
        name: String(value),
        box,
        source_ids: [
          ...new Set([
            ...(draft.items.find((i) => i.item_id === id)?.source_ids ?? []),
            candidate.candidate_id,
          ]),
        ],
      });
      setSelected(id);
    } else if (target.startsWith('amount/')) {
      const id = target.slice(7);
      updateItem(id, {
        price_cents: Number(value),
        amount_box: box,
        source_ids: [
          ...new Set([
            ...(draft.items.find((i) => i.item_id === id)?.source_ids ?? []),
            candidate.candidate_id,
          ]),
        ],
      });
      setSelected(`${id}:amount`);
    } else {
      update({
        [target]: value,
        field_boxes: { ...draft.field_boxes, [target as ReceiptField]: box },
        field_sources: {
          ...draft.field_sources,
          [target as ReceiptField]: [
            ...new Set([
              ...(draft.field_sources?.[target as ReceiptField] ?? []),
              candidate.candidate_id,
            ]),
          ],
        },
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
      {receipt.source === 'model' && (
        <div className="price-overview panel">
          <div>
            <strong>
              {draft.items.length
                ? `${filledCount} of ${draft.items.length} item ${draft.items.length === 1 ? 'price' : 'prices'} filled`
                : 'No items detected'}
            </strong>
            {filledCount > 0 && (
              <span>
                {money(itemSum(draft))} in {missingItems.length ? 'priced items' : 'items'}
                {draft.subtotal_cents !== null && ' · ' + money(draft.subtotal_cents) + ' subtotal'}
              </span>
            )}
          </div>
          {onReprocess && (!draft.items.length || missingItems.length > 0) && (
            <button
              className="text-button"
              onClick={() => {
                if (!reprocessPanel.current) return;
                reprocessPanel.current.open = true;
                reprocessPanel.current.scrollIntoView({ block: 'center' });
              }}
            >
              <RefreshCw size={14} /> Retry from original
            </button>
          )}
          <button
            className="text-button"
            onClick={() => {
              if (missingItems.length) selectFromImage(missingItems[0].item_id + ':amount');
              else itemPanel.current?.scrollIntoView({ block: 'start' });
            }}
          >
            {missingItems.length ? 'Find missing price' : 'Review items'} <ChevronDown size={15} />
          </button>
        </div>
      )}
      {receipt.source === 'model' && apiBase && <BackendOutput id={receipt.receipt_id} />}
      <div className="review-layout">
        <ReceiptViewer
          receipt={draft}
          selected={selected}
          onSelect={selectFromImage}
          rawSelected={rawSelected}
          onRawSelect={selectRaw}
        />
        <div className="editor" ref={editor}>
          {onReprocess && (
            <details className="panel reprocess-panel" ref={reprocessPanel}>
              <summary>Try recognition again</summary>
              <p>
                Creates a new draft from the original file. This saved receipt and its edits stay in
                history.
              </p>
              <label>
                Image preparation
                <select
                  value={preparation}
                  onChange={(e) => setPreparation(e.target.value as Preprocessing)}
                >
                  <option value="original">Original image</option>
                  <option value="contrast">Improve faded text</option>
                  <option value="padded">Add a white margin</option>
                  <option value="upscale">Enlarge small image</option>
                </select>
              </label>
              <button
                className="button secondary"
                onClick={() => onReprocess(preparation)}
                disabled={saving}
              >
                <RefreshCw size={16} /> Reprocess original
              </button>
            </details>
          )}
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
                  aria-label="Store name"
                  value={draft.store}
                  placeholder="Unknown store (optional)"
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
            {!draft.store.trim() && (
              <p className="score-note">
                Store name is optional when it is missing from the image.
              </p>
            )}
            <div className="amount-fields">
              {amountFields(draft).map(([field, label]) => (
                <label
                  key={field}
                  data-row-id={field}
                  onFocus={() => setSelected(field)}
                  className={selected === field ? 'field-selected' : ''}
                >
                  {label}
                  <MoneyInput
                    label={field === 'payment_cents' ? label : field.replace('_cents', '')}
                    value={draft[field] === undefined ? 0 : draft[field]}
                    onChange={(v) => update({ [field]: v })}
                  />
                </label>
              ))}
            </div>
            {draft.payment_cents !== undefined && (
              <div className="review-hint">
                <AlertCircle size={16} />
                <span>
                  Split bill detected. Check the full menu against the subtotal. Enter your own
                  payment under Amount paid. Insights uses that payment and estimates your share of
                  each item.
                </span>
              </div>
            )}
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
          <section className="panel items-panel" ref={itemPanel}>
            <div className="panel-heading">
              <h2>
                Items <span className="count-pill">{draft.items.length}</span>
              </h2>
              <label
                className="sort-label"
                title="Prioritize items needing review within each price group"
              >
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
                <Fragment key={item.item_id}>
                  {priced.length > 0 &&
                    missing.length > 0 &&
                    (index === 0 || index === priced.length) && (
                      <h3 className={'price-group' + (index === 0 ? '' : ' missing')}>
                        {index === 0 ? 'Priced items' : 'Missing prices'}{' '}
                        <span>{index === 0 ? priced.length : missing.length}</span>
                      </h3>
                    )}
                  <div
                    data-row-id={item.item_id}
                    className={
                      'item-row ' +
                      (needsReview(item) ? 'needs-review ' : '') +
                      (selected === item.item_id || selected === item.item_id + ':amount'
                        ? 'row-selected'
                        : '')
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
                          className={
                            'confidence ' +
                            (item.confidence === null || item.confidence < 0.7 ? 'low' : '')
                          }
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
                            {
                              category(item.postprocessing?.category ?? item.predicted_category)
                                ?.name
                            }
                          </small>
                        )}
                      {item.postprocessing && (
                        <details className="item-evidence">
                          <summary>
                            {item.postprocessing.category !== item.predicted_category
                              ? 'Category adjusted · '
                              : ''}
                            {reviewNotes(item).some((reason) =>
                              /amount|quantity|price/i.test(reason),
                            )
                              ? 'Check price · '
                              : ''}
                            Recognition details
                          </summary>
                          <small className="item-review-note">
                            Model predicted {category(item.predicted_category)?.name}. Context
                            suggests {category(item.postprocessing.category)?.name}
                            {' · '}adjusted score {Math.round(item.postprocessing.score * 100)}%
                            (uncalibrated)
                            {Object.entries(item.postprocessing.evidence)
                              .map(([key, value]) => ' · ' + key.replaceAll('_', ' ') + ' ' + value)
                              .join('')}
                          </small>
                          {reviewNotes(item).map((reason, i) => (
                            <small className="item-review-note" key={i}>
                              {reason}
                            </small>
                          ))}
                        </details>
                      )}
                      {item.model_prediction && !item.predicted_category && (
                        <small className="item-review-note">
                          Original model suggestion: {item.model_prediction.category} · earlier
                          category definitions
                        </small>
                      )}
                      {!item.postprocessing &&
                        reviewNotes(item).map((reason, i) => (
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
                        if (e.target instanceof HTMLInputElement)
                          setEditingPrice({ id: item.item_id, missing: item.price_cents === null });
                        setSelected(`${item.item_id}:amount`);
                      }}
                      onBlur={() => setEditingPrice(null)}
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
                </Fragment>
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
              <span>{missingItems.length ? 'Sum of known amounts' : 'Sum of item amounts'}</span>
              <strong>
                {draft.items.every((i) => i.price_cents === null) ? '—' : money(itemSum(draft))}
              </strong>
            </div>
            {missingItems.length > 0 && (
              <p className="error-text padded" role="status">
                {missingItems.length} {missingItems.length === 1 ? 'price is' : 'prices are'}{' '}
                missing. Select an amount box or enter the printed price before confirming.
              </p>
            )}
            <p className="score-note">
              Scores below 70% and unscored items are highlighted. Always check the original.
            </p>
          </section>
          {!!draft.omitted_candidates?.length && (
            <details className="panel omitted-text">
              <summary>Other detected text ({draft.omitted_candidates.length})</summary>
              <p>
                Headings, product codes, service information and preparation options stay here for
                review.
              </p>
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
            <div className="error-message" role="alert" ref={errorSummary}>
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
