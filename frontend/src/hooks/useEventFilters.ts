// Фильтры хранятся не в useState, а в URL (?type=walk&from=...&to=...).
// Плюсы: ссылку можно скопировать, кнопка «Назад» работает, фильтр
// сохраняется при переключении «Расписание» ↔ «История».

import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import type { EventFilters } from '../types';

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

export function useEventFilters() {
  const [params, setParams] = useSearchParams();

  const filters = useMemo<EventFilters>(() => {
    const from = params.get('from') ?? '';
    const to = params.get('to') ?? '';
    return {
      type: params.get('type') ?? '',
      // Игнорируем мусор, вручную вписанный в адресную строку
      from: DATE_RE.test(from) ? from : '',
      to: DATE_RE.test(to) ? to : '',
    };
  }, [params]);

  const setFilters = useCallback(
    (patch: Partial<EventFilters>) => {
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          for (const [key, value] of Object.entries(patch)) {
            if (value) next.set(key, value);
            else next.delete(key);
          }
          return next;
        },
        { replace: true },
      );
    },
    [setParams],
  );

  const resetFilters = useCallback(() => setParams({}, { replace: true }), [setParams]);

  const isActive = Boolean(filters.type || filters.from || filters.to);
  const periodInvalid = Boolean(filters.from && filters.to && filters.from > filters.to);

  return { filters, setFilters, resetFilters, isActive, periodInvalid };
}
