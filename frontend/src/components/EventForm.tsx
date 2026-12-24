import { useState, type FormEvent } from 'react';
import { ApiError } from '../api';
import { useEventTypes } from '../hooks/useEventTypes';
import type { EventInput } from '../types';
import { inputValueToIso, isoToInputValue, nowInputValue } from '../utils/datetime';

const COMMENT_LIMIT = 500;

interface Props {
  /** Начальные значения (для редактирования). Без них — пустая форма добавления. */
  initial?: EventInput;
  submitLabel: string;
  onSubmit(input: EventInput): Promise<void>;
  onCancel(): void;
}

/**
 * Одна форма и для добавления, и для редактирования.
 *
 * Валидация — на бэкенде (ТЗ, раздел 8). Форма лишь подсказывает
 * (счётчик символов), но НЕ блокирует отправку: так ошибка 400 от сервера
 * гарантированно видна у поля — это проверка №5 на защите.
 */
export function EventForm({ initial, submitLabel, onSubmit, onCancel }: Props) {
  const { types, loading: typesLoading } = useEventTypes();
  const initialInputValue = initial ? isoToInputValue(initial.eventAt) : '';
  const [type, setType] = useState(initial?.type ?? '');
  const [eventAt, setEventAt] = useState(initial ? initialInputValue : nowInputValue());
  const [comment, setComment] = useState(initial?.comment ?? '');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFieldErrors({});
    setFormError(null);
    try {
      // Если при редактировании поле даты-времени не менялось, сохраняем исходный
      // eventAt с точностью до миллисекунд (input datetime-local не показывает секунды).
      const nextEventAt = initial && eventAt === initialInputValue ? initial.eventAt : inputValueToIso(eventAt);
      await onSubmit({ type, eventAt: nextEventAt, comment });
    } catch (err) {
      if (err instanceof ApiError && err.isValidation) {
        const byField = err.fieldErrors;
        setFieldErrors(byField);
        // Ошибки по полям, которых нет в форме, показываем общим сообщением
        const unknown = Object.keys(byField).filter((f) => !['type', 'eventAt', 'comment'].includes(f));
        setFormError(unknown.length ? unknown.map((f) => byField[f]).join('; ') : err.message);
      } else {
        setFormError(err instanceof Error ? err.message : 'Неизвестная ошибка');
      }
      setSaving(false);
    }
  }

  const tooLong = comment.length > COMMENT_LIMIT;

  return (
    <form className="form" onSubmit={handleSubmit} noValidate>
      {formError && (
        <div className="alert" role="alert">
          {formError}
        </div>
      )}

      <label className="field">
        <span>Тип события</span>
        <select value={type} onChange={(e) => setType(e.target.value)} disabled={typesLoading} aria-invalid={!!fieldErrors.type}>
          <option value="">— выберите тип —</option>
          {types.map((t) => (
            <option key={t.code} value={t.code}>
              {t.label}
            </option>
          ))}
        </select>
        {fieldErrors.type && <small className="error-text">{fieldErrors.type}</small>}
      </label>

      <label className="field">
        <span>Дата и время</span>
        <input type="datetime-local" value={eventAt} onChange={(e) => setEventAt(e.target.value)} aria-invalid={!!fieldErrors.eventAt} />
        <small className="hint">Время в будущем — событие попадёт в расписание, в прошлом — в историю.</small>
        {fieldErrors.eventAt && <small className="error-text">{fieldErrors.eventAt}</small>}
      </label>

      <label className="field">
        <span>Комментарий</span>
        <textarea rows={4} value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Необязательно" aria-invalid={!!fieldErrors.comment} />
        <small className={tooLong ? 'counter counter--over' : 'counter'}>
          {comment.length} / {COMMENT_LIMIT}
        </small>
        {fieldErrors.comment && <small className="error-text">{fieldErrors.comment}</small>}
      </label>

      <div className="form__actions">
        <button type="button" className="btn" onClick={onCancel} disabled={saving}>
          Отмена
        </button>
        <button type="submit" className="btn btn--primary" disabled={saving}>
          {saving ? 'Сохраняю…' : submitLabel}
        </button>
      </div>
    </form>
  );
}
