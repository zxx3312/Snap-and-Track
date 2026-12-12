import { useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight,
  Check,
  CheckCircle2,
  FileText,
  Minus,
  Plus,
  ScanLine,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { categoriesFor, category } from './categories';
import { amountPaid, displayDate, money, parseMoney } from './domain';
import type { CategoryId, CategorySchema, Receipt } from './types';

export function CategorySelect({
  value,
  onChange,
  label = 'Category',
  schema = 'receipt-12-v4',
}: {
  value: CategoryId | null;
  onChange: (v: CategoryId | null) => void;
  label?: string;
  schema?: CategorySchema;
}) {
  return (
    <select
      aria-label={label}
      title={category(value)?.definition ?? 'Choose a category'}
      value={value ?? ''}
      onChange={(e) => onChange((e.target.value || null) as CategoryId | null)}
    >
      <option value="">Choose category</option>
      {categoriesFor(schema).map((c) => (
        <option key={c.id} value={c.id}>
          {c.id} · {c.name}
        </option>
      ))}
    </select>
  );
}
export function MoneyInput({
  value,
  onChange,
  label,
}: {
  value: number | null;
  onChange: (n: number | null) => void;
  label: string;
}) {
  const [text, setText] = useState(value === null ? '' : (value / 100).toFixed(2));
  const focused = useRef(false);
  useEffect(() => {
    if (!focused.current) setText(value === null ? '' : (value / 100).toFixed(2));
  }, [value]);
  return (
    <div className="money-input">
      <span>$</span>
      <input
        aria-label={label}
        inputMode="decimal"
        placeholder={value === null ? 'Missing' : undefined}
        value={text}
        aria-invalid={text !== '' && parseMoney(text) === null}
        onFocus={() => {
          focused.current = true;
        }}
        onChange={(e) => {
          setText(e.target.value);
          onChange(parseMoney(e.target.value));
        }}
        onBlur={() => {
          focused.current = false;
          if (parseMoney(text) !== null) setText((parseMoney(text)! / 100).toFixed(2));
        }}
      />
    </div>
  );
}
export function Status({ confirmed }: { confirmed: boolean }) {
  return (
    <span className={'status ' + (confirmed ? 'confirmed' : 'pending')}>
      {confirmed ? <Check size={12} /> : <span className="status-dot" />}
      {confirmed ? 'Confirmed' : 'Needs review'}
    </span>
  );
}
export function ReceiptThumb({ receipt }: { receipt: Receipt }) {
  const [url, setUrl] = useState(receipt.image_url);
  useEffect(() => {
    if (receipt.preview_blob) {
      const u = URL.createObjectURL(receipt.preview_blob);
      setUrl(u);
      return () => URL.revokeObjectURL(u);
    }
    if (receipt.image_url) {
      setUrl(receipt.image_url);
      return;
    }
    if (receipt.file_blob && /image\/(jpeg|png)/.test(receipt.file_type)) {
      const u = URL.createObjectURL(receipt.file_blob);
      setUrl(u);
      return () => URL.revokeObjectURL(u);
    }
  }, [receipt.image_url, receipt.file_blob, receipt.file_type, receipt.preview_blob]);
  return (
    <span className={'receipt-thumb ' + (receipt.source === 'demo' ? 'sample-thumb' : '')}>
      {url ? <img src={url} alt="" /> : <FileText size={25} />}
    </span>
  );
}
export function ReceiptRow({ receipt, onOpen }: { receipt: Receipt; onOpen: () => void }) {
  return (
    <button className="recent-row" onClick={onOpen}>
      <ReceiptThumb receipt={receipt} />
      <span className="recent-name">
        <strong>{receipt.store || 'Untitled receipt'}</strong>
        <small>
          {displayDate(receipt.date)} <span>·</span> {receipt.items.length} items
        </small>
      </span>
      <Status confirmed={receipt.confirmed} />
      <strong className="recent-amount">{money(amountPaid(receipt))}</strong>
      <ArrowUpRight size={17} />
    </button>
  );
}
export function Empty({
  title,
  detail,
  children,
}: {
  title: string;
  detail: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <FileText size={25} />
      </div>
      <h3>{title}</h3>
      <p>{detail}</p>
      {children}
    </div>
  );
}
export function Dialog({
  title,
  children,
  onClose,
}: {
  title: string;
  children: React.ReactNode;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog ref={ref} onCancel={onClose}>
      <div className="dialog-heading">
        <h2>{title}</h2>
        <button className="icon-button" aria-label="Close dialog" onClick={onClose}>
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function ReceiptViewer({
  receipt,
  selected,
  onSelect,
  rawSelected = '',
  onRawSelect,
}: {
  receipt: Receipt;
  selected: string;
  onSelect: (id: string) => void;
  rawSelected?: string;
  onRawSelect?: (id: string) => void;
}) {
  const [url, setUrl] = useState(receipt.image_url);
  const [original, setOriginal] = useState('');
  const [zoom, setZoom] = useState(1);
  const [showBoxes, setShowBoxes] = useState(true);
  const [layer, setLayer] = useState(
    receipt.recognition_candidates?.length ? 'layoutlmv3' : 'assembled',
  );
  const [includeOther, setIncludeOther] = useState(true);
  const [labelFilter, setLabelFilter] = useState('all');
  const [failed, setFailed] = useState(false);
  const surface = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; left: number; top: number } | null>(null);
  const moved = useRef(false);
  useEffect(() => {
    setUrl(receipt.image_url);
    setOriginal('');
    setFailed(false);
    setZoom(1);
    const urls: string[] = [];
    if (receipt.preview_blob) {
      const u = URL.createObjectURL(receipt.preview_blob);
      urls.push(u);
      setUrl(u);
    }
    if (receipt.file_blob) {
      const u = URL.createObjectURL(receipt.file_blob);
      urls.push(u);
      setOriginal(u);
      if (
        !receipt.preview_blob &&
        !receipt.image_url &&
        /image\/(jpeg|png)/.test(receipt.file_type)
      )
        setUrl(u);
    }
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [
    receipt.receipt_id,
    receipt.file_blob,
    receipt.image_url,
    receipt.file_type,
    receipt.preview_blob,
  ]);
  useEffect(() => {
    const node = canvas.current?.querySelector<HTMLElement>(
      `[data-box-id="${CSS.escape(rawSelected || selected)}"], [data-active="true"]`,
    );
    const scroller = surface.current;
    if (node && scroller) {
      const a = node.getBoundingClientRect(),
        b = scroller.getBoundingClientRect();
      scroller.scrollBy({
        left: a.left - b.left - b.width / 2 + a.width / 2,
        top: a.top - b.top - b.height / 2 + a.height / 2,
        behavior: 'smooth',
      });
    }
  }, [selected, rawSelected, layer]);
  const editedBoxes = [
    ...Object.entries(receipt.field_boxes).map(([id, box]) => ({
      id,
      box,
      name: id.replace('_cents', ''),
    })),
    ...receipt.items
      .filter((i) => i.box)
      .map((i) => ({ id: i.item_id, box: i.box!, name: i.name || 'Item' })),
    ...receipt.items
      .filter((i) => i.amount_box)
      .map((i) => ({
        id: `${i.item_id}:amount`,
        box: i.amount_box!,
        name: `Amount for ${i.name}`,
      })),
  ];
  const linked = selected.endsWith(':amount') ? selected.slice(0, -7) : selected;
  const sourceIds =
    receipt.items.find((i) => i.item_id === linked)?.source_ids ??
    receipt.field_sources?.[linked as keyof typeof receipt.field_sources] ??
    [];
  const boxes =
    layer === 'assembled'
      ? editedBoxes.map((b) => ({ ...b, raw: false, other: false }))
      : (receipt.recognition_candidates ?? [])
          .filter(
            (c) =>
              c.source === layer &&
              (includeOther || c.label !== 'O') &&
              (labelFilter === 'all' || c.label === labelFilter),
          )
          .map((c) => ({
            id: c.candidate_id,
            box: c.box,
            name: `${c.label}: ${c.text}`,
            raw: true,
            other: c.label === 'O',
          }));
  const labels = [
    ...new Set(
      (receipt.recognition_candidates ?? []).filter((c) => c.source === layer).map((c) => c.label),
    ),
  ].sort();
  const canShow = url && !failed;
  return (
    <section className="viewer panel">
      <div className="panel-heading">
        <span>
          <ScanLine size={17} /> Receipt image
        </span>
        <span className="eyebrow">{receipt.source === 'demo' ? 'SAMPLE' : 'PREVIEW'}</span>
      </div>
      {!!receipt.recognition_candidates?.length && (
        <div className="recognition-layers">
          <label>
            Box layer
            <select
              value={layer}
              onChange={(e) => {
                setLayer(e.target.value);
                setLabelFilter('all');
              }}
            >
              <option value="layoutlmv3">All predicted fields</option>
              <option value="ocr">All OCR text lines</option>
              <option value="assembled">Editable receipt fields</option>
            </select>
          </label>
          {layer !== 'assembled' && (
            <label>
              Field filter
              <select value={labelFilter} onChange={(e) => setLabelFilter(e.target.value)}>
                <option value="all">All labels</option>
                {labels.map((label) => (
                  <option key={label}>{label}</option>
                ))}
              </select>
            </label>
          )}
          {layer === 'layoutlmv3' && (
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={includeOther}
                onChange={(e) => setIncludeOther(e.target.checked)}
              />
              Include unassigned text (O)
            </label>
          )}
          <small>{boxes.length} boxes · predictions can be wrong</small>
        </div>
      )}
      <div
        className="viewer-canvas"
        ref={surface}
        onPointerDown={(e) => {
          if (e.button !== 0 || !surface.current) return;
          moved.current = false;
          drag.current = {
            x: e.clientX,
            y: e.clientY,
            left: surface.current.scrollLeft,
            top: surface.current.scrollTop,
          };
        }}
        onPointerMove={(e) => {
          if (!drag.current || !surface.current) return;
          const dx = e.clientX - drag.current.x,
            dy = e.clientY - drag.current.y;
          if (Math.abs(dx) + Math.abs(dy) > 6) {
            moved.current = true;
            surface.current.setPointerCapture(e.pointerId);
            surface.current.scrollLeft = drag.current.left - dx;
            surface.current.scrollTop = drag.current.top - dy;
          }
        }}
        onPointerUp={() => {
          drag.current = null;
        }}
        onPointerCancel={() => {
          drag.current = null;
        }}
      >
        {canShow ? (
          <div
            className="receipt-sheet"
            ref={canvas}
            style={{ width: `calc(var(--receipt-width, 86%) * ${zoom})` }}
          >
            <img
              src={url}
              alt="Original receipt. Select an outlined field to review its value."
              draggable={false}
              onError={() => setFailed(true)}
            />
            {showBoxes &&
              receipt.image_width > 0 &&
              boxes.map((b) => (
                <button
                  key={b.id}
                  data-box-id={b.id}
                  data-active={
                    selected === b.id || rawSelected === b.id || (b.raw && sourceIds.includes(b.id))
                  }
                  title={b.name}
                  aria-label={`Select receipt field ${b.name}`}
                  className={
                    'receipt-box ' +
                    (b.other ? 'unassigned ' : '') +
                    (selected === b.id ||
                    rawSelected === b.id ||
                    (b.raw && sourceIds.includes(b.id))
                      ? 'selected'
                      : '')
                  }
                  style={{
                    left: `${(b.box![0] / receipt.image_width) * 100}%`,
                    top: `${(b.box![1] / receipt.image_height) * 100}%`,
                    width: `${((b.box![2] - b.box![0]) / receipt.image_width) * 100}%`,
                    height: `${((b.box![3] - b.box![1]) / receipt.image_height) * 100}%`,
                  }}
                  onClick={() => {
                    if (!moved.current) {
                      if (b.raw) onRawSelect?.(b.id);
                      else onSelect(b.id);
                    }
                  }}
                />
              ))}
          </div>
        ) : (
          <Empty
            title="Original file attached"
            detail="This file needs a converted preview. Open the original to check your entries."
          >
            {original && (
              <a className="button secondary" href={original} download={receipt.file_name}>
                Open original file <ArrowUpRight size={16} />
              </a>
            )}
          </Empty>
        )}
      </div>
      <div className="viewer-toolbar">
        <button
          className="icon-button"
          aria-label="Zoom out"
          disabled={zoom <= 0.6 || !canShow}
          onClick={() => setZoom((z) => Math.max(0.6, z - 0.2))}
        >
          <ZoomOut size={18} />
        </button>
        <button className="zoom-reset" disabled={!canShow} onClick={() => setZoom(1)}>
          {Math.round(zoom * 100)}%
        </button>
        <button
          className="icon-button"
          aria-label="Zoom in"
          disabled={zoom >= 3 || !canShow}
          onClick={() => setZoom((z) => Math.min(3, z + 0.2))}
        >
          <ZoomIn size={18} />
        </button>
        <span className="toolbar-divider" />
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={showBoxes}
            onChange={(e) => setShowBoxes(e.target.checked)}
          />{' '}
          Show fields
        </label>
      </div>
      <p className="viewer-help">Drag to move · Select a box to inspect or use its value</p>
      {original && (
        <a className="original-download text-button" href={original} download={receipt.file_name}>
          Download original file
        </a>
      )}
    </section>
  );
}
export function Counter({
  value,
  label,
  icon,
}: {
  value: string;
  label: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="counter">
      <span className="counter-icon">{icon}</span>
      <div>
        <small>{label}</small>
        <strong>{value}</strong>
      </div>
    </div>
  );
}
export function Toast({ message }: { message: string }) {
  return (
    <div className="toast" role="status">
      <CheckCircle2 size={18} />
      {message}
    </div>
  );
}
export { Minus, Plus };
