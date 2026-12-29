import { createHash, randomBytes, randomUUID, scrypt as scryptCb, timingSafeEqual } from 'node:crypto';
import { promisify } from 'node:util';
import { Body, type CanActivate, Controller, createParamDecorator, Delete, type ExecutionContext, Get, HttpCode, Inject, Injectable, Ip, Patch, Post, SetMetadata } from '@nestjs/common';
import { Reflector } from '@nestjs/core';
import { Throttle } from '@nestjs/throttler';
import type { Request } from 'express';
import { z } from 'zod';
import { Db } from './db.js';
import { AppError } from './errors.js';

const scrypt = promisify(scryptCb) as (p: string, s: Buffer, n: number) => Promise<Buffer>;
const sha = (t: string) => createHash('sha256').update(t).digest('hex');

export type AuthedRequest = Request & { userId?: string; tokenHash?: string };
export const Public = () => SetMetadata('public', true);
export const UserId = createParamDecorator((_: unknown, c: ExecutionContext) => c.switchToHttp().getRequest<AuthedRequest>().userId!);

const Credentials = z.object({
  email: z.email('Проверьте адрес почты.').max(200).transform((s) => s.toLowerCase()),
  password: z.string().min(8, 'Пароль должен быть не короче 8 символов.').max(200),
});
const ProfilePatch = z.object({ name: z.string().overwrite((s) => s.replaceAll('\0', '')).trim().max(60).optional(), grade: z.number().int().min(1).max(12).nullable().optional() });

@Injectable()
export class AuthGuard implements CanActivate {
  constructor(@Inject(Db) private db: Db, @Inject(Reflector) private reflector: Reflector) {}

  async canActivate(c: ExecutionContext) {
    const req = c.switchToHttp().getRequest<AuthedRequest>();
    const token = /^Bearer ([\w-]{43})$/.exec(req.headers.authorization ?? '')?.[1];
    if (token) {
      const hash = sha(token);
      const row = await this.db.one<{ user_id: string }>(
        `UPDATE sessions SET last_used_at = now() WHERE token_hash = $1 AND last_used_at > now() - interval '180 days' RETURNING user_id`, [hash]);
      if (row) Object.assign(req, { userId: row.user_id, tokenHash: hash });
    }
    if (!req.userId && !this.reflector.getAllAndOverride('public', [c.getHandler(), c.getClass()])) {
      throw new AppError(401, 'unauthorized', 'Сессия истекла. Войдите снова.');
    }
    return true;
  }
}

@Injectable()
export class AuthService {
  constructor(@Inject(Db) private db: Db) {}

  private async session(userId: string) {
    const token = randomBytes(32).toString('base64url');
    await this.db.query('INSERT INTO sessions (token_hash, user_id) VALUES ($1, $2)', [sha(token), userId]);
    return { token, user: await this.profile(userId) };
  }

  async guest(ip: string) {
    if (await this.db.hit(`guest:${sha(ip)}`, 3600) > 30) throw new AppError(429, 'rate_limited', 'Слишком много новых профилей. Попробуйте через час.');
    const id = randomUUID();
    await this.db.query('INSERT INTO users (id) VALUES ($1)', [id]);
    return this.session(id);
  }

  async profile(id: string) {
    const u = await this.db.one('SELECT id, name, grade, email, created_at FROM users WHERE id = $1', [id]);
    if (!u) throw new AppError(401, 'unauthorized', 'Сессия истекла. Войдите снова.');
    return { id: u.id, name: u.name, grade: u.grade, email: u.email, createdAt: u.created_at };
  }

  /** Превращает гостя в полноценный аккаунт: вся история остаётся на месте. */
  async register(userId: string, email: string, password: string) {
    const me = await this.profile(userId);
    if (me.email) throw new AppError(409, 'already_registered', 'Этот профиль уже привязан к почте.');
    const taken = () => new AppError(409, 'email_taken', 'Аккаунт с этой почтой уже есть. Попробуйте войти.');
    if (await this.db.one('SELECT 1 FROM users WHERE email = $1', [email])) throw taken();
    const salt = randomBytes(16);
    const hash = `${salt.toString('hex')}:${(await scrypt(password, salt, 64)).toString('hex')}`;
    try {
      await this.db.query('UPDATE users SET email = $2, password_hash = $3 WHERE id = $1', [userId, email, hash]);
    } catch (e) {
      throw (e as { code?: string }).code === '23505' ? taken() : e; // ту же почту только что занял другой запрос
    }
    return this.profile(userId);
  }

