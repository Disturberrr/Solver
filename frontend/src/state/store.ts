import { useSyncExternalStore } from 'react';

/** Маленькое внешнее хранилище: достаточно для настроек, сессии и текущего снимка. */
export function createStore<T extends object>(initial: T) {
  let state = initial;
  const subs = new Set<() => void>();
  const get = () => state;
  return {
    get,
    set(patch: Partial<T>) {
      state = { ...state, ...patch };
      subs.forEach((f) => f());
    },
    subscribe(f: () => void) {
      subs.add(f);
      return () => void subs.delete(f);
    },
    useValue: () => useSyncExternalStore((f) => { subs.add(f); return () => void subs.delete(f); }, get, get),
  };
}
