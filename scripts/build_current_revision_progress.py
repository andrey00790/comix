#!/usr/bin/env python3
"""Derive current-version progress without changing author/editorial decisions."""
from pathlib import Path
from collections import Counter
import copy
import hashlib
import json

R = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((R / path).read_text())


def write(path, data):
    (R / path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def accepted(entry):
    return entry['author_approved'] is True if 'author_approved' in entry else entry.get('status') == 'author_approved'


def main():
    ink = read('review/INK_RESTYLE_MANIFEST.json')
    active = read('review/ACTIVE_REVIEW_BATCH.json')
    full = read('review/CURRENT_REFERENCE_REVIEW.json')
    app = read('review/B08_REVIEW_APPENDICES.json')
    d = read('review/APPROVAL_PROGRESS.json')
    editorial_before = copy.deepcopy(d.get('editorial'))
    fm = {e['review_id']: e for e in full['entries']}
    individual_ids = {e['id'] for e in app['approved_individuals']}
    items = []
    for e in ink['entries']:
        rid = e['id']
        category = fm[rid]['category'] if rid in fm else ('core' if rid.startswith('C') else 'additional')
        if category == 'core_character':
            category = 'core'
        assert hashlib.sha256((R / e['image']).read_bytes()).hexdigest() == e['image_sha256'], rid
        items.append({'id': rid, 'name': e['name'], 'category': category, 'file': e['image'],
                      'sha256': e['image_sha256'], 'version': e['version'],
                      'author_approved': accepted(e), 'status': e['status']})
    by_id = {e['id']: e for e in items}
    n = len(items)
    assert len(by_id) == n and individual_ids <= set(by_id)
    pending = [e['id'] for e in items if not e['author_approved']]
    a = n - len(pending)
    assert set(pending) == set(active['pending_review_ids']) == set(ink['pending_review_ids'])
    individual = [e for e in items if e['id'] in individual_ids]
    individual_pending = [e['id'] for e in individual if not e['author_approved']]
    individual_approved = len(individual) - len(individual_pending)
    others = [e for e in items if e['id'] not in individual_ids]
    others_pending = [e['id'] for e in others if not e['author_approved']]
    stage_approved = not pending
    stage_status = 'visual_reference_stage_approved' if stage_approved else 'unified_style_revisions_ready_for_author_review'
    approval_record = active.get('approval_record') or active.get('author_approval_record') or d.get('author_approval_record')
    if stage_approved:
        assert accepted(active), 'All masters accepted, but active batch approval is missing'
        assert approval_record and (R / approval_record).is_file(), 'Explicit author approval record required'
        approval = read(approval_record)
        assert approval.get('status') == 'author_approved' and approval.get('batch_id') == active['batch_id']
    total = Counter(e['category'] for e in items)
    approved = Counter(e['category'] for e in items if e['author_approved'])
    for row in d['summary']:
        category = row['id']
        row.update(total=total[category], approved=approved[category], remaining=total[category] - approved[category])
        if category == 'prop':
            row['name'] = 'Предметы, транспорт, знаки и проявления'
    summary = active['progress_summary']
    assert summary['current_reference_sheets_total'] == n
    assert summary['current_reference_sheets_approved'] == a and summary['current_revisions_pending'] == len(pending)
    assert summary['prior_individual_designs_approved'] == len(individual_ids)
    next_action = (
        'Собрать самодостаточный проект для Codex с утверждёнными точными версиями и журналом решений; '
        'затем начать сценарную разбивку главы 1 с привязкой к страницам книги и раскадровку. '
        'Открытые редакционные вопросы сохраняют отдельные статусы.'
        if stage_approved else
        'Посмотреть обновлённый единый PDF: подтвердить новые версии либо назвать конкретные ID с правками. '
        'Подготовку проекта Codex и сценарной разбивки вести с учётом отдельных редакционных статусов.'
    )
    project_config = read('comic_project.json') if (R / 'comic_project.json').is_file() else {}
    if stage_approved and project_config.get('production', {}).get('next_action'):
        next_action = project_config['production']['next_action']
    approval_note = (
        f'Автор утвердил все {len(active["entries"])} точные версии последнего пакета. '
        'Повторное согласование этих файлов не требуется.' if stage_approved else
        'Статус каждой точной версии взят из реестра. Неутверждённые версии остаются на просмотре.'
    )
    individual_note = (
        'Все текущие индивидуальные версии утверждены; лица, костюмы и локальные исправления закреплены.'
        if not individual_pending else
        'Базовые образы приняты. Повторный просмотр касается только перечисленных текущих версий.'
    )
    d.update(
        schema_version='2.2', status=stage_status, current_batch=active['batch_id'], progress_summary=summary,
        current_visual_sheets={'total': n, 'ready': n, 'approved': a, 'remaining': len(pending), 'items': items},
        active_review_scope={'batch_id': active['batch_id'], 'pending_total': len(pending),
                             'latest_round_revised': len(active.get('latest_round_changed_ids', [])),
                             'pending_individual_roles': len(individual_pending), 'status': active['status']},
        current_pdf_scope={'full_catalogue_cards': len(full['entries']),
                           'approved': sum(accepted(e) for e in full['entries']), 'revised_pending': len(pending),
                           'unchanged_individuals_indexed': len(individual_ids - set(fm)),
                           'individual_current_versions_approved': individual_approved,
                           'pdf_role': 'Exact previously reviewed evidence; the approval record supplies subsequent current statuses.'},
        individual_roles={'total': len(individual), 'designs_approved': len(individual_ids),
                          'approved_current_versions': individual_approved,
                          'remaining_current_versions': len(individual_pending),
                          'remaining_ids': individual_pending, 'note': individual_note},
        author_approval_record=approval_record,
        visual_audit='qa/revision_b10/FINAL_STYLE_AND_CONTEXT_AUDIT.json',
        counting_rules=[f'{n} — эталонные листы, не люди, адреса или страницы готового комикса.',
                        f'{len(individual_ids)} базовых индивидуальных образа сохранены; утверждённых текущих индивидуальных версий — {individual_approved}.',
                        approval_note,
                        'Замена текущего рисунка не аннулирует историю согласованного дизайна. Техническая проверка не заменяет авторское утверждение.',
                        'Редакционные решения и непоказанные сценические вставки считаются отдельно.'],
        next_action=next_action)
    if accepted(active):
        d['last_approved_batch'] = active['batch_id']
    assert d.get('editorial') == editorial_before, 'Editorial decisions must remain unchanged'
    write('review/APPROVAL_PROGRESS.json', d)

    md = ['# «Незакрытый счёт»: согласования и единая рисовка', '',
          f'Текущий пакет: **{active["batch_id"]}**. Дата реестра: {d.get("date", "2026-12-07")}.', '',
          f'**Принятых текущих листов — {a} из {n}; версий на просмотре — {len(pending)}.** '
          f'Утверждённых текущих индивидуальных версий — {individual_approved} из {len(individual)}.', '',
          approval_note, '',
          '| Раздел | Согласовано текущих версий | На просмотре | Всего |', '|---|---:|---:|---:|']
    for row in d['summary']:
        md.append(f'| {row["name"]} | {row["approved"]} | {row["remaining"]} | {row["total"]} |')
    md += ['', 'Это счёт эталонных листов, не процент готовности комикса.', '',
           '## Последний пакет: точные версии и изменения', '']
    for e in active['entries']:
        label = 'утверждено' if accepted(e) else 'на просмотре'
        md.append(f'- **{e["review_id"]} — {e["name"]} ({label}):** {e.get("revision_note", "Текущая версия из реестра.")}')
    md += ['', '## Следующий шаг', '', next_action, '',
           'D01–D16 сохраняют отдельные редакционные статусы. Полный комикс и печатная подготовка ещё не завершены.', '']
    (R / 'review/APPROVAL_PROGRESS.md').write_text('\n'.join(md))

    other_scope = {'batch_id': active['batch_id'], 'total': len(others), 'rendered': len(others),
                   'approved': len(others) - len(others_pending), 'pending_review_ids': others_pending,
                   'status': 'author_approved' if not others_pending else 'awaiting_author_review'}
    individual_scope = {'total': len(individual), 'approved': individual_approved,
                        'designs_approved': len(individual_ids), 'pending_review_ids': individual_pending,
                        'rendered': len(individual)}
    scope_note = (f'{a} exact current reference files accepted; {len(pending)} current versions pending. '
                  f'{len(individual_ids)} base individual design approvals retained. '
                  'Future comic pages, editorial choices and publication remain separately scoped.')
    for name in ['progress.json', 'review/checkpoint.json']:
        x = read(name)
        x.update(current_batch=active['batch_id'], progress_summary=summary, pending_boards=pending,
                 current_review_scope=f'Единая рисовка по барному пилоту, C01 и C11. Принятых текущих листов — {a} из {n}; версий на просмотре — {len(pending)}.',
                 status=stage_status, next_action=next_action, author_approval_record=approval_record,
                 author_approved_scope_note=scope_note,
                 remaining_review=copy.deepcopy(other_scope),
                 new_ink_other_reference_materials=copy.deepcopy(other_scope),
                 new_ink_individual_masters=copy.deepcopy(individual_scope))
        dashboard = x['approval_dashboard']
        dashboard.update(current_batch_pending=len(pending), reference_sheets_total=n, reference_sheets_approved=a,
                         individual_designs_approved=len(individual_ids),
                         individual_current_versions_approved=individual_approved,
                         individual_current_versions_pending=len(individual_pending), editorial_status_unchanged=True)
        for key, category in [('location_sheets_pending', 'location'), ('prop_sheets_pending', 'prop'),
                              ('group_sheets_pending', 'group'), ('creature_sheets_pending', 'bestiary'),
                              ('epilogue_pairs_pending', 'epilogue_pair'), ('cover_concepts_pending', 'cover'),
                              ('animal_designs_pending', 'animal')]:
            dashboard[key] = total[category] - approved[category]
        x['visual_restyle'].update(status=stage_status, current_master_count=n,
                                  approved_current_master_count=a, pending_current_master_count=len(pending),
                                  individual_designs_approved=len(individual_ids),
                                  individual_current_versions_approved=individual_approved,
                                  individual_current_versions_pending=len(individual_pending),
                                  active_batch=active['batch_id'], style_lock='bible/STYLE_LOCK.md')
        if name == 'progress.json':
            x['version'] = project_config.get('version', x.get('version', '0.7.0'))
            x['latest_image_edits'] = {e['review_id']: {'file': e['file'], 'version': e['version'],
                                       'sha256': e.get('sha256') or e.get('image_sha256'),
                                       'status': e['status'], 'author_approved': accepted(e)} for e in active['entries']}
            x['current_visual_audit'] = d['visual_audit']
            x['current_integration_audit'] = 'qa/revision_b10/FINAL_STYLE_AND_CONTEXT_AUDIT.json'
        else:
            if 'historical_initial_approved_design_ids' not in x:
                x['historical_initial_approved_design_ids'] = x.get('author_approved', [])
            x['author_approved'] = [e['id'] for e in items if e['author_approved']]
            x['author_approved_field_scope'] = 'Exact current files; historical base designs remain separately accepted.'
        if project_config.get('handoff_ready'):
            x['status'] = 'codex_project_ready'
            x['final_codex_package_ready'] = True
        write(name, x)
    print(json.dumps({'status': stage_status, 'approved': a, 'pending': len(pending),
                      'individual_approved': individual_approved, 'individual_pending': len(individual_pending),
                      'editorial_status_unchanged': True, 'categories': d['summary']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
