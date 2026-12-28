import AsyncStorage from '@react-native-async-storage/async-storage';

import { createStore } from './store';

const KEY = 'settings.v1';
const defaults = {
  theme: 'light' as 'light' | 'dark' | 'system',
  haptics: true,
  /** Всегда показывать распознанный текст перед решением */
  reviewFirst: false,
  /** Режим «С экрана»: короткие ответы во всплывающем уведомлении */
  screenAnswers: true,
  /** Режим «С экрана»: отправлять ИИ рисунок из задания. Выключено, пока пользователь сам не разрешит */
  screenPictures: false,
  onboarded: false,
};
export type Settings = typeof defaults;

const store = createStore(defaults);

export const useSettings = store.useValue;
export const getSettings = store.get;

export async function loadSettings() {
  try {
    const raw = await AsyncStorage.getItem(KEY);
    if (raw) store.set({ ...defaults, ...JSON.parse(raw) });
  } catch {
    // повреждённые настройки не должны мешать запуску — остаёмся на значениях по умолчанию
  }
}

export function updateSettings(patch: Partial<Settings>) {
  store.set(patch);
  AsyncStorage.setItem(KEY, JSON.stringify(store.get())).catch(() => {});
}
