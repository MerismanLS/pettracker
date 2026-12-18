// Логика «удалить с подтверждением», общая для списка и формы редактирования.
// Шаг 1: request(event) — открыть модалку. Шаг 2: confirm() — DELETE на бэкенд.
// cancel() — закрыть модалку, событие остаётся (проверка №6).

import { useCallback, useState } from 'react';
import { api, ApiError } from '../api';
import type { PetEvent } from '../types';

export function useDeleteEvent(onDeleted: (event: PetEvent) => void) {
  const [target, setTarget] = useState<PetEvent | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const request = useCallback((event: PetEvent) => {
    setError(null);
    setTarget(event);
  }, []);

  const cancel = useCallback(() => setTarget(null), []);

  const confirm = useCallback(async () => {
    if (!target) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteEvent(target.id);
      onDeleted(target);
      setTarget(null);
    } catch (e) {
      if (e instanceof ApiError && e.isNotFound) {
        // Событие уже удалено (например, в другой вкладке) — результат тот же
        onDeleted(target);
        setTarget(null);
      } else {
        setError(e instanceof Error ? e.message : 'Не удалось удалить');
      }
    } finally {
      setBusy(false);
    }
  }, [target, onDeleted]);

  return { target, busy, error, request, cancel, confirm };
}
