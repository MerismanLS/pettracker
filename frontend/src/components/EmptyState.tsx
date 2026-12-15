import { Link } from 'react-router-dom';

interface Props {
  title: string;
  hint: string;
  filtered: boolean;
  onReset(): void;
}

/** Пустой экран — это нормальное состояние, а не ошибка (ТЗ, раздел 9) */
export function EmptyState({ title, hint, filtered, onReset }: Props) {
  return (
    <div className="empty">
      <div className="empty__icon" aria-hidden>
        🐶
      </div>
      <h2>{title}</h2>
      <p>{filtered ? 'По выбранным фильтрам ничего не найдено.' : hint}</p>
      {filtered ? (
        <button type="button" className="btn" onClick={onReset}>
          Сбросить фильтры
        </button>
      ) : (
        <Link to="/events/new" className="btn btn--primary">
          Добавить событие
        </Link>
      )}
    </div>
  );
}
