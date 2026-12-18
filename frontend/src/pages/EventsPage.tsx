import { useState } from 'react';
import { useLocation } from 'react-router-dom';
import { api } from '../api';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { EmptyState } from '../components/EmptyState';
import { EventList } from '../components/EventList';
import { FilterBar } from '../components/FilterBar';
import { useDeleteEvent } from '../hooks/useDeleteEvent';
import { useEventFilters } from '../hooks/useEventFilters';
import { useEventList } from '../hooks/useEventList';
import { useEventTypes } from '../hooks/useEventTypes';
import type { ListMode } from '../types';
import { formatDateTime } from '../utils/datetime';

const TEXT: Record<ListMode, { title: string; subtitle: string; emptyTitle: string; emptyHint: string }> = {
  upcoming: {
    title: 'Расписание',
    subtitle: 'Предстоящие события — ближайшие сверху',
    emptyTitle: 'Впереди ничего не запланировано',
    emptyHint: 'Добавьте кормление, прогулку или визит к ветеринару с датой в будущем.',
  },
  past: {
    title: 'История',
    subtitle: 'Прошедшие события — свежие сверху',
    emptyTitle: 'История пока пуста',
    emptyHint: 'Здесь появятся события, время которых уже прошло.',
  },
};

/** Один компонент на оба экрана: расписание и история отличаются только mode */
export function EventsPage({ mode }: { mode: ListMode }) {
  const text = TEXT[mode];
  const { filters, setFilters, resetFilters, isActive, periodInvalid } = useEventFilters();
  const list = useEventList(mode, filters);
  const { labelOf } = useEventTypes();
  const del = useDeleteEvent(list.reload);
  const highlightId = (useLocation().state as { highlightId?: string } | null)?.highlightId;
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  async function handleExportCsv() {
    setExporting(true);
    setExportError(null);
    try {
      const blob = await api.exportEventsCsv(mode, filters);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `pettracker-${mode === 'upcoming' ? 'schedule' : 'history'}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setExportError(e instanceof Error ? e.message : 'Не удалось выгрузить CSV');
    } finally {
      setExporting(false);
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>{text.title}</h1>
          <p className="muted">{text.subtitle}</p>
        </div>
        {list.status !== 'error' && (
          <div className="page-head__actions">
            <span className="counter-pill" aria-live="polite">
              Найдено: {list.events.length}
            </span>
            <button
              type="button"
              className="btn btn--small"
              onClick={handleExportCsv}
              disabled={exporting || list.events.length === 0}
            >
              {exporting ? 'Выгружаю…' : 'Экспорт CSV'}
            </button>
          </div>
        )}
      </div>

      {exportError && (
        <div className="alert" role="alert">
          {exportError}
        </div>
      )}

      <FilterBar filters={filters} onChange={setFilters} onReset={resetFilters} isActive={isActive} periodInvalid={periodInvalid} />

      {list.status === 'error' ? (
        <div className="alert" role="alert">
          Не удалось загрузить события: {list.message}{' '}
          <button type="button" className="btn btn--small" onClick={list.reload}>
            Повторить
          </button>
        </div>
      ) : list.status === 'loading' && list.events.length === 0 ? (
        <p className="muted">Загрузка…</p>
      ) : list.events.length === 0 ? (
        <EmptyState title={text.emptyTitle} hint={text.emptyHint} filtered={isActive} onReset={resetFilters} />
      ) : (
        <div className={list.status === 'loading' ? 'is-refreshing' : undefined}>
          <EventList events={list.events} highlightId={highlightId} onDelete={del.request} />
        </div>
      )}

      <ConfirmDialog open={!!del.target} title="Удалить событие?" busy={del.busy} error={del.error} onConfirm={del.confirm} onCancel={del.cancel}>
        {del.target && (
          <p>
            «{labelOf(del.target.type)}», {formatDateTime(del.target.eventAt)}. Это действие нельзя отменить.
          </p>
        )}
      </ConfirmDialog>
    </>
  );
}
