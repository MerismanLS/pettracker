// Загрузка списка событий для экрана. Перезапрашивает данные при смене
// режима/фильтров, автоматически переподгружает список раз в минуту,
// при возвращении на вкладку и сразу после наступления ближайшего события.

import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api';
import type { EventFilters, ListMode, PetEvent } from '../types';
import { serverNowMs } from '../utils/datetime';

const AUTO_REFRESH_MS = 60_000;
const BOUNDARY_BUFFER_MS = 1_000;

type State =
  | { status: 'loading'; events: PetEvent[] }
  | { status: 'ok'; events: PetEvent[] }
  | { status: 'error'; events: PetEvent[]; message: string };

export function useEventList(mode: ListMode, filters: EventFilters, enabled = true) {
  const [state, setState] = useState<State>({ status: 'loading', events: [] });
  const [reloadKey, setReloadKey] = useState(0);
  const [silentKey, setSilentKey] = useState(0);
  const { type, from, to } = filters;

  const lastVisibleReloadRef = useRef({ mode, type, from, to, reloadKey });

  useEffect(() => {
    if (!enabled) return;

    const prev = lastVisibleReloadRef.current;
    const isSilent =
      prev.mode === mode &&
      prev.type === type &&
      prev.from === from &&
      prev.to === to &&
      prev.reloadKey === reloadKey &&
      silentKey > 0;
    lastVisibleReloadRef.current = { mode, type, from, to, reloadKey };

    const ctrl = new AbortController();
    if (!isSilent) {
      setState((s) => ({ status: 'loading', events: s.events }));
    }

    api
      .listEvents(mode, { type, from, to }, ctrl.signal)
      .then((events) => setState({ status: 'ok', events }))
      .catch((e: Error) => {
        if (e.name === 'AbortError') return;
        if (!isSilent) {
          setState((s) => ({ status: 'error', events: s.events, message: e.message }));
        }
      });

    return () => ctrl.abort();
  }, [mode, type, from, to, enabled, reloadKey, silentKey]);

  // Периодическая фоновая переподгрузка (раз в 60 с) + обновление при возврате на вкладку
  useEffect(() => {
    if (!enabled) return;

    const triggerSilent = () => {
      if (document.visibilityState === 'visible') {
        setSilentKey((k) => k + 1);
      }
    };

    const intervalId = window.setInterval(triggerSilent, AUTO_REFRESH_MS);
    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        setSilentKey((k) => k + 1);
      }
    };
    document.addEventListener('visibilitychange', onVisibilityChange);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, [enabled]);

  // Если ближайшее событие в расписании наступит в пределах следующей минуты —
  // переподгрузим список сразу после его границы (+1 с), чтобы оно ушло в историю.
  const nextEventAt = mode === 'upcoming' && state.events.length > 0 ? state.events[0].eventAt : null;
  useEffect(() => {
    if (!enabled || !nextEventAt) return;
    const delayMs = new Date(nextEventAt).getTime() - serverNowMs() + BOUNDARY_BUFFER_MS;
    if (delayMs <= 0 || delayMs > AUTO_REFRESH_MS) return;

    const timeoutId = window.setTimeout(() => {
      if (document.visibilityState === 'visible') {
        setSilentKey((k) => k + 1);
      }
    }, delayMs);

    return () => window.clearTimeout(timeoutId);
  }, [enabled, nextEventAt]);

  const reload = useCallback(() => setReloadKey((k) => k + 1), []);

  return { ...state, reload };
}
