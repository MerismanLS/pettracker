import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, ApiError } from '../api';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { EventForm } from '../components/EventForm';
import { useDeleteEvent } from '../hooks/useDeleteEvent';
import type { PetEvent } from '../types';
import { formatDateTime } from '../utils/datetime';
import { navigateAfterSave } from './navigateAfterSave';

type LoadState = { status: 'loading' } | { status: 'ok'; event: PetEvent } | { status: 'not_found' } | { status: 'error'; message: string };

export function EditEventPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const [state, setState] = useState<LoadState>({ status: 'loading' });
  const del = useDeleteEvent(() => navigate('/schedule'));

  useEffect(() => {
    const ctrl = new AbortController();
    setState({ status: 'loading' });
    api
      .getEvent(id, ctrl.signal)
      .then((event) => setState({ status: 'ok', event }))
      .catch((e: Error) => {
        if (e.name === 'AbortError') return;
        if (e instanceof ApiError && e.isNotFound) setState({ status: 'not_found' });
        else setState({ status: 'error', message: e.message });
      });
    return () => ctrl.abort();
  }, [id]);

  if (state.status === 'loading') return <p className="muted">Загрузка…</p>;

  if (state.status === 'not_found') {
    return (
      <div className="empty">
        <h2>Событие не найдено</h2>
        <p>Возможно, его уже удалили.</p>
        <Link to="/schedule" className="btn">
          К расписанию
        </Link>
      </div>
    );
  }

  if (state.status === 'error') {
    return (
      <div className="alert" role="alert">
        Не удалось загрузить событие: {state.message}
      </div>
    );
  }

  const { event } = state;

  return (
    <div className="narrow">
      <div className="page-head">
        <h1>Редактирование</h1>
        <button type="button" className="btn btn--danger" onClick={() => del.request(event)}>
          Удалить
        </button>
      </div>
      <p className="muted">Запись создана {formatDateTime(event.createdAt)}</p>

      <EventForm
        initial={event}
        submitLabel="Сохранить"
        onCancel={() => navigate(-1)}
        onSubmit={async (input) => {
          const saved = await api.updateEvent(event.id, input);
          navigateAfterSave(navigate, saved);
        }}
      />

      <ConfirmDialog open={!!del.target} title="Удалить событие?" busy={del.busy} error={del.error} onConfirm={del.confirm} onCancel={del.cancel}>
        <p>Это действие нельзя отменить.</p>
      </ConfirmDialog>
    </div>
  );
}
