// Единая точка входа в API для всего приложения.
// Компоненты импортируют только `api` отсюда и не знают, ходят ли они
// на настоящий бэкенд или на мок.

import { httpApi } from './http';
import { mockApi } from './mock';
import type { EventFilters, EventInput, EventType, ListMode, PetEvent } from '../types';

export interface PetTrackerApi {
  listTypes(signal?: AbortSignal): Promise<EventType[]>;
  listEvents(mode: ListMode, filters: EventFilters, signal?: AbortSignal): Promise<PetEvent[]>;
  exportEventsCsv(mode: ListMode, filters: EventFilters): Promise<Blob>;
  getEvent(id: string, signal?: AbortSignal): Promise<PetEvent>;
  createEvent(input: EventInput): Promise<PetEvent>;
  updateEvent(id: string, input: EventInput): Promise<PetEvent>;
  deleteEvent(id: string): Promise<void>;
}

export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';

export const api: PetTrackerApi = USE_MOCK ? mockApi : httpApi;

export { ApiError } from './client';
