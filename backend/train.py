"""Train text-only TF-IDF + logistic regression on the original Amazon CSV."""
import argparse
from pathlib import Path
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

parser = argparse.ArgumentParser()
parser.add_argument('csv', help='Path to Datafiniti CSV')
args = parser.parse_args()
df = pd.read_csv(args.csv, usecols=['reviews.text', 'reviews.rating'], low_memory=False).dropna()
df['reviews.rating'] = pd.to_numeric(df['reviews.rating'], errors='coerce')
df = df[df['reviews.rating'].between(1, 5)].drop_duplicates(subset=['reviews.text'])
df['label'] = df['reviews.rating'].map(lambda x: 'negative' if x <= 2 else 'neutral' if x == 3 else 'positive')
train, test = train_test_split(df, test_size=.2, random_state=42, stratify=df['label'])
model = make_pipeline(TfidfVectorizer(max_features=12000, min_df=2, sublinear_tf=True, ngram_range=(1, 2)), LogisticRegression(max_iter=1000, class_weight='balanced', random_state=42))
model.fit(train['reviews.text'], train['label'])
print(classification_report(test['label'], model.predict(test['reviews.text']), zero_division=0))
path = Path(__file__).parent / 'model.joblib'
joblib.dump(model, path)
print(f'Saved {path}; train={len(train)}, test={len(test)}')
