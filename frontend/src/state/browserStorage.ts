/**
 * Small preferences kept in this browser. A browser can block site storage, in which
 * case reading or writing throws; the choice then lasts until the page is closed.
 */
export function recall(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

/** Null forgets the value. */
export function remember(key: string, value: string | null) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // Nothing depends on a preference being stored.
  }
}
