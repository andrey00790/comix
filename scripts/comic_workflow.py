#!/usr/bin/env python3
"""Read-only project checks and local source/prompt packs. No API or approvals.

Python 3.10+ and PyMuPDF (import fitz) for PDF commands; otherwise stdlib only.
Run from any directory. Paths inside project documents are project-relative.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unicodedata


BOOK_SHA256 = "9348725c49db4594d132694b56b48d97550aa55c860dca1a087dfd9915d47f19"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
REQUIRED_CONTEXT = (
    "bible/STYLE_LOCK.md",
    "bible/SCENE_CONTEXT_RULES.md",
    "bible/PROFESSIONAL_COMIC_FINISH.md",
    "bible/author_decisions.json",
)
EXPECTED_IDS = [f"CH{i:02d}" for i in range(1, 12)] + ["EPILOGUE"]
ID_PATTERN = re.compile(r"[A-Z][A-Z0-9_-]*\Z")


class WorkflowError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise WorkflowError(message)


def load_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise WorkflowError(f"Не удалось прочитать JSON {path}: {exc}") from exc
    require(isinstance(data, dict), f"Ожидался JSON-объект: {path}")
    return data


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def pdf_module():
    try:
        import fitz
    except ImportError as exc:
        raise WorkflowError("Нужен PyMuPDF (модуль fitz) из окружения проекта; API и модели не нужны.") from exc
    return fitz


def nonempty(value, label):
    require(isinstance(value, str) and value.strip(), f"Заполните {label}")
    return value.strip()


def normal_text(text):
    # PDF typography only: preserve meaningful punctuation and hard hyphens.
    text = re.sub("\u00ad\\s*", "", text)
    text = text.replace("\u200b", "").replace("\ufeff", "")
    return " ".join(unicodedata.normalize("NFKC", text).split())


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.tracker = self.read("production/chapters.json")
        self.authority = self.tracker["authority"]
        self.ink = self.read(self.authority["reference_manifest"])
        self.current = self.read(self.authority["current_review"])
        self.active = self.read(self.authority["active_review"])
        self.registry = self.read(self.authority["asset_registry"])
        self.source_manifest = self.read(self.authority["source_manifest"])
        self.approval = self.read(self.authority["latest_approval"]["file"])
        self.entries = self.ink["entries"]
        self.refs = {e["id"]: e for e in self.entries}
        self.assets = {e["id"]: e for e in self.registry["assets"]}
        self.chapters = {c["id"]: c for c in self.tracker["chapters"]}
        self.hash_cache = {}

    def path(self, rel):
        require(isinstance(rel, str) and rel, "Пустой путь внутри проекта")
        p = Path(rel)
        require(not p.is_absolute(), f"В JSON нужен путь относительно проекта: {rel}")
        resolved = (self.root / p).resolve()
        require(resolved.is_relative_to(self.root), f"Путь выходит за проект: {rel}")
        return resolved

    def read(self, rel):
        return load_json(self.path(rel))

    def file_record(self, rel):
        p = self.path(rel)
        require(p.is_file(), f"Файл отсутствует: {rel}")
        if rel not in self.hash_cache:
            self.hash_cache[rel] = sha256(p)
        return {"file": rel, "absolute_path": str(p), "sha256": self.hash_cache[rel], "bytes": p.stat().st_size}

    def ref(self, rid):
        require(rid in self.refs, f"Нет текущего референса {rid!r} в INK_RESTYLE_MANIFEST")
        return self.refs[rid]

    def chapter(self, cid):
        require(cid in self.chapters, f"Неизвестный раздел {cid!r}; допустимы {', '.join(self.chapters)}")
        return self.chapters[cid]

    def current_reference(self, rid, role, use):
        e = self.ref(rid)
        record = self.file_record(e["image"])
        require(record["sha256"] == e["image_sha256"], f"Изменились байты референса {rid}")
        require(e["status"] == "author_approved" and e.get("author_approved") is not False,
                f"Текущая версия {rid} не утверждена")
        return {"review_id": rid, "registry_id": e["registry_id"], "name": e.get("name", rid),
                "version": e["version"], **record, "roles": [role], "uses": [use],
                "reference_status": e["status"], "authority": self.authority["reference_manifest"]}


def validation(project):
    errors = []
    checked = []

    def check(condition, message):
        if not condition:
            errors.append(message)

    def file_check(rel, expected, png=False):
        try:
            r = project.file_record(rel)
            r["expected_sha256"] = expected
            r["hash_matches"] = r["sha256"] == expected
            check(r["hash_matches"], f"SHA256 не совпадает: {rel}")
            if png:
                with project.path(rel).open("rb") as stream:
                    signature = stream.read(8)
                r["png_signature_valid"] = signature == PNG_SIGNATURE
                check(rel.lower().endswith(".png") and r["png_signature_valid"], f"Ожидался настоящий PNG: {rel}")
            checked.append(r)
        except (WorkflowError, OSError) as exc:
            errors.append(str(exc))

    t, a = project.tracker, project.authority
    src = t["source"]
    check(src["file"] == "source/book.pdf" and src["sha256"] == BOOK_SHA256, "Трекер не указывает утверждённый PDF книги")
    check(project.source_manifest["book"]["sha256"] == BOOK_SHA256, "source/manifest.json содержит другой хеш книги")
    check(project.source_manifest["book"]["path"] == src["file"], "Путь книги расходится с source/manifest.json")
    file_check(src["file"], BOOK_SHA256)
    file_check(a["latest_approval"]["file"], a["latest_approval"]["sha256"])
    entries = project.entries
    expected_count = a["expected_current_reference_count"]
    check(len(entries) == len(project.refs) == expected_count == 116, "Нужны 116 уникальных текущих референсных листов")
    approved = [e for e in entries if e.get("status") == "author_approved" and e.get("author_approved") is not False]
    check(len(approved) == expected_count, "Не все текущие референсы имеют статус author_approved")
    check(set(project.ink.get("approved_new_review_ids", [])) == set(project.refs), "Список принятых ID INK расходится с текущими записями")
    check(project.ink.get("pending_review_ids") == [], "В INK есть визуальные pending")
    individual = sum(e.get("category") == "secondary_character" or bool(re.fullmatch(r"C\d{2}", e["id"])) for e in entries)
    check(individual == a["expected_approved_individual_master_count"] == 53, "Ожидались 53 индивидуальных мастера")
    for e in entries:
        file_check(e["image"], e["image_sha256"], png=True)
        check(bool(e.get("approval_quote") or e.get("approval_record")), f"Нет свидетельства утверждения {e['id']}")
        asset = project.assets.get(e["registry_id"], {})
        master = asset.get("approved_master", {})
        check(master.get("file") == e["image"] and master.get("sha256") == e["image_sha256"],
              f"approved_master реестра расходится с INK: {e['id']}")

    approval = project.approval
    check(approval.get("status") == "author_approved" and approval.get("id") == a["latest_approval"]["decision_id"],
          "Неверная запись последнего авторского решения")
    check(approval.get("source_book_sha256") == BOOK_SHA256, "Решение B10 относится к другой книге")
    check(approval.get("resulting_current_reference_approved") == 116 and approval.get("resulting_pending_visual_versions") == 0,
          "Итог B10 не совпадает с текущей принятой базой")
    check(bool(approval.get("author_quote")), "В B10 нет цитаты автора")
    approved_rows = approval.get("entries", [])
    approved_ids = {row["review_id"] for row in approved_rows}
    check(len(approved_rows) == len(approved_ids) == 43, "Последнее решение должно точно охватывать 43 версии B10")
    check(approved_ids == set(approval.get("approved_review_ids", [])), "ID в записи B10 расходятся")
    for label, rows in [("approval B10", approved_rows), ("CURRENT", project.current["entries"]), ("ACTIVE", project.active["entries"])]:
        check(len({row["review_id"] for row in rows}) == len(rows), f"Повторяющиеся ID в {label}")
        for row in rows:
            e = project.refs.get(row["review_id"], {})
            check((row.get("file"), row.get("sha256"), row.get("version")) ==
                  (e.get("image"), e.get("image_sha256"), e.get("version")),
                  f"Точная версия расходится: {label}/{row['review_id']}")
            if label != "approval B10":
                check(row.get("status") == "author_approved" and row.get("author_approved") is True,
                      f"Визуальная запись не принята: {label}/{row['review_id']}")
    check(len(project.current["entries"]) == 65, "CURRENT должен содержать 65 визуальных карточек")
    check({row["review_id"] for row in project.active["entries"]} == approved_ids, "ACTIVE не соответствует показанным 43 версиям B10")
    check(project.active.get("author_approved") is True, "ACTIVE не содержит авторского принятия")
    for doc in (project.current, project.active):
        check(doc.get("pending_review_ids") == [], "Текущая очередь содержит визуальные pending")
    # CURRENT.author_approved also covers editorial decisions and is intentionally not used.
    chapters = t["chapters"]
    check([c["id"] for c in chapters] == EXPECTED_IDS, "Нужны главы CH01–CH11 и EPILOGUE в порядке книги")
    check(len(chapters) == len(project.chapters) == 12, "Индекс должен содержать 12 уникальных повествовательных разделов")
    previous_end = src["narrative_physical_range"][0] - 1
    for c in chapters:
        start, end = c["physical_pdf_range"]
        check(isinstance(start, int) and isinstance(end, int) and start == previous_end + 1 and end >= start,
              f"Разрыв или пересечение физических страниц: {c['id']}")
        previous_end = end
    check(previous_end == src["narrative_physical_range"][1] == 191, "Повествовательный индекс должен заканчиваться на PDF 191")
    fitz = pdf_module()
    with fitz.open(project.path(src["file"])) as book:
        check(len(book) == src["physical_page_count"] == 194, "PDF должен содержать 194 физические страницы")
        for c in chapters:
            start, end = c["physical_pdf_range"]
            if 1 <= start <= end <= len(book):
                header = re.sub(r"\s+", "", book[start - 1].get_text("text")[:130]).upper()
                marker = r"ЭПИЛОГ" if c["kind"] == "epilogue" else rf"ГЛАВА{c['number']}(?!\d)"
                check(bool(re.search(marker, header)), f"Заголовок {c['id']} не найден на PDF {start}")
            else:
                errors.append(f"Диапазон вне PDF: {c['id']}")
    for anchor in t["style_anchors"]:
        file_check(anchor["file"], anchor["sha256"], png=True)
        if anchor["id"] in project.refs:
            e = project.refs[anchor["id"]]
            check((anchor["file"], anchor["sha256"]) == (e["image"], e["image_sha256"]),
                  f"Стилевой эталон устарел: {anchor['id']}")
    for rel in t["context_files"]:
        check(project.path(rel).is_file(), f"Нет обязательного контекста: {rel}")
    return {"schema_version": "1.0", "command": "validate", "checked_at": utc_now(), "ok": not errors,
            "book_sha256": BOOK_SHA256, "current_reference_sheets": len(entries),
            "approved_reference_sheets": len(approved), "individual_masters": individual,
            "pending_visual_references": expected_count - len(approved), "narrative_units": len(chapters),
            "latest_exact_approvals_checked": len(approved_rows), "checked_files": checked, "errors": errors,
            "limitations": ["Проверка хешей и структуры не является художественным QA или авторским утверждением.",
                            "Индекс всех глав не означает готовность сценария или полного комикса."],
            "approval_state_modified": False}


def ensure_valid(project):
    result = validation(project)
    require(result["ok"], "Проверка проекта не пройдена:\n- " + "\n- ".join(result["errors"]))
    return result


def status(project):
    counts = Counter(e.get("status", "unknown") for e in project.entries)
    chapters = project.tracker["chapters"]
    return {"project": project.tracker["project"], "counts_are_reference_sheets_not_comic_pages": True,
            "current_reference_sheets": len(project.entries), "reference_statuses": dict(counts),
            "individual_masters": project.ink.get("individual_approved_count"),
            "pending_reference_ids": project.ink.get("pending_review_ids", []),
            "narrative_units_indexed": sum(c["source_index_status"] == "indexed" for c in chapters),
            "narrative_units_total": len(chapters), "full_chapters_completed": sum(c["completed_full_chapter"] for c in chapters),
            "pilot_pages_existing": project.tracker["pilot"]["existing_comic_page_count"],
            "planned_total_comic_pages": None if any(c["planned_comic_page_count"] is None for c in chapters)
            else sum(c["planned_comic_page_count"] for c in chapters),
            "chapters": [{k: c[k] for k in ("id", "title", "physical_pdf_range", "source_index_status", "production_status", "stages", "next_action")} for c in chapters],
            "hashes_verified_by_this_command": False, "approval_state_modified": False}


def context_records(project, additional=()):
    paths = list(dict.fromkeys(project.tracker["context_files"] + list(additional)))
    return [project.file_record(rel) for rel in paths]


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def output_pack(project, destination, writer):
    destination = Path(destination).expanduser().resolve()
    require(not destination.exists(), f"Выходной путь уже существует; выберите новую версию: {destination}")
    require(destination != project.root and not project.root.is_relative_to(destination), "Нельзя использовать корень/родителя проекта как выходной пакет")
    if destination.is_relative_to(project.root):
        first = destination.relative_to(project.root).parts[0]
        require(first in {"production", "exports", "qa"}, "Внутри проекта выводить пакеты можно в production/, exports/ или qa/")
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".comic-pack-", dir=str(destination.parent)))
    try:
        writer(staging)
        require(not destination.exists(), "Выходной путь появился во время сборки; ничего не перезаписано")
        os.rename(staging, destination)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return destination


def extracted_text(book, pages):
    return "\n\n".join(f"=== SOURCE PDF: PHYSICAL PAGE {p} ===\n{book[p - 1].get_text('text')}" for p in pages)


def chapter_pack(project, cid, output):
    ensure_valid(project)
    chapter = project.chapter(cid)
    start, end = chapter["physical_pdf_range"]
    fitz = pdf_module()
    candidates = []
    for e in project.entries:
        asset = project.assets[e["registry_id"]]
        ranges = asset.get("source_pdf_ranges", [])
        if any(lo <= end and hi >= start for lo, hi in ranges):
            candidates.append({"review_id": e["id"], "registry_id": e["registry_id"], "name": e.get("name"),
                               "file": e["image"], "sha256": e["image_sha256"], "version": e["version"],
                               "source_pdf_ranges": ranges, "selection_status": "candidate_only_not_scene_cast"})

    def write(directory):
        with fitz.open(project.path(project.tracker["source"]["file"])) as book:
            # Select pages in a separately opened source document. insert_pdf into
            # a blank document can drop document-level colour/font information.
            with fitz.open(project.path(project.tracker["source"]["file"])) as excerpt:
                excerpt.select(list(range(start - 1, end)))
                excerpt.set_metadata({"title": f"{cid}: source physical PDF pages {start}–{end}"})
                excerpt.save(directory / "source_excerpt.pdf", garbage=4, deflate=True)
            (directory / "source_excerpt.txt").write_text(extracted_text(book, range(start, end + 1)), encoding="utf-8")
        write_json(directory / "chapter.json", chapter)
        context = {"schema_version": "1.0", "kind": "chapter_source_pack", "created_at": utc_now(),
                   "chapter_id": cid, "source": project.file_record(project.tracker["source"]["file"]),
                   "physical_pdf_pages": list(range(start, end + 1)),
                   "excerpt_pdf_sha256": sha256(directory / "source_excerpt.pdf"),
                   "page_mapping": [{"excerpt_page": i + 1, "source_physical_page": p} for i, p in enumerate(range(start, end + 1))],
                   "context_links": context_records(project), "candidate_references": candidates,
                   "candidate_limitations": "Пересечение справочных диапазонов — подсказка, не полный состав главы и не совместное присутствие в сцене.",
                   "script_generated": False, "approval_state_modified": False}
        write_json(directory / "context.json", context)
        (directory / "README.md").write_text(
            f"# {cid}: исходник для адаптации\n\n"
            f"Физические страницы книги: **{start}–{end}**. Внутренние страницы excerpt начинаются с 1; соответствие в context.json.\n\n"
            "source_excerpt.pdf содержит реальные страницы источника, source_excerpt.txt — их машинное извлечение. "
            "Спорное слово сверять с PDF. Сценарий и реплики команда не сочиняла.\n\n"
            "Сначала прочитать всю главу и обязательный контекст. Составить сцены по templates/production/scene.json, "
            "затем панели по panel.json; сохранить источник каждой реплики. Текущие мастера выбирать из INK_RESTYLE_MANIFEST. "
            "Исторические записи и ранние примеры не отменяют current_visual_rules и последнее решение автора.\n\n"
            "Кандидаты референсов не являются полным актёрским составом или поручением поместить всех в один кадр. "
            "Новые сцены и страницы остаются отдельными производственными материалами; никаких утверждений команда не записала.\n",
            encoding="utf-8")

    return output_pack(project, output, write)


def valid_pages(pages, chapter, label):
    require(isinstance(pages, list) and pages, f"Нужен непустой список {label}")
    require(all(type(p) is int for p in pages), f"{label}: номера страниц должны быть целыми")
    require(pages == sorted(set(pages)), f"{label}: страницы должны идти по порядку без повторов")
    lo, hi = chapter["physical_pdf_range"]
    require(all(lo <= p <= hi for p in pages), f"{label}: страница вне диапазона главы {lo}–{hi}")


def validated_panel(project, panel_path):
    panel_path = Path(panel_path).expanduser().resolve()
    panel = load_json(panel_path)
    require(panel.get("schema_version") == "1.0" and panel.get("kind") == "comic_panel", "Нужен panel.json по production-шаблону 1.0")
    for key in ("panel_id", "scene_id", "chapter_id"):
        require(isinstance(panel.get(key), str) and ID_PATTERN.fullmatch(panel[key]), f"Некорректный {key}")
    scene_rel = nonempty(panel.get("scene_file"), "scene_file (относительно корня проекта)")
    scene = project.read(scene_rel)
    require(scene.get("kind") == "comic_scene" and scene.get("schema_version") == "1.0", "Нужен scene.json по production-шаблону 1.0")
    require(scene.get("scene_id") == panel["scene_id"] and scene.get("chapter_id") == panel["chapter_id"], "Панель относится к другой сцене/главе")
    require(panel["panel_id"] in scene.get("panel_ids", []), "ID панели должен входить в scene.panel_ids")
    chapter = project.chapter(panel["chapter_id"])
    source = scene["source"]
    require(source.get("file") == "source/book.pdf" and source.get("sha256") == BOOK_SHA256, "Сцена должна ссылаться на точный текущий source/book.pdf")
    valid_pages(source.get("physical_pdf_pages"), chapter, "scene.source.physical_pdf_pages")
    valid_pages(panel.get("source_pages"), chapter, "panel.source_pages")
    require(set(panel["source_pages"]) <= set(source["physical_pdf_pages"]), "Страницы панели должны входить в источник сцены")
    for key in ("summary",):
        nonempty(scene.get(key), f"scene.{key}")
    for key in ("shot", "composition", "main_action", "emotion_or_tone", "lighting", "background", "continuity_before", "continuity_after", "negative_space_for_lettering"):
        nonempty(panel.get(key), f"panel.{key}")
    for key in ("before", "after", "screen_axis", "clear_routes"):
        nonempty(scene.get("continuity", {}).get(key), f"scene.continuity.{key}")
    for key in ("time_of_day", "season", "source_or_reason"):
        nonempty(scene.get("time", {}).get(key), f"scene.time.{key}; если источник молчит, явно укажите неизвестность")
    location = scene.get("location", {})
    loc = project.ref(location.get("review_id"))
    require(loc.get("category") == "location", "scene.location.review_id должен указывать актуальную локацию")
    nonempty(location.get("zone"), "scene.location.zone")
    nonempty(location.get("source_or_reason"), "scene.location.source_or_reason")
    require(set(REQUIRED_CONTEXT) <= set(scene.get("context_files", [])), "В scene.context_files нужны STYLE_LOCK, SCENE_CONTEXT_RULES, PROFESSIONAL_COMIC_FINISH, author_decisions")
    for rel in scene["context_files"]:
        project.file_record(rel)
    for owner, data in (("scene", scene), ("panel", panel)):
        locks = data.get("disclosure_locks")
        require(isinstance(locks, list) and all(isinstance(v, str) and v.strip() for v in locks), f"{owner}.disclosure_locks должен быть списком строк")
    require(bool(scene["disclosure_locks"] or panel["disclosure_locks"]), "Задайте запреты преждевременного раскрытия; если их нет, это нужно явно написать")
    rules = project.read("bible/author_decisions.json").get("current_visual_rules", {})
    require(isinstance(scene.get("author_overrides"), list), "scene.author_overrides должен быть списком ключей current_visual_rules")
    require(all(isinstance(key, str) and key in rules for key in scene["author_overrides"]),
            "author_overrides может выбирать только существующие ключи current_visual_rules; предложение не является решением автора")
    require(isinstance(scene.get("cast"), list), "scene.cast обязателен, допустим пустой список для безлюдного кадра")
    cast = {}
    for person in scene["cast"]:
        rid = person.get("review_id")
        require(rid not in cast, f"Повторяющийся персонаж сцены: {rid}")
        ref = project.ref(rid)
        require(bool(re.fullmatch(r"C\d{2}", rid)) or ref.get("category") in
                {"secondary_character", "bestiary", "state", "animal", "epilogue_pair", "group"},
                f"{rid} не является персонажем, существом, состоянием или группой")
        for key in ("action", "costume_and_state", "position"):
            nonempty(person.get(key), f"scene.cast/{rid}/{key}")
        cast[rid] = person
    visible = panel.get("visible_cast_review_ids")
    require(isinstance(visible, list) and len(visible) == len(set(visible)), "Нужен список уникальных visible_cast_review_ids")
    require(set(visible) <= set(cast), "Видимые персонажи должны присутствовать в scene.cast")
    if not visible:
        nonempty(panel.get("no_visible_cast_reason"), "panel.no_visible_cast_reason")
    background = panel.get("background_people", {})
    count = background.get("count")
    require(type(count) is int and count >= 0, "background_people.count: целое число >= 0")
    for key in ("description", "source_or_reason"):
        nonempty(background.get(key), f"background_people.{key}")
    group_id = background.get("group_review_id")
    if count:
        group = project.ref(group_id)
        require(group.get("category") == "group", "Для массовки нужен текущий групповой референс")
        require(group_id in scene.get("crowd_context", {}).get("allowed_group_review_ids", []), "Группа массовки не разрешена контекстом сцены")
        nonempty(scene.get("crowd_context", {}).get("source_or_reason"), "scene.crowd_context.source_or_reason")
    else:
        require(group_id is None, "При нулевой массовке group_review_id должен быть null")
    require(isinstance(scene.get("props"), list), "scene.props должен быть списком")
    props = {}
    for prop in scene["props"]:
        prop_id = nonempty(prop.get("prop_id"), "scene.props.prop_id")
        require(prop_id not in props, f"Повтор реквизита {prop_id}")
        for key in ("name", "function", "state_before", "state_after"):
            nonempty(prop.get(key), f"scene.props/{prop_id}/{key}")
        require(type(prop.get("count")) is int and prop["count"] > 0, f"Количество {prop_id} должно быть положительным целым")
        if prop.get("review_id"):
            project.ref(prop["review_id"])
        if prop.get("owner_review_id"):
            require(prop["owner_review_id"] in cast, f"Владелец {prop_id} отсутствует в scene.cast")
        props[prop_id] = prop
    prop_ids = panel.get("props_in_frame")
    require(isinstance(prop_ids, list) and len(prop_ids) == len(set(prop_ids)) and set(prop_ids) <= set(props), "props_in_frame должен выбирать уникальные prop_id из scene.props")
    refs = panel.get("references")
    require(isinstance(refs, list) and refs, "Нужен список panel.references с точными review_id")
    roles = {}
    for ref in refs:
        rid = ref.get("review_id")
        current = project.ref(rid)
        role = ref.get("role")
        require(role in {"character", "location", "prop", "state", "creature", "group", "style"}, f"Неизвестная роль референса {role}")
        nonempty(ref.get("use"), f"references/{rid}/use")
        for field, expected in (("file", current["image"]), ("sha256", current["image_sha256"]), ("version", current["version"])):
            if field in ref and ref[field] is not None:
                require(ref[field] == expected, f"Панель ссылается на устаревшие {rid}/{field}")
        roles.setdefault(rid, set()).add(role)
    require("location" in roles.get(location["review_id"], set()), "Нужен reference локации с role=location")
    for rid in visible:
        require(bool(roles.get(rid, set()) & {"character", "creature", "state"}), f"Нет референса внешности видимого {rid}")
    if count:
        require("group" in roles.get(group_id, set()), "Нет reference массовки с role=group")
    for pid in prop_ids:
        rid = props[pid].get("review_id")
        if rid:
            require("prop" in roles.get(rid, set()), f"Нет reference реквизита {pid}")
    fitz = pdf_module()
    with fitz.open(project.path(source["file"])) as book:
        source_text = {p: normal_text(book[p - 1].get_text("text")) for p in source["physical_pdf_pages"]}
        passages = source.get("passages")
        require(isinstance(passages, list) and passages, "Нужны проверяемые source.passages: page + quote")
        cited = set()
        for passage in passages:
            page = passage.get("page")
            quote = nonempty(passage.get("quote"), "source.passages.quote")
            require(page in source_text, f"Цитата привязана к странице вне сцены: {page}")
            require(normal_text(quote) in source_text[page], f"Цитата не найдена на физической PDF-странице {page}")
            cited.add(page)
        require(set(panel["source_pages"]) <= cited, "Для каждой исходной страницы панели нужен хотя бы один точный passage")
        lettering_ids = set()
        for group in ("dialogue", "captions"):
            require(isinstance(panel.get(group), list), f"panel.{group} должен быть списком")
            for item in panel[group]:
                lid = nonempty(item.get("id"), f"{group}.id")
                require(lid not in lettering_ids, f"Повтор ID наборного текста: {lid}")
                lettering_ids.add(lid)
                text = nonempty(item.get("text"), f"{lid}.text")
                excerpt = nonempty(item.get("source_excerpt"), f"{lid}.source_excerpt")
                page = item.get("source_page")
                require(page in panel["source_pages"], f"Источник реплики {lid} вне страниц панели")
                require(normal_text(excerpt) in source_text[page], f"Источник реплики {lid} не найден в PDF")
                kind = item.get("quotation_type")
                require(kind in {"verbatim", "contiguous_excerpt", "adapted"}, f"Укажите quotation_type для {lid}")
                if kind in {"verbatim", "contiguous_excerpt"}:
                    require(normal_text(text) in normal_text(excerpt), f"Реплика {lid} изменена: отметьте adapted и объясните изменение")
                else:
                    nonempty(item.get("adaptation_note"), f"{lid}.adaptation_note")
                speaker = item.get("speaker_review_id")
                require(speaker == "narrator" or speaker in cast, f"Говорящий {lid} отсутствует в сцене")
        raw_excerpt = extracted_text(book, panel["source_pages"])
    require(panel.get("image_text") == "none", "Рисунок должен создаваться без букв и облаков: image_text=none")
    return panel, scene, panel_path, raw_excerpt


def prompt_pack(project, panel_path, output):
    ensure_valid(project)
    panel, scene, panel_path, source_text = validated_panel(project, panel_path)
    attachments = {}

    def add(record):
        key = record["file"]
        if key in attachments:
            attachments[key]["roles"] = list(dict.fromkeys(attachments[key]["roles"] + record["roles"]))
            attachments[key]["uses"] = list(dict.fromkeys(attachments[key]["uses"] + record["uses"]))
        else:
            attachments[key] = record

    anchors = {a["id"]: a for a in project.tracker["style_anchors"]}
    for aid in project.tracker["default_prompt_style_anchor_ids"]:
        anchor = anchors[aid]
        if aid in project.refs:
            add(project.current_reference(aid, "style_only", "Только линия, тень и локальный цвет; не переносить человека или интерьер в сцену."))
        else:
            r = project.file_record(anchor["file"])
            require(r["sha256"] == anchor["sha256"], f"Изменился эталон {aid}")
            add({"anchor_id": aid, **r, "roles": ["style_only"], "uses": ["Рисовка готового кадра; содержание пилота не копировать."], "authority": "bible/STYLE_LOCK.md"})
    for ref in panel["references"]:
        add(project.current_reference(ref["review_id"], ref["role"], ref["use"]))
    ordered = list(attachments.values())
    for i, record in enumerate(ordered, 1):
        record["attachment_number"] = i
    visible = set(panel["visible_cast_review_ids"])
    cast_text = "\n".join(f"- {p['review_id']} / {project.ref(p['review_id']).get('name')}: {p['action']}; {p['costume_and_state']}; положение: {p['position']}" for p in scene["cast"] if p["review_id"] in visible)
    props = [p for p in scene["props"] if p["prop_id"] in panel["props_in_frame"]]
    props_text = "\n".join(f"- {p['prop_id']}: {p['name']}, количество {p['count']}, функция: {p['function']}, до: {p['state_before']}, после: {p['state_after']}" for p in props)
    locks = list(dict.fromkeys(scene["disclosure_locks"] + panel["disclosure_locks"]))
    rules = project.read("bible/author_decisions.json")["current_visual_rules"]
    rule_keys = ["style", "professional_finish", "stars"] + scene["author_overrides"]
    for rid, key in {"C01": "artem", "C11": "waitress", "C12": "bartender", "E02-B": "alyona"}.items():
        if rid in visible:
            rule_keys.append(key)
    if scene["location"]["review_id"] in {"L01", "L01b", "L01_plan"}:
        rule_keys.append("bar")
        if panel["background_people"]["count"]:
            rule_keys.append("bar_crowd")
    rule_text = "\n".join(f"- {key}: {rules[key]}" for key in dict.fromkeys(rule_keys))
    ref_text = "\n".join(f"{r['attachment_number']}. {Path(r['file']).name} — {', '.join(r['roles'])}; {' '.join(r['uses'])}" for r in ordered)
    prompt = f"""Создай один оригинальный рисованный кадр для комикса «Незакрытый счёт».
