import math
from flask import Flask, render_template, request

app = Flask(__name__, template_folder="../templates")

HOURLY_SALARY_NET = 800.0

K_TAXES = 1.33       # налоги и взносы
K_OVERHEAD = 1.30    # накладные расходы
K_MARGIN = 0.30      # маржа (30% прибыли)
MIN_PRICE = 35000.0  # минимальная цена проекта

RATE_FULL = HOURLY_SALARY_NET * K_TAXES * K_OVERHEAD

BASE_HOURS_PER_M2 = {
    "Частный дом": 0.15,
    "Коммерция": 0.20,
    "Соц. объект": 0.22,
    "Производство": 0.25,
}

AUTOMATION_COEFFS = {
    "Нет автоматики": 1.00,
    "Базовая автоматика / АВР": 1.20,
    "Сложная автоматика, диспетчеризация, АСУ ТП, умный дом": 1.40,
}

# Степень детализации
DETAIL_COEFFS = {
    "Стандарт": 1.00,
    "Рабочая документация (РД) с детализацией до клемм": 1.30,
    "Максимальная детализация (журналы, узлы, BIM/3D)": 1.50,
}

# Стадия
STAGE_COEFFS = {
    "П": 0.60,
    "РД": 1.00,
    "П+РД": 1.20,
}

# Срочность
URGENCY_COEFFS = {
    "Стандартные сроки": 1.00,
    "Срочно": 1.25,
    "Критично": 1.50,
}


def format_rub(value):
    """Форматирование числа с разделителями тысяч и 'руб.'"""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value
    formatted = f"{value:,.0f}".replace(",", " ")
    return f"{formatted} руб."



app.jinja_env.filters["rub"] = format_rub

# расчеты

def calculate_electrical_design(
    area_m2,
    object_type,
    automation_level,
    detail_level,
    stage,
    urgency,
):
    """
    Возвращает словарь:
    - total_cost: финальная цена для клиента
    - t_adjusted: скорректированная трудоемкость (часы, ceil)
    - t_base: базовая трудоемкость (часы)
    - k_total: общий коэффициент сложности
    - cost_company: стоимость для компании (без маржи)
    - rate_full: полная часовая ставка компании
    - breakdown: частные коэффициенты
    """

    if area_m2 <= 0:
        raise ValueError("Площадь должна быть больше нуля.")

    # 1. Базовая трудоемкость
    if object_type not in BASE_HOURS_PER_M2:
        raise KeyError("Неизвестный тип объекта.")

    base_hours_per_m2 = BASE_HOURS_PER_M2[object_type]
    t_base = area_m2 * base_hours_per_m2

    # 2. Коэффициенты
    if automation_level not in AUTOMATION_COEFFS:
        raise KeyError("Неизвестный уровень автоматики.")
    if detail_level not in DETAIL_COEFFS:
        raise KeyError("Неизвестная степень детализации.")
    if stage not in STAGE_COEFFS:
        raise KeyError("Неизвестная стадия проекта.")
    if urgency not in URGENCY_COEFFS:
        raise KeyError("Неизвестный уровень срочности.")

    k_automation = AUTOMATION_COEFFS[automation_level]
    k_detail = DETAIL_COEFFS[detail_level]
    k_stage = STAGE_COEFFS[stage]
    k_urgency = URGENCY_COEFFS[urgency]

    k_total = k_automation * k_detail * k_stage * k_urgency

    # скорректированная трудоемкость
    t_adjusted_raw = t_base * k_total
    t_adjusted = math.ceil(t_adjusted_raw)

    # стоимость для компании
    cost_company = t_adjusted * RATE_FULL

    # Ииттоговая стоимость для клиента
    cost_total = cost_company * (1.0 + K_MARGIN)

    # мин цена
    cost_final = max(cost_total, MIN_PRICE)

    return {
        "total_cost": cost_final,
        "t_adjusted": t_adjusted,
        "t_base": t_base,
        "k_total": k_total,
        "cost_company": cost_company,
        "rate_full": RATE_FULL,
        "breakdown": {
            "k_automation": k_automation,
            "k_detail": k_detail,
            "k_stage": k_stage,
            "k_urgency": k_urgency,
        },
    }

@app.route("/", methods=["GET", "POST"])
def calculator():
    result = None
    error_message = None

    form_data = {
        "area": "",
        "object_type": None,
        "automation_level": None,
        "detail_level": None,
        "stage": None,
        "urgency": None,
    }

    if request.method == "POST":
        try:
            area_str = request.form.get("area", "").replace(",", ".").strip()
            if not area_str:
                raise ValueError("Не указана площадь.")

            area_m2 = float(area_str)
            object_type = request.form.get("object_type")
            automation_level = request.form.get("automation_level")
            detail_level = request.form.get("detail_level")
            stage = request.form.get("stage")
            urgency = request.form.get("urgency")

            form_data.update(
                {
                    "area": area_str,
                    "object_type": object_type,
                    "automation_level": automation_level,
                    "detail_level": detail_level,
                    "stage": stage,
                    "urgency": urgency,
                }
            )

            if not all([object_type, automation_level, detail_level, stage, urgency]):
                raise ValueError("Не все параметры выбраны.")

            result = calculate_electrical_design(
                area_m2=area_m2,
                object_type=object_type,
                automation_level=automation_level,
                detail_level=detail_level,
                stage=stage,
                urgency=urgency,
            )

        except Exception as exc:
            error_message = str(exc)

    return render_template(
        "calculator.html",
        object_types=list(BASE_HOURS_PER_M2.keys()),
        automation_levels=list(AUTOMATION_COEFFS.keys()),
        detail_levels=list(DETAIL_COEFFS.keys()),
        stages=list(STAGE_COEFFS.keys()),
        urgencies=list(URGENCY_COEFFS.keys()),
        rate_full=RATE_FULL,
        margin=K_MARGIN,
        min_price=MIN_PRICE,
        result=result,
        error_message=error_message,
        form_data=form_data,
    )


if __name__ == "__main__":
    app.run(debug=True)


