import Constants from 'expo-constants';
import { File } from 'expo-file-system';
import { Platform } from 'react-native';

import { clearToken, getToken, saveToken } from '@/state/session';
import type { CheckResult, Health, Hint, Page, Region, ScreenResult, Session, SolutionCard, Source, Stats, User } from './types';

/** Адрес сервера: переменная сборки или тот же компьютер, с которого запущен Expo. */
function baseUrl(): string {
  if (process.env.EXPO_PUBLIC_API_URL) return process.env.EXPO_PUBLIC_API_URL.replace(/\/$/, '');
  if (Platform.OS === 'web' && typeof location !== 'undefined') return `${location.protocol}//${location.hostname}:4000`;
  const host = Constants.expoConfig?.hostUri?.split(':')[0];
  return `http://${host ?? 'localhost'}:4000`;
}

export class ApiError extends Error {
  constructor(readonly code: string, message: string, readonly status = 0) {
    super(message);
  }
  get retryable() {
    return this.status === 0 || this.status === 429 || this.status >= 500;
  }
}

type Body = object | FormData | undefined;
interface Options { auth?: boolean; timeout?: number; retries?: number; signal?: AbortSignal }

const DEFAULT_TIMEOUT = 20_000;
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function send(method: string, path: string, body: Body, token: string | null, o: Options): Promise<Response> {
  const abort = new AbortController(), limit = o.timeout ?? DEFAULT_TIMEOUT;
  let late = false;
  const timer = setTimeout(() => { late = true; abort.abort(); }, limit);
  const cancel = () => abort.abort();
  o.signal?.addEventListener('abort', cancel);
  if (o.signal?.aborted) cancel();
  try {
    const form = body instanceof FormData;
    return await fetch(`${baseUrl()}/v1${path}`, {
      method,
      signal: abort.signal,
      headers: { ...(token ? { authorization: `Bearer ${token}` } : {}), ...(body && !form ? { 'content-type': 'application/json' } : {}) },
      body: form ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch (e) {
    // долгий запрос сам не повторяем: иначе вместо 90 секунд пользователь ждал бы почти пять минут
    if (late && limit > DEFAULT_TIMEOUT) throw new ApiError('timeout', 'Сервер долго не отвечает. Попробуйте ещё раз.');
    throw e;
  } finally {
    clearTimeout(timer);
    o.signal?.removeEventListener('abort', cancel);
  }
}

async function request<T>(method: string, path: string, body?: Body, o: Options = {}): Promise<T> {
  const retries = o.retries ?? 2;
  let renewed = false;
  for (let attempt = 0; ; attempt++) {
    let res: Response;
    try {
      const token = o.auth === false ? null : await getToken(createGuest);
      res = await send(method, path, body, token, o);
    } catch (e) {
      if (o.signal?.aborted) throw new ApiError('cancelled', 'Отменено.');
      if (e instanceof ApiError) throw e;
      console.warn(`${method} ${path}:`, e);
      if (attempt < retries) {
        await wait(500 * 2 ** attempt);
        continue;
      }
      throw new ApiError('network', 'Нет связи с сервером. Проверьте интернет и попробуйте ещё раз.');
    }
    if (res.status === 204) return undefined as T;
    const data = await res.json().catch(() => null);
    if (res.ok && data) return data as T;
    // истёкшая гостевая сессия: создаём новую и повторяем один раз
    if (res.status === 401 && o.auth !== false && data?.code === 'unauthorized' && !renewed) {
      renewed = true;
      await clearToken();
      continue;
    }
    if ([502, 503, 504].includes(res.status) && attempt < retries) {
      await wait(700 * 2 ** attempt);
      continue;
    }
    throw new ApiError(data?.code ?? 'http', data?.message ?? 'Сервер ответил ошибкой. Попробуйте ещё раз.', res.status);
  }
}

const createGuest = () => request<Session>('POST', '/auth/guest', undefined, { auth: false });

async function imageForm(uri: string): Promise<FormData> {
  const form = new FormData();
  if (Platform.OS === 'web') form.append('image', await (await fetch(uri)).blob(), 'image.jpg');
  // fetch из Expo не умеет { uri }: нужен объект с bytes(), то есть File
  else form.append('image', new File(uri), 'image.jpg');
  return form;
}

export const api = {
  health: () => request<Health>('GET', '/health', undefined, { auth: false, retries: 0 }),
  recognize: async (uri: string, signal?: AbortSignal) =>
    request<{ problems: Region[]; source: string; warnings: string[] }>('POST', '/recognize', await imageForm(uri), { timeout: 90_000, signal }),
  detect: async (uri: string, signal?: AbortSignal) =>
    request<{ regions: Region[] }>('POST', '/detect', await imageForm(uri), { timeout: 30_000, retries: 0, signal }),
  solve: (text: string, source: Source, clientId: string, signal?: AbortSignal) =>
    request<SolutionCard>('POST', '/solve', { text, source, clientId }, { timeout: 90_000, signal }),
  screenFrame: async (uri: string, answers: boolean, pictures: boolean, signal?: AbortSignal) => request<ScreenResult>('POST', `/screen/frame${answers ? `?answers=1${pictures ? '&pictures=1' : ''}` : ''}`, await imageForm(uri), { timeout: answers ? 90_000 : 30_000, retries: 0, signal }),
  hint: (text: string) => request<Hint>('POST', '/training/hint', { text }, { timeout: 60_000 }),
  check: (text: string, answer: string) => request<CheckResult>('POST', '/training/check', { text, answer }, { timeout: 60_000 }),
  list: (p: { q?: string; subject?: string; saved?: boolean; cursor?: string; limit?: number }) => {
    const q = Object.entries(p).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&');
    return request<Page>('GET', `/solutions${q ? `?${q}` : ''}`);
  },
  get: (id: string) => request<SolutionCard>('GET', `/solutions/${id}`),
  setSaved: (id: string, saved: boolean) => request<SolutionCard>('PATCH', `/solutions/${id}`, { saved }),
  remove: (id: string) => request<void>('DELETE', `/solutions/${id}`),
  clearHistory: () => request<void>('DELETE', '/solutions'),
  stats: () => request<Stats>('GET', '/stats'),
  me: () => request<User>('GET', '/me'),
  updateMe: (p: { name?: string; grade?: number | null }) => request<User>('PATCH', '/me', p),
  register: (email: string, password: string) => request<User>('POST', '/auth/register', { email, password }, { retries: 0 }),
  login: async (email: string, password: string) => {
    const s = await request<Session>('POST', '/auth/login', { email, password }, { retries: 0 });
    await saveToken(s.token);
    return s.user;
  },
  logout: async () => {
    await request<void>('POST', '/auth/logout', undefined, { retries: 0 }).catch(() => {});
    await clearToken();
  },
  deleteAccount: async () => {
    await request<void>('DELETE', '/me');
    await clearToken();
  },
};

export const errorText = (e: unknown) => (e instanceof ApiError ? e.message : 'Что-то пошло не так. Попробуйте ещё раз.');
