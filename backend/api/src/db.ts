import { mkdirSync } from 'node:fs';
import { Injectable, type OnApplicationShutdown } from '@nestjs/common';
import { config } from './config.js';

type Row = Record<string, any>;
interface Driver {
  query(sql: string, params?: unknown[]): Promise<{ rows: Row[] }>;
  exec(sql: string): Promise<unknown>;
  close(): Promise<void>;
}

/** Миграции выполняются по порядку и не редактируются задним числом: новая схема = новый элемент. */
const MIGRATIONS = [
  `CREATE TABLE users (
     id uuid PRIMARY KEY, name text NOT NULL DEFAULT '', grade int, email text UNIQUE, password_hash text,
     assessed_until timestamptz, created_at timestamptz NOT NULL DEFAULT now());
   CREATE TABLE sessions (
     token_hash text PRIMARY KEY, user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
     created_at timestamptz NOT NULL DEFAULT now(), last_used_at timestamptz NOT NULL DEFAULT now());
   CREATE INDEX sessions_user ON sessions(user_id);
   CREATE TABLE solutions (
     id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE, client_id uuid,
     question text NOT NULL, search text NOT NULL, subject text NOT NULL, topic_title text NOT NULL, source text NOT NULL,
     result jsonb NOT NULL, saved boolean NOT NULL DEFAULT false, created_at timestamptz NOT NULL DEFAULT now(),
     UNIQUE (user_id, client_id));
   CREATE INDEX solutions_list ON solutions(user_id, created_at DESC, id DESC);
   CREATE INDEX solutions_saved ON solutions(user_id, created_at DESC) WHERE saved;
   CREATE TABLE solution_cache (key text PRIMARY KEY, result jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now());`,
  'CREATE TABLE ai_usage (day date PRIMARY KEY, n int NOT NULL)',
  'CREATE TABLE quick_usage (user_id uuid PRIMARY KEY, day date NOT NULL, n int NOT NULL)',
  'CREATE TABLE rate (key text PRIMARY KEY, n int NOT NULL, since timestamptz NOT NULL DEFAULT now()); CREATE INDEX rate_since ON rate(since)',
];

async function connect(): Promise<Driver> {
  if (config.databaseUrl) {
    const { default: pg } = await import('pg');
    const pool = new pg.Pool({ connectionString: config.databaseUrl, max: 10 });
    return { query: (s, p) => pool.query(s, p as any[]), exec: (s) => pool.query(s), close: () => pool.end() };
  }
  const { PGlite } = await import('@electric-sql/pglite');
  const memory = config.dataDir === 'memory';
  if (!memory) mkdirSync(config.dataDir, { recursive: true });
  const db = await PGlite.create(memory ? 'memory://' : config.dataDir);
  return { query: (s, p) => db.query<Row>(s, p as any[]), exec: (s) => db.exec(s), close: () => db.close() };
}

@Injectable()
export class Db implements OnApplicationShutdown {
  private constructor(private readonly driver: Driver) {}

  static async create(): Promise<Db> {
    const db = new Db(await connect());
    await db.driver.exec('CREATE TABLE IF NOT EXISTS migrations (id int PRIMARY KEY)');
    const { rows } = await db.driver.query('SELECT coalesce(max(id), 0)::int AS v FROM migrations');
    for (let i = rows[0].v; i < MIGRATIONS.length; i++) {
      try {
        // несколько команд одним запросом — это одна транзакция; номер первым, чтобы второй экземпляр ждал первого
        await db.driver.exec(`INSERT INTO migrations VALUES (${i + 1}); ${MIGRATIONS[i]}`);
      } catch (e) {
        if ((e as { code?: string }).code !== '23505') throw e; // 23505: эту миграцию только что выполнил другой экземпляр
      }
    }
    return db;
  }

  async query<T = Row>(sql: string, params: unknown[] = []): Promise<T[]> {
    return (await this.driver.query(sql, params)).rows as T[];
  }

  async one<T = Row>(sql: string, params: unknown[] = []): Promise<T | undefined> {
    return (await this.query<T>(sql, params))[0];
  }

  /** Счётчик попыток за период. Лежит в базе: на Vercel серверов несколько, и общей памяти у них нет. */
  async hit(key: string, seconds: number): Promise<number> {
    if (Math.random() < 0.01) await this.query("DELETE FROM rate WHERE since < now() - interval '2 days'");
    const r = await this.one<{ n: number }>(
      `INSERT INTO rate (key, n) VALUES ($1, 1) ON CONFLICT (key) DO UPDATE SET
         n = CASE WHEN rate.since < now() - $2::int * interval '1 second' THEN 1 ELSE rate.n + 1 END,
         since = CASE WHEN rate.since < now() - $2::int * interval '1 second' THEN now() ELSE rate.since END RETURNING n`, [key, seconds]);
    return r!.n;
  }

  onApplicationShutdown() {
    return this.driver.close();
  }
}
