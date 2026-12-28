import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

import type { Session } from '@/lib/types';

const KEY = 'solver.token';
let token: string | null = null;
let pending: Promise<string> | null = null;

/** На телефоне токен лежит в Keychain/Keystore; в браузере защищённого хранилища нет, поэтому localStorage. */
const storage = Platform.OS === 'web'
  ? { get: () => AsyncStorage.getItem(KEY), set: (v: string) => AsyncStorage.setItem(KEY, v), del: () => AsyncStorage.removeItem(KEY) }
  : { get: () => SecureStore.getItemAsync(KEY), set: (v: string) => SecureStore.setItemAsync(KEY, v), del: () => SecureStore.deleteItemAsync(KEY) };

export async function saveToken(t: string) {
  token = t;
  await storage.set(t);
}

export async function clearToken() {
  token = null;
  await storage.del();
}

/** Возвращает токен; при первом запуске незаметно создаёт гостевой профиль. */
export function getToken(createGuest: () => Promise<Session>): Promise<string> {
  if (token) return Promise.resolve(token);
  pending ??= (async () => {
    const stored = await storage.get().catch(() => null);
    if (stored) return (token = stored);
    const s = await createGuest();
    await saveToken(s.token);
    return s.token;
  })().finally(() => { pending = null; });
  return pending;
}
