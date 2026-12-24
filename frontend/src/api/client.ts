// Низкоуровневый HTTP-клиент: один fetch-обёртка на всё приложение.
// Он знает про JSON, коды ответа и формат ошибок — и больше ни про что.

import type { ApiErrorBody } from '../types';
import { syncServerClock } from '../utils/datetime';

/** Ошибка API. Компоненты различают её по status (400 / 404 / 0 = сеть). */
export class ApiError extends Error {
  readonly status: number;
  readonly body: ApiErrorBody | undefined;

  constructor(status: number, body?: ApiErrorBody, message?: string) {
    super(message ?? body?.message ?? `Ошибка сервера (${status})`);
    this.name = 'ApiError';
    this.status = status;
    this.body = body;
  }

  get isValidation() {
    return this.status === 400 && this.body?.error === 'validation_error';
  }

  get isNotFound() {
    return this.status === 404;
  }

  /** Ошибки полей в удобном для формы виде: { comment: "Не более 500 символов" } */
  get fieldErrors(): Record<string, string> {
    const result: Record<string, string> = {};
    for (const f of this.body?.fields ?? []) {
      if (!result[f.field]) result[f.field] = f.message;
    }
    return result;
  }
}

/** Собирает query-строку, пропуская пустые значения. Значения кодирует URLSearchParams. */
export function buildQuery(params: Record<string, string | undefined>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value) qs.set(key, value);
  }
  const s = qs.toString();
  return s ? `?${s}` : '';
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...(init.body ? { 'Content-Type': 'application/json' } : {}),
        ...init.headers,
      },
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e;
    throw new ApiError(0, undefined, 'Нет связи с сервером. Запущен ли бэкенд?');
  }

  syncServerClock(res.headers.get('X-Server-Time'));

  if (res.status === 204) return undefined as T;

  const text = await res.text();
  let data: unknown;
  try {
    data = text ? JSON.parse(text) : undefined;
  } catch {
    data = undefined;
  }

  if (!res.ok) {
    throw new ApiError(res.status, data as ApiErrorBody | undefined);
  }
  return data as T;
}
