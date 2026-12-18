// Мок-API для разработки фронтенда, пока бэкенд не готов (`npm run dev:mock`).
//
// ВАЖНО: здесь фильтрация и сортировка сделаны в JS только потому, что это
// заглушка. В настоящем проекте по ТЗ это обязан делать бэкенд запросом к БД
// (WHERE + ORDER BY). Мок не попадает в сдачу как «логика приложения».
//
// Мок повторяет контракт настоящего API: те же поля, те же коды ошибок
// и тот же формат ошибок валидации — поэтому переключение на бэкенд
// не требует изменений в компонентах.

import { ApiError } from './client';
import type { PetTrackerApi } from './index';
import type { EventInput, EventType, FieldError, PetEvent } from '../types';
import { dayEndIso, dayStartIso } from '../utils/datetime';

const TYPES: EventType[] = [
  { code: 'feeding', label: 'Кормление' },
  { code: 'walk', label: 'Прогулка' },
  { code: 'vet', label: 'Визит к ветеринару' },
];

const COMMENTS: Record<string, string[]> = {
  feeding: ['Сухой корм, 80 г', 'Влажный корм, пауч', 'Съел всё', 'Оставил половину', ''],
  walk: ['Парк у дома, 40 минут', 'Короткая прогулка', 'Играли с мячом', 'Долго нюхал кусты', ''],
  vet: ['Плановая прививка', 'Осмотр зубов', 'Взять ветпаспорт!', 'Обработка от клещей'],
};

let events: PetEvent[] = seed();
let nextId = events.length + 1;

function seed(): PetEvent[] {
  const now = Date.now();
  const hour = 3_600_000;
  const list: PetEvent[] = [];
  // ~40 событий от −20 до +14 дней, плюс одно ровно на границе «сейчас»
  for (let i = 0; i < 40; i++) {
    const type = TYPES[i % 3].code;
    const offsetHours = Math.round((i - 26) * 12.3 + (i % 5) * 1.7);
    const at = new Date(now + offsetHours * hour);
    at.setSeconds(0, 0);
    const comments = COMMENTS[type];
    list.push({
      id: String(i + 1),
      type,
      eventAt: at.toISOString(),
      comment: comments[i % comments.length],
      createdAt: new Date(now - 30 * 24 * hour).toISOString(),
    });
  }
  list.push({ id: '41', type: 'feeding', eventAt: new Date(now).toISOString(), comment: 'Событие на границе «сейчас»', createdAt: new Date(now).toISOString() });
  return list;
}

const delay = <T,>(value: T, ms = 250) => new Promise<T>((r) => setTimeout(() => r(value), ms));
const clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v));

/** Та же валидация, что должна быть на бэкенде — чтобы проверять ошибки у полей */
function validate(input: Partial<EventInput>): EventInput {
  const fields: FieldError[] = [];
  if (!input.type || !TYPES.some((t) => t.code === input.type)) {
    fields.push({ field: 'type', message: 'Выберите тип из списка' });
  }
  if (!input.eventAt || Number.isNaN(new Date(input.eventAt).getTime())) {
    fields.push({ field: 'eventAt', message: 'Укажите корректные дату и время' });
  }
  if (typeof input.comment !== 'string') {
    fields.push({ field: 'comment', message: 'Комментарий должен быть строкой' });
  } else if (input.comment.length > 500) {
    fields.push({ field: 'comment', message: `Не более 500 символов (сейчас ${input.comment.length})` });
  }
  if (fields.length) {
    throw new ApiError(400, { error: 'validation_error', message: 'Проверьте поля формы', fields });
  }
  return { type: input.type!, eventAt: new Date(input.eventAt!).toISOString(), comment: input.comment! };
}

function find(id: string): PetEvent {
  const ev = events.find((e) => e.id === id);
  if (!ev) throw new ApiError(404, { error: 'not_found', message: 'Событие не найдено' });
  return ev;
}

export const mockApi: PetTrackerApi = {
  async listTypes() {
    return delay(clone(TYPES));
  },

  async listEvents(mode, filters) {
    const now = Date.now();
    const from = filters.from ? new Date(dayStartIso(filters.from)).getTime() : -Infinity;
    const to = filters.to ? new Date(dayEndIso(filters.to)).getTime() : Infinity;
    const result = events
      .filter((e) => {
        const t = new Date(e.eventAt).getTime();
        // Граница: событие ровно «сейчас» относится к расписанию (t >= now)
        const inMode = mode === 'upcoming' ? t >= now : t < now;
        return inMode && (!filters.type || e.type === filters.type) && t >= from && t <= to;
      })
      .sort((a, b) => {
        const diff = new Date(a.eventAt).getTime() - new Date(b.eventAt).getTime();
        return mode === 'upcoming' ? diff : -diff;
      });
    return delay(clone(result));
  },

  async exportEventsCsv(mode, filters) {
    const list = await mockApi.listEvents(mode, filters);
    const esc = (v: string) => `"${v.replace(/"/g, '""')}"`;
    const labelOf = (code: string) => TYPES.find((t) => t.code === code)?.label ?? code;
    const rows = [
      ['ID', 'Тип', 'Дата и время (UTC)', 'Комментарий', 'Создано (UTC)'],
      ...list.map((e) => [e.id, labelOf(e.type), e.eventAt, e.comment, e.createdAt]),
    ];
    const csv = '\ufeff' + rows.map((r) => r.map(esc).join(',')).join('\r\n') + '\r\n';
    return new Blob([csv], { type: 'text/csv;charset=utf-8' });
  },

  async getEvent(id) {
    return delay(clone(find(id)));
  },

  async createEvent(input) {
    const data = validate(input);
    const ev: PetEvent = { id: String(nextId++), ...data, createdAt: new Date().toISOString() };
    events.push(ev);
    return delay(clone(ev));
  },

  async updateEvent(id, input) {
    const ev = find(id);
    Object.assign(ev, validate(input));
    return delay(clone(ev));
  },

  async deleteEvent(id) {
    find(id);
    events = events.filter((e) => e.id !== id);
    return delay(undefined);
  },
};
