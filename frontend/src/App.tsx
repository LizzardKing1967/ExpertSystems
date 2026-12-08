import { FormEvent, useState } from 'react';

type Fact = { attribute: string; aspect?: string; value: string | boolean; target?: string; cf: number; source: string; markers?: string[] };
type Trace = { rule_id: string; rule_name: string; explanation: string; conclusion_cf: number };
type Analysis = { facts: Fact[]; action: string; flags: string[]; recommendations: string[]; rating_adjustment: string | null; trace: Trace[]; ml_prediction?: { predicted_rating: number; rating_class: string; confidence: number; model_name: string; model_version: string } | null };

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export default function App() {
  const [productId, setProductId] = useState('jacket-001');
  const [productName, setProductName] = useState('Куртка демисезонная');
  const [category, setCategory] = useState('Одежда');
  const [text, setText] = useState('Куртка красивая, но маломерит, доставку ждала две недели');
  const [rating, setRating] = useState(3);
  const [verified, setVerified] = useState(true);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_URL}/api/reviews/analyze`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: productId, product_name: productName, category, text, rating, verified_purchase: verified }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? 'Не удалось проанализировать отзыв');
      setAnalysis(payload.analysis);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Неизвестная ошибка');
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="page">
      <header>
        <p className="eyebrow">Учебный проект</p>
        <h1>Экспертная система отзывов</h1>
        <p className="lead">Детерминированный анализ аспектов, правил и коэффициентов уверенности.</p>
      </header>
      <section className="layout">
        <form className="panel" onSubmit={submit}>
          <h2>Новый отзыв</h2>
          <label>Артикул<input value={productId} onChange={(e) => setProductId(e.target.value)} required /></label>
          <label>Товар<input value={productName} onChange={(e) => setProductName(e.target.value)} required /></label>
          <label>Категория<select value={category} onChange={(e) => setCategory(e.target.value)}><option>Одежда</option><option>Электроника</option><option>Товары для дома</option></select></label>
          <label>Оценка<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((value) => <option key={value}>{value}</option>)}</select></label>
          <label>Текст отзыва<textarea value={text} onChange={(e) => setText(e.target.value)} rows={6} required /></label>
          <label className="checkbox"><input type="checkbox" checked={verified} onChange={(e) => setVerified(e.target.checked)} /> Подтверждённая покупка</label>
          <button disabled={loading}>{loading ? 'Анализируем…' : 'Проанализировать'}</button>
          {error && <p className="error">{error}</p>}
        </form>
        <section className="panel result">
          <h2>Заключение</h2>
          {!analysis && <p className="muted">Отправьте отзыв, чтобы увидеть вывод экспертной системы.</p>}
          {analysis && <>
            <dl className="summary"><div><dt>Действие</dt><dd>{analysis.action}</dd></div><div><dt>Корректировка</dt><dd>{analysis.rating_adjustment ?? 'Нет'}</dd></div></dl>
            {analysis.ml_prediction && <div className="ml-result"><strong>ML-прогноз:</strong> {analysis.ml_prediction.predicted_rating.toFixed(2)} / 5 · {analysis.ml_prediction.rating_class}<span>{analysis.ml_prediction.model_name}, надёжность по MAE: {analysis.ml_prediction.confidence.toFixed(2)}</span></div>}
            {analysis.flags.length > 0 && <Notice title="Флаги" values={analysis.flags} />}
            {analysis.recommendations.length > 0 && <Notice title="Рекомендации" values={analysis.recommendations} />}
            <h3>Извлечённые факты</h3>
            <ul>{analysis.facts.map((fact, index) => <li key={index}><strong>{fact.aspect ?? fact.attribute}:</strong> {String(fact.value)} · CF {fact.cf.toFixed(2)} · {fact.source}</li>)}</ul>
            <h3>Трассировка правил</h3>
            {analysis.trace.length === 0 ? <p className="muted">Продукционные правила не сработали.</p> : <ol>{analysis.trace.map((item) => <li key={item.rule_id}><strong>{item.rule_id}</strong> — {item.rule_name} (CF вывода: {item.conclusion_cf.toFixed(2)}). {item.explanation}</li>)}</ol>}
          </>}
        </section>
      </section>
    </main>
  );
}

function Notice({ title, values }: { title: string; values: string[] }) {
  return <div className="notice"><strong>{title}:</strong> {values.join('; ')}</div>;
}

