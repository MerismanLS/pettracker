// Общие типы фронтенда. Они повторяют JSON-контракт с бэкендом
// (см. раздел «Контракт API» в ARCHITECTURE-frontend.md).

/** Тип события, как его отдаёт GET /api/types */
export interface EventType {
  /** Машинное значение, которое хранится в БД: "feeding" | "walk" | "vet" */
  code: string;
  /** Подпись для интерфейса: "Кормление" */
  label: string;
}

/** Событие, как его отдаёт бэкенд */
export interface PetEvent {
  id: string;
  type: string;
  /** Дата-время события, ISO 8601 в UTC: "2026-12-14T09:30:00.000Z" */
  eventAt: string;
  comment: string;
  /** Дата создания записи — ставит бэкенд, UTC */
  createdAt: string;
}

/** Тело запроса POST /api/events и PUT /api/events/{id} */
export interface EventInput {
  type: string;
  eventAt: string;
  comment: string;
}

/** Режим списка: расписание (будущее) или история (прошлое) */
export type ListMode = 'upcoming' | 'past';

/** Фильтры, которые живут в URL: ?type=walk&from=2026-12-01&to=2026-12-31 */
export interface EventFilters {
  type: string; // '' — все типы
  from: string; // 'YYYY-MM-DD' или ''
  to: string; // 'YYYY-MM-DD' или ''
}

/** Структурированная ошибка от бэкенда (400/404/500) */
export interface ApiErrorBody {
  error: string; // машинный код: "validation_error", "not_found", ...
  message?: string; // человекочитаемое описание
  fields?: FieldError[]; // только для validation_error
}

export interface FieldError {
  field: string; // "type" | "eventAt" | "comment"
  message: string;
}
