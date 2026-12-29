import { createHash, randomUUID } from 'node:crypto';
import { Body, Controller, Delete, Get, HttpCode, Inject, Injectable, Param, Patch, Post, Query, Res, UploadedFile, UseInterceptors } from '@nestjs/common';
import { FileInterceptor } from '@nestjs/platform-express';
import { Throttle } from '@nestjs/throttler';
import type { Response } from 'express';
import { z } from 'zod';
import { UserId } from './auth.js';
import { config } from './config.js';
import { Db } from './db.js';
import { EngineClient, type ScreenResult, type Solution } from './engine.client.js';
import { AppError } from './errors.js';

const CACHE_VERSION = 2; // увеличить, когда меняется формат или логика решений
const heavy = Throttle({ default: { limit: 30, ttl: 60_000 } });
const frames = Throttle({ default: { limit: 60, ttl: 60_000 } });
const Image = () => UseInterceptors(FileInterceptor('image', { limits: { fileSize: 8 * 1024 * 1024, files: 1 } }));

// PostgreSQL не хранит нулевой символ, а он встречается в скопированном тексте
const noNull = (s: string) => s.replaceAll('\0', '');
const text = z.string({ error: 'Введите задание.' }).overwrite(noNull).trim().min(1, 'Введите задание.').max(4000, 'Слишком длинное задание: разбейте его на части.');
const SolveBody = z.object({ text, clientId: z.uuid().optional(), source: z.enum(['camera', 'gallery', 'manual', 'screen']).default('manual') });
const CheckBody = z.object({ text, answer: z.string().overwrite(noNull).trim().min(1, 'Введите ответ.').max(500) });
const ListQuery = z.object({
  q: z.string().overwrite(noNull).trim().max(200).optional(), subject: z.string().max(40).optional(), saved: z.enum(['true', 'false']).optional(),
  cursor: z.string().max(200).optional(), limit: z.coerce.number().int().min(1).max(50).default(20),
});
const Id = z.uuid('Решение не найдено.');

function card(r: any) {
  const s: Solution = r.result;
  return { id: r.id, question: r.question, subject: r.subject, topicTitle: r.topic_title, source: r.source, saved: r.saved, createdAt: new Date(r.created_at).toISOString(), solution: s };
}

@Injectable()
export class SolutionsService {
  constructor(@Inject(Db) private db: Db, @Inject(EngineClient) private engine: EngineClient) {}

  async solve(userId: string, b: z.infer<typeof SolveBody>) {
    if (b.source === 'screen') await this.assertNotAssessed(userId);
    if (b.clientId) { // повтор запроса после обрыва сети не создаёт дубликат
      const old = await this.db.one('SELECT * FROM solutions WHERE user_id = $1 AND client_id = $2', [userId, b.clientId]);
      if (old) return card(old);
    }
    const today = await this.db.one<{ n: number }>(`SELECT count(*)::int AS n FROM solutions WHERE user_id = $1 AND created_at > now() - interval '1 day'`, [userId]);
    if (today!.n >= config.dailyLimit) throw new AppError(429, 'daily_limit', 'Дневной лимит решений исчерпан. Он обновится завтра.');
    const result = await this.cached(userId, b.text);
    const row = await this.db.one(
      `INSERT INTO solutions (id, user_id, client_id, question, search, subject, topic_title, source, result) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
       ON CONFLICT (user_id, client_id) DO UPDATE SET client_id = excluded.client_id RETURNING *`,
      [randomUUID(), userId, b.clientId ?? null, b.text, `${b.text} ${result.topic_title} ${result.short_answer}`.toLowerCase(), result.subject, result.topic_title, b.source, JSON.stringify(result)]);
    return card(row);
  }

  /** Кэшируются только уверенные решения; ключ — хеш текста, данных о пользователе в кэше нет. */
  private async cached(userId: string, question: string): Promise<Solution> {
    const key = createHash('sha256').update(`${CACHE_VERSION}|${question.replace(/\s+/g, ' ')}`).digest('hex');
    const hit = await this.db.one(`SELECT result FROM solution_cache WHERE key = $1 AND created_at > now() - interval '30 days'`, [key]);
    if (hit) return hit.result;
    await this.spend(userId);
    const r = await this.engine.solve(question);
    if (r.verified || r.confidence >= 0.8) {
      await this.db.query('INSERT INTO solution_cache (key, result) VALUES ($1, $2) ON CONFLICT (key) DO UPDATE SET result = excluded.result, created_at = now()', [key, JSON.stringify(r)]);
    }
    return r;
  }

