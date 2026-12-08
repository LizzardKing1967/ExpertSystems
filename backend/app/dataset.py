import csv
import io
from collections import Counter

from fastapi import HTTPException

from .knowledge_client import KnowledgeServiceUnavailable, analyze_batch
from .ml_client import predict_batch
from .models import ReviewInput

TEXT_COLUMNS = ("reviews.text", "text", "review", "review_text", "текст отзыва", "отзыв")
PRODUCT_COLUMNS = ("name", "product", "product_name", "название товара", "товар")
PRODUCT_ID_COLUMNS = ("product_id", "asins", "sku", "артикул", "id товара")
RATING_COLUMNS = ("reviews.rating", "rating", "оценка", "рейтинг", "star_rating")
CATEGORY_COLUMNS = ("category", "product_category", "primarycategories", "категория")
VERIFIED_COLUMNS = ("verified_purchase", "reviews.didpurchase", "подтверждена покупка")
AGE_COLUMNS = ("account_days", "author_age_days", "возраст аккаунта")
COUNT_COLUMNS = ("reviews_total", "author_reviews_total", "число отзывов")

CATEGORY_ALIASES = {
    "clothing": "Одежда", "одежда": "Одежда", "apparel": "Одежда",
    "electronics": "Электроника", "электроника": "Электроника", "computers": "Электроника",
    "home": "Товары для дома", "home & kitchen": "Товары для дома", "товары для дома": "Товары для дома", "appliances": "Товары для дома",
}


