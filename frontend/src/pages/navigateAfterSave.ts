import type { NavigateFunction } from 'react-router-dom';
import type { PetEvent } from '../types';

/**
 * После сохранения переходим на тот экран, куда попало событие,
 * и подсвечиваем его. Так на защите хорошо видно, как событие
 * «переезжает» между расписанием и историей (проверки №1 и №2).
 *
 * Фронтенд здесь лишь выбирает, КУДА перейти. Что окажется в списке,
 * всё равно решает бэкенд запросом к БД.
 */
export function navigateAfterSave(navigate: NavigateFunction, saved: PetEvent) {
  const isFuture = new Date(saved.eventAt).getTime() >= Date.now();
  navigate(isFuture ? '/schedule' : '/history', { state: { highlightId: saved.id } });
}
