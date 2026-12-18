// Список типов событий загружается с бэкенда один раз (GET /api/types)
// и раздаётся всем компонентам через React Context.

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api } from '../api';
import type { EventType } from '../types';

interface TypesState {
  types: EventType[];
  loading: boolean;
  error: string | null;
  /** Подпись по коду: "walk" → "Прогулка" */
  labelOf(code: string): string;
  /** Порядковый номер типа — по нему выбирается цвет карточки */
  colorIndexOf(code: string): number;
}

const TypesContext = createContext<TypesState | null>(null);

export function TypesProvider({ children }: { children: ReactNode }) {
  const [types, setTypes] = useState<EventType[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    api
      .listTypes(ctrl.signal)
      .then(setTypes)
      .catch((e: Error) => {
        if (e.name !== 'AbortError') setError(e.message);
      })
      .finally(() => setLoading(false));
    return () => ctrl.abort();
  }, []);

  const value = useMemo<TypesState>(
    () => ({
      types,
      loading,
      error,
      labelOf: (code) => types.find((t) => t.code === code)?.label ?? code,
      colorIndexOf: (code) => Math.max(0, types.findIndex((t) => t.code === code)),
    }),
    [types, loading, error],
  );

  return <TypesContext.Provider value={value}>{children}</TypesContext.Provider>;
}

export function useEventTypes(): TypesState {
  const ctx = useContext(TypesContext);
  if (!ctx) throw new Error('useEventTypes должен вызываться внутри <TypesProvider>');
  return ctx;
}