def _column(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    normalised = {column.strip().lower(): column for column in columns}
    return next((normalised[item] for item in candidates if item in normalised), None)


def _cell(row: dict[str, str], column: str | None) -> str:
    return (row.get(column) or "").strip() if column else ""


def _category(value: str, fallback: str) -> str:
    return CATEGORY_ALIASES.get(value.strip().lower(), fallback)


def _bool(value: str) -> bool:
    return value.strip().lower() in {"true", "1", "yes", "да"}


def parse_csv(contents: bytes, fallback_category: str) -> tuple[list[ReviewInput], dict, int]:
    if len(contents) > 100 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Файл больше 100 МБ")
    try:
        text = contents.decode("utf-8-sig")
        dialect = csv.Sniffer().sniff(text[:65536], delimiters=",;\t")
        reader = csv.DictReader(io.StringIO(text), dialect=dialect)
        columns = reader.fieldnames or []
    except (UnicodeDecodeError, csv.Error) as error:
        raise HTTPException(status_code=400, detail=f"Не удалось прочитать CSV в UTF-8: {error}") from error

    mapping = {
        "text": _column(columns, TEXT_COLUMNS),
        "product": _column(columns, PRODUCT_COLUMNS),
        "product_id": _column(columns, PRODUCT_ID_COLUMNS),
        "rating": _column(columns, RATING_COLUMNS),
        "category": _column(columns, CATEGORY_COLUMNS),
        "verified": _column(columns, VERIFIED_COLUMNS),
        "author_age_days": _column(columns, AGE_COLUMNS),
        "author_reviews_total": _column(columns, COUNT_COLUMNS),
    }
    if not mapping["text"] or (not mapping["product"] and not mapping["product_id"]):
        raise HTTPException(status_code=400, detail="Нужны столбцы текста и товара: reviews.text/text и name/product либо product_id.")

    reviews: list[ReviewInput] = []
    skipped = 0
    for row in reader:
        review_text = _cell(row, mapping["text"])
        product_id = _cell(row, mapping["product_id"])
        product_name = _cell(row, mapping["product"]) or product_id
        rating_text = _cell(row, mapping["rating"])
        try:
            rating = int(float(rating_text))
        except ValueError:
            rating = 0
        if not review_text or not product_name or rating not in {1, 2, 3, 4, 5}:
            skipped += 1
            continue
        def optional_number(column: str | None) -> int | None:
            value = _cell(row, column)
            return int(value) if value.isdigit() else None

        reviews.append(ReviewInput(
            product_id=product_id or product_name,
            product_name=product_name,
            category=_category(_cell(row, mapping["category"]), fallback_category),
            text=review_text[:5000],
            rating=rating,
            verified_purchase=_bool(_cell(row, mapping["verified"])) if _cell(row, mapping["verified"]).lower() in {"true", "1", "yes", "да", "false", "0", "no", "нет"} else True,
            author_age_days=optional_number(mapping["author_age_days"]),
            author_reviews_total=optional_number(mapping["author_reviews_total"]),
        ))
    if not reviews:
        raise HTTPException(status_code=400, detail="Не найдено строк с текстом, товаром и оценкой от 1 до 5.")
    return reviews, mapping, skipped


async def analyze_dataset(contents: bytes, fallback_category: str) -> dict:
    reviews, mapping, skipped = parse_csv(contents, fallback_category)
    products: dict[tuple[str, str, str], dict] = {}
    model_available = True
    batch_size = 250
    try:
        for offset in range(0, len(reviews), batch_size):
            batch = reviews[offset:offset + batch_size]
            predictions = await predict_batch([review.text for review in batch])
            model_available = model_available and predictions is not None
            analyses = await analyze_batch(batch, predictions)
            for review, analysis in zip(batch, analyses, strict=True):
                key = (review.product_id, review.product_name, review.category)
                product = products.setdefault(key, {
                    "product_id": review.product_id, "product_name": review.product_name, "category": review.category,
                    "ratings": [], "aspects": Counter(), "recommendations": Counter(), "recommendation_evidence": {}, "flags": Counter(), "actions": Counter(), "examples": [], "rules": {},
                })
                product["ratings"].append(review.rating)
                product["actions"][analysis["action"]] += 1
                for fact in analysis["facts"]:
                    if fact.get("attribute") == "аспект" and fact.get("value") == "негатив":
                        product["aspects"][fact["aspect"]] += 1
                for recommendation in analysis["recommendations"]:
                    product["recommendations"][recommendation] += 1
                per_review = {}
                for conclusion in analysis["conclusions"]:
                    if conclusion["kind"] != "recommendation":
                        continue
                    name = conclusion["value"]
                    previous = per_review.get(name)
                    if previous is None or conclusion["cf"] * conclusion.get("weight", 1) > previous["cf"] * previous.get("weight", 1):
                        per_review[name] = conclusion
                for name, conclusion in per_review.items():
                    evidence = product["recommendation_evidence"].setdefault(name, {"count": 0, "cf_sum": 0.0, "importance_sum": 0.0, "rule_ids": set()})
                    evidence["count"] += 1
                    evidence["cf_sum"] += conclusion["cf"]
                    evidence["importance_sum"] += conclusion["cf"] * conclusion.get("weight", 1)
                    evidence["rule_ids"].add(conclusion["rule_id"])
                for flag in analysis["flags"]:
                    product["flags"][flag] += 1
                for trace in analysis["trace"]:
                    rule = product["rules"].setdefault(trace["rule_id"], {
                        "rule_id": trace["rule_id"], "explanation": trace["explanation"],
                        "cf": trace["conclusion_cf"], "count": 0, "examples": [],
                    })
                    rule["count"] += 1
                    if len(rule["examples"]) < 2:
                        rule["examples"].append(review.text[:240])
                if len(product["examples"]) < 3:
                    product["examples"].append({"text": review.text[:240], "rating": review.rating, "action": analysis["action"]})
    except KnowledgeServiceUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    output = []
    for product in products.values():
        count = len(product["ratings"])
        ranked = []
        for name, evidence in product["recommendation_evidence"].items():
            n = evidence["count"]
            mean_cf = evidence["cf_sum"] / n
            mean_importance = evidence["importance_sum"] / n
            ranked.append({
                "text": name, "count": n, "mean_cf": round(mean_cf, 3),
                "score": round(mean_importance * n / (n + 3), 4),
                "rule_ids": sorted(evidence["rule_ids"]),
            })
        ranked.sort(key=lambda item: (-item["score"], -item["count"], item["text"]))
        output.append({
            "product_id": product["product_id"], "product_name": product["product_name"], "category": product["category"],
            "reviews_total": count, "average_rating": round(sum(product["ratings"]) / count, 2),
            "negative_aspects": product["aspects"].most_common(), "recommendations": product["recommendations"].most_common(),
            "flags": product["flags"].most_common(), "actions": product["actions"].most_common(), "examples": product["examples"],
            "rules": list(product["rules"].values()),
            "ranked_recommendations": ranked,
        })
    output.sort(key=lambda product: (-product["reviews_total"], product["product_name"]))
    return {"reviews_processed": len(reviews), "rows_skipped": skipped, "products_total": len(output), "model_available": model_available, "columns": mapping, "products": output}
