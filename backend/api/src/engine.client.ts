import { Injectable, Logger } from '@nestjs/common';
import { config } from './config.js';
import { AppError } from './errors.js';

export interface Step { title: string; explanation: string; formula: string }
export interface Solution {
  recognized_question: string; question_latex: string; subject: string; topic: string; topic_title: string;
  short_answer: string; answer_latex: string; steps: Step[]; alternatives: string[]; warnings: string[];
  confidence: number; verified: boolean; engine: string;
}
export interface Region { text: string; confidence: number; box: number[] | null }

export interface ScreenResult {
  status: 'ok' | 'private' | 'assessed'; tasks: Region[]; message: string;
  answers?: { number: string; option: string; answer: string }[];
}

/** Единственная точка общения с AI Engine. */
@Injectable()
export class EngineClient {
  private readonly log = new Logger('Engine');

  solve = (text: string) => this.json<Solution>('/solve', { text });
  hint = (text: string) => this.json<Record<string, string>>('/hint', { text });
  check = (text: string, answer: string) => this.json<{ correct: boolean; feedback: string; topic_title: string }>('/check', { text, answer });
  recognize = (image: Buffer) => this.image<{ problems: Region[]; source: string; warnings: string[] }>('/recognize', image);
  detect = (image: Buffer) => this.image<{ regions: Region[] }>('/detect', image);
  screen = (image: Buffer, answers = false, pictures = false, title = '', signal?: AbortSignal) => this.image<ScreenResult>(`/screen${answers ? `?answers=true&pictures=${pictures}` : ''}`, image, title, signal);

  async health(): Promise<{ ok: boolean; provider: string | null; local_ocr: boolean }> {
    try {
      const r = await fetch(config.engineUrl + '/health', { signal: AbortSignal.timeout(15_000) });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return (await r.json()) as any;
    } catch (e) {
      this.log.warn(`/health: ${e} ${(e as { cause?: unknown }).cause ?? ''}`);
      return { ok: false, provider: null, local_ocr: false };
    }
  }

  private json<T>(path: string, body: unknown) {
    return this.call<T>(path, () => ({ body: JSON.stringify(body), headers: { 'content-type': 'application/json' } }));
  }

  private image<T>(path: string, image: Buffer, title = '', signal?: AbortSignal) {
    return this.call<T>(path, () => {
      const form = new FormData();
      form.append('image', new Blob([new Uint8Array(image)]), 'image');
      if (title) form.append('title', title);
      return { body: form, headers: {} };
    }, signal);
  }

  private async call<T>(path: string, init: () => { body: BodyInit; headers: Record<string, string> }, signal?: AbortSignal): Promise<T> {
    for (let attempt = 0; ; attempt++) {
      try {
        const { body, headers } = init();
        const r = await fetch(config.engineUrl + path, {
          method: 'POST', body, headers: { ...headers, 'x-engine-token': config.engineToken }, signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(95_000)]) : AbortSignal.timeout(150_000),
        });
        const data = (await r.json().catch(() => null)) as any;
        if (r.ok && data) return data as T;
        if (data?.code) throw new AppError(r.status, data.code, data.message);
        this.log.error(`${path}: ${r.status}`);
        throw new AppError(502, 'engine_error', 'Модуль решения ответил ошибкой. Попробуйте ещё раз.');
      } catch (e) {
        if (e instanceof AppError) throw e;
        if (signal?.aborted) throw new AppError(499, 'cancelled', 'Запрос отменён.');
        const timeout = e instanceof Error && e.name === 'TimeoutError';
        if (attempt >= 2 || timeout) {
          this.log.error(`${path}: ${e} ${(e as { cause?: unknown }).cause ?? ''}`);
          throw new AppError(503, 'engine_unavailable', 'Модуль решения временно недоступен. Попробуйте чуть позже.');
        }
        await new Promise((ok) => setTimeout(ok, 300 * 2 ** attempt));
      }
    }
  }
}
