import re

from .knowledge_base import CONTACT_MARKERS, DEFAULT_ONTOLOGY, POSITIVE_MARKERS
from .imported_knowledge import RULES

IMPORTED_CATEGORIES = {
    "Одежда": "clothing",
    "Электроника": "electronics",
    "Товары для дома": "appliances",
}
IMPORTED_PATTERNS = {
    rule.id: re.compile(rule.pattern, re.IGNORECASE)
    for rule in RULES if rule.condition == "text"
}


def _normalise(text: str) -> str:
    return " ".join(text.lower().split())


def extract_facts(review: dict) -> list[dict]:
    text = _normalise(review["text"])
    category = review.get("category", "Одежда")
    facts: list[dict] = [{"attribute": "категория", "value": category, "cf": 1.0, "source": "входные данные"}]
    ontology = {**DEFAULT_ONTOLOGY["Любая"], **DEFAULT_ONTOLOGY.get(category, {})}
    for aspect, details in ontology.items():
        matched = [marker for marker in details["markers"] if marker in text]
        if matched:
            facts.append({
                "attribute": "аспект", "aspect": aspect, "value": "негатив", "target": details["target"],
                "cf": 0.85, "source": "онтология", "markers": matched, "category": category,
            })
    positive = [marker for marker in POSITIVE_MARKERS if marker in text]
    aspect_facts = [fact for fact in facts if fact.get("attribute") == "аспект"]
    if positive:
        facts.append({"attribute": "тональность", "value": "позитив", "cf": 0.65, "source": "словарь тональности", "markers": positive})
    if aspect_facts and positive:
        facts.append({"attribute": "общая тональность", "value": "смешанная", "cf": 0.75, "source": "правило тональности"})
    elif aspect_facts:
        facts.append({"attribute": "общая тональность", "value": "негатив", "cf": 0.80, "source": "правило тональности"})
    else:
        facts.append({"attribute": "общая тональность", "value": "нейтральная", "cf": 0.50, "source": "значение по умолчанию"})
    has_contact = bool(re.search(r"\+?\d[\d\s()\-]{7,}\d", text)) or any(marker in text for marker in CONTACT_MARKERS)
    if has_contact:
        facts.append({"attribute": "контакты", "value": True, "cf": 0.95, "source": "регулярное выражение"})
    prediction = review.get("ml_prediction")
    if prediction:
        facts.append({
            "attribute": "ML-прогноз рейтинга", "value": round(prediction["predicted_rating"], 2),
            "cf": prediction["confidence"], "source": prediction["model_name"],
        })
    return facts


def _condition_matches(condition: dict, review: dict, facts: list[dict]) -> tuple[bool, float, list[dict]]:
    kind = condition["type"]
    aspects = [fact for fact in facts if fact.get("attribute") == "аспект"]
    if kind == "only_target":
        matched = bool(aspects) and review["rating"] <= condition["max_rating"] and all(fact["target"] == condition["target"] for fact in aspects)
        return matched, min((fact["cf"] for fact in aspects), default=0), aspects
    if kind == "has_contact":
        evidence = [fact for fact in facts if fact.get("attribute") == "контакты"]
        return bool(evidence), evidence[0]["cf"] if evidence else 0, evidence
    if kind == "unverified_new_account":
        matched = (not review["verified_purchase"] and review.get("author_age_days") is not None
                   and review["author_age_days"] < condition["max_age_days"]
                   and review.get("author_reviews_total") is not None
                   and review["author_reviews_total"] <= condition["max_reviews"])
        evidence = [{"attribute": "профиль автора", "value": "новый без подтверждённой покупки", "cf": 0.75, "source": "входные данные"}] if matched else []
        return matched, 0.75 if matched else 0, evidence
    if kind == "negative_aspect":
        evidence = [fact for fact in aspects if fact["aspect"] == condition["aspect"] and fact["value"] == "негатив"]
        return bool(evidence), evidence[0]["cf"] if evidence else 0, evidence
    return False, 0, []


