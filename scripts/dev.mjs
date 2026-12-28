// Запускает AI Engine, backend и клиент одной командой. Аргументы: engine | api | web | app
import { spawn, spawnSync } from 'node:child_process';
import { join, resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..'), win = process.platform === 'win32';
const py = join(root, 'backend/ai-engine', win ? '.venv/Scripts/python.exe' : '.venv/bin/python');
const parts = {
  engine: { cwd: 'backend/ai-engine', cmd: `"${py}" -m uvicorn app.main:app --host 127.0.0.1 --port 8000` },
  api: { cwd: 'backend/api', cmd: 'npm run dev' },
  key: { cwd: 'backend/ai-engine', cmd: `"${py}" set_key.py && "${py}" check_ai.py`, tty: true },
  check: { cwd: 'backend/ai-engine', cmd: `"${py}" check_ai.py` },
  web: { cwd: 'frontend', cmd: 'npx expo start --web --port 8081' },
  app: { cwd: 'frontend', cmd: 'npx expo start --port 8081' },
};
const names = process.argv.slice(2).length ? process.argv.slice(2) : ['engine', 'api', 'app'];
const kids = names.map((n) => spawn(parts[n].cmd, { cwd: join(root, parts[n].cwd), shell: true, stdio: n === 'app' || parts[n].tty ? 'inherit' : ['ignore', 'inherit', 'inherit'], env: { ...process.env, PYTHONUTF8: '1' } }));
const stop = () => { for (const k of kids) if (k.exitCode === null) { if (win) spawnSync('taskkill', ['/pid', String(k.pid), '/t', '/f']); else k.kill(); } process.exit(); };
process.on('SIGINT', stop).on('SIGTERM', stop);
kids.forEach((k, i) => k.on('exit', (c) => { console.error(`${names[i]} остановлен (код ${c})`); stop(); }));
