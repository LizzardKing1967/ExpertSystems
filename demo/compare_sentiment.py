"""Run the same synthetic comparison used by the interface."""
import sys
from pathlib import Path
import joblib
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / 'backend'))
from evaluation import evaluate
result = evaluate(joblib.load(root / 'backend' / 'model.joblib'))
for label, key in [('Модель', 'model'), ('Словарь', 'baseline'), ('Модель на общих ответах', 'model_same'), ('Словарь на общих ответах', 'baseline_same')]:
    metric = result[key]
    print(f"{label}: ответов {metric['answered']}/{metric['total']}, правильно {metric['correct']}, точность среди ответов {metric['accuracy_answered']:.1%}" if metric['accuracy_answered'] is not None else f'{label}: нет ответов')
