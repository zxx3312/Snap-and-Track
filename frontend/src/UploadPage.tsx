import { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  ArrowUpRight,
  Camera,
  Check,
  FileUp,
  FolderOpen,
  Leaf,
  ReceiptText,
  ShieldCheck,
  Sparkles,
  Upload,
  Wallet,
  X,
} from 'lucide-react';
import { Counter, ReceiptRow } from './components';
import { apiBase, stages } from './api';
import { dateRange, money, summarize } from './domain';
import { makeDemo, samples } from './demo';
import type { Preprocessing, Receipt, Stage, Workspace } from './types';

const samplePreviews = samples.map((_, i) => makeDemo(i));
function RecognitionStatus() {
  const [message, setMessage] = useState('Checking recognition service…');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!apiBase) return;
    const controller = new AbortController();
    fetch(apiBase + '/health', {
      signal: AbortSignal.any([controller.signal, AbortSignal.timeout(5000)]),
    })
      .then(async (response) => {
        if (!response.ok) throw new Error('offline');
        const health = await response.json();
        if (health.status !== 'ok')
          setMessage('Recognition needs setup. ' + (health.problems ?? []).join(' '));
        else
          setMessage(
            health.classifier_mode === 'current'
              ? 'Recognition ready · current categories with brand and receipt context.'
              : 'Recognition ready · earlier classifier. Split categories will need your selection.',
          );
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setMessage(
            'Recognition is offline. Start the backend, then check again. Saved receipts and samples are still available.',
          );
      });
    return () => controller.abort();
  }, [attempt]);
  if (!apiBase) return null;
  return (
    <div className="notice recognition-status" role="status">
      <ShieldCheck size={18} />
      <div>
        <span>{message}</span>
        <button className="text-button" onClick={() => setAttempt((n) => n + 1)}>
          Check again
        </button>
      </div>
    </div>
  );
}
export default function UploadPage({
  receipts,
  workspace,
  onFile,
  onSample,
  onOpen,
  onHistory,
  onInsights,
  processing,
  onCancel,
}: {
  receipts: Receipt[];
  workspace: Workspace;
  onFile: (file: File, preprocessing: Preprocessing) => void;
  onSample: (index: number) => void;
  onOpen: (r: Receipt) => void;
  onHistory: () => void;
  onInsights: () => void;
  processing: { stage: Stage; demo: boolean } | null;
  onCancel: () => void;
}) {
  const file = useRef<HTMLInputElement>(null),
    camera = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [preprocessing, setPreprocessing] = useState<Preprocessing>('original');
  const range = dateRange('month'),
    summary = summarize(receipts, range.start, range.end);
  const recent = [...receipts]
    .sort((a, b) => b.date.localeCompare(a.date) || b.updated_at.localeCompare(a.updated_at))
    .slice(0, 3);
  return (
    <div className="page upload-page">
      <div className="page-intro">
        <div>
          <div className="eyebrow intro-eyebrow">
            <span className="tiny-dot" /> SMALL HABITS. CLEARER PICTURE.
          </div>
          <h1>
            Your receipts,
            <br />
            <span>making sense.</span>
          </h1>
          <p>
            From a quick snap to a little more clarity.
            <br />
            See where your everyday spending goes.
          </p>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="art-orbit" />
          <div className="art-note">
            <div className="art-store">
              <Leaf size={22} />
              <span>THE DAILY MARKET</span>
            </div>
            <span className="art-line wide" />
            <span className="art-line" />
            <div className="art-dashed" />
            <div className="art-item">
              <span>Fresh groceries</span>
              <span>$24.80</span>
            </div>
            <div className="art-item">
              <span>A little treat</span>
              <span>$5.20</span>
            </div>
            <div className="art-dashed" />
            <div className="art-total">
              <span>A clearer picture</span>
              <Check size={19} />
            </div>
          </div>
          <span className="floating-tag">
            <Check size={14} /> A little more organized
          </span>
          <span className="art-spark">✳</span>
        </div>
      </div>
      <RecognitionStatus />
      <div className="upload-grid">
        <section
          className={'upload-zone ' + (dragging ? 'dragging' : '')}
          onDragOver={(e) => {
            e.preventDefault();
            if (!processing) setDragging(true);
          }}
          onDragLeave={(e) => {
            if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragging(false);
          }}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            if (!processing && e.dataTransfer.files[0])
              onFile(e.dataTransfer.files[0], preprocessing);
          }}
        >
          {processing ? (
            <div className="processing" role="status" aria-live="polite">
              <div className="upload-symbol pulsing">
                <ScanIcon />
              </div>
              <h2>{processing.demo ? 'Exploring a sample receipt' : 'Reading your receipt'}</h2>
              <p>
                {processing.demo
                  ? 'Simulated steps · no model is running'
                  : 'The first receipt loads the models and may take a minute. Keep this tab open.'}
              </p>
              <ol className="processing-stages">
                {stages.map((s, i) => {
                  const active = stages.findIndex((x) => x.id === processing.stage);
                  return (
                    <li key={s.id} className={i <= active ? 'active' : ''}>
                      <span>{i < active ? <Check size={13} /> : i + 1}</span>
                      {s.label}
                    </li>
                  );
                })}
              </ol>
              <button className="text-button" onClick={onCancel}>
                <X size={14} /> Cancel waiting
              </button>
            </div>
          ) : (
            <>
              <div className="upload-symbol">
                <Upload size={28} strokeWidth={1.5} />
              </div>
              <h2>A fresh start, one receipt at a time.</h2>
              <p>Drop your receipt here, or choose a file to get started.</p>
              <div className="upload-actions">
                <button className="button primary" onClick={() => file.current?.click()}>
                  <FileUp size={17} /> Upload receipt <ArrowUpRight size={16} />
                </button>
                <button
                  className="button secondary camera-button"
                  onClick={() => camera.current?.click()}
                >
                  <Camera size={17} /> Take a photo
                </button>
              </div>
              <span className="file-support">
                JPG, PNG, HEIC or PDF <span>·</span> Up to 20 MB
              </span>
              {apiBase && (
                <label className="preprocessing-choice">
                  Image preparation
                  <select
                    value={preprocessing}
                    onChange={(e) => setPreprocessing(e.target.value as Preprocessing)}
                  >
                    <option value="original">Original image</option>
                    <option value="contrast">Improve faded text contrast</option>
                    <option value="padded">Add a white margin</option>
                    <option value="upscale">Enlarge a small image</option>
                  </select>
                  <small>Try another option if recognition is poor. Always check the result.</small>
                </label>
              )}
              <div className="upload-footnote">
                <ShieldCheck size={14} />
                {apiBase
                  ? 'Your file is sent to the connected recognition service.'
                  : 'Saved in this browser. Manual entry is available.'}
              </div>
            </>
          )}
          <input
            ref={file}
            type="file"
            className="sr-only"
            accept=".jpg,.jpeg,.png,.heic,.heif,.pdf"
            aria-label="Upload receipt file"
            onChange={(e) => {
              if (e.target.files?.[0]) onFile(e.target.files[0], preprocessing);
              e.target.value = '';
            }}
          />
          <input
            ref={camera}
            type="file"
            className="sr-only"
            accept="image/*"
            capture="environment"
            aria-label="Take receipt photo"
            onChange={(e) => {
              if (e.target.files?.[0]) onFile(e.target.files[0], preprocessing);
              e.target.value = '';
            }}
          />
        </section>
        <section className="sample-panel">
          <div className="eyebrow">
            <Sparkles size={14} /> TAKE A LOOK AROUND
          </div>
          <h2>No receipt handy?</h2>
          <p>Try a sample and see how it all comes together.</p>
          <div className="sample-list">
            {samples.map((sample, i) => (
              <button
                key={sample.id}
                disabled={!!processing}
                className="sample-button"
                onClick={() => onSample(i)}
              >
                <span className="sample-image" style={{ background: sample.color }}>
                  <img src={samplePreviews[i].image_url} alt="" />
                </span>
                <span>
                  <strong>{sample.store}</strong>
                  <small>{sample.tag}</small>
                </span>
                <ArrowUpRight size={17} />
              </button>
            ))}
          </div>
          <span className="sample-disclaimer">
            Synthetic examples. Separate from your receipts.
          </span>
        </section>
      </div>
      <div className="section-title">
        <h2>
          A month at a glance{' '}
          <span>{new Date().toLocaleDateString('en-US', { month: 'long' })}</span>
        </h2>
        <button className="text-button" onClick={onInsights}>
          View insights <ArrowRight size={16} />
        </button>
      </div>
      <div className="counter-strip">
        <Counter
          value={money(summary.total)}
          label="Confirmed spending"
          icon={<Wallet size={20} />}
        />
        <Counter
          value={String(summary.included.length).padStart(2, '0')}
          label="Receipts organized"
          icon={<ReceiptText size={20} />}
        />
        <Counter
          value={String(receipts.filter((r) => !r.confirmed).length).padStart(2, '0')}
          label="Ready for your review"
          icon={<FolderOpen size={20} />}
        />
      </div>
      <div className="section-title recent-title">
        <h2>Recent receipts</h2>
        <button className="text-button" onClick={onHistory}>
          View all receipts <ArrowRight size={16} />
        </button>
      </div>
      <div className="panel recent-list">
        {recent.length ? (
          recent.map((r) => <ReceiptRow key={r.receipt_id} receipt={r} onOpen={() => onOpen(r)} />)
        ) : (
          <div className="inline-empty">
            <ReceiptText size={22} />
            <div>
              <strong>Your next receipt starts the story.</strong>
              <p>Upload a file or explore a sample above.</p>
            </div>
          </div>
        )}
      </div>
      <p className="page-footnote">
        {workspace === 'demo'
          ? 'You’re exploring the sample workspace. All amounts shown are illustrative.'
          : 'Your edited records are saved in this browser. Export them before clearing site data.'}
      </p>
    </div>
  );
}
function ScanIcon() {
  return <ReceiptText size={28} strokeWidth={1.5} />;
}
