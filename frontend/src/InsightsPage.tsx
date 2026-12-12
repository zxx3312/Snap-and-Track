import { useMemo, useState } from 'react';
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  ChevronDown,
  ReceiptText,
  Wallet,
} from 'lucide-react';
import { reportingCategories } from './categories';
import { Counter, Empty } from './components';
import { dateRange, displayDate, money, summarize, trendData, validDate } from './domain';
import type { CategoryId, Receipt } from './types';

export default function InsightsPage({
  receipts,
  confirmedDate,
  onOpen,
  onUpload,
}: {
  receipts: Receipt[];
  confirmedDate?: string;
  onOpen: (r: Receipt) => void;
  onUpload: () => void;
}) {
  const month = dateRange('month');
  const dates = receipts
    .filter((r) => r.confirmed && validDate(r.date))
    .map((r) => r.date)
    .sort();
  const allRange = { start: dates[0] ?? month.start, end: dates.at(-1) ?? month.end };
  const initialPreset =
    (confirmedDate && (confirmedDate < month.start || confirmedDate > month.end)) ||
    (dates.length && !dates.some((date) => date >= month.start && date <= month.end))
      ? 'all'
      : 'month';
  const [preset, setPreset] = useState<'week' | 'month' | 'all' | 'custom'>(initialPreset),
    [range, setRange] = useState(initialPreset === 'all' ? allRange : month),
    [selected, setSelected] = useState<CategoryId | ''>(''),
    [interval, setInterval] = useState<'week' | 'month'>('week');
  const summary = useMemo(() => summarize(receipts, range.start, range.end), [receipts, range]);
  const categories = reportingCategories(receipts);
  const amounts = [...summary.amounts].sort((a, b) => b.amount - a.amount),
    top = amounts[0];
  const trend = trendData(receipts, range.start, range.end, interval, selected),
    max = Math.max(1, ...trend.map((d) => d.value));
  const detail = summary.detail.filter(({ item }) => !selected || item.final_category === selected);
  const activeCategory = categories.find((c) => c.id === selected);
  return (
    <div className="page insights-page">
      <div className="section-title page-title">
        <div>
          <div className="eyebrow">THE BIGGER PICTURE</div>
          <h1>Everyday, in perspective.</h1>
          <p>A clearer view of the little things that add up.</p>
        </div>
        <div className="segmented">
          {(['week', 'month', 'all', 'custom'] as const).map((p) => (
            <button
              key={p}
              className={preset === p ? 'active' : ''}
              onClick={() => {
                setPreset(p);
                if (p === 'all') setRange(allRange);
                else if (p !== 'custom') setRange(dateRange(p));
              }}
            >
              {p === 'week'
                ? 'This week'
                : p === 'month'
                  ? 'This month'
                  : p === 'all'
                    ? 'All time'
                    : 'Custom'}
            </button>
          ))}
        </div>
      </div>
      {preset === 'all' && (
        <p className="score-note">
          Showing all confirmed receipts · {displayDate(range.start)} – {displayDate(range.end)}
        </p>
      )}
      {preset === 'custom' && (
        <div className="date-filters">
          <label>
            From
            <input
              aria-label="Insights start date"
              type="date"
              min="2000-01-01"
              max="2100-12-31"
              value={range.start}
              onChange={(e) => setRange((r) => ({ ...r, start: e.target.value }))}
            />
          </label>
          <span>—</span>
          <label>
            To
            <input
              aria-label="Insights end date"
              type="date"
              min="2000-01-01"
              max="2100-12-31"
              value={range.end}
              onChange={(e) => setRange((r) => ({ ...r, end: e.target.value }))}
            />
          </label>
          {(!range.start || !range.end || range.start > range.end) && (
            <span className="error-text">Choose a valid start and end date.</span>
          )}
        </div>
      )}
      <div className="counter-strip insight-counters">
        <Counter
          label="Total spent · including tax & fees"
          value={money(summary.total)}
          icon={<Wallet size={21} />}
        />
        <Counter
          label="Confirmed receipts"
          value={String(summary.included.length).padStart(2, '0')}
          icon={<ReceiptText size={21} />}
        />
        <Counter
          label="Your biggest category · before tax"
          value={top?.amount ? top.name : '—'}
          icon={<BarChart3 size={21} />}
        />
      </div>
      {summary.included.some((r) => r.payment_cents !== undefined) && (
        <p className="score-note">
          Split bills count only your payment. Item and category amounts on those bills are
          estimates based on your share of the bill total.
        </p>
      )}
      {!summary.included.length ? (
        <section className="panel">
          <Empty
            title="A little tracking goes a long way."
            detail="Confirm a receipt in this date range to start seeing your spending patterns."
          >
            <button className="button primary" onClick={onUpload}>
              Add a receipt <ArrowRight size={16} />
            </button>
          </Empty>
        </section>
      ) : (
        <>
          <div className="insights-grid">
            <section className="panel category-chart">
              <div className="panel-heading">
                <div>
                  <h2>Where it went</h2>
                  <p>Item spending · before tax</p>
                </div>
                <span className="tag">
                  12 categories{categories.length > 12 ? ' + earlier labels' : ''}
                </span>
              </div>
              <div className="category-bars">
                {amounts.map((c) => (
                  <button
                    key={c.id}
                    className={'category-bar ' + (selected === c.id ? 'active' : '')}
                    onClick={() => setSelected((v) => (v === c.id ? '' : c.id))}
                    title={c.definition}
                    aria-pressed={selected === c.id}
                  >
                    <span className="bar-label">
                      <i style={{ background: c.color }} />
                      {c.name}
                    </span>
                    <span className="bar-track">
                      <span
                        style={{
                          width: `${top.amount ? (c.amount / top.amount) * 100 : 0}%`,
                          background: c.color,
                        }}
                      />
                    </span>
                    <span className="bar-amount">{money(c.amount)}</span>
                    <span className="bar-percent">
                      {summary.itemTotal ? Math.round((c.amount / summary.itemTotal) * 100) : 0}%
                    </span>
                  </button>
                ))}
              </div>
              <p className="chart-footnote">Select a category to explore its items and trend.</p>
            </section>
            <section className="panel trend-panel">
              <div className="panel-heading">
                <div>
                  <h2>A rhythm to your spending</h2>
                  <p>
                    {selected
                      ? `${activeCategory?.name} · before tax`
                      : 'Receipt totals · including tax & fees'}
                  </p>
                </div>
              </div>
              <div className="trend-controls">
                <select
                  aria-label="Trend category"
                  value={selected}
                  onChange={(e) => setSelected(e.target.value as CategoryId | '')}
                >
                  <option value="">All categories</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Trend interval"
                  value={interval}
                  onChange={(e) => setInterval(e.target.value as 'week' | 'month')}
                >
                  <option value="week">Weekly</option>
                  <option value="month">Monthly</option>
                </select>
              </div>
              <div
                className="trend-chart"
                role="img"
                aria-label={`Spending by ${interval}. ${trend.map((d) => `${d.label}: ${money(d.value)}`).join('. ')}`}
              >
                <div className="trend-grid">
                  {[1, 0.75, 0.5, 0.25, 0].map((f) => (
                    <div key={f}>
                      <span>{money(Math.round(max * f))}</span>
                      <i />
                    </div>
                  ))}
                </div>
                <div className="trend-columns">
                  {trend.map((d) => (
                    <div className="trend-column" key={d.label}>
                      <div className="trend-bar-holder">
                        <div
                          className="trend-bar"
                          title={`${d.label}: ${money(d.value)}`}
                          style={{ height: `${(d.value / max) * 100}%` }}
                        >
                          <span>{money(d.value)}</span>
                        </div>
                      </div>
                      <small>
                        {interval === 'month'
                          ? new Date(d.label + '-01T12:00:00').toLocaleDateString('en-US', {
                              month: 'short',
                            })
                          : new Date(d.label + 'T12:00:00').toLocaleDateString('en-US', {
                              month: 'short',
                              day: 'numeric',
                            })}
                      </small>
                    </div>
                  ))}
                </div>
              </div>
              <div className="trend-note">
                <span className="trend-note-icon">
                  <ReceiptText size={20} />
                </span>
                <div>
                  <strong>Only the receipts you’ve checked.</strong>
                  <p>Drafts stay out of your totals until you confirm them.</p>
                </div>
              </div>
            </section>
          </div>
          <section className="panel detail-panel">
            <div className="panel-heading">
              <div>
                <h2>
                  {activeCategory?.name ?? 'All items'}{' '}
                  <span className="count-pill">{detail.length}</span>
                </h2>
                <p>
                  {displayDate(range.start)} – {displayDate(range.end)}
                </p>
              </div>
              {selected && (
                <button className="text-button" onClick={() => setSelected('')}>
                  Clear filter
                </button>
              )}
            </div>
            {detail.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Item</th>
                      <th>Category</th>
                      <th>Receipt</th>
                      <th>Date</th>
                      <th className="align-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.map(({ receipt: r, item: i, amount }) => (
                      <tr key={r.receipt_id + i.item_id}>
                        <td>{i.name}</td>
                        <td>
                          <span
                            className="category-pill"
                            style={{
                              background:
                                categories.find((c) => c.id === i.final_category)?.color + '20',
                            }}
                          >
                            {categories.find((c) => c.id === i.final_category)?.name}
                          </span>
                        </td>
                        <td>
                          <button className="text-button" onClick={() => onOpen(r)}>
                            {r.store || 'Unknown store'}
                            <ArrowUpRight size={14} />
                          </button>
                        </td>
                        <td className="muted">{displayDate(r.date)}</td>
                        <td className="align-right strong">
                          {r.payment_cents !== undefined && <small className="muted">Est. </small>}
                          {money(amount)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty
                title="Nothing in this category yet."
                detail="Choose another category to see its items."
              />
            )}
          </section>
        </>
      )}
      <p className="page-footnote">
        Totals use confirmed receipts. Category amounts use item prices and your final categories;
        tax, tips, fees and receipt-level discounts are not allocated to categories.
      </p>
    </div>
  );
}
