import assert from 'node:assert/strict';
import { test } from 'node:test';

process.env.PGLITE_DIR = 'memory';
process.env.DATABASE_URL = '';
process.env.DAILY_LIMIT_TOTAL = '2';

test('общий дневной лимит: считает все запросы и закрывается', async () => {
  const { Db } = await import('../src/db.js');
  const { SolutionsService } = await import('../src/solutions.js');
  const db = await Db.create();
  let calls = 0;
  const s = new SolutionsService(db, { screen: async () => { calls++; return { status: 'ok', tasks: [], message: '' }; } } as any);
  const user = '00000000-0000-4000-8000-000000000001';
  await s.screen(user, Buffer.from('x'), true);
  await s.screen(user, Buffer.from('x'), true);
  await assert.rejects(s.screen(user, Buffer.from('x'), true), /дневной лимит/);
  assert.equal(calls, 2);
  await db.onApplicationShutdown();
});

test('короткие ответы: личный лимит хранится в базе и переживает перезапуск', async () => {
  const { Db } = await import('../src/db.js');
  const { SolutionsService } = await import('../src/solutions.js');
  const { config } = await import('../src/config.js');
  config.dailyTotal = 0;
  config.dailyLimit = 2;
  const db = await Db.create(), user = '00000000-0000-4000-8000-000000000002';
  const asked: boolean[] = [];
  const engine = { screen: async (_: Buffer, answers: boolean) => { asked.push(answers); return { status: 'ok', tasks: [], message: '' }; } } as any;
  for (let i = 0; i < 3; i++) await new SolutionsService(db, engine).screen(user, Buffer.from('x'), true);
  assert.deepEqual(asked, [true, true, false]);
  await db.query("UPDATE quick_usage SET day = current_date - 1");
  await new SolutionsService(db, engine).screen(user, Buffer.from('x'), true);
  assert.equal(asked.at(-1), true);
  await db.onApplicationShutdown();
});
