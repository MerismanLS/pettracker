// Настоящая реализация API: HTTP-запросы к бэкенду команды.
// Фильтрация, разделение на расписание/историю и сортировка делает
// БЭКЕНД в запросе к БД — фронтенд только передаёт параметры.

import { ApiError, buildQuery, request } from './client';
import type { PetTrackerApi } from './index';
import type { EventFilters, ListMode } from '../types';
import { dayEndIso, dayStartIso } from '../utils/datetime';

function eventsQuery(mode: ListMode, filters: EventFilters): string {
  return buildQuery({
    mode, // upcoming | past
    type: filters.type,
    // Период задаётся днями в местном времени; переводим в точные
    // UTC-границы, чтобы оба конца дня включались в выборку.
    from: filters.from ? dayStartIso(filters.from) : undefined,
    to: filters.to ? dayEndIso(filters.to) : undefined,
  });
}

export const httpApi: PetTrackerApi = {
  listTypes(signal) {
    return request('/api/types', { signal });
  },

  listEvents(mode, filters, signal) {
    return request(`/api/events${eventsQuery(mode, filters)}`, { signal });
  },

  async exportEventsCsv(mode, filters) {
    let res: Response;
    try {
      res = await fetch(`/api/events/export${eventsQuery(mode, filters)}`);
    } catch {
      throw new ApiError(0, undefined, 'Нет связи с сервером. Запущен ли бэкенд?');
    }
    if (!res.ok) {
      throw new ApiError(res.status, undefined, `Не удалось выгрузить CSV (${res.status})`);
    }
    return res.blob();
  },

  getEvent(id, signal) {
    return request(`/api/events/${encodeURIComponent(id)}`, { signal });
  },

  createEvent(input) {
    return request('/api/events', { method: 'POST', body: JSON.stringify(input) });
  },

  updateEvent(id, input) {
    return request(`/api/events/${encodeURIComponent(id)}`, {
      method: 'PUT',
      body: JSON.stringify(input),
    });
  },

  deleteEvent(id) {
    return request(`/api/events/${encodeURIComponent(id)}`, { method: 'DELETE' });
  },
};
