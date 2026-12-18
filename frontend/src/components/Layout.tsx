import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { USE_MOCK } from '../api';

/** Шапка с навигацией. Query-строка (фильтры) переносится между вкладками. */
export function Layout() {
  const { search } = useLocation();
  const tabClass = ({ isActive }: { isActive: boolean }) => (isActive ? 'tab tab--active' : 'tab');

  return (
    <div className="app">
      <header className="header">
        <Link to="/schedule" className="logo">
          🐾 ПитомецТрекер
        </Link>
        <nav className="tabs" aria-label="Разделы">
          <NavLink to={{ pathname: '/schedule', search }} className={tabClass}>
            Расписание
          </NavLink>
          <NavLink to={{ pathname: '/history', search }} className={tabClass}>
            История
          </NavLink>
        </nav>
        <Link to="/events/new" className="btn btn--primary">
          + Добавить событие
        </Link>
      </header>
      {USE_MOCK && <div className="mock-banner">Режим мока: данные хранятся в памяти браузера, бэкенд не используется</div>}
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