  async list(userId: string, q: z.infer<typeof ListQuery>) {
    const where = ['user_id = $1'], params: unknown[] = [userId];
    const add = (sql: string, ...v: unknown[]) => where.push(sql.replace(/\?/g, () => `$${params.push(v.shift())}`));
    if (q.q) add(`search LIKE ? ESCAPE '!'`, `%${q.q.toLowerCase().replace(/[!%_]/g, '!$&')}%`);
    if (q.subject) add('subject = ?', q.subject);
    if (q.saved === 'true') where.push('saved');
    if (q.cursor) {
      const [at, id] = Buffer.from(q.cursor, 'base64url').toString().split('|');
      if (!Id.safeParse(id).success || Number.isNaN(Date.parse(at))) throw new AppError(400, 'bad_request', 'Некорректный запрос.');
      add('(created_at, id) < (?::timestamptz, ?::uuid)', at, id);
    }
    const rows = await this.db.query(`SELECT *, created_at::text AS at FROM solutions WHERE ${where.join(' AND ')} ORDER BY created_at DESC, id DESC LIMIT ${q.limit + 1}`, params);
    const page = rows.slice(0, q.limit), last = page.at(-1);
    return { items: page.map(card), nextCursor: rows.length > q.limit ? Buffer.from(`${last!.at}|${last!.id}`).toString('base64url') : null };
  }

  async get(userId: string, id: string) {
    const r = await this.db.one('SELECT * FROM solutions WHERE id = $1 AND user_id = $2', [Id.parse(id), userId]);
    if (!r) throw new AppError(404, 'not_found', 'Решение не найдено.');
    return card(r);
  }

  async setSaved(userId: string, id: string, saved: boolean) {
    const r = await this.db.one('UPDATE solutions SET saved = $3 WHERE id = $1 AND user_id = $2 RETURNING *', [Id.parse(id), userId, saved]);
    if (!r) throw new AppError(404, 'not_found', 'Решение не найдено.');
    return card(r);
  }

  async stats(userId: string) {
    const subjects = await this.db.query('SELECT subject, count(*)::int AS count FROM solutions WHERE user_id = $1 GROUP BY subject ORDER BY count DESC', [userId]);
    const t = await this.db.one(`SELECT count(*)::int AS total, count(*) FILTER (WHERE saved)::int AS saved, count(*) FILTER (WHERE created_at > now() - interval '7 days')::int AS week FROM solutions WHERE user_id = $1`, [userId]);
    return { ...t, subjects };
  }

  /** Расход на ИИ за сутки, личный и общий: защищает баланс от одного пользователя и от многих сразу. */
  async spend(userId?: string) {
    // фото, решение, подсказка и проверка — отдельные запросы, поэтому запас больше лимита решений
    if (userId && await this.db.hit(`ai:${userId}`, 86_400) > config.dailyLimit * 3) throw new AppError(429, 'daily_limit', 'Дневной лимит запросов исчерпан. Попробуйте завтра.');
    if (!config.dailyTotal) return;
    const r = await this.db.one<{ n: number }>('INSERT INTO ai_usage (day, n) VALUES (current_date, 1) ON CONFLICT (day) DO UPDATE SET n = ai_usage.n + 1 RETURNING n');
    if (r!.n > config.dailyTotal) throw new AppError(429, 'daily_total', 'Сервер исчерпал дневной лимит запросов. Попробуйте завтра.');
  }

  /** Короткие ответы запрашиваются у ИИ на каждый новый экран, поэтому у них свой дневной счётчик. */
  private async takeQuick(userId: string): Promise<boolean> {
    const r = await this.db.one<{ n: number }>(
      `INSERT INTO quick_usage (user_id, day, n) VALUES ($1, current_date, 1) ON CONFLICT (user_id) DO UPDATE
       SET n = CASE WHEN quick_usage.day = current_date THEN quick_usage.n + 1 ELSE 1 END, day = current_date RETURNING n`, [userId]);
    return r!.n <= config.dailyLimit;
  }

