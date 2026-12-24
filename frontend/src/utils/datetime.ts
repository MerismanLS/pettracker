// Всё, что связано с датами, собрано здесь.
// Правило: бэкенд и БД работают в UTC (ISO-строки), а пользователь видит
// и вводит местное время. Текущее время фронта синхронизируется с часами БД
// через заголовок X-Server-Time, чтобы расписание и история не расходились.

const pad = (n: number) => String(n).padStart(2, '0');
const INPUT_DATETIME_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/;

let serverClockOffsetMs = 0;

/** Синхронизирует локальные часы клиента с часами БД (PostgreSQL NOW()). */
export function syncServerClock(serverIso: string | null | undefined): void {
  if (!serverIso) return;
  const serverMs = Date.parse(serverIso);
  if (!Number.isNaN(serverMs)) {
    serverClockOffsetMs = serverMs - Date.now();
  }
}

/** Текущий момент (мс) по часам БД/сервера */
export function serverNowMs(): number {
  return Date.now() + serverClockOffsetMs;
}

/** Текущий момент (Date) по часам БД/сервера */
export function serverNow(): Date {
  return new Date(serverNowMs());
}

/** ISO (UTC) → значение для <input type="datetime-local">: "2026-12-14T12:30" (местное время) */
export function isoToInputValue(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return (
    `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}` +
    `T${pad(d.getHours())}:${pad(d.getMinutes())}`
  );
}

/** Значение datetime-local (местное время) → ISO в UTC. Пустая/битая строка → '' (пусть решает бэкенд). */
export function inputValueToIso(value: string): string {
  if (!value) return '';
  const match = INPUT_DATETIME_RE.exec(value.trim());
  if (match) {
    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const hour = Number(match[4]);
    const minute = Number(match[5]);
    const second = match[6] ? Number(match[6]) : 0;
    const d = new Date(year, month - 1, day, hour, minute, second, 0);
    // Проверяем, что календарная дата не «перетекла» (например, 31 февраля → 3 марта)
    if (
      d.getFullYear() === year &&
      d.getMonth() === month - 1 &&
      d.getDate() === day &&
      d.getHours() === hour &&
      d.getMinutes() === minute &&
      d.getSeconds() === second
    ) {
      return d.toISOString();
    }
    return value;
  }
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : d.toISOString();
}

/** Текущий момент по часам сервера в формате datetime-local — значение по умолчанию для новой формы */
export function nowInputValue(): string {
  return isoToInputValue(serverNow().toISOString());
}

/** Начало дня 'YYYY-MM-DD' по местному времени → ISO UTC (граница «с» включается) */
export function dayStartIso(day: string): string {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(y, m - 1, d, 0, 0, 0, 0).toISOString();
}

/** Конец дня 'YYYY-MM-DD' по местному времени → ISO UTC (граница «по» включается) */
export function dayEndIso(day: string): string {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(y, m - 1, d, 23, 59, 59, 999).toISOString();
}

const timeFmt = new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' });
const dayFmt = new Intl.DateTimeFormat('ru-RU', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
const fullFmt = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short' });

export const formatTime = (iso: string) => timeFmt.format(new Date(iso));
export const formatDateTime = (iso: string) => fullFmt.format(new Date(iso));

/** Ключ дня для группировки списка (местное время) */
export function dayKey(iso: string): string {
  const d = new Date(iso);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** Заголовок дня: «Сегодня», «Завтра», «Вчера» или полная дата */
export function formatDayHeading(iso: string): string {
  const key = dayKey(iso);
  const today = serverNow();
  const shift = (days: number) => dayKey(new Date(today.getFullYear(), today.getMonth(), today.getDate() + days).toISOString());
  if (key === shift(0)) return 'Сегодня';
  if (key === shift(1)) return 'Завтра';
  if (key === shift(-1)) return 'Вчера';
  const text = dayFmt.format(new Date(iso));
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const rtf = new Intl.RelativeTimeFormat('ru', { numeric: 'auto' });

/** «через 3 часа», «2 дня назад» — подсказка рядом со временем */
export function formatRelative(iso: string, now = serverNowMs()): string {
  const diffSec = Math.round((new Date(iso).getTime() - now) / 1000);
  const abs = Math.abs(diffSec);
  if (abs < 60) return rtf.format(0, 'second');
  if (abs < 3600) return rtf.format(Math.round(diffSec / 60), 'minute');
  if (abs < 86400) return rtf.format(Math.round(diffSec / 3600), 'hour');
  // Для дней считаем разницу календарных дат, а не 24-часовых интервалов,
  // иначе событие завтра в 23:00 превратится в «послезавтра».
  const d = new Date(iso);
  const n = new Date(now);
  const dayDiff = Math.round(
    (Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - Date.UTC(n.getFullYear(), n.getMonth(), n.getDate())) / 86_400_000,
  );
  return rtf.format(dayDiff, 'day');
}
