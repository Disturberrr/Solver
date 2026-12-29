// Собирает сервер для VPS без ключей, баз и библиотек: builds/solver-server.tgz. На Vercel сервер попадает через GitHub, архив там не нужен.
import { spawnSync } from 'node:child_process';
import { mkdirSync, rmSync } from 'node:fs';
import { join, resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..'), win = process.platform === 'win32', engine = join(root, 'backend/ai-engine');
const run = (cmd, args, cwd = root) => spawnSync(cmd, args, { cwd, encoding: 'utf8' });
const test = run(join(engine, win ? '.venv/Scripts/python.exe' : '.venv/bin/python'), ['-m', 'pytest', 'tests/test_protection.py', '-q', '-W', 'ignore'], engine);
if (test.status !== 0) {
  console.error(`${test.stdout}\nЗащита от списывания не прошла проверку, архив не создан. Исправьте safety.py или base.py.`);
  process.exit(1);
}
const file = 'builds/solver-server.tgz';
mkdirSync(join(root, 'builds'), { recursive: true });
rmSync(join(root, file), { force: true });
const skip = ['.env', '.venv', 'node_modules', '.data', 'dist', '__pycache__', '.pytest_cache', 'backups'].map((n) => `--exclude=${n}`);
const tar = run(win ? 'C:/Windows/System32/tar.exe' : 'tar', ['-czf', file, ...skip, 'backend']);
if (tar.status !== 0) { console.error(tar.stderr); process.exit(1); }
const names = run(win ? 'C:/Windows/System32/tar.exe' : 'tar', ['-tzf', file]).stdout.split(/\r?\n/);
if (names.some((n) => /(^|\/)(\.env|\.data|node_modules|\.venv)(\/|$)/.test(n))) { rmSync(join(root, file)); console.error('В архив попало лишнее, он удалён.'); process.exit(1); }
console.log(`Готово: ${file}, файлов: ${names.filter((n) => n && !n.endsWith('/')).length}`);
