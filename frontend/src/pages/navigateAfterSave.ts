import type { NavigateFunction } from 'react-router-dom';
import type { PetEvent } from '../types';
import { serverNowMs } from '../utils/datetime';

/**
 * После сохранения переходим на тот экран, куда попало событие,
 * и подсвечиваем его. Сравниваем с синхронизированным временем БД
 * (из X-Server-Time), чтобы выбор экрана совпадал с PostgreSQL NOW().
 */
export function navigateAfterSave(navigate: NavigateFunction, saved: PetEvent) {
  const isFuture = new Date(saved.eventAt).getTime() >= serverNowMs();
  navigate(isFuture ? '/schedule' : '/history', { state: { highlightId: saved.id } });
}