  async screen(userId: string, image: Buffer, answers: boolean, pictures = false, title = '', signal?: AbortSignal): Promise<ScreenResult> {
    if (answers) {
      try {
        await this.assertNotAssessed(userId);
      } catch (e) {
        if (e instanceof AppError) return { status: 'assessed', tasks: [], message: e.message };
        throw e;
      }
    }
    const allowed = answers && await this.takeQuick(userId);
    if (allowed) await this.spend();
    const r = await this.engine.screen(image, allowed, pictures, title, signal);
    if (r.status === 'assessed') await this.db.query(`UPDATE users SET assessed_until = now() + interval '10 minutes' WHERE id = $1`, [userId]);
    if (answers && !allowed && r.status === 'ok') r.message = 'Дневной лимит коротких ответов исчерпан.';
    return r;
  }

  /** После обнаружения контрольной подсказки по экрану закрыты на 10 минут — проверка на сервере, а не в клиенте. */
  async assertNotAssessed(userId: string) {
    if (await this.db.one('SELECT 1 FROM users WHERE id = $1 AND assessed_until > now()', [userId])) {
      throw new AppError(403, 'assessed', 'Похоже, идёт оцениваемая работа. Подсказки по экрану временно отключены.');
    }
  }
}

function need(file?: Express.Multer.File): Buffer {
  if (!file?.buffer?.length) throw new AppError(400, 'no_image', 'Изображение не получено.');
  return file.buffer;
}

@Controller('v1')
export class SolutionsController {
  constructor(@Inject(SolutionsService) private s: SolutionsService, @Inject(EngineClient) private engine: EngineClient, @Inject(Db) private db: Db) {}

  @heavy @Post('recognize') @HttpCode(200) @Image()
  async recognize(@UserId() u: string, @UploadedFile() f: Express.Multer.File) {
    const image = need(f);
    await this.s.spend(u);
    return this.engine.recognize(image);
  }

  @heavy @Post('detect') @HttpCode(200) @Image()
  detect(@UploadedFile() f: Express.Multer.File) { return this.engine.detect(need(f)); }

  @heavy @Post('solve') @HttpCode(200)
  solve(@UserId() u: string, @Body() b: unknown) { return this.s.solve(u, SolveBody.parse(b)); }

  @frames @Post('screen/frame') @HttpCode(200) @Image()
  screen(@UserId() u: string, @UploadedFile() f: Express.Multer.File, @Query('answers') answers?: string, @Query('pictures') pictures?: string, @Body('title') title?: unknown, @Res({ passthrough: true }) res?: Response) {
    // приложение бросило запрос ради свежего экрана — не тратим на старый ни процессор, ни ИИ
    const gone = new AbortController();
    res?.once('close', () => { if (!res.writableFinished) gone.abort(); });
    return this.s.screen(u, need(f), answers === '1', pictures === '1', typeof title === 'string' ? title.slice(0, 300) : '', gone.signal);
  }

  @heavy @Post('training/hint') @HttpCode(200)
  async hint(@UserId() u: string, @Body() b: unknown) {
    const { text: t } = z.object({ text }).parse(b);
    await this.s.assertNotAssessed(u);
    await this.s.spend(u);
    return this.engine.hint(t);
  }

  @heavy @Post('training/check') @HttpCode(200)
  async check(@UserId() u: string, @Body() b: unknown) {
    const { text: t, answer } = CheckBody.parse(b);
    await this.s.assertNotAssessed(u);
    await this.s.spend(u);
    return this.engine.check(t, answer);
  }

  @Get('solutions')
  list(@UserId() u: string, @Query() q: unknown) { return this.s.list(u, ListQuery.parse(q)); }

  @Get('stats')
  stats(@UserId() u: string) { return this.s.stats(u); }

  @Get('solutions/:id')
  get(@UserId() u: string, @Param('id') id: string) { return this.s.get(u, id); }

  @Patch('solutions/:id')
  save(@UserId() u: string, @Param('id') id: string, @Body() b: unknown) { return this.s.setSaved(u, id, z.object({ saved: z.boolean() }).parse(b).saved); }

  @Delete('solutions/:id') @HttpCode(204)
  async remove(@UserId() u: string, @Param('id') id: string) { await this.db.query('DELETE FROM solutions WHERE id = $1 AND user_id = $2', [Id.parse(id), u]); }

  /** Очистка истории не трогает сохранённые решения. */
  @Delete('solutions') @HttpCode(204)
  async clear(@UserId() u: string) { await this.db.query('DELETE FROM solutions WHERE user_id = $1 AND NOT saved', [u]); }
}
