#!/usr/bin/env python3
"""
Генерация учебных PDF-счетов для прототипа.

Скрипт не нужен для работы сайта: готовые PDF лежат в assets/ и отдаются как статика.
Он нужен, чтобы документы можно было воспроизвести из тех же данных, что использует фронтенд.

Запуск (без npm, используется uv):
    uv run --with fpdf2 python scripts/generate_invoices.py
"""

from __future__ import annotations

import json
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "application.json"
OUT_DIR = ROOT / "assets"

FONT_REGULAR = Path("/usr/share/fonts/liberation-sans-fonts/LiberationSans-Regular.ttf")
FONT_BOLD = Path("/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf")

# Палитра прототипа
PINE = (18, 59, 51)
INK = (21, 35, 31)
MUTED = (110, 118, 114)
LINE = (222, 218, 208)
PAPER = (247, 245, 240)
AMBER_BG = (255, 245, 224)
AMBER_LINE = (236, 200, 130)
AMBER_TEXT = (128, 74, 8)
WHITE = (255, 255, 255)


def load_data() -> dict:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def fmt_money(value: float) -> str:
    """131786 -> '131 786,00'; 371.5 -> '371,50'."""
    whole, frac = divmod(round(value * 100), 100)
    grouped = f"{whole:,}".replace(",", " ")
    return f"{grouped},{frac:02d}"


