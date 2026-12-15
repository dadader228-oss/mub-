"""
Вспомогательные функции: PDF-чеки, форматирование, уведомления.
"""

import logging
import os
from datetime import datetime
from typing import List, Dict, Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from config import FONT_PATH, TEMP_DIR, ADMIN_CONTACT, ADMIN_IDS

logger = logging.getLogger(__name__)

# Регистрируем шрифт с поддержкой кириллицы
_FONT_REGISTERED = False


def _ensure_font() -> str:
    global _FONT_REGISTERED
    if not _FONT_REGISTERED:
        if os.path.isfile(FONT_PATH):
            pdfmetrics.registerFont(TTFont("DejaVu", FONT_PATH))
            _FONT_REGISTERED = True
            return "DejaVu"
        else:
            logger.warning(
                "Шрифт DejaVuSans.ttf не найден в %s. "
                "Русский текст в PDF может отображаться некорректно. "
                "Скачайте шрифт и положите в папку fonts/",
                FONT_PATH,
            )
            return "Helvetica"
    return "DejaVu"


def generate_receipt_pdf(invoice: Dict[str, Any]) -> str:
    """
    Генерирует PDF-чек по счёту.
    Возвращает путь к файлу.
    """
    font_name = _ensure_font()

    filename = f"receipt_{invoice['id']}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(TEMP_DIR, filename)

    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="TitleRu",
            fontName=font_name,
            fontSize=18,
            leading=22,
            alignment=1,  # center
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="NormalRu",
            fontName=font_name,
            fontSize=11,
            leading=14,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SmallRu",
            fontName=font_name,
            fontSize=9,
            leading=12,
            spaceAfter=4,
        )
    )

    story = []

    # Заголовок
    story.append(Paragraph("ЧЕК ОБ ОПЛАТЕ", styles["TitleRu"]))
    story.append(Spacer(1, 8 * mm))

    # Дата и номер
    paid_at = invoice.get("paid_at") or datetime.utcnow().isoformat()
    try:
        dt = datetime.fromisoformat(paid_at)
        paid_str = dt.strftime("%d.%m.%Y %H:%M UTC")
    except Exception:
        paid_str = paid_at

    story.append(Paragraph(f"<b>Счёт №{invoice['id']}</b>", styles["NormalRu"]))
    story.append(Paragraph(f"Дата и время оплаты: {paid_str}", styles["NormalRu"]))

    client = invoice.get("client_username") or str(invoice.get("client_tg_id", "—"))
    story.append(Paragraph(f"Клиент: {client}", styles["NormalRu"]))
    story.append(Spacer(1, 6 * mm))

    # Таблица услуг
    data = [["Наименование", "Кол-во", "Цена (⭐)"]]
    items = invoice.get("items") or []
    if not items and invoice.get("kind") == "donation":
        items = [{"name": "Пожертвование", "quantity": 1, "price": invoice["total"]}]

    for item in items:
        data.append(
            [
                str(item.get("name", "—")),
                str(item.get("quantity", 1)),
                str(item.get("price", 0)),
            ]
        )

    data.append(["", "ИТОГО:", f"{invoice['total']} ⭐"])

    table = Table(data, colWidths=[100 * mm, 30 * mm, 35 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.9, 0.9, 0.9)),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -2), 0.5, colors.grey),
                ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, -1), (-1, -1), font_name),
                ("FONTSIZE", (0, -1), (-1, -1), 11),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 10 * mm))

    # Дедлайн
    story.append(
        Paragraph(
            f"Дедлайн: от 1 до 7 дней. Уточняйте у админа: {ADMIN_CONTACT}",
            styles["SmallRu"],
        )
    )
    story.append(Spacer(1, 4 * mm))
    story.append(
        Paragraph(
            "Спасибо за оплату!",
            styles["NormalRu"],
        )
    )

    doc.build(story)
    logger.info("PDF-чек создан: %s", filepath)
    return filepath


def format_invoice_short(inv: Dict[str, Any]) -> str:
    """Короткое текстовое представление счёта для списков."""
    status_map = {
        "created": "⏳ создан",
        "paid": "✅ оплачен",
        "done": "🏁 выполнен",
        "expired": "⏰ просрочен",
    }
    status = status_map.get(inv["status"], inv["status"])
    client = inv.get("client_username") or inv.get("client_tg_id", "—")
    created = inv.get("created_at", "")[:16].replace("T", " ")
    return (
        f"№{inv['id']} | {client} | {inv['total']} ⭐ | {status} | {created}"
    )


def format_invoice_full(inv: Dict[str, Any]) -> str:
    """Полное описание счёта."""
    lines = [
        f"<b>Счёт №{inv['id']}</b>",
        f"Клиент: {inv.get('client_username') or inv.get('client_tg_id')}",
        f"Сумма: <b>{inv['total']} ⭐</b>",
        f"Статус: {inv['status']}",
        f"Создан: {inv.get('created_at', '')[:19].replace('T', ' ')}",
    ]
    if inv.get("paid_at"):
        lines.append(f"Оплачен: {inv['paid_at'][:19].replace('T', ' ')}")

    items = inv.get("items") or []
    if items:
        lines.append("\n<b>Услуги:</b>")
        for it in items:
            lines.append(f"• {it['name']} — {it['price']} ⭐")

    return "\n".join(lines)


async def notify_admins(bot, text: str, document_path: Optional[str] = None) -> None:
    """Отправляет уведомление всем админам. Не падает при ошибках."""
    for admin_id in ADMIN_IDS:
        try:
            if document_path and os.path.isfile(document_path):
                from aiogram.types import FSInputFile
                await bot.send_document(
                    admin_id,
                    document=FSInputFile(document_path),
                    caption=text,
                    parse_mode="HTML",
                )
            else:
                await bot.send_message(admin_id, text, parse_mode="HTML")
        except Exception as e:
            logger.warning("Не удалось уведомить админа %s: %s", admin_id, e)
