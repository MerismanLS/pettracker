// Загрузка списка событий для экрана. Перезапрашивает данные при смене
// режима или фильтров и отменяет устаревший запрос (AbortController),
// чтобы быстрый клик по фильтрам не показал «чужой» ответ.

import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import type { EventFilters, ListMode, PetEvent } from '../types';

type State =
  | { status: 'loading'; events: PetEvent[] }
  | { status: 'ok'; events: PetEvent[] }
  | { status: 'error'; events: PetEvent[]; message: string };

export function useEventList(mode: ListMode, filters: EventFilters, enabled = true) {
  const [state, setState] = useState<State>({ status: 'loading', events: [] });
  const [reloadKey, setReloadKey] = useState(0);
  const { type, from, to } = filters;

  useEffect(() => {
    if (!enabled) return;
    const ctrl = new AbortController();
    setState((s) => ({ status: 'loading', events: s.events }));
    api
      .listEvents(mode, { type, from, to }, ctrl.signal)
      .then((events) => setState({ status: 'ok', events }))
      .catch((e: Error) => {
        if (e.name === 'AbortError') return;
        setState((s) => ({ status: 'error', events: s.events, message: e.message }));
      });
    return () => ctrl.abort();
  }, [mode, type, from, to, enabled, reloadKey]);

  const reload = useCallback(() => setReloadKey((k) => k + 1), []);

  return { ...state, reload };
}
