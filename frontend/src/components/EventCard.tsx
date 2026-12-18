import { Link } from 'react-router-dom';
import { useEventTypes } from '../hooks/useEventTypes';
import type { PetEvent } from '../types';
import { formatRelative, formatTime } from '../utils/datetime';

interface Props {
  event: PetEvent;
  highlighted?: boolean;
  onDelete(event: PetEvent): void;
}

export function EventCard({ event, highlighted, onDelete }: Props) {
  const { labelOf, colorIndexOf } = useEventTypes();

  return (
    <article className={`card card--c${colorIndexOf(event.type) % 6}${highlighted ? ' card--highlight' : ''}`}>
      <div className="card__time">
        <time dateTime={event.eventAt}>{formatTime(event.eventAt)}</time>
        <span className="card__relative">{formatRelative(event.eventAt)}</span>
      </div>
      <div className="card__body">
        <span className="badge">{labelOf(event.type)}</span>
        {/* Комментарий выводится как текст: React сам экранирует HTML.
            dangerouslySetInnerHTML не используется (ТЗ, раздел 8). */}
        {event.comment ? <p className="card__comment">{event.comment}</p> : <p className="card__comment card__comment--empty">Без комментария</p>}
      </div>
      <div className="card__actions">
        <Link to={`/events/${encodeURIComponent(event.id)}/edit`} className="btn btn--small">
          Изменить
        </Link>
        <button type="button" className="btn btn--small btn--danger" onClick={() => onDelete(event)}>
          Удалить
        </button>
      </div>
    </article>
  );
}