Это {panel['panel_id']}, сцена {scene['scene_id']}, раздел {panel['chapter_id']}.
Следуй приложенным актуальным мастерам. Эталоны style_only задают рисовку, а не новых людей или предметы.

РИСОВКА
Уверенная чёрная тушь с осмысленной толщиной; крупные связанные чёрные/тёмные тени; обобщённый реализм; сдержанный локальный цвет; выборочная штриховка. Формы рисованные, без фотографического основания, пластиковой кожи и россыпи микрофактуры. Освещение соответствует этой сцене. Российский мир и утверждённые личности сохраняются.

ТЕКУЩИЕ ВИЗУАЛЬНЫЕ РЕШЕНИЯ АВТОРА
{rule_text}

СЦЕНА И ПРОСТРАНСТВО
{scene['summary']}
Локация {scene['location']['review_id']}, зона: {scene['location']['zone']}.
Время: {scene['time']['time_of_day']}; сезон: {scene['time']['season']}. Основание: {scene['time']['source_or_reason']}.
Ось: {scene['continuity']['screen_axis']}. Проходы и опоры: {scene['continuity']['clear_routes']}.

КАДР
План/камера: {panel['shot']}
Композиция: {panel['composition']}
Действие: {panel['main_action']}
Эмоция/тон: {panel['emotion_or_tone']}
Свет: {panel['lighting']}
Фон: {panel['background']}

