import { type ArgumentsHost, Catch, type ExceptionFilter, HttpException, Logger } from '@nestjs/common';
import type { Response } from 'express';
import { ZodError } from 'zod';

/** Ошибка с кодом для клиента и готовым текстом для пользователя. */
export class AppError extends HttpException {
  constructor(status: number, readonly code: string, message: string) {
    super({ code, message }, status);
  }
}

const DEFAULTS: Record<number, [string, string]> = {
  400: ['bad_request', 'Некорректный запрос.'],
  401: ['unauthorized', 'Сессия истекла. Войдите снова.'],
  404: ['not_found', 'Ничего не найдено.'],
  413: ['too_large', 'Изображение больше 8 МБ.'],
  429: ['rate_limited', 'Слишком много запросов. Подождите минуту и попробуйте снова.'],
};

@Catch()
export class ErrorFilter implements ExceptionFilter {
  private readonly log = new Logger('Error');

  catch(e: unknown, host: ArgumentsHost) {
    const res = host.switchToHttp().getResponse<Response>();
    if (e instanceof AppError) return void res.status(e.getStatus()).json({ code: e.code, message: e.message });
    if (e instanceof ZodError) return void res.status(400).json({ code: 'bad_request', message: e.issues[0]?.message ?? DEFAULTS[400][1] });
    const status = e instanceof HttpException ? e.getStatus() : 500;
    if (status >= 500) this.log.error(e instanceof Error ? e.stack : e);
    const [code, message] = DEFAULTS[status] ?? ['internal', 'Что-то пошло не так. Попробуйте ещё раз.'];
    res.status(status).json({ code, message });
  }
}
