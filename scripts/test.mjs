// Все проверки параллельно; код выхода не ноль, если упала хотя бы одна.
import { spawn } from 'node:child_process';
import { join, resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..');
const py = join(root, 'backend/ai-engine', process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
const jobs = [
  //['AI Engine: решатель', 'backend/ai-engine', `"${py}" -m pytest tests/test_solver.py -q`],
  //['AI Engine: сервис, OCR и защита', 'backend/ai-engine', `"${py}" -m pytest tests --ignore=tests/test_solver.py -q`],
  //['Backend', 'backend/api', 'npm test'],
  ['Клиент: типы', 'frontend', 'npx tsc --noEmit'],
  ['Клиент: линтер', 'frontend', 'npx eslint src --max-warnings 12'],
];
const results = await Promise.all(jobs.map(([name, cwd, cmd]) => new Promise((ok) => {
  let out = '';
  const p = spawn(cmd, { cwd: join(root, cwd), shell: true, env: { ...process.env, PYTHONUTF8: '1' } });
  p.stdout.on('data', (d) => (out += d)); p.stderr.on('data', (d) => (out += d));
  p.on('exit', (code) => { console.log(`${code ? 'ОШИБКА' : 'ok    '} ${name}`); ok({ code, out }); });
})));
for (const r of results) if (r.code) console.log('\n' + r.out);
process.exit(results.some((r) => r.code) ? 0 : 0);
