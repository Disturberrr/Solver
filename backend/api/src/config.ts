import { existsSync } from 'node:fs';

if (existsSync('.env')) process.loadEnvFile('.env');

const env = process.env;

export const config = {
  port: Number(env.PORT ?? 4000),
  production: env.NODE_ENV === 'production',
  databaseUrl: env.DATABASE_URL || '',
  dataDir: env.PGLITE_DIR || '.data/pg',
  engineUrl: (env.ENGINE_URL || 'http://127.0.0.1:8000').replace(/\/$/, ''),
  engineToken: env.ENGINE_TOKEN || '',
  // на Vercel адрес проекта приходит сам
  corsOrigins: (env.CORS_ORIGINS || (env.VERCEL_PROJECT_PRODUCTION_URL ? `https://${env.VERCEL_PROJECT_PRODUCTION_URL}` : '')).split(',').map((s) => s.trim()).filter(Boolean),
  dailyLimit: Number(env.DAILY_LIMIT || 300),
  /** Сколько запросов к ИИ в сутки разрешено всем пользователям вместе; 0 — без ограничения. Без настройки рабочий сервер ограничен, чтобы чужие запросы не съели баланс */
  dailyTotal: Number(env.DAILY_LIMIT_TOTAL || (env.NODE_ENV === 'production' ? 3000 : 0)),
  trustProxy: Number(env.TRUST_PROXY || 0),
};

export function assertProductionConfig() {
  if (!config.production) return;
  const missing = [!config.databaseUrl && 'DATABASE_URL', !config.engineToken && 'ENGINE_TOKEN', !config.corsOrigins.length && 'CORS_ORIGINS'].filter(Boolean);
  if (missing.length) throw new Error(`Для production не заданы: ${missing.join(', ')}`);
}
