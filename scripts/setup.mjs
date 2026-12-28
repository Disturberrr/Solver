// Установка зависимостей всех частей проекта: node scripts/setup.mjs
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..'), win = process.platform === 'win32';
const engine = join(root, 'backend/ai-engine');
const py = join(engine, win ? '.venv/Scripts/python.exe' : '.venv/bin/python');
const run = (cmd, cwd) => {
  console.log(`\n> ${cmd}`);
  const r = spawnSync(cmd, { cwd, shell: true, stdio: 'inherit' });
  if (r.status) process.exit(r.status);
};
if (!existsSync(py)) run(`${win ? 'python' : 'python3'} -m venv .venv`, engine);
run(`"${py}" -m pip install -r requirements.txt`, engine);
for (const app of ['backend/api', 'frontend']) run('npm install', join(root, app));
for (const dir of ['backend/ai-engine', 'backend/api']) if (!existsSync(join(root, dir, '.env'))) copyFileSync(join(root, dir, '.env.example'), join(root, dir, '.env'));
console.log('\nГотово. Запуск: npm run dev');
