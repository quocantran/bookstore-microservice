/**
 * CartContext — manages cart item count globally.
 * - Reads/writes to localStorage so count persists across navigations.
 * - Fetches from API once on login; pages call `refreshCartCount()` after mutations.
 * - No API call on every route change.
 */
import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { cartAPI } from '../api';

const CartContext = createContext({ cartCount: 0, refreshCartCount: () => {}, setCartCount: () => {} });

const STORAGE_KEY = 'cart_count';

function readCached() {
  try { return parseInt(localStorage.getItem(STORAGE_KEY) || '0', 10); }
  catch { return 0; }
}

function writeCached(n) {
  try { localStorage.setItem(STORAGE_KEY, String(n)); }
  catch {}
}

export function CartProvider({ children }) {
  const [cartCount, setCartCountState] = useState(readCached);

  const setCartCount = useCallback((nOrUpdater) => {
    if (typeof nOrUpdater === 'function') {
      // Updater form: setCartCount(prev => prev + 1)
      setCartCountState(prev => {
        const next = Math.max(0, nOrUpdater(prev));
        writeCached(next);
        return next;
      });
    } else {
      const num = Math.max(0, Number(nOrUpdater) || 0);
      setCartCountState(num);
      writeCached(num);
    }
  }, []);

  /** Call this after add / remove / update cart item */
  const refreshCartCount = useCallback(() => {
    cartAPI.get()
      .then(res => {
        const cart = res.data?.cart || {};
        const count = cart.total_quantity ?? cart.total_items ?? 0;
        setCartCount(count);
      })
      .catch(() => {});
  }, [setCartCount]);

  /** Called by AuthContext when user logs in */
  const initCartCount = useCallback(() => {
    refreshCartCount();
  }, [refreshCartCount]);

  /** Called on logout */
  const clearCartCount = useCallback(() => {
    setCartCount(0);
    writeCached(0);
  }, [setCartCount]);

  return (
    <CartContext.Provider value={{ cartCount, setCartCount, refreshCartCount, initCartCount, clearCartCount }}>
      {children}
    </CartContext.Provider>
  );
}

export const useCart = () => useContext(CartContext);
