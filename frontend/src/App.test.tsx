// @vitest-environment jsdom
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App';
import { repository } from './storage';

beforeEach(async () => {
  localStorage.clear();
  history.replaceState(null, '', '#/');
  await new Promise<void>((resolve, reject) => {
    const req = indexedDB.deleteDatabase('snap-and-track-v1');
    req.onsuccess = () => resolve();
    req.onerror = () => reject(req.error);
  });
  window.scrollTo = vi.fn();
  HTMLElement.prototype.scrollIntoView = vi.fn();
  HTMLElement.prototype.scrollBy = vi.fn();
  Object.defineProperty(window, 'CSS', {
    configurable: true,
    value: { escape: (value: string) => value.replace(/[^\w-]/g, '\\$&') },
  });
  HTMLDialogElement.prototype.showModal = function () {
    this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function () {
    this.removeAttribute('open');
  };
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('receipt workspace flow', () => {
  it('opens a processed sample at a stable URL that survives reloading', async () => {
    const user = userEvent.setup();
    const app = render(<App />);
    await screen.findByRole('button', { name: /Greenway Market.*Needs review/ });
    await user.click(
      screen.getByRole('button', { name: /Juniper Kitchen\s*A lunch worth keeping/ }),
    );
    expect(await screen.findByText('Simulated steps · no model is running')).toBeTruthy();
    await screen.findByRole('heading', { name: 'Make it yours.' }, { timeout: 4000 });
    const saved = (await repository.list()).find((r) => !r.receipt_id.startsWith('demo-'))!;
    expect(saved.store).toBe('Juniper Kitchen');
    expect(location.hash).toBe(`#/review/${saved.receipt_id}`);
    expect(screen.queryByRole('alert')).toBeNull();
    app.unmount();
    render(<App />);
    await screen.findByRole('heading', { name: 'Make it yours.' });
    expect((screen.getByRole('textbox', { name: 'Store name' }) as HTMLInputElement).value).toBe(
      'Juniper Kitchen',
    );
    expect(screen.queryByRole('alert')).toBeNull();
  });
  it('edits a category, preserves its prediction, confirms, filters history and reloads the saved record', async () => {
    const user = userEvent.setup();
    const app = render(<App />);
    const recent = await screen.findByRole('button', { name: /Greenway Market.*Needs review/ });
    await user.click(recent);
    expect(await screen.findByRole('heading', { name: 'Make it yours.' })).toBeTruthy();
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Category for OAT MILK ORIGINAL' }),
      'N09',
    );
    await user.click(screen.getByRole('button', { name: 'Confirm & save' }));
    expect(await screen.findByRole('heading', { name: 'Everyday, in perspective.' })).toBeTruthy();
    const saved = (await repository.list()).find((r) => r.receipt_id === 'demo-review')!;
    const oat = saved.items.find((i) => i.original_name === 'OAT MILK ORIGINAL')!;
    expect(saved.confirmed).toBe(true);
    expect(oat.final_category).toBe('N09');
    expect(oat.predicted_category).toBe('N05');
    expect(saved.corrections.some((c) => c.field === 'final_category')).toBe(true);
    await user.click(screen.getByRole('button', { name: /Receipt history/ }));
    await user.type(screen.getByRole('textbox', { name: 'Search by store' }), 'Juniper');
    expect(screen.getByText('2 of 6 receipts')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Edit Greenway Market' })).toBeNull();
    app.unmount();
    history.replaceState(null, '', '#/review/demo-review');
    render(<App />);
    const category = await screen.findByRole('combobox', {
      name: 'Category for OAT MILK ORIGINAL',
    });
    expect((category as HTMLSelectElement).value).toBe('N09');
  });
  it('protects unsaved changes and keeps sample receipts out of the personal workspace', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole('button', { name: /Greenway Market.*Needs review/ }));
    await user.clear(screen.getByRole('textbox', { name: 'Store name' }));
    await user.type(screen.getByRole('textbox', { name: 'Store name' }), 'Edited store');
    await user.click(screen.getByRole('button', { name: 'Spending insights' }));
    expect(screen.getByRole('dialog')).toBeTruthy();
    await user.click(screen.getByRole('button', { name: 'Keep editing' }));
    expect((screen.getByRole('textbox', { name: 'Store name' }) as HTMLInputElement).value).toBe(
      'Edited store',
    );
    await user.click(screen.getByRole('button', { name: 'Overview' }));
    await user.click(screen.getByRole('button', { name: 'Discard changes' }));
    await user.selectOptions(screen.getByRole('combobox', { name: 'Workspace' }), 'personal');
    expect(await screen.findByText('Your next receipt starts the story.')).toBeTruthy();
    await user.click(screen.getByRole('button', { name: 'Spending insights' }));
    expect(
      screen.getByRole('heading', { name: 'A little tracking goes a long way.' }),
    ).toBeTruthy();
    const original = (await repository.list()).find((r) => r.receipt_id === 'demo-review')!;
    expect(original.store).toBe('Greenway Market');
  });
  it('rejects unsupported uploads without creating receipts', async () => {
    const user = userEvent.setup({ applyAccept: false });
    render(<App />);
    await screen.findByRole('button', { name: /Greenway Market.*Needs review/ });
    await user.upload(
      screen.getByLabelText('Upload receipt file'),
      new File(['hello'], 'document.txt', { type: 'text/plain' }),
    );
    expect(screen.getByRole('alert').textContent).toContain('Choose a JPG, PNG, HEIC or PDF');
    await waitFor(async () =>
      expect((await repository.list()).filter((r) => r.source !== 'demo')).toHaveLength(0),
    );
  });
});
