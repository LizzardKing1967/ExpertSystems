from pathlib import Path
from typing import Literal
import joblib
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from expert import ExpertSystem, classify_texts
from dataset import analyze_dataset
from storage import save_report, list_reports, get_report
from evaluation import evaluate

app = FastAPI(title='Анализ отзывов')
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173', 'http://127.0.0.1:5173'], allow_methods=['*'], allow_headers=['*'])
expert = ExpertSystem()
model_path = Path(__file__).parent / 'model.joblib'
model = joblib.load(model_path) if model_path.exists() else None

class Review(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    category: Literal['electronics', 'appliances', 'clothing']
    rating: int | None = Field(default=None, ge=1, le=5)
    verified_purchase: bool | None = None
    account_days: int | None = Field(default=None, ge=0)
    reviews_total: int | None = Field(default=None, ge=0)

@app.get('/api/health')
def health():
    return {'model_ready': model is not None}

@app.get('/api/demo-comparison')
def demo_comparison():
    if model is None:
        raise HTTPException(503, 'Модель не обучена')
    return evaluate(model)

@app.post('/api/dataset')
def dataset(file: UploadFile = File(...), category: Literal['electronics', 'appliances', 'clothing'] = Form('electronics')):
    if model is None:
        raise HTTPException(503, 'Модель не обучена')
    if not (file.filename or '').lower().endswith('.csv'):
        raise HTTPException(400, 'Загрузите CSV-файл')
    file.file.seek(0, 2)
    if file.file.tell() > 700 * 1024 * 1024:
        raise HTTPException(413, 'Файл больше 700 МБ')
    report = analyze_dataset(file.file, model, category)
    report['report_id'] = save_report(file.filename, report)
    return report

@app.get('/api/reports')
def reports():
    return list_reports()

@app.get('/api/reports/{report_id}')
def report(report_id: str):
    doc = get_report(report_id)
    if doc is None:
        raise HTTPException(404, 'Отчёт не найден')
    return {**doc['report'], 'report_id': doc['id']}

@app.post('/api/analyze')
def analyze(review: Review):
    if not review.text.strip():
        raise HTTPException(422, 'Введите текст отзыва')
    if model is None:
        raise HTTPException(503, 'Модель не обучена. Выполните backend/train.py и перезапустите сервер.')
    ml = classify_texts(model, [review.text])[0]
    return {'sentiment': ml['label'], 'sentiment_score': ml['sentiment_score'], 'probabilities': ml['probabilities'], 'recognized_terms': ml['recognized_terms'], 'expert': expert.analyze(review.text, review.rating, review.verified_purchase, review.account_days, review.reviews_total, review.category, ml)}

frontend = Path(__file__).parent.parent / 'frontend' / 'dist'
if frontend.exists():
    app.mount('/', StaticFiles(directory=frontend, html=True), name='frontend')
