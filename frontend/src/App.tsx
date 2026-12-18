import { Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { EditEventPage } from './pages/EditEventPage';
import { EventsPage } from './pages/EventsPage';
import { NewEventPage } from './pages/NewEventPage';

/** Карта экранов приложения (клиентская маршрутизация) */
export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/schedule" replace />} />
        <Route path="schedule" element={<EventsPage key="upcoming" mode="upcoming" />} />
        <Route path="history" element={<EventsPage key="past" mode="past" />} />
        <Route path="events/new" element={<NewEventPage />} />
        <Route path="events/:id/edit" element={<EditEventPage />} />
        <Route path="*" element={<Navigate to="/schedule" replace />} />
      </Route>
    </Routes>
  );
}
