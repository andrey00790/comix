#!/usr/bin/env python3
"""Read-only measurements against scoped publishing rules; writes one JSON report.

No network, uploading, purchases, PDF changes or changes to author approvals.
Exit codes: 0 pass, 1 fail, 2 needs_clarification (argparse also uses 2 for usage).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ROOT / "publishing/profiles.json"
MM_PER_PT = 25.4 / 72
TOOL = "release_preflight"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def file_info(path: Path) -> dict:
    return {"path": str(path), "bytes": path.stat().st_size,
            "decimal_MB": round(path.stat().st_size / 1_000_000, 6),
            "sha256": sha256(path)}


def canonical_font(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", re.sub(r"^[A-Z]{6}\+", "", name).lower())


def pdf_info(path: Path, tolerance_mm: float) -> dict:
    import fitz

    result = file_info(path)
    result.update({"format": "PDF", "pages": [], "raster_count": 0})
    ppi_values, text_margins, unresolved_geometry = [], [], []
    unsupported_rasters, unknown_rasters, observed_spaces, font_cache = [], [], set(), {}
    used_font_embedding, unmatched_font_names = [], []
    with fitz.open(path) as doc:
        if not doc.is_pdf:
            raise ValueError("Входной файл не является PDF.")
        if doc.needs_pass:
            raise ValueError("Для чтения PDF нужен пароль; файл не изменён и защита не снята.")
        result.update({"page_count": len(doc), "metadata": doc.metadata,
                       "encrypted": bool(doc.is_encrypted),
                       "permissions": doc.permissions})
        if not len(doc):
            raise ValueError("PDF не содержит страниц.")
        icc_objects, output_intent_objects = [], []
        # Inspect object dictionaries, not raw image bytes. These are findings,
        # not a full PDF/X or complete vector colour-space certification.
        for xref in range(1, doc.xref_length()):
            obj = doc.xref_object(xref, compressed=False)
            if re.search(r"/(ICCBased|DestOutputProfile)\b", obj):
                icc_objects.append(xref)
            if re.search(r"/(OutputIntents|OutputIntent)\b", obj):
                output_intent_objects.append(xref)
        for n, page in enumerate(doc, 1):
            # Avoid including decoded images in the text dictionary.
            spans = [s for block in page.get_text("dict", flags=0)["blocks"]
                     if block["type"] == 0 for line in block["lines"]
                     for s in line["spans"] if s.get("text", "").strip()]
            used_names = {s["font"] for s in spans}
            fonts, matched = [], set()
            for xref, ext, kind, base, resource, encoding, *_ in page.get_fonts(full=True):
                if xref not in font_cache:
                    try:
                        payload = doc.extract_font(xref)[3] if xref else b""
                        embedded = bool(payload) if kind != "Type3" else None
                        font_cache[xref] = (embedded, len(payload))
                    except (RuntimeError, ValueError):
                        font_cache[xref] = (None, None)
                embedded, embedded_bytes = font_cache[xref]
                matched_names = {name for name in used_names
                                 if canonical_font(name) == canonical_font(base)}
                matched |= matched_names
                if matched_names:
                    used_font_embedding.append(embedded)
                fonts.append({"xref": xref, "base_name": base, "type": kind,
                              "resource_name": resource,
                              "used_by_extracted_text": bool(matched_names),
                              "embedded": embedded,
                              "embedded_bytes": embedded_bytes})
            for name in sorted(used_names - matched):
                unmatched_font_names.append({"page": n, "name": name})
            images = []
            for index, im in enumerate(page.get_image_info(xrefs=True), 1):
                a, b, c, d, _, _ = im["transform"]
                width_pt, height_pt = math.hypot(a, b), math.hypot(c, d)
                ppi = ([im["width"] * 72 / width_pt, im["height"] * 72 / height_pt]
                       if width_pt > 0 and height_pt > 0 else None)
                if ppi and all(math.isfinite(v) for v in ppi):
                    ppi_values.extend(ppi)
                else:
                    ppi = None
                cs = im.get("cs-name", "unknown")
                components = im.get("colorspace")
                observed_spaces.add(cs)
                # Gray is reported separately, not silently prohibited in an RGB
                # colour publication. Full vector colours remain a manual gate.
                if components in (None, 0):
                    unknown_rasters.append({"page": n, "image": index,
                                            "colorspace": cs, "components": components})
                elif "CMYK" in cs.upper() or components not in (1, 3):
                    unsupported_rasters.append({"page": n, "image": index,
                                                "colorspace": cs,
                                                "components": components})
                images.append({"xref": im.get("xref", 0),
                               "pixels": [im["width"], im["height"]],
                               "bbox_points": list(im["bbox"]),
                               "transform": list(im["transform"]),
                               "placed_size_mm": [round(width_pt * MM_PER_PT, 5),
                                                  round(height_pt * MM_PER_PT, 5)],
                               "effective_ppi_xy": [round(v, 5) for v in ppi] if ppi else None,
                               "colorspace": cs, "components": components})
            result["raster_count"] += len(images)
            explicit = {name: doc.xref_get_key(page.xref, name)[0] != "null"
                        for name in ("MediaBox", "CropBox", "TrimBox", "BleedBox")}
            media, crop, trim = page.mediabox, page.cropbox, page.trimbox
            margins, bleed = None, None
            # This narrow geometric case is intentional: avoid falsely measuring
            # trim-relative margins in rotated/cropped coordinate systems.
            straightforward = (page.rotation == 0 and
                               all(abs(x - y) < 0.001 for x, y in zip(media, crop)) and
                               abs(media.x0) < 0.001 and abs(media.y0) < 0.001)
            if explicit["TrimBox"] and straightforward:
                bleed = [(trim.x0 - media.x0) * MM_PER_PT,
                         (trim.y0 - media.y0) * MM_PER_PT,
                         (media.x1 - trim.x1) * MM_PER_PT,
                         (media.y1 - trim.y1) * MM_PER_PT]
                if spans:
                    rect = fitz.Rect(spans[0]["bbox"])
                    for span in spans[1:]:
                        rect |= fitz.Rect(span["bbox"])
                    margins = [(rect.x0 - trim.x0) * MM_PER_PT,
                               (rect.y0 - trim.y0) * MM_PER_PT,
                               (trim.x1 - rect.x1) * MM_PER_PT,
                               (trim.y1 - rect.y1) * MM_PER_PT]
                    text_margins.extend(margins)
            else:
                unresolved_geometry.append(n)
            result["pages"].append({
                "number": n, "rotation": page.rotation,
                "page_dimensions_mm": [round(media.width * MM_PER_PT, 5),
                                       round(media.height * MM_PER_PT, 5)],
                "visible_dimensions_mm": [round(page.rect.width * MM_PER_PT, 5),
                                          round(page.rect.height * MM_PER_PT, 5)],
                "boxes_points": {"MediaBox": list(media), "CropBox": list(crop),
                                 "TrimBox": list(trim), "BleedBox": list(page.bleedbox)},
                "explicit_boxes": explicit,
                "trim_dimensions_mm": [round(trim.width * MM_PER_PT, 5),
                                       round(trim.height * MM_PER_PT, 5)] if explicit["TrimBox"] else None,
                "media_to_trim_margins_mm": [round(v, 5) for v in bleed] if bleed else None,
                "text_margin_from_explicit_trim_mm": [round(v, 5) for v in margins] if margins else None,
                "extracted_text_characters": sum(len(s.get("text", "")) for s in spans),
                "font_sizes_pt": sorted({round(s["size"], 5) for s in spans}),
                "used_font_names": sorted(used_names), "font_resources": fonts,
                "images": images})
        first = result["pages"][0]["page_dimensions_mm"]
        result["uniform_page_dimensions"] = all(
            all(abs(a - b) <= tolerance_mm for a, b in zip(p["page_dimensions_mm"], first))
            for p in result["pages"])
        trim_sizes = [p["trim_dimensions_mm"] for p in result["pages"]]
        result["uniform_explicit_trim_dimensions"] = (
            all(all(abs(a - b) <= tolerance_mm for a, b in zip(size, trim_sizes[0]))
                for size in trim_sizes) if all(size is not None for size in trim_sizes) else None)
        result["all_pages_portrait"] = all(
            p["visible_dimensions_mm"][0] < p["visible_dimensions_mm"][1]
            for p in result["pages"])
        result["minimum_effective_ppi"] = round(min(ppi_values), 5) if ppi_values else None
        result["unmeasurable_raster_instances"] = sum(
            im["effective_ppi_xy"] is None for p in result["pages"] for im in p["images"])
        result["minimum_text_margin_from_explicit_trim_mm"] = (
            round(min(text_margins), 5) if text_margins and not unresolved_geometry else None)
        result["pages_with_unresolved_trim_geometry"] = unresolved_geometry
        result["color"] = {"observed_raster_spaces": sorted(observed_spaces),
                           "unsupported_rasters": unsupported_rasters,
                           "unknown_rasters": unknown_rasters,
                           "embedded_icc_objects": icc_objects,
                           "output_intent_objects": output_intent_objects,
                           "complete_vector_color_certified": False}
        embedded_status = (None if not used_font_embedding or unmatched_font_names or
                           any(v is None for v in used_font_embedding)
                           else all(used_font_embedding))
        result["fonts"] = {"all_identifiable_used_fonts_embedded": embedded_status,
                           "used_font_occurrences_checked": len(used_font_embedding),
                           "unmatched_used_font_names": unmatched_font_names,
                           "no_extractable_text": not any(p["used_font_names"] for p in result["pages"]),
                           "licences_checked": False,
                           "outlines_or_raster_lettering_not_certified": True}
    return result


def cover_info(path: Path | None, tolerance_mm: float) -> dict:
    if path is None:
        return {"present": False}
    from PIL import Image

    with path.open("rb") as f:
        is_pdf = b"%PDF-" in f.read(1024)
    if is_pdf:
        result = pdf_info(path, tolerance_mm)
        result["present"] = True
        return result
    result = file_info(path)
    with Image.open(path) as image:
        image.load()
        result.update({"present": True, "format": image.format,
                       "dimensions_px": list(image.size), "image_mode": image.mode,
                       "width_height_ratio": image.width / image.height,
                       "embedded_icc_profile": bool(image.info.get("icc_profile")),
                       "dpi_metadata": image.info.get("dpi"),
                       "dpi_metadata_is_effective_ppi": False,
                       "color": {"unsupported_rasters": [] if image.mode in ("RGB", "RGBA", "L", "LA", "1") else [image.mode],
                                 "embedded_icc_objects": ["image ICC profile"] if image.info.get("icc_profile") else [],
                                 "complete_vector_color_certified": True}})
    return result


def metric_value(observed: dict, dotted: str):
    current = observed
    for key in dotted.split("."):
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def evaluate(rule: dict, observed: dict) -> dict:
    value = metric_value(observed, rule["metric"])
    answer = {"id": rule["id"], "status": None, "level": rule["level"],
              "metric": rule["metric"], "observed": value,
              "operator": rule["operator"], "expected": rule["value"],
              "evidence": rule["evidence"], "scope_note": rule.get("scope_note", "")}
    if rule["metric"] == "cover.present" and value is False:
        answer.update(status="needs_clarification", reason="Отдельная обложка не передана для проверки.")
        return answer
    if rule["metric"] == "pdf.minimum_effective_ppi":
        pdf = observed.get("pdf", {})
        if pdf.get("raster_count") == 0:
            answer.update(status="pass", applicable=False, reason="В PDF нет растров: растровое ppi неприменимо.")
            return answer
        if pdf.get("unmeasurable_raster_instances"):
            answer.update(status="needs_clarification", reason="Для части растров размещение нельзя надёжно измерить.")
            return answer
    if value is None:
        answer.update(status="needs_clarification", reason="Нет достаточных измерений; значение не подставлено по умолчанию.")
        return answer
    op, target = rule["operator"], rule["value"]
    if op == "max_mb":
        if target * 1_000_000 < value <= target * 1_048_576:
            answer.update(status="needs_clarification", reason="Файл между десятичным MB и MiB: точную единицу лимита надо уточнить.")
            return answer
        passed = value <= target * 1_000_000
    elif op == "min":
        passed = value >= target
    elif op == "max":
        passed = value <= target
    elif op == "eq":
        passed = value == target
    elif op == "in":
        passed = value in target
    elif op == "range":
        passed = target[0] <= value <= target[1]
    elif op == "min_dimensions":
        passed = len(value) == 2 and all(v >= t for v, t in zip(value, target))
    elif op == "multiple_of":
        passed = value % target == 0
    elif op == "empty":
        passed = len(value) == 0
    else:
        raise ValueError(f"Неизвестный оператор профиля: {op}")
    answer["status"] = ("pass" if passed else "fail" if rule["level"] == "mandatory"
                        else "needs_clarification")
    answer["reason"] = ("Измеренное условие выполнено в указанном объёме проверки."
                        if passed else "Несоответствие обязательному условию."
                        if rule["level"] == "mandatory" else
                        "Рекомендованный параметр не достигнут; это не автоматический отказ площадки.")
    return answer


def aggregate(checks: list[dict]) -> str:
    statuses = {c["status"] for c in checks}
    return "fail" if "fail" in statuses else "needs_clarification" if "needs_clarification" in statuses else "pass"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, help="ID из publishing/profiles.json")
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--cover", type=Path)
    parser.add_argument("--report", required=True, type=Path, help="Новый JSON-отчёт или предыдущий отчёт этого инструмента")
    args = parser.parse_args(argv)
    pdf, cover, report_path = args.pdf.resolve(), args.cover.resolve() if args.cover else None, args.report.resolve()
    config = json.loads(PROFILES.read_text(encoding="utf-8"))
    if args.profile not in config["profiles"]:
        parser.error("Неизвестный профиль. Доступны: " + ", ".join(config["profiles"]))
    protected = {pdf, cover, PROFILES.resolve()} | {
        (ROOT / p).resolve() for p in config["research_files"]}
    if report_path in protected or report_path.suffix.lower() != ".json":
        parser.error("Отчёт должен быть отдельным JSON и не может заменять входные данные.")
    if report_path.exists():
        try:
            previous = json.loads(report_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            parser.error("Существующий файл отчёта не принадлежит этому инструменту; выберите новый путь.")
        if not isinstance(previous, dict) or previous.get("tool") != TOOL:
            parser.error("Не перезаписываю существующий файл другого назначения; выберите новый путь.")
    profile = config["profiles"][args.profile]
    observed, checks, before = {}, [], {}
    for label, path in (("pdf", pdf), ("cover", cover)):
        if path is None:
            observed[label] = {"present": False}
            continue
        try:
            if not path.is_file():
                raise ValueError("Файл не найден или путь не является обычным файлом.")
            before[label] = sha256(path)
            observed[label] = (pdf_info(path, config["measurement_policy"]["mm_tolerance"])
                               if label == "pdf" else cover_info(path, config["measurement_policy"]["mm_tolerance"]))
            checks.append({"id": label + "_readable", "status": "pass",
                           "level": "inspection_prerequisite", "reason": "Файл прочитан без изменений.",
                           "is_publisher_acceptance_check": False})
        except Exception as exc:
            observed[label] = {"path": str(path), "present": path.is_file(), "inspection_error": str(exc)}
            checks.append({"id": label + "_readable", "status": "fail",
                           "level": "inspection_prerequisite", "reason": str(exc),
                           "is_publisher_acceptance_check": False})
    for rule in profile["rules"]:
        checks.append(evaluate(rule, observed))
    # Ensure inspected inputs have not changed during the assessment.
    unchanged = all(path.is_file() and sha256(path) == before[label]
                    for label, path in (("pdf", pdf), ("cover", cover)) if label in before)
    checks.append({"id": "inputs_unchanged", "status": "pass" if unchanged else "fail",
                   "level": "inspection_prerequisite", "reason": "SHA256 до и после проверки совпадают." if unchanged else "Входной файл изменился во время проверки; отчёт нельзя применять к текущей версии.",
                   "is_publisher_acceptance_check": False})
    technical_status = aggregate(checks)
    manual = [dict(g, assessment_status="needs_clarification") for g in profile["manual_gates"]]
    status = "fail" if technical_status == "fail" else "needs_clarification" if manual or technical_status == "needs_clarification" else "pass"
    report = {
        "tool": TOOL, "schema_version": "1.0", "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "requirements_verified_on": config["verified_on"],
        "profile_id": args.profile, "profile_name": profile["name"],
        "route_type": profile["route_type"], "status": status,
        "technical_status": technical_status,
        "status_meaning": config["status_contract"][status],
        "publisher_acceptance": "not_assessed", "legal_check": "not_assessed",
        "ready_for_publication": False, "author_approvals_changed": False,
        "network_used": False, "uploads_performed": False, "costs_incurred": False,
        "input_files_unchanged": unchanged,
        "profiles_file": {"path": str(PROFILES), "sha256": sha256(PROFILES)},
        "observed": observed, "checks": checks,
        "check_counts": {s: sum(c["status"] == s for c in checks) for s in ("pass", "fail", "needs_clarification")},
        "manual_gates": manual, "unknown_requirements": profile["unknown_requirements"],
        "conditional_requirements": profile.get("conditional_requirements", []),
        "release_packet": {"metadata_path": "publishing/metadata.json", "provenance_path": "publishing/provenance.json",
                           "automatic_validation_performed": False, "rights_status": "open",
                           "schema_and_open_template": "publishing/profiles.json#release_metadata_schema"},
        "limits": ["Измерения относятся только к указанным SHA256.",
                   "Проверка не подтверждает принятие площадкой, права, договоры или авторское согласование выпуска.",
                   "Растровое ppi измерено по матрице размещения; DPI в свойствах изображения не добавляет детализации.",
                   "Векторные цветовые пространства и лицензии шрифтов требуют отдельной проверки.",
                   "Поля измеряются только по извлекаемому тексту и явно заданному обрезу; растровые/контурные буквы не сертифицированы.",
                   "Обложка, смысл реплик, анатомия, порядок чтения, печатная проба и читаемость на телефоне требуют визуального контроля.",
                   "Неизвестные нормы не заменены универсальными 300 ppi, CMYK или размером пилота."]}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"report": str(report_path), "profile": args.profile, "status": status,
                      "technical_status": technical_status, "checks": report["check_counts"],
                      "manual_gates_open": len(manual),
                      "publisher_acceptance": "not_assessed"}, ensure_ascii=False))
    return {"pass": 0, "fail": 1, "needs_clarification": 2}[status]


if __name__ == "__main__":
    sys.exit(main())
