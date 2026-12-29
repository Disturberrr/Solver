import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { createServer } from 'node:http';
import { after, before, test } from 'node:test';

process.env.PGLITE_DIR = 'memory';
process.env.DATABASE_URL = '';
process.env.DAILY_LIMIT = '8';
let hang = false, dropped = false, lastBody = '', base = '', solves = 0, screenStatus = 'ok', failNext = 0;
const engine = createServer((req, res) => {
  const chunks: Buffer[] = [];
  req.on('data', (c) => chunks.push(c)).on('end', () => {
    lastBody = Buffer.concat(chunks).toString('latin1');
    if (hang) return void res.once('close', () => { dropped = true; });
    if (failNext-- > 0) return void req.socket.destroy();
    const send = (c: number, b: unknown) => res.writeHead(c, { 'content-type': 'application/json' }).end(JSON.stringify(b));
    if (req.url === '/health') return send(200, { ok: true, provider: null, local_ocr: true });
    if (req.url === '/screen') return send(200, { status: screenStatus, tasks: [], message: '' });
    if (req.url === '/hint') return send(200, { idea: 'i' });
    if (req.url === '/recognize') return send(200, { problems: [{ text: '2+2', confidence: 1, box: null }], source: 'local', warnings: [] });
    const { text } = JSON.parse(Buffer.concat(chunks).toString());
    if (text === 'слова') return send(422, { code: 'needs_ai', message: 'нужен ИИ' });
    solves++;
    send(200, { recognized_question: text, subject: text.includes('H2') ? 'chemistry' : 'mathematics', topic_title: 'Линейное УРАВНЕНИЕ', short_answer: 'x = 1', steps: [], confidence: 0.99, verified: true });
  });
});
let app: any;

before(async () => {
  await new Promise<void>((ok) => engine.listen(0, '127.0.0.1', ok));
  process.env.ENGINE_URL = `http://127.0.0.1:${(engine.address() as any).port}`;
  const { createApp } = await import('../src/app.js');
  app = await createApp();
  await app.listen(0, '127.0.0.1');
  base = `http://127.0.0.1:${app.getHttpServer().address().port}/v1`;
});
after(async () => { await app.close(); engine.close(); engine.closeAllConnections(); });

async function call(method: string, path: string, token?: string, body?: unknown) {
  const form = body instanceof FormData;
  const r = await fetch(base + path, { method, headers: { ...(token && { authorization: `Bearer ${token}` }), ...(body && !form ? { 'content-type': 'application/json' } : {}) }, body: form ? body : body ? JSON.stringify(body) : undefined });
  return { status: r.status, body: r.status === 204 ? null : ((await r.json()) as any) };
}
const guest = async () => (await call('POST', '/auth/guest')).body.token as string;
const picture = () => { const f = new FormData(); f.append('image', new Blob(['x']), 'a.jpg'); return f; };

test('доступ только с токеном', async () => {
  assert.equal((await call('GET', '/solutions')).status, 401);
  assert.equal((await call('GET', '/health')).status, 200);
});

test('решение: сохранение, кэш, идемпотентность, повтор при обрыве', async () => {
  const t = await guest(), clientId = randomUUID();
  failNext = 1;
  const a = await call('POST', '/solve', t, { text: '2x+3=5', clientId });
  assert.equal(a.status, 200);
  const b = await call('POST', '/solve', t, { text: '2x+3=5', clientId });
  assert.equal(a.body.id, b.body.id);
  const n = solves;
  assert.notEqual((await call('POST', '/solve', t, { text: '2x+3=5' })).body.id, a.body.id);
  assert.equal(solves, n, 'второе решение берётся из кэша');
  assert.equal((await call('POST', '/solve', t, { text: 'слова' })).body.code, 'needs_ai');
  assert.equal((await call('POST', '/solve', t, { text: '  ' })).status, 400);
});

test('история: поиск, фильтр, страницы, избранное, удаление, изоляция', async () => {
  const t = await guest(), other = await guest();
  const ids: string[] = [];
  for (const text of ['x+1=2', 'x+2=3', 'H2+O2=H2O']) ids.push((await call('POST', '/solve', t, { text })).body.id);
  const list = async (q = '', tok = t) => (await call('GET', '/solutions' + q, tok)).body;
  assert.equal((await list()).items.length, 3);
  assert.equal((await list('?q=' + encodeURIComponent('УРАВНЕНИЕ'))).items.length, 3, 'поиск кириллицей без учёта регистра');
  assert.equal((await list('?q=' + encodeURIComponent('%'))).items.length, 0, 'спецсимволы экранируются');
  assert.equal((await list('?subject=chemistry')).items.length, 1);
  const p1 = await list('?limit=2'), p2 = await list('?limit=2&cursor=' + p1.nextCursor);
  assert.deepEqual([...p1.items, ...p2.items].map((i: any) => i.id), [...ids].reverse());
  assert.equal(p2.nextCursor, null);
  assert.equal((await call('GET', '/solutions/' + ids[0], other)).status, 404);
  assert.equal((await call('PATCH', '/solutions/' + ids[0], other, { saved: true })).status, 404);
  assert.equal((await call('PATCH', '/solutions/' + ids[0], t, { saved: true })).body.saved, true);
  assert.equal((await list('?saved=true')).items.length, 1);
  await call('DELETE', '/solutions/' + ids[1], t);
  await call('DELETE', '/solutions', t);
  assert.deepEqual((await list()).items.map((i: any) => i.id), [ids[0]], 'сохранённые переживают очистку');
  assert.equal((await call('GET', '/stats', t)).body.total, 1);
});

