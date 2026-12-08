import io
import csv
from collections import Counter, defaultdict
import pandas as pd
from fastapi import HTTPException
from expert import ExpertSystem, classify_texts

TEXT = ['reviews.text', 'text', 'review', 'review_text', 'текст отзыва', 'отзыв', 'текст']
PRODUCT = ['name', 'product', 'product_name', 'product_id', 'название товара', 'товар', 'id товара']
RATING = ['reviews.rating', 'rating', 'оценка', 'рейтинг']
SELLER = ['seller', 'seller_name', 'seller_id', 'продавец', 'продавец_id']
PRODUCT_ID = ['product_id', 'sku', 'артикул', 'id товара']
CATEGORY = ['category', 'category_id', 'категория']
BRAND = ['brand', 'бренд']
DATE = ['reviews.date', 'date', 'review_date', 'дата', 'дата отзыва']
VERIFIED = ['verified_purchase', 'reviews.didpurchase', 'подтверждена покупка']
ACCOUNT_DAYS = ['account_days', 'возраст аккаунта']
REVIEW_COUNT = ['reviews_total', 'число отзывов']
def category_value(value, fallback):
    if value is None or pd.isna(value) or not str(value).strip():
        return fallback
    v = str(value).strip().lower()
    aliases = {'electronics':'electronics', 'электроника':'electronics', 'appliances':'appliances', 'бытовая техника':'appliances', 'clothing':'clothing', 'одежда':'clothing'}
    return aliases.get(v, 'unknown')

def optional_bool(value):
    if pd.isna(value): return None
    s = str(value).strip().lower()
    return True if s in ('true', '1', 'yes', 'да') else False if s in ('false', '0', 'no', 'нет') else None
from knowledge import RULES, ISSUE_GROUPS, ISSUE_ATTENTION
RECOMMENDATIONS = {rule.id: rule.recommendation for rule in RULES if rule.recommendation}

def choose(columns, candidates):
    mapping = {str(c).strip().lower(): c for c in columns}
    return next((mapping[x] for x in candidates if x in mapping), None)

