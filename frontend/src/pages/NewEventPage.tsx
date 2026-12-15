import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import { EventForm } from '../components/EventForm';
import { navigateAfterSave } from './navigateAfterSave';

export function NewEventPage() {
  const navigate = useNavigate();

  return (
    <div className="narrow">
      <h1>Новое событие</h1>
      <EventForm
        submitLabel="Добавить"
        onCancel={() => navigate(-1)}
        onSubmit={async (input) => {
          const saved = await api.createEvent(input);
          navigateAfterSave(navigate, saved);
        }}
      />
    </div>
  );
}
