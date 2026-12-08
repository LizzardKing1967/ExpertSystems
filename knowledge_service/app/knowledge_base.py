PRODUCT_CATEGORIES = ("Одежда", "Электроника", "Товары для дома")


DEFAULT_ONTOLOGY = {
    "Любая": {
        "Доставка": {
            "target": "логистика",
            "markers": ["долго везли", "долго ждала", "доставку ждала", "задержка доставки", "пвз", "пункт выдачи", "slow delivery", "late delivery", "shipping delay", "shipping took"],
        },
        "Соответствие описанию": {
            "target": "продавец",
            "markers": ["не как на фото", "не соответствует описанию", "цвет не как на фото", "not as described", "not as pictured", "wrong color"],
        },
    },
    "Одежда": {
        "Размер": {"target": "товар", "markers": ["маломерит", "большемерит", "маленький размер", "великоват", "too small", "too large", "wrong size", "does not fit"]},
        "Качество": {"target": "товар", "markers": ["катышки", "линяет", "шов разошёлся", "брак", "порвался", "плохое качество", "poor fabric", "loose seam", "torn"]},
        "Посадка": {"target": "товар", "markers": ["не сидит", "неудобная посадка", "bad fit", "uncomfortable fit"]},
    },
    "Электроника": {
        "Батарея": {"target": "товар", "markers": ["быстро разряжается", "не держит заряд", "батарея садится", "battery drains", "battery life is poor", "does not hold charge"]},
        "Зарядка": {"target": "товар", "markers": ["не заряжается", "проблема с зарядкой", "нет зарядки", "not charging", "charging problem", "charger is missing"]},
        "Экран": {"target": "товар", "markers": ["мерцает экран", "разбит экран", "плохой экран", "screen flickers", "broken screen", "bad display"]},
        "Производительность": {"target": "товар", "markers": ["тормозит", "зависает", "медленно работает", "очень медленный", "very slow", "keeps freezing", "lags"]},
        "Комплектация": {"target": "продавец", "markers": ["неполная комплектация", "нет кабеля", "нет зарядки", "missing parts", "missing cable", "charger is missing"]},
    },
    "Товары для дома": {
        "Материал": {"target": "товар", "markers": ["некачественный материал", "неприятный запах", "сломался материал", "cheap material", "poor material", "bad smell"]},
        "Сборка": {"target": "товар", "markers": ["сложно собрать", "нет инструкции", "детали не подходят", "hard to assemble", "missing instructions", "parts do not fit"]},
        "Габариты": {"target": "товар", "markers": ["слишком маленький", "слишком большой", "не подходит по размеру", "too small", "too large", "wrong dimensions"]},
        "Упаковка": {"target": "продавец", "markers": ["плохая упаковка", "пришло разбитым", "повреждена упаковка", "poor packaging", "arrived damaged", "damaged package"]},
    }
}

POSITIVE_MARKERS = ["красив", "отличн", "качественн", "удобн", "рекомендую", "понравил", "great", "excellent", "perfect", "good quality", "love it"]
CONTACT_MARKERS = ["http://", "https://", "@", ".ru", ".com"]

DEFAULT_RULES = [
    {
        "rule_id": "R-ОБЪ-01",
        "name": "Логистика не влияет на рейтинг товара",
        "group_name": "Объект претензии",
        "condition": {"type": "only_target", "target": "логистика", "max_rating": 2},
        "conclusion": {"kind": "rating_adjustment", "value": "Не учитывать в рейтинге товара"},
        "cf": 0.85,
        "priority": 10,
        "explanation": "Низкая оценка связана только с доставкой или ПВЗ.",
        "enabled": True,
    },
    {
        "rule_id": "R-МОД-01",
        "name": "Контакты или ссылка в отзыве",
        "group_name": "Модерация",
        "condition": {"type": "has_contact"},
        "conclusion": {"kind": "action", "value": "На модерацию"},
        "cf": 0.95,
        "priority": 20,
        "explanation": "В тексте обнаружен телефон, адрес электронной почты или ссылка.",
        "enabled": True,
    },
    {
        "rule_id": "R-ДОСТ-01",
        "name": "Новый аккаунт без подтверждённой покупки",
        "group_name": "Достоверность",
        "condition": {"type": "unverified_new_account", "max_age_days": 7, "max_reviews": 1},
        "conclusion": {"kind": "flag", "value": "Подозрительный отзыв"},
        "cf": 0.60,
        "priority": 30,
        "explanation": "Покупка не подтверждена, аккаунт новый и отзывов почти нет.",
        "enabled": True,
    },
    {
        "rule_id": "R-РЕК-01",
        "name": "Проблема с размером",
        "group_name": "Рекомендации",
        "condition": {"type": "negative_aspect", "aspect": "Размер"},
        "conclusion": {"kind": "recommendation", "value": "Проверить и уточнить размерную сетку"},
        "cf": 0.80,
        "priority": 40,
        "explanation": "В отзыве есть негативное упоминание размера.",
        "enabled": True,
    },
]

