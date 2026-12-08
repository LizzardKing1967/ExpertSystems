"""Механизм прямого вывода по базе знаний."""
import re
from dataclasses import asdict
from knowledge import Fact, RULES, DECISION_RULES, ML_CONFIDENCE_THRESHOLD, REVIEW_PRIORITY_WEIGHTS, REVIEW_PRIORITY_THRESHOLDS, SENTIMENT_PRIORITY_BANDS

def review_priority(evidence, trace):
    """Объяснимый приоритет ручной проверки; баллы не являются вероятностью."""
    reasons = []
    def add(key, message):
        reasons.append({'code': key, 'points': REVIEW_PRIORITY_WEIGHTS[key], 'text': message})
    if evidence['rating'] is not None and evidence['rating'] <= 2:
        add('low_rating', 'Низкая оценка покупателя (1–2)')
    sentiment_score = evidence.get('sentiment_score')
    if sentiment_score is not None:
        for threshold, points in SENTIMENT_PRIORITY_BANDS:
            if sentiment_score <= threshold:
                reasons.append({'code': 'sentiment_score', 'points': points, 'text': f'Негативный sentiment_score {sentiment_score:.3f}'})
                break
    if evidence['conflict']:
        add('conflict', 'Противоречие оценки и прогноза модели')
    if not evidence['recognized_terms']:
        add('unrecognized', 'Модель не нашла признаков в своём словаре')
    # Маркеры аспектов учитываются только при негативном основании;
    # флаги модерации учитываются независимо от тональности.
    eligible_rules = [t for t in trace if t.get('attribute') == 'флаг' or evidence.get('eligible', False)]
    weighted_rules = sorted(eligible_rules, key=lambda t: (-t['weight'], t['id']))
    if weighted_rules:
        strongest = weighted_rules[0]
        reasons.append({'code':'rule_weight', 'points':strongest['weight'], 'text':f"Вес правила {strongest['id']}: {strongest['explanation']} (максимальный из подходящих)"})
    score = sum(r['points'] for r in reasons)
    level = 'high' if score >= REVIEW_PRIORITY_THRESHOLDS['high'] else 'medium' if score >= REVIEW_PRIORITY_THRESHOLDS['medium'] else 'low'
    return {'score': score, 'level': level, 'reasons': reasons, 'matched_rule_weights': [{'id':t['id'], 'weight':t['weight'], 'counted':bool(weighted_rules and t['id']==weighted_rules[0]['id'])} for t in weighted_rules]}

def classify_texts(model, texts):
    """Одинаковый ML-вход для одиночного отзыва и пакетного анализа."""
    vectors = model.named_steps['tfidfvectorizer'].transform(texts)
    probabilities = model.named_steps['logisticregression'].predict_proba(vectors)
    coverage = vectors.getnnz(axis=1)
    output = []
    for scores, terms in zip(probabilities, coverage):
        values = {str(label): float(score) for label, score in zip(model.classes_, scores)}
        label = max(values, key=values.get)
        sentiment_score = values['positive'] - values['negative'] if terms else None
        output.append({'label': label if terms else None, 'confidence': values[label] if terms else None,
                       'probabilities': values if terms else None, 'sentiment_score': sentiment_score, 'recognized_terms': int(terms)})
    return output

class ExpertSystem:
    def __init__(self):
        self.rules = sorted(RULES, key=lambda rule: -rule.priority)
        self.patterns = {rule.id: re.compile(rule.pattern, re.I) for rule in self.rules if rule.condition == 'text'}

    def analyze(self, text, rating=None, verified=None, account_days=None, reviews_total=None, category='electronics', ml=None):
        facts = [asdict(Fact('категория', category, 1.0, 'ввод'))]
        if rating is not None and 1 <= rating <= 5:
            facts.append(asdict(Fact('оценка', str(rating), 1.0, 'ввод')))
        else:
            rating = None
        label = ml.get('label') if ml else None
        confidence = ml.get('confidence') if ml else None
        if label is not None and confidence is not None:
            facts.append(asdict(Fact('общая тональность', label, float(confidence), 'ML: TF-IDF + логистическая регрессия')))
            if ml.get('sentiment_score') is not None:
                facts.append(asdict(Fact('sentiment_score', f"{ml['sentiment_score']:.3f}", float(confidence), 'ML: P(positive) − P(negative)')))
        else:
            facts.append(asdict(Fact('общая тональность', 'не определена', 0.0, 'ML: нет известных признаков')))
        strong = label is not None and confidence is not None and confidence >= ML_CONFIDENCE_THRESHOLD
        rating_negative = rating is not None and rating <= 2
        rating_positive = rating is not None and rating >= 4
        conflict = bool(strong and ((rating_negative and label == 'positive') or (rating_positive and label == 'negative')))
        if conflict:
            decision = 'EVIDENCE-CONFLICT'
        elif rating_negative and strong and label == 'negative':
            decision = 'EVIDENCE-BOTH'
        elif rating_negative:
            decision = 'EVIDENCE-RATING'
        elif strong and label == 'negative':
            decision = 'EVIDENCE-ML'
        else:
            decision = 'EVIDENCE-NONE'
        eligible = decision in ('EVIDENCE-BOTH', 'EVIDENCE-RATING', 'EVIDENCE-ML')
        facts.append(asdict(Fact('основание для рекомендаций', decision, 1.0, 'правило вывода')))
        evidence = {'rule': decision, 'eligible': eligible, 'conflict': conflict, 'explanation': DECISION_RULES[decision], 'rating': rating,
                    'ml_label': label, 'ml_confidence': float(confidence) if confidence is not None else None,
                    'sentiment_score': ml.get('sentiment_score') if ml else None, 'recognized_terms': ml.get('recognized_terms', 0) if ml else 0}
        trace = []
        for rule in self.rules:
            if category not in rule.categories and not (category == 'unknown' and len(rule.categories) == 3):
                continue
            if rule.condition == 'text':
                matched = bool(self.patterns[rule.id].search(text))
            elif rule.condition == 'new_unverified_author':
                matched = verified is False and account_days is not None and account_days < 7 and reviews_total == 1
            else:
                raise ValueError(f'Неизвестное условие правила: {rule.condition}')
            if matched:
                facts.append(asdict(Fact(rule.attribute, rule.conclusion, rule.cf, rule.id)))
                trace.append({'id': rule.id, 'cf': rule.cf, 'weight':rule.weight, 'attribute':rule.attribute, 'explanation': rule.explanation, 'recommendation': rule.recommendation})
        return {'facts': facts, 'trace': trace, 'evidence': evidence, 'priority':review_priority(evidence, trace), 'action': 'проверить' if conflict or any(f['attribute'] == 'флаг' for f in facts) else 'обычная очередь', 'note': 'Тональность относится ко всему отзыву; упоминание аспекта не доказывает жалобу на него. Оценка модели не калибрована.'}