def analyze_dataset(contents, model, category='electronics'):
    source = io.BytesIO(contents) if isinstance(contents, bytes) else contents
    source.seek(0)
    try:
        sample = source.read(65536).decode('utf-8-sig', errors='ignore')
        source.seek(0)
        delimiter = csv.Sniffer().sniff(sample, delimiters=',;\t').delimiter
        reader = pd.read_csv(source, sep=delimiter, encoding='utf-8-sig', chunksize=5000, low_memory=False)
        df = next(reader)
    except (ValueError, UnicodeError, csv.Error, StopIteration, pd.errors.ParserError) as exc:
        raise HTTPException(400, f'Не удалось прочитать CSV в UTF-8: {exc}') from exc
    text_col, product_col, rating_col = choose(df.columns, TEXT), choose(df.columns, PRODUCT), choose(df.columns, RATING)
    cols = {key: choose(df.columns, aliases) for key, aliases in [('seller', SELLER), ('product_id', PRODUCT_ID), ('category', CATEGORY), ('brand', BRAND), ('date', DATE), ('verified', VERIFIED), ('account_days', ACCOUNT_DAYS), ('reviews_total', REVIEW_COUNT)]}
    if text_col is None or product_col is None:
        raise HTTPException(400, 'Нужны столбцы текста и товара: reviews.text и name либо text и product.')
    groups = defaultdict(lambda: {'count': 0, 'covered': 0, 'sentiments': Counter(), 'ratings': [], 'rules': Counter(), 'examples': defaultdict(list), 'evidence_examples': defaultdict(list), 'issues':defaultdict(lambda: {'count':0, 'high_priority':0, 'examples':[], 'rules':Counter()}), 'decisions': Counter(), 'conflicts': [], 'priority_counts':Counter(), 'priority_reviews':[], 'unrecognized_examples':[], 'quality_dates': [], 'dated_reviews': [], 'small_dates': [], 'latest_date': None, 'brands': Counter()})
    moderation = []
    expert = ExpertSystem()
    rows = 0
    try:
        from itertools import chain
        for chunk in chain([df], reader):
            rows += process_chunk(chunk, text_col, product_col, rating_col, model, expert, groups, category, cols, moderation)
    except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
        raise HTTPException(400, f'Не удалось прочитать CSV в UTF-8: {exc}') from exc
    if not rows:
        raise HTTPException(400, 'Нет строк с заполненными текстом и товаром.')
    products = []
    for (seller, product_id, name, product_category), group in groups.items():
        recs = [{'rule': rule, 'text': RECOMMENDATIONS[rule], 'count': count, 'examples': group['examples'][rule], 'evidence_examples':group['evidence_examples'][rule]} for rule, count in group['rules'].most_common()]
        issues = []
        for issue_id, found in group['issues'].items():
            share = found['count'] / group['count']
            level = 'high' if found['count'] >= ISSUE_ATTENTION['high_count'] and share >= ISSUE_ATTENTION['high_share'] else 'medium' if found['count'] >= ISSUE_ATTENTION['medium_count'] and share >= ISSUE_ATTENTION['medium_share'] else 'normal'
            issues.append({'id':issue_id, 'name':ISSUE_GROUPS[issue_id]['name'], 'recommendation':ISSUE_GROUPS[issue_id]['recommendation'], 'count':found['count'], 'total':group['count'], 'share':share, 'high_priority':found['high_priority'], 'level':level, 'rules':dict(found['rules']), 'examples':found['examples']})
        issues.sort(key=lambda x: (-x['count'], x['name']))
        alerts = []
        if group['quality_dates']:
            end = group['latest_date']
            recent = sum(0 <= (end - d).days < 14 for d in group['quality_dates'])
            previous = sum(14 <= (end - d).days < 28 for d in group['quality_dates'])
            if previous >= 2 and recent > previous * 2:
                alerts.append({'rule':'TREND-01', 'text':f'Рост отзывов с признаками проблем качества: {previous} за предыдущие 14 дней и {recent} за последние 14 дней; конец периода — {end.date()}. Проверьте товар и партию.', 'cf':.7})
        if product_category == 'clothing' and group['latest_date'] is not None:
            end = group['latest_date']
            total30 = sum(0 <= (end - d).days < 30 for d in group['dated_reviews'])
            small30 = sum(0 <= (end - d).days < 30 for d in group['small_dates'])
            if total30 >= 3 and small30 / total30 >= .3:
                alerts.append({'rule':'SIZE-30', 'text':f'Маломерит: {small30} из {total30} датированных отзывов за 30 дней до {end.date()}. Проверьте размерную сетку и замеры.', 'cf':.8})
        products.append({'seller':seller, 'product_id':product_id, 'name': name, 'category':product_category, 'brand':group['brands'].most_common(1)[0][0] if group['brands'] else None, 'count': group['count'], 'covered': group['covered'], 'sentiments': dict(group['sentiments']), 'avg_rating': round(sum(group['ratings']) / len(group['ratings']), 2) if group['ratings'] else None, 'issues':issues, 'recommendations': recs, 'alerts':alerts, 'evidence_counts':dict(group['decisions']), 'conflicts':group['conflicts'], 'priority_counts':dict(group['priority_counts']), 'priority_reviews':group['priority_reviews'], 'unrecognized_examples':group['unrecognized_examples']})
    products.sort(key=lambda p: (-p['count'], p['name']))
    moderation.sort(key=lambda item: -item['cf'])
    return {'rows': rows, 'truncated': False, 'product_count': len(products), 'seller_count':len({p['seller'] for p in products}), 'products': products, 'moderation':moderation[:200], 'moderation_count':len(moderation), 'columns': {'text': text_col, 'product': product_col, 'rating': rating_col, **cols}}

