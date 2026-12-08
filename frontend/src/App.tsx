import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { ReportPage } from './ReportPage';
import type { DatasetReport } from './ReportPage';

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
const reportKey = 'dataset-report-v1';
type Result = { filename: string; report: DatasetReport };

function readResult(): Result | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(reportKey) ?? 'null');
    return Array.isArray(saved?.report?.products) ? saved : null;
  } catch { return null; }
}

function getPage() {
  return location.hash === '#/report' ? 'report' : 'upload';
}

export default function App() {
  const [page, setPage] = useState(getPage);
  const [result, setResult] = useState(readResult);
  const [file, setFile] = useState<File | null>(null);
  const [category, setCategory] = useState('Электроника');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [dragging, setDragging] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const navigate = () => { setPage(getPage()); window.scrollTo(0, 0); };
    window.addEventListener('hashchange', navigate);
    return () => window.removeEventListener('hashchange', navigate);
  }, []);
  useEffect(() => {
    document.title = (page === 'upload' ? 'Загрузка датасета' : 'Отчёт по товарам') + ' · Обзор отзывов';
    title.current?.focus({ preventScroll: true });
  }, [page]);

  function selectFile(next?: File) {
    if (!next || busy) return;
    const message = !next.name.toLowerCase().endsWith('.csv') ? 'Выберите файл с расширением .csv.'
      : next.size === 0 ? 'Файл пуст. Выберите CSV с отзывами.'
      : next.size > 100 * 1024 * 1024 ? 'Файл превышает лимит 100 МБ.' : '';
    setError(message);
    setFile(message ? null : next);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file || busy) return;
    setBusy(true);
    setError('');
    try {
      const body = new FormData();
      body.append('file', file);
      body.append('category', category);
      const response = await fetch(API_URL + '/api/datasets/analyze', { method: 'POST', body });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(typeof payload.detail === 'string' ? payload.detail : 'Сервер отклонил файл. Проверьте формат CSV.');
      }
      const next = { filename: file.name, report: await response.json() as DatasetReport };
      setResult(next);
      try {
        sessionStorage.removeItem(reportKey);
        sessionStorage.setItem(reportKey, JSON.stringify(next));
      } catch { /* Большие отчёты остаются в памяти вкладки. */ }
      location.hash = '/report';
    } catch (reason) {
      setError(reason instanceof TypeError ? 'Сервер недоступен. Попробуйте ещё раз.' : reason instanceof Error ? reason.message : 'Ошибка загрузки.');
    } finally { setBusy(false); }
  }

  return <>
    <header className="top"><div className="bar">
      <a className="brand" href="#/upload"><span className="bars" aria-hidden="true"><i/><i/><i/></span>Обзор отзывов</a>
      <nav aria-label="Страницы">
        <a href="#/upload" aria-current={page === 'upload' ? 'page' : undefined}>Загрузка</a>
        <a href="#/report" aria-current={page === 'report' ? 'page' : undefined}>Отчёт</a>
      </nav>
    </div></header>
    <main>
      <h1 ref={title} tabIndex={-1}>{page === 'upload' ? 'Загрузка датасета' : 'Отчёт по товарам'}</h1>
      {page === 'report' ? result ? <ReportPage {...result}/> : <div className="panel empty"><h2>Пока нет отчёта</h2><p>Загрузите CSV с отзывами, чтобы увидеть результаты по товарам.</p><a className="primary" href="#/upload">Загрузить датасет</a></div> : <>
        <p className="sub">Загрузите отзывы, чтобы увидеть оценки, частые жалобы и рекомендации по каждому товару.</p>
        <div className="workspace">
          <form className="panel uploader" onSubmit={submit} aria-busy={busy}>
            <h2>Файл с отзывами</h2>
            <div className={'drop' + (dragging ? ' over' : '')}
              onDragOver={e => { e.preventDefault(); if (!busy) setDragging(true); }}
              onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDragging(false); }}
              onDrop={e => { e.preventDefault(); setDragging(false); selectFile(e.dataTransfer.files[0]); }}>
              <span className="sheet" aria-hidden="true">CSV</span>
              <strong>{file ? file.name : 'Перетащите CSV-файл сюда'}</strong>
              <small>{file ? new Intl.NumberFormat('ru-RU').format(file.size) + ' байт' : 'UTF-8 · до 100 МБ'}</small>
              <input ref={picker} type="file" hidden accept=".csv,text/csv" onChange={e => { selectFile(e.target.files?.[0]); e.target.value = ''; }}/>
              <button type="button" className="pick" disabled={busy} onClick={() => picker.current?.click()}>{file ? 'Заменить файл' : 'Выбрать файл'}</button>
            </div>
            <label htmlFor="category">Категория по умолчанию</label>
            <select id="category" value={category} disabled={busy} onChange={e => setCategory(e.target.value)}>
              <option>Одежда</option><option>Электроника</option><option>Товары для дома</option>
            </select>
            <small>Для строк с пустой или неизвестной категорией.</small>
            {error && <p className="error" role="alert">{error}</p>}
            <div className="footer"><button className="primary" disabled={!file || busy}>{busy ? 'Обрабатываем отзывы…' : 'Сформировать отчёт'} <span aria-hidden="true">→</span></button></div>
          </form>
          <aside className="guide"><h2>Структура CSV</h2><p>Первая строка содержит названия столбцов. Разделитель — запятая, точка с запятой или табуляция.</p>
            <dl>{[['Товар', 'product', 'name', 'product_id'], ['Текст отзыва', 'text', 'reviews.text'], ['Оценка от 1 до 5', 'rating', 'reviews.rating']].map(([label, ...cols]) => <div key={label}><dt>{label}</dt><dd>{cols.map(c => <code key={c}>{c}</code>)}</dd></div>)}</dl>
            <small>Для файлов с разными категориями добавьте столбец <code>category</code>.</small>
          </aside>
        </div>
      </>}
    </main>
  </>;
}

