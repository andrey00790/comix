#!/usr/bin/env python3
"""Build the seven-page author guide; preserve all comic source files.

Renders every page with Poppler. QA is marked pending_visual_review until the
rendered pages have actually been inspected by the operator.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from xml.sax.saxutils import escape

import fitz
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "exports/Nezakryty_Schet_Codex_Start.pdf"
COPY = ROOT.parent / "Nezakryty_Schet_Codex_Start.pdf"
QA_DIR = ROOT / "qa/codex_handoff"
RENDERS = QA_DIR / "guide_pages"
QA = QA_DIR / "GUIDE_PDF_QA.json"
W, H = A4
M = 43
CW = W - M * 2
INK = colors.HexColor("#1D2A31")
MUTED = colors.HexColor("#5D6A6F")
TEAL = colors.HexColor("#365E61")
GOLD = colors.HexColor("#AE7546")
PAPER = colors.HexColor("#FCFBF8")
PALE = colors.HexColor("#EDF2F0")
WARM = colors.HexColor("#F4EBDF")
LINE = colors.HexColor("#D8DFDC")
TOTAL_PAGES = 7


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(text):
    return str(text).replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")


class Guide:
    def __init__(self):
        pdfmetrics.registerFont(TTFont("Guide", str(ROOT / "assets/fonts/DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("GuideBold", str(ROOT / "assets/fonts/DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily("Guide", normal="Guide", bold="GuideBold")
        self.styles = {
            "body": ParagraphStyle("body", fontName="Guide", fontSize=10.2, leading=14.5,
                                   textColor=INK, spaceAfter=0, alignment=TA_LEFT),
            "small": ParagraphStyle("small", fontName="Guide", fontSize=8.5, leading=11.8,
                                    textColor=MUTED, spaceAfter=0),
            "tiny": ParagraphStyle("tiny", fontName="Guide", fontSize=7.6, leading=10.5,
                                   textColor=MUTED, spaceAfter=0),
            "label": ParagraphStyle("label", fontName="GuideBold", fontSize=10.2, leading=14,
                                    textColor=TEAL, spaceAfter=0),
            "h2": ParagraphStyle("h2", fontName="GuideBold", fontSize=14.4, leading=19,
                                 textColor=INK, spaceAfter=0),
            "code": ParagraphStyle("code", fontName="Guide", fontSize=9.0, leading=13,
                                   textColor=INK, spaceAfter=0, splitLongWords=False),
        }
        OUT.parent.mkdir(exist_ok=True, parents=True)
        self.c = canvas.Canvas(str(OUT), pagesize=A4, pageCompression=1)
        self.c.setTitle("Незакрытый счёт - инструкция для продолжения в Codex")
        self.c.setAuthor("Проект Андрея Ярова")
        self.c.setSubject("Состояние проекта, запуск, навыки, производство и подготовка издания")
        self.page = 0
        self.layout = []

    def mark(self, kind, x, top, width, height, label=""):
        self.layout.append({"page": self.page, "kind": kind, "x": round(x, 2),
                            "top": round(top, 2), "width": round(width, 2),
                            "height": round(height, 2), "bottom": round(top - height, 2),
                            "label": label[:120]})
        if x < M - 1 or x + width > W - M + 1 or top > H - 50 or top - height < 55:
            raise ValueError(f"Content outside guide area: page {self.page} {kind} {label}")

    def paragraph(self, text, y, x=M, width=CW, style="body", gap=8):
        p = Paragraph(clean(text), self.styles[style])
        _, h = p.wrap(width, H)
        p.drawOn(self.c, x, y - h)
        self.mark("paragraph", x, y, width, h, text)
        return y - h - gap

    def box(self, text, y, style="body", fill=PALE, width=CW, x=M, pad=13, gap=13):
        p = Paragraph(clean(text), self.styles[style])
        _, h = p.wrap(width - pad * 2, H)
        boxh = h + pad * 2
        self.c.setFillColor(fill)
        self.c.roundRect(x, y - boxh, width, boxh, 6, stroke=0, fill=1)
        p.drawOn(self.c, x + pad, y - pad - h)
        self.mark("box", x, y, width, boxh, text)
        return y - boxh - gap

    def table(self, rows, y, widths, style="body", header=True, gap=14, pad=8):
        cells = []
        for row_index, row in enumerate(rows):
            cellstyle = self.styles["label" if header and row_index == 0 else style]
            cells.append([Paragraph(clean(str(s)), cellstyle) for s in row])
        t = Table(cells, colWidths=widths, hAlign="LEFT")
        settings = [("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), pad),
                    ("RIGHTPADDING", (0, 0), (-1, -1), pad),
                    ("TOPPADDING", (0, 0), (-1, -1), pad),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE)]
        if header:
            settings += [("BACKGROUND", (0, 0), (-1, 0), PALE)]
        t.setStyle(TableStyle(settings))
        _, height = t.wrap(CW, H)
        t.drawOn(self.c, M, y - height)
        self.mark("table", M, y, sum(widths), height, str(rows[0]))
        return y - height - gap

    def link(self, url, y, label=None, width=CW):
        visible = label or url
        return self.paragraph(f'<link href="{escape(url)}" color="#365E61">{escape(visible)}</link>',
                              y, width=width, style="tiny", gap=4)

    def picture(self, relative, x, y, width, height):
        path = ROOT / relative
        reader = ImageReader(str(path))
        iw, ih = reader.getSize()
        scale = min(width / iw, height / ih)
        rw, rh = iw * scale, ih * scale
        self.c.drawImage(reader, x + (width - rw) / 2, y - rh,
                         width=rw, height=rh, preserveAspectRatio=True, mask="auto")
        self.mark("image", x, y, width, rh, relative)
        return y - rh

    def new_page(self, title, kicker):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.c.setFillColor(PAPER)
        self.c.rect(0, 0, W, H, fill=1, stroke=0)
        self.c.setFillColor(TEAL)
        self.c.rect(M, H - 38, 29, 3, fill=1, stroke=0)
        self.c.setFont("GuideBold", 8)
        self.c.drawString(M + 39, H - 37, clean(kicker).upper())
        self.c.setFillColor(INK)
        self.c.setFont("GuideBold", 23)
        self.c.drawString(M, H - 76, clean(title))
        self.c.bookmarkPage(f"page{self.page}")
        self.c.addOutlineEntry(clean(title), f"page{self.page}", 0)
        self.c.setStrokeColor(LINE)
        self.c.line(M, 42, W - M, 42)
        self.c.setFillColor(MUTED)
        self.c.setFont("Guide", 7.6)
        self.c.drawString(M, 27, "Незакрытый счёт / Андрей Яров / 7 декабря 2026")
        self.c.drawRightString(W - M, 27, f"{self.page} / {TOTAL_PAGES}")
        return H - 103

    def stat(self, x, top, width, number, label):
        height = 60
        self.c.setFillColor(PALE)
        self.c.roundRect(x, top - height, width, height, 5, fill=1, stroke=0)
        self.c.setFillColor(TEAL)
        self.c.setFont("GuideBold", 25)
        self.c.drawString(x + 12, top - 29, str(number))
        self.paragraph(label, top - 36, x + 12, width - 24, "small", 0)
        self.mark("stat", x, top, width, height, label)

    def save(self):
        if self.page != TOTAL_PAGES:
            raise ValueError("Guide must contain exactly seven pages.")
        self.c.save()


def build():
    project = json.loads((ROOT / "comic_project.json").read_text())
    chapters = json.loads((ROOT / "production/chapters.json").read_text())
    profiles = json.loads((ROOT / "publishing/profiles.json").read_text())
    state = project["reference_status"]
    if (state["approved"], state["total_sheets"], state["pending"], state["individual_masters"]) != (116, 116, 0, 53):
        raise ValueError("Approval baseline changed; review guide content before rebuilding.")
    g = Guide()

    # 1. Concrete state, scope and the next author-visible deliverable.
    y = g.new_page("Незакрытый счёт", "Инструкция для автора / продолжение в Codex")
    y = g.paragraph("Полный проект для производства комикса по книге.<br/>Рабочий план: 11 глав и эпилог. Дата состояния: <b>7 декабря 2026 года</b>.", y)
    width = (CW - 12) / 2
    g.stat(M, y, width, "116 / 116", "эталонных листов утверждено")
    g.stat(M + width + 12, y, width, "53", "индивидуальных мастера")
    g.stat(M, y - 70, width, "0", "референсов на согласовании")
    g.stat(M + width + 12, y - 70, width, "3", "страницы частичной пробы")
    y -= 151
    leftw = 245
    lefty = g.paragraph("Следующий результат", y, width=leftw, style="h2")
    lefty = g.paragraph("<b>Один PDF со сценарием и миниатюрной раскадровкой всей главы 1.</b> Источник: физические страницы 3-8 книги.", lefty, width=leftw)
    lefty = g.paragraph("Вы просматриваете новые страницы, сокращения и конкретные сюжетные решения. После замечаний или утверждения начинаются финальные страницы главы.", lefty, width=leftw)
    lefty = g.paragraph("<b>Персонажей, локации и выбранную рисовку повторно не согласовываем.</b> Точные принятые версии закреплены в проекте.", lefty, width=leftw)
    lefty = g.paragraph("Три барные страницы задают визуальную опору. Они охватывают начало главы и не означают, что первая глава или вся книга уже сделаны.", lefty, width=leftw)
    bottom = g.picture("exports/xfiles_style_test/page_001_preview.png", M + 269, y, 237, 356)
    g.paragraph("Страница существующей барной пробы.", bottom - 6, M + 269, 237, "tiny")
    y = min(lefty, bottom - 28) - 18
    g.box("<b>Что переносится:</b> книга и исходные материалы, утверждённые мастера, сценарные исходники, промпты, редактируемый пилот, шрифты, сборка, журнал решений и производственные инструкции.<br/><br/><b>Полный комикс ещё предстоит создать.</b> Число референсов не является количеством сюжетных страниц или процентом готовности книги.", y, style="small", fill=WARM)

    # 2. A short exact action the author can copy.
    y = g.new_page("Как начать в Codex", "Три действия и стартовое задание")
    y = g.paragraph("<b>1.</b> Распакуйте <b>Nezakryty_Schet_Codex_Project.zip</b>. Откройте в Codex всю папку <b>Nezakryty_Schet_Comic_Kit</b>, содержащую AGENTS.md.", y)
    y = g.paragraph("<b>2.</b> Отправьте сообщение из блока ниже. Контекст, текущие версии и решения читаются из файлов проекта.", y)
    y = g.paragraph("<b>3.</b> Просмотрите сценарий и миниатюры главы 1 в одном PDF. Дайте замечания по страницам или подтвердите этот конкретный результат.", y, gap=14)
    y = g.paragraph("Скопировать в Codex", y, style="h2")
    prompt = ("Используй $comic-studio и продолжи проект «Незакрытый счёт».<br/>"
              "Прочитай AGENTS.md, comic_project.json, START_HERE.md<br/>"
              "и CODEX_FIRST_TASK.md. Проверь проект командой:<br/>"
              "python scripts/comic_workflow.py validate<br/><br/>"
              "Все 116 текущих эталонных листов утверждены. Сохрани их<br/>"
              "точные версии, стиль пилота, C01, C11 и L01 и решения автора.<br/><br/>"
              "Выполни CODEX_FIRST_TASK.md: прочитай всю главу 1<br/>"
              "на физических страницах 3-8 source/book.pdf, подготовь<br/>"
              "сценарий по кадрам с источниками реплик и событий<br/>"
              "и миниатюрную раскадровку. Сохрани прежние три страницы.<br/>"
              "Покажи сценарий и миниатюры в одном PDF для моего просмотра.<br/>"
              "Новые страницы не считай утверждёнными заранее.<br/><br/>"
              "Не подключай платные API или новые подписки. Если нет<br/>"
              "встроенного генератора, подготовь схемы и точные промпты<br/>"
              "с референсами для ChatGPT. Поздние развилки не блокируют<br/>"
              "главу 1. Обнови фактический прогресс и следующий шаг.")
    y = g.box(prompt, y, style="code", pad=15)
    y = g.paragraph("Если имя навыка не распознаётся", y, style="h2")
    y = g.paragraph("Попросите прочитать <b>.agents/skills/comic-studio/SKILL.md</b> и выполнить его вместе с AGENTS.md. Это инструкции проекта; сам вызов навыка не добавляет инструмент рисования и не отменяет лимиты интерфейса.", y)
    g.paragraph("При недостающем файле проверяется комплектность по CODEX_PACKAGE_MANIFEST.json. Отсутствующий сценарий или изображение нельзя восстанавливать догадкой.", y, style="small")

    # 3. Seven skills; no statement about personal installation.
    y = g.new_page("Семь навыков проекта", "Кто отвечает за каждый этап")
    y = g.paragraph("Обычно достаточно <b>$comic-studio</b> и названия результата. Отдельные навыки поддерживают общий процесс и читают актуальные реестры.", y)
    rows = [["Навык", "Что он делает"],
            ["$comic-studio", "Восстанавливает состояние, выбирает следующий разрешённый результат и ведёт прогресс всей книги."],
            ["$comic-adapt-book", "Превращает главу в сценарий; связывает события и реплики с книгой, показывает сокращения и предложения."],
            ["$comic-storyboard", "Планирует страницы, действия, пространство, взгляд, порядок чтения и место для текста."],
            ["$comic-draw-consistent", "Готовит рисунок по реальным утверждённым референсам и текущему состоянию сцены."],
            ["$comic-check-art", "Проверяет стиль, лицо, анатомию, опоры, предметы и непрерывность соседних кадров."],
            ["$comic-lettering", "Набирает русские реплики и облака отдельно от рисунка; собирает редактируемые страницы и PDF."],
            ["$comic-prepare-release", "Собирает профиль площадки, метаданные, происхождение материалов, проверки и пакет подачи."]]
    y = g.table(rows, y, [190, CW - 190], style="small", pad=9)
    y = g.box("<b>Где находятся инструкции:</b> .agents/skills/&lt;название&gt;/SKILL.md.<br/>Описание и вызовы: SKILLS.md. Копии инструкций переносятся вместе с проектом. Если список навыков в новой среде не отображается, используйте файловый путь со страницы 2.", y, style="small")
    y = g.paragraph("Генерация изображений", y, style="h2")
    y = g.paragraph("Используется доступный встроенный инструмент. Если его нет, Codex готовит промпт и точные изображения-референсы для ChatGPT; результат возвращается в проект. Сценарий, схемы, учёт, вёрстка и проверки выполняются локально.", y)
    g.paragraph("Новая подписка и платный API не требуются. Результаты сохраняются в рабочем репозитории по последнему поручению автора. Полная автономная отрисовка не обещается в среде без доступной генерации.", y, style="small")

    # 4. Author-approved canon and visual anchors.
    y = g.new_page("Сохраняем согласованное", "Внешность, рисовка и логика сцены")
    y = g.paragraph("Строгая визуальная опора: три страницы барного пилота и текущие <b>C01, C11, L01</b>. В новый промпт прикладываются реальные файлы; одного названия чужого комикса недостаточно.", y)
    imagew = (CW - 14) / 2
    b1 = g.picture("review/assets/style_tests/C01_xfiles_ink_v02_stars.png", M, y, imagew, 166)
    b2 = g.picture("review/assets/style_tests/C11_xfiles_ink_v04_no_tail_celestial.png", M + imagew + 14, y, imagew, 166)
    g.paragraph("C01 / утверждённый Артём", b1 - 5, M, imagew, "tiny")
    g.paragraph("C11 / утверждённая официантка", b2 - 5, M + imagew + 14, imagew, "tiny")
    y = min(b1, b2) - 33
    rows = [["Что сохраняем", "Правило кадра"],
            ["Рисовка", "Выразительная тушь, крупные чёрные тени, обобщённый реализм и сдержанный локальный цвет. Российская среда и славянская мистика сохраняются."],
            ["Лица и костюмы", "Артём чисто выбрит, атлетичен, в гражданской одежде. Бармен - выбранная мудрая мистическая версия. У Алёны сохранены каштановые волосы."],
            ["Бар и официантки", "У официанток нет хвостов; рожки накладные. В баре молодые современные взрослые, без картин и рам. Ранний бар не получает окна наружу или выход раньше текста."],
            ["Метки и время", "Звёзды лучистые, без пентаграмм. Количество, анатомическая сторона и момент раскрытия определяются книгой; события поздних глав не появляются раньше."],
            ["Физика и контекст", "Конечности связаны с телом, есть понятные опоры и хват. Люди и предметы нужны конкретной сцене. Основная линия весенняя; в эпилоге сохраняется принятый свет."]]
    y = g.table(rows, y, [119, CW - 119], style="small", pad=7)
    g.box("<b>Локальная правка проверяется на всём изображении.</b> Агент осматривает также соседние и формально нетронутые панели: генератор может изменить их. Исправление технического дефекта не разрешает незаметно менять принятый дизайн.", y, style="small", fill=WARM)

    # 5. Whole-book roadmap and a compact source-page index.
    y = g.new_page("Как будет сделана вся книга", "Сцены, пакеты просмотра и главы")
    rows = [["Этап", "Результат и ваше участие"],
            ["1. Источник и сценарий", "Агент читает главу целиком и предлагает кадры с источниками. Вы видите конкретные сокращения и новые сюжетные решения."],
            ["2. Миниатюрная раскадровка", "В одном PDF проверяются темп, причинность, крупность и место для реплик. После замечаний или утверждения идёт финальная отрисовка."],
            ["3. Рисунок, QA и набор", "Несколько последовательных страниц сцены: рисунок без букв, проверка всего кадра, затем отдельные реплики и облака."],
            ["4. Просмотр пакета", "Вы правите или утверждаете точные новые версии. Принятые файлы сохраняются; затем завершается глава и начинается следующая."],
            ["5. Финальный выпуск", "После эпилога - общая корректура, контекстная проверка, отдельные экспорты и условия выбранного издания."]]
    y = g.table(rows, y, [140, CW - 140], style="small", pad=8)
    y = g.box("<b>Размер пакета определяется связностью сцены.</b> Просмотр идёт пакетами. Не фиксируем заранее объём всего комикса и не повторяем механически сетку 2×2 на каждой странице.", y, style="small")
    y = g.paragraph("Карта источника: 11 глав и эпилог", y, style="h2")
    source_rows = [["Раздел", "PDF книги", "Раздел", "PDF книги"]]
    items = chapters["chapters"]
    for i in range(6):
        row = []
        for item in (items[i], items[i + 6]):
            start, end = item["physical_pdf_range"]
            row += [item["title"], f"{start}-{end}"]
        source_rows.append(row)
    y = g.table(source_rows, y, [135, 95, 155, CW - 385], style="small", pad=5)
    y = g.paragraph("Диапазоны - физические страницы source/book.pdf, а не будущие страницы комикса. Индекс и стадии: production/chapters.json.", y, style="tiny")
    g.box("<b>Поздние развилки решаются у соответствующей сцены.</b> Например, D07 о последней звезде и D14 о доступе к карте машины остаются открытыми. Они не блокируют сценарий первой главы; новые трактовки не утверждаются автоматически.", y, style="small", fill=WARM)

    # 6. Four publishing destinations with compact source-linked facts.
    y = g.new_page("Четыре направления издания", "Проверено 7 декабря 2026 года")
    y = g.paragraph("Выбор пути делается по готовому выпуску и реальным условиям. Следующие маршруты различаются по подаче, расходам и способу дохода.", y, style="small")
    destinations = [
        ("Литрес Авторы", "Готовый PDF-комикс: минимум 4 страницы, до 70 МБ, отдельная обложка, модерация. Самопубликация бесплатна. Стартовые ставки для электронной книги - 25% при неисключительной и 35% при исключительной лицензии; база выплаты и повышенные условия проверяются по договору. PDF-маршрут не включает печать тиража.", ["https://blog.selfpub.ru/vozmozhnosti-formata-pdf", "https://selfpub.ru/status/"]),
        ("Ridero", "Собственный цифровой PDF требует PRO и продаётся только в магазине Ridero. Цветной авторский тираж - отдельный согласованный заказ и смета; для одного тиража PRO не нужен. Розничная дистрибуция и передача собственного PDF в Яндекс не предполагаются автоматически.", ["https://ridero.ru/faq/elektronnaya-kniga-v-formate-pdf/", "https://ridero.ru/faq/kak-podgotovit-maket-tekstovogo-blo/"]),
        ("Яндекс Книги", "Коммерческая поставка идёт через издателя/партнёра. Личная загрузка EPUB/FB2 доступна только владельцу и не монетизирует книгу в общем каталоге. Приём именно нашего комикса, техническое ТЗ и выплаты нужно подтвердить у поставщика.", ["https://yandex.ru/support/books/ru/partners", "https://yandex.ru/support/books/ru/search"]),
        ("BUBBLE", "Редакционный питч: синопсис, сценарий и последовательные страницы. Приглашение BUBBLE ГАМ не гарантирует издание всего романа. Публичных универсальных печатных параметров, ставок роялти и правил приёма ИИ-графики для нашего проекта не установлено.", ["https://bubble.ru/category/pecatnye-komiksy/bubble-gam/about", "https://bubble.ru/news/magiya-tvorchestva-kak-sozdat-svoi-komiks-s-nulya"]),
    ]
    for title, body, urls in destinations:
        y = g.paragraph(title, y, style="h2", gap=4)
        y = g.paragraph(body, y, style="small", gap=4)
        for url in urls:
            y = g.link(url, y)
        y -= 9
    y = g.box("<b>ИИ: уточнение необходимо до внешней подачи.</b> FAQ Литрес описывает источник нейросетевой обложки, но это не общее разрешение на внутренние рисунки. Правила размещения ограничивают ИИ-тексты без существенной переработки и содержат более широкую формулировку об автоматически сгенерированном контенте. Сохраняем честную историю производства. Конкурс «Румиксы» 2026 закрыт и запрещает генеративный ИИ на всех этапах.", y, style="tiny", fill=WARM, pad=10, gap=5)
    y = g.link("https://selfpub.ru/faq/ebook/", y)
    y = g.link("https://selfpub.ru/publication_rules/", y)
    g.link("https://landing.selfpub.ru/rumixes_terms", y)

    # 7. Concrete preflight behavior and final actions; no readiness promise.
    y = g.new_page("Перед отправкой или продажей", "Отдельный выпуск и отдельный контроль")
    y = g.box("<b>Текущие файлы не готовы к подаче как полное издание.</b> Пилот - RGB-проба 170×255 мм, примерно 153 ppi, без печатных вылетов и профиля выбранной типографии. Эти параметры внутренние. Нельзя объявить универсальными 300 ppi, CMYK или размер пилота для всех площадок.", y, style="small", fill=WARM)
    y = g.paragraph("Проверка конкретного экспортного файла", y, style="h2")
    y = g.box("python scripts/release_preflight.py --profile litres_pdf<br/>"
              "--pdf exports/xfiles_style_test/comic_pilot.pdf<br/>"
              "--report qa/release_preflight/litres_pdf_pilot.json", y, style="code", pad=12)
    y = g.paragraph("Команду выше выполнить одной строкой. Для готового выпуска заменить путь PDF; отдельную обложку передать параметром <b>--cover</b>. Скрипт только читает входы и записывает отчёт.", y, style="small")
    rows = [["Результат на текущем пилоте", "Что означает"],
            ["Литрес: fail", "3 страницы меньше подтверждённого минимума 4. Не добавлять пустую страницу ради прохождения."],
            ["Ridero digital: needs_clarification", "Нужны обложка и условия конкретного продукта; печатные 300 ppi и чётность сюда не перенесены."],
            ["Ridero color print: fail", "Проба имеет нечётные 3 полосы и около 153 ppi вместо нормы этого печатного маршрута."],
            ["Яндекс / BUBBLE: needs_clarification", "Открываемость PDF проверена; контейнер, ТЗ, редакционный приём и условия не подтверждены."]]
    y = g.table(rows, y, [235, CW - 235], style="small", pad=7)
    y = g.paragraph("Последние действия по выпуску", y, style="h2")
    for text in [
        "<b>1.</b> Закончить страницы, общую корректуру и просмотр в реальном размере. Сохранить исходники, набор и точные утверждения.",
        "<b>2.</b> Заполнить metadata.json и provenance.json в publishing/: авторы, возраст, источники, ИИ-помощь, шрифты, права и условия канала.",
        "<b>3.</b> Получить недостающее ТЗ и договор, подготовить цифровой и при необходимости отдельный печатный экспорт. Пройти RELEASE_CHECKLIST.md.",
        "<b>4.</b> Зафиксировать решение автора о конкретной отправке, публикации или платеже. Только после реального выхода вести продажи и отчёты."]:
        y = g.paragraph(text, y, style="small", gap=6)
    g.paragraph("При следующем открытии Codex: прочитать comic_project.json, progress.json и production/chapters.json, проверить файлы и продолжить записанный next_action. Полный комикс создаётся до эпилога без повторного выбора уже принятых референсов.", y, style="small", gap=0)
    g.save()
    shutil.copyfile(OUT, COPY)

    renderer = shutil.which("pdftoppm")
    if not renderer:
        raise RuntimeError("Poppler pdftoppm is required to render the guide for inspection.")
    RENDERS.mkdir(parents=True, exist_ok=True)
    subprocess.run([renderer, "-png", "-scale-to", "1500", str(OUT), str(RENDERS / "page")], check=True)
    render_files = sorted(RENDERS.glob("page-*.png"))
    source_files = ["START_HERE.md", "CODEX_START_HERE.md", "CODEX_FIRST_TASK.md", "SKILLS.md",
                    "comic_project.json", "production/chapters.json", "publishing/profiles.json",
                    "review/approval_2026_12_07_B10.json", "qa/release_preflight/PROFILE_SMOKE_TEST.json"]
    pages = []
    with fitz.open(OUT) as pdf:
        for number, p in enumerate(pdf, 1):
            text = p.get_text()
            fonts = []
            for xref, ext, kind, name, *_ in p.get_fonts(full=True):
                fonts.append({"name": name, "type": kind,
                              "embedded": bool(pdf.extract_font(xref)[3]) if xref else False})
            pages.append({"number": number, "characters": len(text),
                          "replacement_character_present": "\ufffd" in text,
                          "page_size_points": list(p.rect), "font_resources": fonts,
                          "render": str(render_files[number - 1].relative_to(ROOT)),
                          "visual_review": "pending"})
        if len(pdf) != TOTAL_PAGES or len(render_files) != TOTAL_PAGES:
            raise ValueError("Unexpected page/render count.")
    report = {
        "schema_version": "1.0", "date": "2026-12-07",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pending_visual_review", "page_count": TOTAL_PAGES,
        "files": [{"path": str(p), "bytes": p.stat().st_size, "sha256": sha(p)} for p in (OUT, COPY)],
        "copies_identical": sha(OUT) == sha(COPY),
        "generator": {"file": "scripts/build_codex_start_guide.py", "sha256": sha(Path(__file__))},
        "input_sources": [{"path": s, "sha256": sha(ROOT / s)} for s in source_files],
        "layout_bounds_check": "passed", "content_elements": g.layout,
        "pages": pages, "renderer": renderer,
        "visual_review_method": "Pending actual inspection of all seven Poppler page PNGs.",
        "reference_status": state, "chapters": len(chapters["chapters"]),
        "publisher_acceptance_claimed": False, "print_ready_claimed": False,
        "personal_skills_installation_claimed": False,
        "rights_clearance_claimed": False, "source_files_changed": False,
        "source_summary_scope": "Compact route facts and links; no extended quotation or more than 300 words summarising one site in the guide."
    }
    QA.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"pdf": str(OUT), "copy": str(COPY), "pages": TOTAL_PAGES,
                      "bytes": OUT.stat().st_size, "sha256": sha(OUT), "qa": str(QA),
                      "visual_review": "pending"}, ensure_ascii=False))


if __name__ == "__main__":
    build()