  /** Подбор пароля: считаем попытки по паре «почта и адрес», по адресу и по почте. Предел по почте высокий, чтобы чужой не мог закрыть вход владельцу. */
  private async limitLogin(email: string, ip: string) {
    const pair = `login:${sha(`${email}|${ip}`)}`;
    const [a, b, c] = await Promise.all([this.db.hit(pair, 900), this.db.hit(`login-ip:${sha(ip)}`, 900), this.db.hit(`login-mail:${sha(email)}`, 3600)]);
    if (a > 10 || b > 50 || c > 200) throw new AppError(429, 'login_limited', 'Слишком много попыток входа. Подождите 15 минут и попробуйте снова.');
    return pair;
  }

  async login(guestId: string | undefined, email: string, password: string, ip: string) {
    const attempts = await this.limitLogin(email, ip);
    const u = await this.db.one('SELECT id, password_hash FROM users WHERE email = $1', [email]);
    // при неизвестной почте считаем хеш впустую, чтобы время ответа не выдавало наличие аккаунта
    const [salt, want] = (u?.password_hash ?? `${'0'.repeat(32)}:${'0'.repeat(128)}`).split(':');
    const got = await scrypt(password, Buffer.from(salt, 'hex'), 64);
    if (!timingSafeEqual(got, Buffer.from(want, 'hex')) || !u) throw new AppError(401, 'bad_credentials', 'Неверная почта или пароль.');
    await this.db.query('DELETE FROM rate WHERE key = $1', [attempts]);
    if (guestId && guestId !== u.id) {
      const guest = await this.db.one('SELECT email FROM users WHERE id = $1', [guestId]);
      if (guest && !guest.email) { // переносим решения гостя в аккаунт
        await this.db.query('UPDATE solutions SET user_id = $2 WHERE user_id = $1', [guestId, u.id]);
        await this.db.query('DELETE FROM users WHERE id = $1', [guestId]);
      }
    }
    return this.session(u.id);
  }
}

@Controller('v1')
export class AuthController {
  constructor(@Inject(AuthService) private auth: AuthService, @Inject(Db) private db: Db) {}

  @Public() @Throttle({ default: { limit: 20, ttl: 3_600_000 } })
  @Post('auth/guest')
  guest(@Ip() ip: string) { return this.auth.guest(ip); }

  @Throttle({ default: { limit: 10, ttl: 60_000 } })
  @Post('auth/register')
  register(@UserId() id: string, @Body() body: unknown) {
    const b = Credentials.parse(body);
    return this.auth.register(id, b.email, b.password);
  }

  @Public() @Throttle({ default: { limit: 10, ttl: 60_000 } })
  @Post('auth/login') @HttpCode(200)
  login(@UserId() id: string | undefined, @Body() body: unknown, @Ip() ip: string) {
    const b = Credentials.parse(body);
    return this.auth.login(id, b.email, b.password, ip);
  }

  @Post('auth/logout') @HttpCode(204)
  async logout(@TokenHash() hash: string) { await this.db.query('DELETE FROM sessions WHERE token_hash = $1', [hash]); }

  @Get('me')
  me(@UserId() id: string) { return this.auth.profile(id); }

  @Patch('me')
  async update(@UserId() id: string, @Body() body: unknown) {
    const b = ProfilePatch.parse(body);
    await this.db.query('UPDATE users SET name = coalesce($2, name), grade = CASE WHEN $3 THEN $4::int ELSE grade END WHERE id = $1', [id, b.name ?? null, b.grade !== undefined, b.grade ?? null]);
    return this.auth.profile(id);
  }

  @Delete('me') @HttpCode(204)
  async remove(@UserId() id: string) { await this.db.query('DELETE FROM users WHERE id = $1', [id]); }
}

function TokenHash() {
  return createParamDecorator((_: unknown, c: ExecutionContext) => c.switchToHttp().getRequest<AuthedRequest>().tokenHash!)();
}