def analyze(review: dict, rules: list[dict]) -> dict:
    facts = extract_facts(review)
    facts.append({"attribute": "оценка", "value": review["rating"], "cf": 1.0, "source": "входные данные"})
    conclusions: list[dict] = []
    trace: list[dict] = []
    for rule in rules:
        matched, condition_cf, evidence = _condition_matches(rule["condition"], review, facts)
        if not matched:
            continue
        conclusion_cf = round(condition_cf * rule["cf"], 2)
        conclusion = {**rule["conclusion"], "cf": conclusion_cf, "rule_id": rule["rule_id"], "weight": 1}
        conclusions.append(conclusion)
        trace.append({"rule_id": rule["rule_id"], "rule_name": rule["name"], "evidence": evidence, "rule_cf": rule["cf"], "conclusion_cf": conclusion_cf, "explanation": rule["explanation"]})

    category = IMPORTED_CATEGORIES[review.get("category", "Одежда")]
    for rule in sorted(RULES, key=lambda item: -item.priority):
        if category not in rule.categories:
            continue
        if rule.condition == "text":
            match = IMPORTED_PATTERNS[rule.id].search(review["text"])
            matched = bool(match)
        else:
            match = None
            matched = (review.get("verified_purchase") is False
                       and review.get("author_age_days") is not None
                       and review["author_age_days"] < 7
                       and review.get("author_reviews_total") == 1)
        if not matched:
            continue
        fact = {"attribute": rule.attribute, "value": rule.conclusion, "cf": rule.cf,
                "source": rule.id, "matched_text": match.group(0) if match else None}
        facts.append(fact)
        trace.append({"rule_id": rule.id, "rule_name": rule.conclusion, "evidence": [fact],
                      "rule_cf": rule.cf, "conclusion_cf": rule.cf, "explanation": rule.explanation,
                      "weight": rule.weight})
        if rule.attribute == "флаг":
            conclusions.append({"kind": "flag", "value": rule.conclusion, "cf": rule.cf, "rule_id": rule.id})
        elif rule.recommendation and review["rating"] <= 2:
            conclusions.append({"kind": "recommendation", "value": rule.recommendation, "cf": rule.cf, "rule_id": rule.id, "weight": rule.weight})

    actions = [item["value"] for item in conclusions if item["kind"] == "action"] or ["Опубликовать"]
    flags = [item["value"] for item in conclusions if item["kind"] == "flag"]
    if flags and actions == ["Опубликовать"]:
        actions = ["На модерацию"]
    recommendations = [item["value"] for item in conclusions if item["kind"] == "recommendation"]
    adjustments = [item["value"] for item in conclusions if item["kind"] == "rating_adjustment"]
    return {
        "facts": facts,
        "conclusions": conclusions,
        "action": actions[0],
        "flags": list(dict.fromkeys(flags)),
        "recommendations": list(dict.fromkeys(recommendations)),
        "rating_adjustment": adjustments[0] if adjustments else None,
        "trace": trace,
        "ml_prediction": review.get("ml_prediction"),
    }


def build_product_report(product_id: str, reviews: list[dict]) -> dict:
    aspect_counts: dict[str, int] = {}
    excluded = 0
    for item in reviews:
        analysis = item["analysis"]
        if analysis.get("rating_adjustment"):
            excluded += 1
        for fact in analysis.get("facts", []):
            if fact.get("attribute") == "аспект" and fact.get("value") == "негатив":
                aspect_counts[fact["aspect"]] = aspect_counts.get(fact["aspect"], 0) + 1
    recommendations = []
    if reviews and aspect_counts.get("Размер", 0) / len(reviews) >= 0.3:
        recommendations.append("Исправить или уточнить размерную сетку")
    return {"product_id": product_id, "reviews_total": len(reviews), "negative_aspects": aspect_counts, "excluded_from_product_rating": excluded, "recommendations": recommendations}

