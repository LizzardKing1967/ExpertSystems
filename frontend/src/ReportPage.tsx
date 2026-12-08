import { useState } from 'react';

type Counts = [string, number][];
type Product = {
  product_id: string;
  product_name: string;
  category: string;
  reviews_total: number;
  average_rating: number;
  negative_aspects: Counts;
  recommendations: Counts;
  ranked_recommendations?: { text: string; count: number; mean_cf: number; score: number; rule_ids: string[] }[];
  flags: Counts;
  rules?: { rule_id: string; explanation: string; cf: number; count: number; examples: string[] }[];
  examples: { text: string; rating: number; action: string }[];
};
export type DatasetReport = {
  reviews_processed: number;
  rows_skipped: number;
  products_total: number;
  model_available: boolean;
  products: Product[];
};

function Findings({ title, items }: { title: string; items: Counts }) {
  return items.length > 0 && <div className="findings"><h3>{title}</h3>
    <ul>{items.map(([name, count]) => <li key={name}>{name} <b>{count}</b></li>)}</ul>
  </div>;
}

export function ReportPage({ filename, report }: { filename: string; report: DatasetReport }) {
  const [query, setQuery] = useState('');
  const [limit, setLimit] = useState(20);
  const term = query.trim().toLocaleLowerCase();
  const products = report.products.filter(p => [p.product_name, p.product_id, p.category].some(v => v.toLocaleLowerCase().includes(term)));
  return <>
    <div className="report-head"><p className="sub">{filename} · {report.model_available ? 'Правила и ML' : 'Анализ по правилам'}</p><a className="pick" href="#/upload">Загрузить другой CSV</a></div>
    <dl className="stats">
      {Object.entries({'Обработано отзывов': report.reviews_processed, 'Товаров': report.products_total, 'Пропущено строк': report.rows_skipped}).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value.toLocaleString('ru-RU')}</dd></div>)}
    </dl>
    <section className="panel results"><h2>Товары</h2>
      <input type="search" value={query} aria-label="Поиск по товарам" placeholder="Название, артикул или категория" onChange={e => { setQuery(e.target.value); setLimit(20); }}/>
      {products.slice(0, limit).map(p => <details className="product" key={JSON.stringify([p.product_id, p.product_name, p.category])}>
        <summary><span><strong>{p.product_name}</strong><small>{p.category} · Отзывов {p.reviews_total}</small></span><b aria-label={'Средняя оценка ' + p.average_rating}>{p.average_rating.toLocaleString('ru-RU')} / 5</b></summary>
        <div className="body">
          <Findings title="Негативные аспекты" items={p.negative_aspects}/>
          {p.ranked_recommendations ? <div className="findings"><h3>Рекомендации по приоритету</h3>
            <p className="muted">Приоритет учитывает CF, значимость правила и число отзывов.</p>
            <ol>{p.ranked_recommendations.map(item => <li key={item.text}>{item.text}
              <small>Приоритет {item.score.toFixed(2)} · отзывов {item.count} · средний CF {item.mean_cf.toFixed(2)} · {item.rule_ids.join(', ')}</small>
            </li>)}</ol>
          </div> : <Findings title="Рекомендации" items={p.recommendations}/>}
          <Findings title="Флаги" items={p.flags}/>
          {!!p.rules?.length && <details className="rule-list"><summary>Сработавшие правила и факты ({p.rules.length})</summary>
            {p.rules.map(rule => <div key={rule.rule_id}><strong>{rule.rule_id}</strong> · {rule.explanation} · CF {rule.cf} · отзывов {rule.count}
              {rule.examples.map((example, index) => <blockquote key={index}>{example}</blockquote>)}
            </div>)}
          </details>}
          {!p.flags.length && !p.negative_aspects.length && !p.recommendations.length && <p>Правила не выявили проблем.</p>}
          <h3>Примеры отзывов</h3>
          {p.examples.map((e, index) => <blockquote key={index}>{e.text}<small>{e.rating}/5 · {e.action}</small></blockquote>)}
        </div>
      </details>)}
      {!products.length && <p>По вашему запросу товаров не найдено.</p>}
      {products.length > limit && <button className="pick" onClick={() => setLimit(limit + 20)}>Показать ещё</button>}
    </section>
  </>;
}
