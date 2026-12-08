"""Локальное документное хранилище сохранённых отчётов."""
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4
from tinydb import TinyDB, Query

DB_PATH = Path(__file__).parent / 'data' / 'marketplace.json'
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
db = TinyDB(DB_PATH, ensure_ascii=False, indent=2)
lock = RLock()

def save_report(filename, report):
    document = {'id': str(uuid4()), 'filename': filename, 'created_at': datetime.now(timezone.utc).isoformat(), 'rows': report['rows'], 'seller_count': report['seller_count'], 'product_count': report['product_count'], 'report': report}
    with lock:
        db.insert(document)
    return document['id']

def list_reports():
    with lock:
        return [{key: doc[key] for key in ('id','filename','created_at','rows','seller_count','product_count')} for doc in reversed(db.all())]

def get_report(report_id):
    with lock:
        return db.get(Query().id == report_id)