class InvoicePDF(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4", unit="mm")
        self.set_auto_page_break(auto=False)
        self.set_margins(14, 14, 14)
        self.add_font("Lib", "", str(FONT_REGULAR))
        self.add_font("Lib", "B", str(FONT_BOLD))

    def text_at(self, x: float, y: float, text: str, size: float, *, bold: bool = False,
                color: tuple[int, int, int] = INK, align: str = "L", width: float = 0) -> None:
        self.set_font("Lib", "B" if bold else "", size)
        self.set_text_color(*color)
        self.set_xy(x, y)
        self.cell(width, size * 0.45, text, align=align)

    def lines(self, width: float, text: str, lh: float) -> list[str]:
        self.multi_cell(width, lh, text, dry_run=True, output="LINES")
        return list(self.multi_cell(width, lh, text, dry_run=True, output="LINES"))


def build_invoice(data: dict, *, preliminary: bool) -> Path:
    app = data["application"]
    seller = data["seller"]
    buyer = data["buyer"]
    invoice_meta = data["invoice"]

    items = data["items"]
    mode = "partial" if preliminary else "full"
    rows = []
    for item in items:
        matched = mode == "full" or bool(item.get("matchedInPartial"))
        rows.append({**item, "matched": matched})

    matched_count = sum(1 for row in rows if row["matched"])
    total = sum(row["price"] * row["qty"] for row in rows if row["matched"])

    pdf = InvoicePDF()
    pdf.set_title(
        f"Учебный {'предварительный ' if preliminary else ''}счёт {invoice_meta['number']} от {invoice_meta['date']}"
    )
    pdf.set_author("ООО «СнабТех» — учебный прототип")
    pdf.set_creator("scripts/generate_invoices.py")
    pdf.add_page()

    # Верхняя фирменная полоса
    pdf.set_fill_color(*PINE)
    pdf.rect(0, 0, 210, 4, "F")

    # --- Шапка: продавец слева, документ справа ---
    x_left, x_right = 14, 118
    pdf.text_at(x_left, 15, seller["name"], 16, bold=True, color=PINE)
    pdf.text_at(x_left, 23.5, f"ИНН {seller['inn']} · КПП {seller['kpp']} · ОГРН {seller['ogrn']}", 8, color=MUTED)
    pdf.text_at(x_left, 28, seller["address"], 8, color=MUTED)
    pdf.text_at(x_left, 32.5, f"Тел.: +7 (495) 120-45-67 · zakaz@snabsnab.example", 8, color=MUTED)

    # Плашка «учебный документ»
    badge = "ПРЕДВАРИТЕЛЬНЫЙ · УЧЕБНЫЙ" if preliminary else "УЧЕБНЫЙ ДОКУМЕНТ"
    pdf.set_font("Lib", "B", 7)
    badge_w = pdf.get_string_width(badge) + 6
    pdf.set_fill_color(*AMBER_BG)
    pdf.set_draw_color(*AMBER_LINE)
    pdf.set_line_width(0.25)
    badge_x = 196 - badge_w
    pdf.rect(badge_x, 13, badge_w, 5.4, "DF")
    pdf.set_xy(badge_x, 13.2)
    pdf.set_text_color(*AMBER_TEXT)
    pdf.cell(badge_w, 5.0, badge, align="C")

    title = "СЧЁТ НА ОПЛАТУ" if not preliminary else "СЧЁТ НА ОПЛАТУ"
    pdf.text_at(x_right, 22, title, 16, bold=True, color=PINE, align="R", width=78)
    pdf.text_at(
        x_right, 31,
        f"№ {invoice_meta['number']} от {invoice_meta['date']}",
        10, bold=True, align="R", width=78,
    )
    subtitle = (
        "Предварительный · по 9 из 10 позиций"
        if preliminary
        else f"Окончательный · все {len(rows)} позиций"
    )
    pdf.text_at(x_right, 37, subtitle, 8, color=MUTED, align="R", width=78)

    # Разделитель
    pdf.set_draw_color(*LINE)
    pdf.set_line_width(0.3)
    pdf.line(14, 43, 196, 43)

    # --- Покупатель/плательщик и реквизиты ---
    box_y, box_h, gap = 48, 31, 4
    box_w = (182 - gap) / 2

    for bx in (14, 14 + box_w + gap):
        pdf.set_fill_color(*PAPER)
        pdf.rect(bx, box_y, box_w, box_h, "F")

    # Левый блок: покупатель и плательщик
    bx = 14 + 4
    pdf.text_at(bx, box_y + 3, "ПОКУПАТЕЛЬ И ПЛАТЕЛЬЩИК", 7, bold=True, color=MUTED)
    pdf.text_at(bx, box_y + 7.5, buyer["name"], 9.5, bold=True)
    pdf.text_at(
        bx, box_y + 12.5,
        f"ИНН {buyer['inn']} · КПП {buyer['kpp']} · ОГРН {buyer['ogrn']}",
        8, color=INK,
    )
    for i, line in enumerate(pdf.lines(box_w - 8, buyer["address"], 3.7)[:2]):
        pdf.text_at(bx, box_y + 17 + i * 3.7, line, 8, color=INK)
    pdf.text_at(bx, box_y + 26.6, f"Контакт: {buyer['contact']}", 8, color=MUTED)

    # Правый блок: реквизиты для оплаты
    bx2 = 14 + box_w + gap + 4
    pdf.text_at(bx2, box_y + 3, "РЕКВИЗИТЫ ДЛЯ ОПЛАТЫ", 7, bold=True, color=MUTED)
    pdf.text_at(bx2, box_y + 7.5, f"Получатель: {seller['name']}, ИНН {seller['inn']} / КПП {seller['kpp']}", 8, bold=True)
    pdf.text_at(bx2, box_y + 12.2, f"Р/с {seller['account']} в {seller['bank']}", 8)
    pdf.text_at(bx2, box_y + 16.9, f"БИК {seller['bik']} · К/с {seller['corrAccount']}", 8)
    pdf.text_at(bx2, box_y + 21.6, f"Назначение платежа: оплата по счёту {invoice_meta['number']}", 8, color=INK)
    pdf.text_at(bx2, box_y + 26.6, "Счёт учебный · не предназначен для оплаты", 7.5, bold=True, color=AMBER_TEXT)

    # --- Таблица позиций ---
    table_x = 14
    col_w = [9, 86, 15, 13, 27, 32]  # сумма 182
    col_x = [table_x]
    for w in col_w[:-1]:
        col_x.append(col_x[-1] + w)

    table_y = 85
    header_h = 9
    pdf.set_fill_color(*PINE)
    pdf.rect(table_x, table_y, sum(col_w), header_h, "F")

    headers = ["№", "Наименование товара", "Кол-во", "Ед.", "Цена, руб.", "Сумма, руб."]
    aligns = ["C", "L", "C", "C", "R", "R"]
    pdf.set_font("Lib", "B", 7.5)
    pdf.set_text_color(*WHITE)
    for i, text in enumerate(headers):
        pad = 2.2 if aligns[i] == "R" else (2.2 if aligns[i] == "L" else 0)
        width = col_w[i] - pad
        x = col_x[i] + (pad if aligns[i] == "R" else (2.2 if aligns[i] == "L" else 0))
        pdf.set_xy(x, table_y + 2.2)
        pdf.cell(width, 4.5, text, align=aligns[i])

    y = table_y + header_h
    lh = 3.9
    name_w = col_w[1] - 4.4

    for idx, row in enumerate(rows):
        name = row["offer"] if row["matched"] else row["original"]
        name_for_lines = name if row["matched"] else f"{name} (ожидает подбора — в счёт не включена)"
        pdf.set_font("Lib", "B" if row["matched"] else "", 8)
        text_lines = pdf.lines(name_w, name_for_lines, lh)
        row_h = max(8.2, len(text_lines) * lh + 3.4)

        # Фон строки
        if not row["matched"]:
            pdf.set_fill_color(*AMBER_BG)
            pdf.rect(table_x, y, sum(col_w), row_h, "F")
        elif idx % 2 == 1:
            pdf.set_fill_color(252, 251, 248)
            pdf.rect(table_x, y, sum(col_w), row_h, "F")

        # Границы
        pdf.set_draw_color(*LINE)
        pdf.set_line_width(0.2)
        pdf.rect(table_x, y, sum(col_w), row_h, "D")

        # №
        pdf.set_font("Lib", "B", 8)
        pdf.set_text_color(*MUTED)
        pdf.set_xy(col_x[0], y + 2.4)
        pdf.cell(col_w[0], 4, str(row["id"]), align="C")

        # Наименование
        pdf.set_font("Lib", "B" if row["matched"] else "", 8)
        pdf.set_text_color(*(INK if row["matched"] else AMBER_TEXT))
        pdf.set_xy(col_x[1] + 2.2, y + 1.6)
        pdf.multi_cell(name_w, lh, name_for_lines, align="L")

        baseline = y + 2.4
        # Кол-во и единица
        pdf.set_font("Lib", "", 8)
        pdf.set_text_color(*INK)
        pdf.set_xy(col_x[2], baseline)
        pdf.cell(col_w[2], 4, str(row["qty"]), align="C")
        pdf.set_xy(col_x[3], baseline)
        pdf.cell(col_w[3], 4, row["unit"], align="C")

        if row["matched"]:
            pdf.set_xy(col_x[4], baseline)
            pdf.cell(col_w[4] - 2.2, 4, fmt_money(row["price"]), align="R")
            pdf.set_font("Lib", "B", 8)
            pdf.set_xy(col_x[5], baseline)
            pdf.cell(col_w[5] - 2.2, 4, fmt_money(row["price"] * row["qty"]), align="R")
        else:
            pdf.set_text_color(*AMBER_TEXT)
            pdf.set_xy(col_x[4], baseline)
            pdf.cell(col_w[4] - 2.2, 4, "—", align="R")
            pdf.set_xy(col_x[5], baseline)
            pdf.cell(col_w[5] - 2.2, 4, "—", align="R")

        y += row_h

    # --- Итоги и пояснение ---
    totals_y = y + 6

    # Пояснение слева
    note_w = 104
    note_text = (
        "Итог предварительный. Позиция № 10 «Клеммы наборные WAGO 221-413» ещё подбирается "
        "у поставщиков: её цена и сумма не включены в расчёт. После подбора позиции счёт "
        "будет пересчитан, а итог — изменён."
        if preliminary
        else "Все 10 позиций заявки подобраны и оценены. Цены и сроки отгрузки зафиксированы "
        "в предложении. После оплаты состав и сумма счёта не изменяются."
    )
    pdf.set_font("Lib", "", 8)
    note_lines = pdf.lines(note_w - 8, note_text, 4.0)
    note_h = max(19, len(note_lines) * 4.0 + 11)
    pdf.set_fill_color(*(AMBER_BG if preliminary else PAPER))
    pdf.rect(14, totals_y, note_w, note_h, "F")
    pdf.set_font("Lib", "B", 8)
    pdf.set_text_color(*(AMBER_TEXT if preliminary else PINE))
    pdf.set_xy(14 + 4, totals_y + 3)
    pdf.cell(note_w - 8, 4, "Итог предварительный" if preliminary else "Предложение зафиксировано")
    pdf.set_font("Lib", "", 8)
    pdf.set_text_color(*(AMBER_TEXT if preliminary else INK))
    pdf.set_xy(14 + 4, totals_y + 7.5)
    pdf.multi_cell(note_w - 8, 4.0, note_text, align="L")

    # Суммы справа
    rx = 122
    rw = 74
    pdf.set_font("Lib", "", 8)
    pdf.set_text_color(*MUTED)
    pdf.set_xy(rx, totals_y)
    pdf.cell(rw * 0.62, 4, "Подобрано позиций")
    pdf.set_text_color(*INK)
    pdf.set_font("Lib", "B", 8)
    pdf.set_xy(rx + rw * 0.62, totals_y)
    pdf.cell(rw * 0.38, 4, f"{matched_count} из {len(rows)}", align="R")

    pdf.set_draw_color(*LINE)
    pdf.set_line_width(0.3)
    pdf.line(rx, totals_y + 6, 196, totals_y + 6)

    label = (
        "Итог по оценённым позициям"
        if preliminary
        else f"Итого по {len(rows)} позициям"
    )
    pdf.set_font("Lib", "B", 8.5)
    pdf.set_text_color(*INK)
    pdf.set_xy(rx, totals_y + 9)
    pdf.cell(rw, 4.5, label)

    pdf.set_font("Lib", "B", 15)
    pdf.set_text_color(*PINE)
    pdf.set_xy(rx, totals_y + 14)
    pdf.cell(rw, 7, f"{fmt_money(total)} руб.", align="R")

    pdf.set_font("Lib", "", 7.5)
    pdf.set_text_color(*MUTED)
    pdf.set_xy(rx, totals_y + 22.5)
    pdf.cell(rw, 3.8, "НДС не облагается (учебные данные)", align="R")

    if preliminary:
        pdf.set_xy(rx, totals_y + 27)
        pdf.cell(rw, 3.8, "Итог может измениться после подбора", align="R", )
    else:
        pdf.set_text_color(*AMBER_TEXT)
        pdf.set_font("Lib", "B", 7.5)
        pdf.set_xy(rx, totals_y + 27)
        pdf.cell(rw, 3.8, f"Срок оплаты — до {invoice_meta['dueDate']}", align="R")

    # --- Нижний колонтитул ---
    footer_y = 268
    pdf.set_draw_color(*LINE)
    pdf.set_line_width(0.3)
    pdf.line(14, footer_y - 3, 196, footer_y - 3)

    pdf.set_font("Lib", "", 7.5)
    pdf.set_text_color(*MUTED)
    pdf.set_xy(14, footer_y)
    pdf.cell(110, 3.8, f"Продавец: {seller['name']} · {seller['address']}")
    pdf.set_xy(14, footer_y + 4)
    pdf.cell(110, 3.8, f"Заявка № {app['number']} от {app['createdAt']} · менеджер: {app['manager']}")

    pdf.set_font("Lib", "B", 7.5)
    pdf.set_text_color(*AMBER_TEXT)
    pdf.set_xy(124, footer_y)
    pdf.cell(72, 3.8, "УЧЕБНЫЙ ДОКУМЕНТ", align="R")
    pdf.set_font("Lib", "", 7.5)
    pdf.set_text_color(*MUTED)
    pdf.set_xy(124, footer_y + 4)
    pdf.cell(72, 3.8, "Не предназначен для оплаты", align="R")
    pdf.set_xy(124, footer_y + 8)
    pdf.cell(72, 3.8, f"Сформирован {invoice_meta['date']} · стр. 1 из 1", align="R")

    pdf.set_draw_color(*PINE)
    pdf.rect(0, 293, 210, 4, "F")

    OUT_DIR.mkdir(exist_ok=True)
    filename = "invoice-preliminary.pdf" if preliminary else "invoice-final.pdf"
    out_path = OUT_DIR / filename
    pdf.output(str(out_path))
    return out_path


def main() -> None:
    data = load_data()
    for preliminary in (True, False):
        path = build_invoice(data, preliminary=preliminary)
        print(f"OK: {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
