import { useEffect, useState } from 'react';
import { parseMoney, validDate } from './domain';
import type { AmountField, Box, Receipt, RecognitionCandidate } from './types';

const amountLabels = {
  subtotal_cents: 'Subtotal',
  tax_cents: 'Tax',
  tip_cents: 'Tip',
  service_charge_cents: 'Service fee',
  discount_cents: 'Discount',
  total_cents: 'Total',
} as const;

export function amountFields(receipt: Receipt) {
  const labels =
    receipt.payment_cents === undefined
      ? amountLabels
      : { ...amountLabels, total_cents: 'Bill total', payment_cents: 'Amount paid' };
  return Object.entries(labels) as [AmountField, string][];
}

export interface CandidateAssignment {
  target: string;
  value: string | number;
  box: Box;
  candidate: RecognitionCandidate;
}

export default function RecognitionInspector({
  receipt,
  candidateId,
  selected,
  onSelect,
  onApply,
}: {
  receipt: Receipt;
  candidateId: string;
  selected: string;
  onSelect: (id: string) => void;
  onApply: (assignment: CandidateAssignment) => void;
}) {
  const candidates = receipt.recognition_candidates ?? [];
  const candidate = candidates.find((c) => c.candidate_id === candidateId);
  const [target, setTarget] = useState('store');
  const [value, setValue] = useState('');
  const [wholeLine, setWholeLine] = useState(false);
  const [error, setError] = useState('');
  function proposal(c: RecognitionCandidate, destination: string, line: boolean) {
    if (destination === 'date') return c.date_value || '';
    if (
      !line &&
      (destination.endsWith('_cents') || destination.startsWith('amount/')) &&
      c.amount_cents !== null
    )
      return (c.amount_cents / 100).toFixed(2);
    return line ? c.line_text : c.text;
  }
  useEffect(() => {
    if (!candidate) return;
    let destination = selected;
    if (receipt.items.some((i) => i.item_id === selected)) destination = `name/${selected}`;
    else if (selected.endsWith(':amount')) destination = `amount/${selected.slice(0, -7)}`;
    else if (!['store', 'date', ...Object.keys(amountLabels), 'payment_cents'].includes(selected)) {
      const labels: Record<string, string> = {
        MERCHANT: 'store',
        DATE: 'date',
        SUBTOTAL: 'subtotal_cents',
        TAX: 'tax_cents',
        TOTAL: 'total_cents',
        TIP: 'tip_cents',
        SERVICE_CHARGE: 'service_charge_cents',
      };
      destination = labels[candidate.label] ?? 'new-item';
    }
    const line =
      destination === 'store' || destination.startsWith('name/') || destination === 'new-item';
    setTarget(destination);
    setWholeLine(line);
    setValue(proposal(candidate, destination, line));
    setError('');
  }, [candidate, selected, receipt.items]);
  function apply() {
    if (!candidate) return;
    let parsed: string | number = value.trim();
    if (target.endsWith('_cents') || target.startsWith('amount/')) {
      if (!/^\s*\$?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?\s*$/.test(value)) {
        setError('Enter a valid dollar amount, such as 2.88 or 1,234.56.');
        return;
      }
      const amount = parseMoney(
        value
          .replace(/^\s*\$\s*/, '')
          .replaceAll(',', '')
          .trim(),
      );
      if (amount === null) {
        setError(
          'Enter an amount with a decimal point, such as 2.88. Check missing OCR decimals against the image.',
        );
        return;
      }
      // An unpunctuated OCR currency string is not a reliable dollar amount.
      if (/^\s*\$?\d{3,}\s*$/.test(value) && value.trim() === candidate.text.trim()) {
        setError('The OCR amount has no decimal point. Check and edit it before applying.');
        return;
      }
      parsed = amount;
    } else if (target === 'date' && !validDate(value)) {
      setError('Enter a valid date as YYYY-MM-DD.');
      return;
    } else if (!parsed) {
      setError('Enter a value to use.');
      return;
    }
    onApply({
      target,
      value: parsed,
      box: wholeLine ? candidate.line_box : candidate.box,
      candidate,
    });
    setError('');
  }
  if (!candidates.length)
    return receipt.source === 'model' ? (
      <p className="score-note">
        This older result has no saved raw fields. Upload the original again to get the complete
        recognition view.
      </p>
    ) : null;
  return (
    <section className="panel recognition-inspector" aria-label="Recognition evidence">
      <h2>Detected text</h2>
      <p>
        Select a box on the image, then choose where to use its value. Original predictions stay
        available.
      </p>
      <label>
        Recognition candidate
        <select value={candidateId} onChange={(e) => onSelect(e.target.value)}>
          <option value="">Choose detected text ({candidates.length})</option>
          {candidates.map((c) => (
            <option key={c.candidate_id} value={c.candidate_id}>
              {c.source === 'ocr' ? 'OCR line' : c.label} · {c.text} [{c.candidate_id}]
            </option>
          ))}
        </select>
      </label>
      {candidate && (
        <>
          <div className="candidate-original">
            <strong>{candidate.text}</strong>
            <small>
              {candidate.label} · {candidate.source === 'ocr' ? 'OCR line' : 'LayoutLMv3 field'}
              {candidate.confidence !== null &&
                ` · field score ${Math.round(candidate.confidence * 100)}%`}
              {candidate.ocr_confidence !== null &&
                ` · OCR line score ${Math.round(candidate.ocr_confidence * 100)}%`}
            </small>
            <small>Full line: {candidate.line_text}</small>
          </div>
          <label>
            Apply to
            <select
              value={target}
              onChange={(e) => {
                const destination = e.target.value;
                const useLine =
                  destination === 'store' ||
                  destination.startsWith('name/') ||
                  destination === 'new-item';
                setTarget(destination);
                setWholeLine(useLine);
                setValue(proposal(candidate, destination, useLine));
                setError('');
              }}
            >
              <option value="store">Store name</option>
              <option value="date">Receipt date</option>
              {amountFields(receipt).map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
              {receipt.items.map((i) => (
                <optgroup key={i.item_id} label={i.name || 'Unnamed item'}>
                  <option value={`name/${i.item_id}`}>Item name: {i.name || 'Unnamed item'}</option>
                  <option value={`amount/${i.item_id}`}>
                    Item amount: {i.name || 'Unnamed item'}
                  </option>
                </optgroup>
              ))}
              <option value="new-item">Add a new item</option>
            </select>
          </label>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={wholeLine}
              onChange={(e) => {
                setWholeLine(e.target.checked);
                setValue(proposal(candidate, target, e.target.checked));
              }}
            />
            Use full OCR line
          </label>
          <label>
            Value to use
            <input value={value} onChange={(e) => setValue(e.target.value)} />
          </label>
          {error && (
            <p className="error-message" role="alert">
              {error}
            </p>
          )}
          <button className="button secondary" onClick={apply}>
            Use this value
          </button>
        </>
      )}
    </section>
  );
}