def process_chunk(df, text_col, product_col, rating_col, model, expert, groups, category, cols, moderation):
    df = df.dropna(subset=[text_col, product_col]).copy()
    df[text_col] = df[text_col].astype(str).str.strip().str.slice(0, 10000)
    df[product_col] = df[product_col].astype(str).str.strip()
    df = df[(df[text_col] != '') & (df[product_col] != '')]
    if df.empty:
        return 0
    texts = df[text_col].tolist()
    predictions = classify_texts(model, texts)
    for i, (_, row) in enumerate(df.iterrows()):
        def val(key, default=''):
            col = cols[key]
            return str(row[col]).strip() if col and pd.notna(row[col]) and str(row[col]).strip() else default
        seller = val('seller', 'Продавец не указан')
        product_id = val('product_id', row[product_col])
        product_category = category_value(row[cols['category']] if cols['category'] else None, category)
        group = groups[(seller, product_id, row[product_col], product_category)]
        group['count'] += 1
        brand = val('brand')
        if brand: group['brands'][brand] += 1
        date = pd.to_datetime(row[cols['date']], errors='coerce', utc=True) if cols['date'] else None
        if date is not None and pd.notna(date) and (group['latest_date'] is None or date > group['latest_date']): group['latest_date'] = date
        if date is not None and pd.notna(date): group['dated_reviews'].append(date)
        rating = None
        if rating_col:
            rating = pd.to_numeric(row[rating_col], errors='coerce')
            if pd.notna(rating) and 1 <= rating <= 5:
                group['ratings'].append(float(rating))
        if predictions[i]['label'] is not None:
            group['covered'] += 1
            group['sentiments'][predictions[i]['label']] += 1
        verified = optional_bool(row[cols['verified']]) if cols['verified'] else None
        days = pd.to_numeric(row[cols['account_days']], errors='coerce') if cols['account_days'] else None
        count = pd.to_numeric(row[cols['reviews_total']], errors='coerce') if cols['reviews_total'] else None
        analysis = expert.analyze(texts[i], rating, verified, days, count, product_category, predictions[i])
        evidence = analysis['evidence']
        group['decisions'][evidence['rule']] += 1
        priority = analysis['priority']
        group['priority_counts'][priority['level']] += 1
        item = {'text': texts[i][:500], 'rating': evidence['rating'], 'ml_label': evidence['ml_label'], 'ml_confidence': evidence['ml_confidence'], 'sentiment_score':evidence['sentiment_score'], 'recognized_terms':evidence['recognized_terms'], 'priority':priority}
        if priority['score'] > 0:
            group['priority_reviews'].append(item)
            group['priority_reviews'].sort(key=lambda x: (-x['priority']['score'], x['sentiment_score'] if x['sentiment_score'] is not None else float('inf')))
            del group['priority_reviews'][10:]
        if not evidence['recognized_terms'] and len(group['unrecognized_examples']) < 5:
            group['unrecognized_examples'].append(item)
        if evidence['conflict'] and len(group['conflicts']) < 5:
            group['conflicts'].append({'text':texts[i][:300], **evidence})
        if date is not None and pd.notna(date) and any(t['id'] == 'CLO-01' for t in analysis['trace']): group['small_dates'].append(date)
        flags = [t for t in analysis['trace'] if t['id'] in ('MOD-01','TRUST-01')]
        if flags:
            moderation.append({'seller':seller, 'product':row[product_col], 'text':texts[i][:500], 'cf':max(t['cf'] for t in flags), 'flags':flags})
        if evidence['eligible']:
            matched_ids = {t['id'] for t in analysis['trace']}
            for issue_id, spec in ISSUE_GROUPS.items():
                matched = matched_ids.intersection(spec['rules'])
                if matched:
                    issue = group['issues'][issue_id]
                    issue['count'] += 1
                    issue['high_priority'] += priority['level'] == 'high'
                    issue['rules'].update(matched)
                    if len(issue['examples']) < 3:
                        issue['examples'].append({'text':texts[i][:500], 'rating':evidence['rating'], 'evidence_rule':evidence['rule'], 'matched_rules':sorted(matched)})
            for trace in analysis['trace']:
                rule_id = trace['id']
                if rule_id in RECOMMENDATIONS:
                    group['rules'][rule_id] += 1
                    if len(group['examples'][rule_id]) < 2:
                        group['examples'][rule_id].append(texts[i][:300])
                        group['evidence_examples'][rule_id].append({'text':texts[i][:300], 'aspect_rule':rule_id, **evidence})
            if cols['date'] and any(t['id'] in ('GEN-01','GEN-02','DEV-01','HOME-01','CLO-04') for t in analysis['trace']):
                if date is not None and pd.notna(date): group['quality_dates'].append(date)
    return len(df)
