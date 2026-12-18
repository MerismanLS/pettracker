import type { PetEvent } from '../types';
import { dayKey, formatDayHeading } from '../utils/datetime';
import { EventCard } from './EventCard';

interface Props {
  events: PetEvent[];
  highlightId?: string;
  onDelete(event: PetEvent): void;
}

/**
 * Хронологический список, сгруппированный по дням.
 * Порядок событий НЕ меняется — он уже правильный из БД (ORDER BY на бэкенде).
 * Группировка лишь вставляет заголовки дней между соседними событиями.
 */
export function EventList({ events, highlightId, onDelete }: Props) {
  const groups: { key: string; heading: string; items: PetEvent[] }[] = [];
  for (const ev of events) {
    const key = dayKey(ev.eventAt);
    const last = groups[groups.length - 1];
    if (last && last.key === key) last.items.push(ev);
    else groups.push({ key, heading: formatDayHeading(ev.eventAt), items: [ev] });
  }

  return (
    <div className="list">
      {groups.map((g) => (
        <section key={g.key} className="day">
          <h3 className="day__heading">{g.heading}</h3>
          {g.items.map((ev) => (
            <EventCard key={ev.id} event={ev} highlighted={ev.id === highlightId} onDelete={onDelete} />
          ))}
        </section>
      ))}
    </div>
  );
}
