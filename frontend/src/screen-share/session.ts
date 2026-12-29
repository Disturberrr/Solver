import { api, ApiError, errorText } from '@/lib/api';
import type { QuickAnswer, Region } from '@/lib/types';
import { getSettings, updateSettings } from '@/state/settings';
import { createStore } from '@/state/store';
import { screenSource } from './source';

type Status = 'off' | 'starting' | 'looking' | 'analyzing' | 'found' | 'empty' | 'private' | 'assessed' | 'error';
const store = createStore({ active: false, status: 'off' as Status, message: '', tasks: [] as Region[], answers: [] as string[] });

export const useScreenSession = store.useValue;
const STUCK_MS = 40_000, RETRY_MS = 15_000, MAX_SKIPS = 2;
let busy = false, queued = '', shown = '', startedAt = 0, skips = 0;
let current: AbortController | null = null;

/** Таймеры в фоне стоят, поэтому зависший запрос сбрасываем по сигналу сервиса захвата. */
function beat() {
  if (!busy) { // после ошибки пробуем снова сами: сервер мог перезапуститься
    if (store.get().active && store.get().status === 'error' && Date.now() - startedAt > RETRY_MS) screenSource.captureNow();
    return;
  }
  if (Date.now() - startedAt < STUCK_MS) return;
  startedAt = Date.now();
  current?.abort();
}

/** «1) Б: 12» — номер, вариант и сам ответ в одну строку. */
function line(a: QuickAnswer, i: number, all: QuickAnswer[]) {
  const n = (a.number || (all.length > 1 ? String(i + 1) : '')).replace(/[).:\s]+$/, ''), option = a.option.replace(/[).:\s]+$/, '').toUpperCase();
  return `${n ? `${n}) ` : ''}${[option, a.answer].filter(Boolean).join(': ')}`;
}

/** Уведомление всплывает заново, только когда ответы изменились. */
function showAnswers(lines: string[]) {
  store.set({ answers: lines });
  const key = lines.join('\n');
  if (key === shown) return;
  shown = key;
  screenSource.answer(lines.length ? { title: lines[0], body: lines.slice(1).join('\n') } : null);
}

export function setScreenAnswers(on: boolean) {
  updateSettings({ screenAnswers: on });
  if (!on) showAnswers([]);
  else if (store.get().active) analyzeNow();
}

export function setScreenPictures(on: boolean) {
  updateSettings({ screenPictures: on });
  if (on && store.get().active) analyzeNow();
}

/** Показ остановлен: недосланный кадр отменяется и не попадёт в следующий показ. */
function stop() {
  store.set({ active: false, status: 'off', message: '', tasks: [], answers: [] });
  current?.abort();
}

export async function startSession() {
  shown = '';
  skips = 0;
  store.set({ status: 'starting', message: '', tasks: [], answers: [] });
  try {
    const ok = await screenSource.start({ frame: analyze, beat, stop });
    store.set(ok ? { active: true, status: 'looking' } : { status: 'off', message: 'Доступ к экрану не предоставлен.' });
  } catch {
    store.set({ status: 'off', message: 'Не удалось начать демонстрацию. Попробуйте ещё раз или импортируйте скриншот.' });
  }
}

export const stopSession = () => screenSource.stop();
export function analyzeNow() {
  shown = ''; // по просьбе пользователя тот же ответ всплывает снова
  store.set({ status: 'analyzing' });
  screenSource.captureNow();
  // кадр мог не прийти (например, окно свёрнуто) — не оставляем индикатор крутиться вечно
  setTimeout(() => { if (!busy && store.get().status === 'analyzing') store.set({ status: 'looking' }); }, 6000);
}

/** Кадры идут строго по одному; если пришло несколько, анализируется самый свежий. */
async function analyze(uri: string) {
  if (busy) {
    if (queued) screenSource.release(queued);
    queued = uri;
    // экран уже другой: прежний ответ не нужен. Но если экран меняется постоянно, даём запросу закончиться
    if (skips < MAX_SKIPS) { skips++; current?.abort(); }
    return;
  }
  busy = true;
  startedAt = Date.now();
  current = new AbortController();
  store.set({ status: 'analyzing' });
  screenSource.notify('Экран изменился', 'Читаем задания…');
  try {
    const r = await api.screenFrame(uri, getSettings().screenAnswers, getSettings().screenPictures, current.signal);
    skips = 0;
    if (!store.get().active) return;
    if (r.status !== 'ok') {
      store.set({ status: r.status, message: r.message, tasks: [] });
      showAnswers([]);
      screenSource.notify(r.status === 'assessed' ? 'Подсказки отключены' : 'Кадр пропущен', r.message);
      return;
    }
    const answers = getSettings().screenAnswers ? (r.answers ?? []).map(line) : [];
    store.set({ status: r.tasks.length || answers.length ? 'found' : 'empty', message: r.message, tasks: r.tasks });
    showAnswers(answers);
    if (answers.length) screenSource.notify(answers.length > 1 ? `Готово, ответов: ${answers.length}` : 'Ответ готов', 'Следим за экраном');
    else if (r.message) screenSource.notify('Нет коротких ответов', r.message);
    else if (!r.tasks.length) screenSource.notify('Заданий на экране нет', 'Откройте задание, ответ придёт сам');
    else screenSource.notify(r.tasks.length > 1 ? `Найдено заданий: ${r.tasks.length}` : 'Найдено задание', r.tasks[0].text);
  } catch (e) {
    if (store.get().active && !queued) { // если ждёт новый кадр, отмена прежнего — не ошибка
      const message = e instanceof ApiError && e.code === 'cancelled' ? 'Сервер долго не отвечал. Нажмите «Обновить».' : errorText(e);
      store.set({ status: 'error', message });
      screenSource.notify('Не удалось проверить экран', message);
    }
  } finally {
    screenSource.release(uri);
    busy = false;
    const next = queued;
    queued = '';
    if (next) { if (store.get().active) analyze(next); else screenSource.release(next); }
  }
}
