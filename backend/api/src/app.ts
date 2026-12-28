import 'reflect-metadata';
import { Controller, ExecutionContext, Get, Inject, Injectable, Module } from '@nestjs/common';
import { APP_FILTER, APP_GUARD, NestFactory } from '@nestjs/core';
import type { NestExpressApplication } from '@nestjs/platform-express';
import { ThrottlerGuard, ThrottlerModule } from '@nestjs/throttler';
import { hidePoweredBy, noSniff, frameguard, xssFilter, hsts } from 'helmet';
import { AuthController, AuthGuard, AuthService, Public, type AuthedRequest } from './auth.js';
import { assertProductionConfig, config } from './config.js';
import { Db } from './db.js';
import { EngineClient } from './engine.client.js';
import { ErrorFilter } from './errors.js';
import { SolutionsController, SolutionsService } from './solutions.js';

@Injectable()
class UserThrottler extends ThrottlerGuard {
  protected async getTracker(req: Record<string, any>) {
    return (req as AuthedRequest).userId ?? req.ip;
  }

  protected async shouldSkip(c: ExecutionContext) {
    return c.switchToHttp().getRequest().path === '/v1/health';
  }
}

@Controller('v1')
class HealthController {
  constructor(@Inject(EngineClient) private engine: EngineClient) {}

  @Public() @Get('health')
  async health() {
    const e = await this.engine.health();
    return { ok: true, engine: e.ok, ai: Boolean(e.provider), ocr: Boolean(e.provider) || e.local_ocr };
  }
}

@Module({
  imports: [ThrottlerModule.forRoot([{ ttl: 60_000, limit: 150 }])],
  controllers: [HealthController, AuthController, SolutionsController],
  providers: [
    { provide: Db, useFactory: () => Db.create() },
    EngineClient, AuthService, SolutionsService,
    { provide: APP_GUARD, useClass: AuthGuard },
    { provide: APP_GUARD, useClass: UserThrottler },
    { provide: APP_FILTER, useClass: ErrorFilter },
  ],
})
class AppModule {}

export async function createApp() {
  assertProductionConfig();
  const app = await NestFactory.create<NestExpressApplication>(AppModule, { logger: ['error', 'warn', 'log'] });
    app.use(hidePoweredBy());
    app.use(noSniff());
    app.use(frameguard());
    app.use(xssFilter());
    app.use(hsts());
    app.set('trust proxy', config.trustProxy);
  app.useBodyParser('json', { limit: '100kb' });
  app.enableCors({ origin: config.corsOrigins.length ? config.corsOrigins : true, methods: ['GET', 'POST', 'PATCH', 'DELETE'], maxAge: 86_400 });
  app.enableShutdownHooks();
  return app;
}