test('две регистрации на одну почту сразу: одна проходит, вторая получает понятный ответ', async () => {
  const body = { email: 'race@example.com', password: randomUUID() }, users = await Promise.all([guest(), guest()]);
  const r = await Promise.all(users.map((t) => call('POST', '/auth/register', t, body)));
  assert.deepEqual(r.map((x) => x.status).sort(), [201, 409]);
});

test('нулевой символ в тексте не ломает запросы', async () => {
  const t = await guest();
  assert.equal((await call('POST', '/solve', t, { text: 'x+7=9\0' })).body.question, 'x+7=9');
  assert.equal((await call('GET', '/solutions?q=%00x', t)).body.items.length, 1);
  assert.equal((await call('PATCH', '/me', t, { name: 'Ая\0' })).body.name, 'Ая');
});

test('аккаунт: регистрация, вход с переносом истории гостя, выход, удаление', async () => {
  const t = await guest(), email = 'User@Example.com', password = randomUUID();
  await call('POST', '/solve', t, { text: 'x=1' });
  assert.equal((await call('POST', '/auth/register', t, { email, password: 'short' })).status, 400);
  assert.equal((await call('POST', '/auth/register', t, { email, password })).body.email, 'user@example.com');
  const g = await guest();
  await call('POST', '/solve', g, { text: 'x=2' });
  assert.equal((await call('POST', '/auth/login', g, { email, password: password + '1' })).status, 401);
  const l = await call('POST', '/auth/login', g, { email, password });
  assert.equal(l.status, 200);
  assert.equal((await call('GET', '/solutions', l.body.token)).body.items.length, 2);
  assert.equal((await call('GET', '/me', g)).status, 401);
  assert.equal((await call('PATCH', '/me', t, { name: ' Аня ', grade: 9 })).body.name, 'Аня');
  assert.equal((await call('PATCH', '/me', t, { grade: null })).body.grade, null);
  await call('POST', '/auth/logout', t);
  assert.equal((await call('GET', '/me', t)).status, 401);
  assert.equal((await call('DELETE', '/me', l.body.token)).status, 204);
  assert.equal((await call('GET', '/me', l.body.token)).status, 401);
});

test('экран: контрольная закрывает подсказки на сервере', async () => {
  const t = await guest();
  assert.equal((await call('POST', '/training/hint', t, { text: '2x=4' })).status, 200);
  const titled = picture();
  titled.append('title', 'Quiz page');
  await call('POST', '/screen/frame', t, titled);
  assert.match(lastBody, /name="title"\r\n\r\nQuiz page/); // заголовок вкладки доходит до проверки
  hang = true;
  const abort = new AbortController();
  const old = fetch(`${base}/screen/frame?answers=1`, { method: 'POST', headers: { authorization: `Bearer ${t}` }, body: picture(), signal: abort.signal }).catch(() => null);
  setTimeout(() => abort.abort(), 300);
  await old;
  for (let i = 0; i < 40 && !dropped; i++) await new Promise((r) => setTimeout(r, 50));
  hang = false;
  assert.ok(dropped); // брошенный кадр отменяется и в модуле решения
  screenStatus = 'assessed';
  assert.equal((await call('POST', '/screen/frame', t, picture())).body.status, 'assessed');
  screenStatus = 'ok'; // контрольной на экране уже не видно, но запрет ещё действует
  assert.equal((await call('POST', '/screen/frame?answers=1', t, picture())).body.status, 'assessed');
  assert.equal((await call('POST', '/training/hint', t, { text: '2x=4' })).body.code, 'assessed');
  assert.equal((await call('POST', '/solve', t, { text: '2x=4', source: 'screen' })).status, 403);
});

test('изображения и лимиты', async () => {
  const t = await guest();
  assert.equal((await call('POST', '/recognize', t, picture())).body.problems.length, 1);
  assert.equal((await call('POST', '/recognize', t, new FormData())).status, 400);
  const big = new FormData(); big.append('image', new Blob([new Uint8Array(9e6)]), 'a.jpg');
  assert.equal((await call('POST', '/recognize', t, big)).status, 413);
  const codes = [];
  for (let i = 0; i < 9; i++) codes.push((await call('POST', '/solve', t, { text: 'x=' + i })).status);
  assert.deepEqual(codes.slice(-2), [200, 429]);
  let last = 0;
  for (let i = 0; i < 31; i++) last = (await call('POST', '/recognize', t, picture())).status;
  assert.equal(last, 429);
});

test('подбор пароля: попытки ограничены, смена гостевого профиля не помогает', async () => {
  const owner = await guest(), email = 'victim@example.com', password = randomUUID();
  await call('POST', '/auth/register', owner, { email, password });
  const { AuthService } = await import('../src/auth.js'), auth = app.get(AuthService);
  const from = (ip: string, p: string) => auth.login(undefined, email, p, ip).then(() => 200, (e: any) => e.getStatus());
  const codes = [];
  for (let i = 0; i < 11; i++) codes.push(await from('10.0.0.1', 'wrong' + i));
  assert.deepEqual(codes, [...Array(10).fill(401), 429]);
  assert.equal(await from('10.0.0.1', password), 429);
  assert.equal(await from('10.0.0.2', password), 200); // владелец с другого адреса входит
  let last = 0;
  for (let i = 0; i < 12; i++) last = (await call('POST', '/auth/login', i % 2 ? owner : undefined, { email: `x${i}@example.com`, password: 'wrong' })).status;
  assert.equal(last, 429);
});