ВИДИМЫЕ ПЕРСОНАЖИ
{cast_text or panel['no_visible_cast_reason']}
Фоновые люди: {panel['background_people']['count']}; {panel['background_people']['description']}. Основание: {panel['background_people']['source_or_reason']}.
Не добавляй других людей ради заполнения кадра.

РЕКВИЗИТ
{props_text or 'Дополнительного отдельного реквизита в кадре нет.'}
Состояние до: {panel['continuity_before']}
Состояние после: {panel['continuity_after']}
Проверяй анатомические соединения, масштаб, опору, хват, количество и стороны тела. Конечности и предметы физически связны; не добавляй случайных украшений или оружия.

ТЕКСТ И ОГРАНИЧЕНИЯ
Рисунок без текста, букв, подписей, водяных знаков и облаков. Реплики собираются отдельным редактируемым слоем.
Оставить свободное место: {panel['negative_space_for_lettering']}
Не раскрывать раньше времени и не нарушать:
{chr(10).join('- ' + item for item in locks)}
У официанток бара нет хвостов; рожки только накладные. Звёздные метки имеют светлый центр и свободные лучи, без пентаграммы; количество, видимость и сторона задаются сценой.

ВЛОЖЕНИЯ В ПОРЯДКЕ
{ref_text}
"""

    def write(directory):
        (directory / "prompt.txt").write_text(prompt, encoding="utf-8")
        (directory / "source_excerpt.txt").write_text(source_text, encoding="utf-8")
        write_json(directory / "panel.json", panel)
        write_json(directory / "scene.json", scene)
        write_json(directory / "attachments.json", {"attachments": ordered, "paths_relative_to": "project_root", "copy_images_included": False})
        write_json(directory / "lettering.json", {"panel_id": panel["panel_id"], "dialogue": panel["dialogue"], "captions": panel["captions"], "render_inside_generated_art": False})
        provenance = project.read("templates/production/provenance.json")
        provenance.update(stage="prompt_prepared", material_id=panel["panel_id"], chapter_id=panel["chapter_id"], scene_id=panel["scene_id"], panel_id=panel["panel_id"], created_at=utc_now())
        provenance["source_book"]["physical_pdf_pages"] = panel["source_pages"]
        provenance["inputs"] = [{"file": str(panel_path), "sha256": sha256(panel_path)}, project.file_record(panel["scene_file"])]
        provenance["references"] = ordered
        provenance["context_files"] = context_records(project, scene["context_files"])
        provenance["prompt"] = {"file": "prompt.txt", "sha256": sha256(directory / "prompt.txt")}
        provenance["approval_state_modified"] = False
        provenance["semantic_and_visual_review_required"] = True
        provenance["no_api_called"] = True
        write_json(directory / "provenance.json", provenance)
        (directory / "README.md").write_text(
            f"# {panel['panel_id']}: пакет промпта\n\n"
            "prompt.txt составлен из заполненной сцены и панели. attachments.json содержит точные пути, версии, роли и SHA256; изображения не скопированы. "
            "При переносе проекта используйте относительные пути или соберите пакет заново. Прикладывать реальные PNG в указанном порядке.\n\n"
            "Никакой API, генератор или оплата не запускались. Если встроенная генерация доступна, выполнить вручную с этим промптом; иначе перенести промпт и изображения в ChatGPT. "
            "lettering.json предназначен для отдельного набора, не для букв в рисунке.\n\n"
            "Цитаты проверены в PDF с нормализацией пробелов, мягких переносов и типографики Unicode. Семантика постановки, состояние персонажей и физика требуют проверки человеком/визуального просмотра. "
            "Утверждение референсов не означает принятие этой новой панели. После получения арта отдельно заполнить происхождение, QA и запись решения автора.\n",
            encoding="utf-8")

    return output_pack(project, output, write)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="Корень Comic Kit; по умолчанию определяется по расположению скрипта")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "validate"):
        p = sub.add_parser(name)
        p.add_argument("--json", action="store_true", help="Машиночитаемый отчёт в stdout")
    chapter = sub.add_parser("chapter-pack", help="Извлечь реальный PDF главы и ссылки контекста")
    chapter.add_argument("chapter_id", choices=EXPECTED_IDS)
    chapter.add_argument("--output", type=Path, required=True)
    panel = sub.add_parser("prompt-pack", help="Проверить сцену/панель и подготовить локальный промпт без API")
    panel.add_argument("--panel", type=Path, required=True)
    panel.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        project = Project(args.root)
        if args.command == "status":
            result = status(project)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                print(f"{result['project']}: {result['reference_statuses'].get('author_approved', 0)}/{result['current_reference_sheets']} референсных листов принято; индивидуальных мастеров {result['individual_masters']}.")
                print(f"Индекс: {result['narrative_units_indexed']}/{result['narrative_units_total']} разделов; завершённых глав: {result['full_chapters_completed']}; существующих страниц пилота: {result['pilot_pages_existing']}.")
                print("Общий объём комикса ещё не задан. Пилот не завершает главу 1; статус не заменяет проверку SHA256.")
                for c in result["chapters"]:
                    lo, hi = c["physical_pdf_range"]
                    print(f"{c['id']:9} PDF {lo:3}–{hi:<3} | {c['source_index_status']} / {c['production_status']} | арт: {c['stages']['art']}")
        elif args.command == "validate":
            result = validation(project)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                print(f"{'PASS' if result['ok'] else 'FAIL'}: книга; {result['current_reference_sheets']} PNG; 43 точных решения B10; 12 границ глав; текущие мастера и стилевые эталоны.")
                for error in result["errors"]:
                    print(f"- {error}")
                print("Авторские утверждения не изменены. Визуальный QA команда не заменяет.")
            return 0 if result["ok"] else 1
        elif args.command == "chapter-pack":
            destination = chapter_pack(project, args.chapter_id, args.output)
            print(f"Подготовлен исходник главы: {destination}\nСценарий не сочинялся; реестры утверждения не изменены.")
        elif args.command == "prompt-pack":
            destination = prompt_pack(project, args.panel, args.output)
            print(f"Подготовлен промпт и список вложений: {destination}\nAPI не запускались; новые изображения и утверждения не созданы.")
        return 0
    except (WorkflowError, KeyError, TypeError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
