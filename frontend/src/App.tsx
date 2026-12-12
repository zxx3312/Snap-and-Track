import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  BarChart3,
  Check,
  ChevronDown,
  CircleHelp,
  History,
  LayoutGrid,
  Leaf,
  Menu,
  Plus,
  ReceiptText,
  Sparkles,
  X,
} from 'lucide-react';
import { apiBase, recognize, stages } from './api';
import { Dialog, Empty, Toast } from './components';
import { makeDemo, starterDemos } from './demo';
import { blankReceipt } from './domain';
import HistoryPage from './HistoryPage';
import InsightsPage from './InsightsPage';
import ReviewPage from './ReviewPage';
import { repository } from './storage';
import type { Receipt, Stage, Workspace } from './types';
import UploadPage from './UploadPage';

const getPage = () => location.hash.slice(1) || '/';
const readPreference = () => {
  try {
    return localStorage.getItem('snap-workspace') === 'personal' ? 'personal' : 'demo';
  } catch {
    return 'demo';
  }
};
export default function App() {
  const [page, setPage] = useState(getPage),
    [confirmedDate, setConfirmedDate] = useState(''),
    [workspace, setWorkspace] = useState<Workspace>(readPreference),
    [receipts, setReceipts] = useState<Receipt[]>([]),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(''),
    [toast, setToast] = useState(''),
    [mobileNav, setMobileNav] = useState(false),
    [help, setHelp] = useState(false),
    [dirty, setDirty] = useState(false),
    [pending, setPending] = useState<(() => void) | null>(null),
    [processing, setProcessing] = useState<{ stage: Stage; demo: boolean } | null>(null);
  const abort = useRef<AbortController | null>(null),
    loadingRef = useRef(false),
    toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const setIsDirty = useCallback((value: boolean) => setDirty(value), []);
  useEffect(() => {
    if (loadingRef.current) return;
    loadingRef.current = true;
    (async () => {
      try {
        let records = await repository.list();
        let seeded = false;
        try {
          seeded = localStorage.getItem('snap-demo-seeded') === 'yes';
        } catch {
          /* Samples remain usable without preferences. */
        }
        if (!seeded && !records.some((r) => r.source === 'demo')) {
          const samples = starterDemos();
          for (const r of samples) await repository.save(r);
          records = [...records, ...samples];
        }
        try {
          localStorage.setItem('snap-demo-seeded', 'yes');
        } catch {
          /* IndexedDB is the data store. */
        }
        setReceipts(records);
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Could not load receipts.');
      } finally {
        setLoading(false);
      }
    })();
  }, []);
  function setMode(mode: Workspace) {
    setWorkspace(mode);
    try {
      localStorage.setItem('snap-workspace', mode);
    } catch {
      /* Preference is optional. */
    }
  }
  function navigate(next: string) {
    if (next !== '/insights') setConfirmedDate('');
    // Internal navigation has already passed its guard. pushState does not emit
    // hashchange, so an older render cannot mistake completion for a user exit.
    if (location.hash !== `#${next}`) history.pushState(null, '', `#${next}`);
    setPage(next);
    setMobileNav(false);
    window.scrollTo({ top: 0, behavior: 'instant' });
  }
  function guard(action: () => void) {
    if (processing) {
      setError('Cancel the current processing step before leaving this page.');
      return;
    }
    if (dirty) setPending(() => action);
    else action();
  }
  const go = (next: string) => guard(() => navigate(next));
  useEffect(() => {
    const changed = () => {
      const next = getPage();
      if (next === page) return;
      if (dirty || processing) {
        history.replaceState(null, '', `#${page}`);
        if (dirty) setPending(() => () => navigate(next));
        else setError('Cancel the current processing step before leaving this page.');
      } else {
        setPage(next);
        window.scrollTo(0, 0);
      }
    };
    window.addEventListener('hashchange', changed);
    window.addEventListener('popstate', changed);
    return () => {
      window.removeEventListener('hashchange', changed);
      window.removeEventListener('popstate', changed);
    };
  }, [page, dirty, processing]);
  useEffect(() => {
    const leave = (e: BeforeUnloadEvent) => {
      if (dirty) {
        e.preventDefault();
      }
    };
    window.addEventListener('beforeunload', leave);
    return () => window.removeEventListener('beforeunload', leave);
  }, [dirty]);
  useEffect(
    () => () => {
      abort.current?.abort();
      if (toastTimer.current) clearTimeout(toastTimer.current);
    },
    [],
  );
  function notify(message: string) {
    setToast(message);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(''), 4500);
  }
  async function store(r: Receipt) {
    await repository.save(r);
    setReceipts((all) => [...all.filter((x) => x.receipt_id !== r.receipt_id), r]);
  }
  async function save(r: Receipt, confirmed: boolean) {
    await store(r);
    setDirty(false);
    notify(
      confirmed
        ? 'Receipt confirmed. Your insights are up to date.'
        : 'Draft saved in this browser.',
    );
    if (confirmed) {
      setConfirmedDate(r.date);
      navigate('/insights');
    }
  }
  async function remove(id: string) {
    await repository.remove(id);
    setReceipts((all) => all.filter((r) => r.receipt_id !== id));
    notify('Receipt deleted.');
  }
  function open(r: Receipt) {
    guard(() => {
      setMode(r.source === 'demo' ? 'demo' : 'personal');
      navigate('/review/' + encodeURIComponent(r.receipt_id));
    });
  }
  async function chooseSample(index: number) {
    if (abort.current) return;
    setError('');
    const controller = new AbortController();
    abort.current = controller;
    setProcessing({ stage: 'ocr', demo: true });
    try {
      for (const stage of stages) {
        controller.signal.throwIfAborted();
        setProcessing({ stage: stage.id, demo: true });
        await new Promise<void>((resolve) => setTimeout(resolve, 450));
      }
      controller.signal.throwIfAborted();
      const r = makeDemo(index);
      await store(r);
      setMode('demo');
      navigate('/review/' + r.receipt_id);
    } catch (e) {
      if (!controller.signal.aborted)
        setError(e instanceof Error ? e.message : 'Could not open the sample.');
    } finally {
      abort.current = null;
      setProcessing(null);
    }
  }
  async function upload(file: File, preprocessing: import('./types').Preprocessing = 'original') {
    if (abort.current) return;
    setError('');
    if (!/\.(jpe?g|png|heic|heif|pdf)$/i.test(file.name)) {
      setError('Choose a JPG, PNG, HEIC or PDF file.');
      return;
    }
    if (file.size === 0 || file.size > 20 * 1024 * 1024) {
      setError('Choose a non-empty file smaller than 20 MB.');
      return;
    }
    const controller = new AbortController();
    abort.current = controller;
    try {
      let receipt: Receipt;
      if (apiBase) {
        setProcessing({ stage: 'ocr', demo: false });
        receipt = await recognize(
          file,
          (stage) => setProcessing({ stage, demo: false }),
          controller.signal,
          preprocessing,
        );
      } else {
        receipt = blankReceipt(file);
        if (/\.(jpe?g|png)$/i.test(file.name)) {
          receipt.file_type = /\.png$/i.test(file.name) ? 'image/png' : 'image/jpeg';
          const u = URL.createObjectURL(file);
          try {
            const image = new Image();
            image.src = u;
            await image.decode();
            receipt.image_width = image.naturalWidth;
            receipt.image_height = image.naturalHeight;
          } catch {
            throw new Error('This image could not be opened. Choose a valid JPG or PNG.');
          } finally {
            URL.revokeObjectURL(u);
          }
        }
      }
      controller.signal.throwIfAborted();
      await store(receipt);
      setMode('personal');
      navigate('/review/' + encodeURIComponent(receipt.receipt_id));
    } catch (e) {
      if (!controller.signal.aborted)
        setError(
          e instanceof Error && e.name === 'TimeoutError'
            ? 'Recognition took longer than five minutes. Try again or check the service.'
            : e instanceof Error
              ? e.message
              : 'Could not process this file. Please try again.',
        );
    } finally {
      abort.current = null;
      setProcessing(null);
    }
  }
  const visible = receipts.filter((r) =>
    workspace === 'demo' ? r.source === 'demo' : r.source !== 'demo',
  );
  const receiptId = page.startsWith('/review/') ? page.slice('/review/'.length) : '';
  const activeReceipt = receipts.find((r) => encodeURIComponent(r.receipt_id) === receiptId);
  const nav = [
    { path: '/', label: 'Overview', icon: LayoutGrid },
    { path: '/insights', label: 'Spending insights', icon: BarChart3 },
    { path: '/history', label: 'Receipt history', icon: History },
  ];
  return (
    <div className="app-shell">
      <a
        className="skip-link"
        href="#main"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById('main')?.focus();
        }}
      >
        Skip to content
      </a>
      {mobileNav && (
        <button
          className="nav-scrim"
          aria-label="Close navigation"
          onClick={() => setMobileNav(false)}
        />
      )}
      <aside className={'sidebar ' + (mobileNav ? 'is-open' : '')}>
        <button className="brand" onClick={() => go('/')} aria-label="Snap and Track home">
          <span className="brand-icon">
            <ReceiptText size={25} strokeWidth={1.5} />
          </span>
          <span>
            snap<span className="brand-amp">&</span>track
            <span className="brand-caption">A LITTLE MORE CLARITY</span>
          </span>
        </button>
        <div className="workspace-switch">
          <span className="workspace-avatar">
            {workspace === 'demo' ? <Sparkles size={18} /> : <Leaf size={18} />}
          </span>
          <label>
            <small>YOUR WORKSPACE</small>
            <select
              aria-label="Workspace"
              value={workspace}
              onChange={(e) => {
                const mode = e.target.value as Workspace;
                guard(() => {
                  setMode(mode);
                  navigate('/');
                });
              }}
            >
              <option value="demo">Sample workspace</option>
              <option value="personal">My receipts</option>
            </select>
          </label>
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {nav.map((n) => (
            <button
              key={n.path}
              className={
                'nav-item ' +
                (page === n.path || (n.path === '/history' && receiptId) ? 'active' : '')
              }
              onClick={() => go(n.path)}
            >
              <n.icon size={18} strokeWidth={1.6} />
              {n.label}
              {n.path === '/history' && <span className="nav-count">{visible.length}</span>}
            </button>
          ))}
        </nav>
        <button className="sidebar-add" onClick={() => go('/')}>
          <Plus size={17} /> New receipt
        </button>
        <div className="sidebar-bottom">
          <div className="sidebar-tip">
            <span className="tip-icon">
              <Leaf size={20} />
            </span>
            <h3>
              Little habits.
              <br />A clearer everyday.
            </h3>
            <p>A few minutes of tracking can tell you a lot.</p>
            <span className="tip-line" />
          </div>
          <button className="help-button" onClick={() => setHelp(true)}>
            <CircleHelp size={17} /> A little help <ArrowRight size={15} />
          </button>
          <div className="local-status">
            <span /> Saved on this device
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="icon-button menu-toggle"
              aria-label="Open navigation"
              onClick={() => setMobileNav(true)}
            >
              <Menu size={21} />
            </button>
            <span>Workspace</span>
            <span className="breadcrumb-slash">/</span>
            <strong>
              {receiptId
                ? 'Review receipt'
                : page === '/insights'
                  ? 'Spending insights'
                  : page === '/history'
                    ? 'Receipt history'
                    : 'Overview'}
            </strong>
          </div>
          <div className="topbar-right">
            <span className="today">
              {new Date().toLocaleDateString('en-US', {
                weekday: 'short',
                month: 'short',
                day: 'numeric',
              })}
            </span>
            <span className="profile-badge">{workspace === 'demo' ? 'S' : 'M'}</span>
          </div>
        </header>
        {workspace === 'demo' && (
          <div className="demo-banner">
            <span>
              <Sparkles size={14} /> A space to explore. You’re viewing synthetic sample receipts.
            </span>
            <button
              onClick={() =>
                guard(() => {
                  setMode('personal');
                  navigate('/');
                })
              }
            >
              Go to my receipts <ArrowRight size={14} />
            </button>
          </div>
        )}
        <main id="main" tabIndex={-1}>
          {error && (
            <div className="global-error" role="alert">
              <span>{error}</span>
              <button
                className="icon-button"
                aria-label="Dismiss error"
                onClick={() => setError('')}
              >
                <X size={18} />
              </button>
            </div>
          )}
          {loading ? (
            <Empty title="Getting things organized…" detail="Loading your saved receipts." />
          ) : receiptId ? (
            activeReceipt ? (
              <ReviewPage
                key={activeReceipt.receipt_id}
                receipt={activeReceipt}
                onSave={save}
                onBack={() => go('/history')}
                onDirty={setIsDirty}
                onReprocess={
                  apiBase && activeReceipt.file_blob && activeReceipt.source !== 'demo'
                    ? (preparation) =>
                        guard(() => {
                          const file = new File(
                            [activeReceipt.file_blob!],
                            activeReceipt.file_name,
                            { type: activeReceipt.file_type },
                          );
                          navigate('/');
                          void upload(file, preparation);
                        })
                    : undefined
                }
              />
            ) : (
              <Empty
                title="We couldn’t find this receipt."
                detail="It may have been deleted or saved in another browser."
              >
                <button className="button primary" onClick={() => go('/history')}>
                  Back to history
                </button>
              </Empty>
            )
          ) : page === '/insights' ? (
            <InsightsPage
              receipts={visible}
              confirmedDate={confirmedDate}
              onOpen={open}
              onUpload={() => go('/')}
            />
          ) : page === '/history' ? (
            <HistoryPage
              receipts={visible}
              onOpen={open}
              onDelete={remove}
              onUpload={() => go('/')}
            />
          ) : (
            <UploadPage
              receipts={visible}
              workspace={workspace}
              onFile={upload}
              onSample={chooseSample}
              onOpen={open}
              onHistory={() => go('/history')}
              onInsights={() => go('/insights')}
              processing={processing}
              onCancel={() => {
                abort.current?.abort();
              }}
            />
          )}
        </main>
        <footer className="app-footer">
          <span>snap&track</span>
          <span>A little more mindful, one receipt at a time.</span>
          <span>CS 441 · 2026</span>
        </footer>
      </div>
      {toast && <Toast message={toast} />}{' '}
      {pending && (
        <Dialog title="Keep your changes?" onClose={() => setPending(null)}>
          <p>
            You have edits that haven’t been saved. Stay to save them, or leave and discard these
            changes.
          </p>
          <div className="dialog-actions">
            <button className="button secondary" onClick={() => setPending(null)}>
              Keep editing
            </button>
            <button
              className="button destructive"
              onClick={() => {
                setDirty(false);
                pending();
                setPending(null);
              }}
            >
              Discard changes
            </button>
          </div>
        </Dialog>
      )}
      {help && (
        <Dialog title="A little help getting started" onClose={() => setHelp(false)}>
          <ol className="help-steps">
            <li>
              <strong>Add a receipt.</strong> Choose a file or explore one of three synthetic
              samples.
            </li>
            <li>
              <strong>Make it yours.</strong> Check the original, edit the details and choose each
              item’s category. Yellow rows need a closer look.
            </li>
            <li>
              <strong>Confirm and track.</strong> Save a draft for later, or confirm it to add it to
              your spending insights.
            </li>
          </ol>
          <p>
            Your edited records are saved in this browser. Export CSV from History before clearing
            site data. Samples stay separate from your own receipts.
            {apiBase &&
              ' The recognition service also retains uploaded files and original predictions.'}
          </p>
          <button className="button primary" onClick={() => setHelp(false)}>
            Got it <Check size={16} />
          </button>
        </Dialog>
      )}
    </div>
  );
}
