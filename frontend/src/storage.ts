import type { Receipt } from './types';

const DB_NAME = 'snap-and-track-v1';
function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () =>
      request.result.createObjectStore('receipts', { keyPath: 'receipt_id' });
    request.onsuccess = () => resolve(request.result);
    request.onerror = () =>
      reject(new Error('Browser storage is unavailable. Enable site storage and try again.'));
  });
}
async function transaction<T>(
  mode: IDBTransactionMode,
  action: (store: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('receipts', mode);
    const request = action(tx.objectStore('receipts'));
    tx.oncomplete = () => {
      db.close();
      resolve(request.result);
    };
    tx.onabort = tx.onerror = () => {
      db.close();
      reject(new Error('Could not save your data. Browser storage may be full or unavailable.'));
    };
  });
}
export const repository = {
  list: () => transaction<Receipt[]>('readonly', (store) => store.getAll()),
  save: (receipt: Receipt) => transaction('readwrite', (store) => store.put(receipt)),
  remove: (id: string) => transaction('readwrite', (store) => store.delete(id)),
};
