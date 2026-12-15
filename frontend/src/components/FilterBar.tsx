import { useEventTypes } from '../hooks/useEventTypes';
import type { EventFilters } from '../types';

interface Props {
  filters: EventFilters;
  onChange(patch: Partial<EventFilters>): void;
  onReset(): void;
  isActive: boolean;
  periodInvalid: boolean;
}

/** Панель фильтров над списком: тип + период «с»–«по» (обе границы включаются) */
export function FilterBar({ filters, onChange, onReset, isActive, periodInvalid }: Props) {
  const { types } = useEventTypes();

  return (
    <form className="filters" onSubmit={(e) => e.preventDefault()} aria-label="Фильтры">
      <label className="field field--inline">
        <span>Тип</span>
        <select value={filters.type} onChange={(e) => onChange({ type: e.target.value })}>
          <option value="">Все типы</option>
          {types.map((t) => (
            <option key={t.code} value={t.code}>
              {t.label}
            </option>
          ))}
        </select>
      </label>

      <label className="field field--inline">
        <span>С</span>
        <input type="date" value={filters.from} max={filters.to || undefined} onChange={(e) => onChange({ from: e.target.value })} />
      </label>

      <label className="field field--inline">
        <span>По</span>
        <input type="date" value={filters.to} min={filters.from || undefined} onChange={(e) => onChange({ to: e.target.value })} />
      </label>

      <button type="button" className="btn btn--ghost" onClick={onReset} disabled={!isActive}>
        Сбросить
      </button>

      {periodInvalid && <p className="filters__warning">Дата «с» позже даты «по» — за такой период событий не будет.</p>}
    </form>
  );
}
