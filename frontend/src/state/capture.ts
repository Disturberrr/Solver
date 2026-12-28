import type { Region, Source } from '@/lib/types';

import { createStore } from './store';

export interface Picture { uri: string; width: number; height: number }
export interface Rect { x: number; y: number; width: number; height: number }

/** Состояние одного прохода «снимок → рамка → распознавание → решение». */
const store = createStore({
  picture: null as Picture | null,
  /** Рамка в долях изображения */
  frame: null as Rect | null,
  source: 'manual' as Source,
  crop: null as Picture | null,
  problems: [] as Region[],
  text: '',
  /** Меняется на каждую попытку и защищает от дублей при повторе запроса */
  attempt: '',
});

export const useCapture = store.useValue;
export const getCapture = store.get;
export const setCapture = store.set;

export function newAttempt(): string {
  const id = 'xxxxxxxx-xxxx-4xxx-8xxx-xxxxxxxxxxxx'.replace(/x/g, () => Math.floor(Math.random() * 16).toString(16));
  store.set({ attempt: id });
  return id;
}
