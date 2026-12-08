"""Сравнение на демонстрационной размеченной выборке; не обучение модели."""
import csv
from pathlib import Path
from expert import classify_texts

POS = ('excellent', 'love', 'great', 'perfect', 'happy', 'comfortable', 'good', 'works well')
NEG = ('broken', 'terrible', 'failed', 'broke', 'missing', 'disappointed', 'leaks', 'wrong item', 'stopped working', 'shrank')

def baseline(text):
    text = text.lower()
    pos, neg = any(x in text for x in POS), any(x in text for x in NEG)
    return 'positive' if pos and not neg else 'negative' if neg and not pos else None

def evaluate(model):
    path = Path(__file__).parent.parent / 'demo' / 'sentiment_comparison.csv'
    with path.open(encoding='utf-8-sig', newline='') as source:
        rows = list(csv.DictReader(source))
    ml = classify_texts(model, [r['text'] for r in rows])
    results = [{'text':row['text'], 'expected':row['expected'], 'model':prediction['label'], 'baseline':baseline(row['text'])} for row, prediction in zip(rows, ml)]
    def metrics(field, subset):
        answered = [r for r in subset if r[field] is not None]
        correct = sum(r[field] == r['expected'] for r in answered)
        return {'total':len(subset), 'answered':len(answered), 'correct':correct, 'accuracy_answered':correct / len(answered) if answered else None}
    same = [r for r in results if r['model'] is not None and r['baseline'] is not None]
    return {'model':metrics('model', results), 'baseline':metrics('baseline', results), 'same_cases':len(same), 'model_same':metrics('model', same), 'baseline_same':metrics('baseline', same), 'results':results}
