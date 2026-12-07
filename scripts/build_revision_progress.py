#!/usr/bin/env python3
"""Current exact-master progress after B09, separate from historical audits."""
from pathlib import Path
from collections import Counter
import json, hashlib

R=Path(__file__).resolve().parents[1]
def read(name):return json.loads((R/name).read_text())
def write(name,data):(R/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')

def main():
    if read('review/ACTIVE_REVIEW_BATCH.json').get('batch_id') == 'INK-B10':
        from build_current_revision_progress import main as current
        return current()
    ink=read('review/INK_RESTYLE_MANIFEST.json')
    active=read('review/ACTIVE_REVIEW_BATCH.json')
    full=read('review/CURRENT_REFERENCE_REVIEW.json')
    assert active['batch_id']=='INK-B09'
    oldpath=R/'review/history/before_2026_12_07_author_changes/review/APPROVAL_PROGRESS.json'
    old=json.loads(oldpath.read_text())
    fullmap={e['review_id']:e for e in full['entries']}
    names={'core':('Основные персонажи',12),'additional':('Дополнительные индивидуальные персонажи',41),
           'epilogue_pair':('Женщина и ребёнок в эпилоге',1),'animal':('Кот',1),
           'group':('Групповые листы',5),'bestiary':('Листы существ',6),'state':('Состояния и маски',6),
           'location':('Локации и план бара',34),'prop':('Реквизит, транспорт и знаки',9),'cover':('Обложка',1)}
    items=[]
    for x in ink['entries']:
        rid=x['id'];category=fullmap[rid]['category'] if rid in fullmap else ('core' if rid.startswith('C') else 'additional')
        if category=='core_character':category='core'
        item={'id':rid,'name':x['name'],'category':category,'file':x['image'],'sha256':x['image_sha256'],
              'version':x['version'],'author_approved':x['status']=='author_approved','status':x['status']}
        assert (R/item['file']).exists()
        assert hashlib.sha256((R/item['file']).read_bytes()).hexdigest()==item['sha256']
        items.append(item)
    totals=Counter(x['category'] for x in items);approved=Counter(x['category'] for x in items if x['author_approved'])
    rows=[]
    for cat,(name,total) in names.items():
        assert totals[cat]==total,(cat,totals[cat],total)
        rows.append({'id':cat,'name':name,'total':total,'approved':approved[cat],'remaining':total-approved[cat],'unit':'визуальный лист'})
    assert sum(x['approved'] for x in rows)==106 and sum(x['remaining'] for x in rows)==10
    result={
      'schema_version':'2.0','project':'Незакрытый счёт','date':'2026-12-07','current_batch':'INK-B09','last_approved_batch':'INK-B08_partial',
      'scope':'Точные текущие визуальные листы. Сценические вставки, будущие страницы и редакционные решения учитываются отдельно.',
      'progress_summary':active['progress_summary'],'summary':rows,
      'active_review_scope':{'batch_id':'INK-B09','pending_total':10,'pending_individual_roles':2,'status':active['status']},
      'current_visual_sheets':{'total':116,'ready':116,'approved':106,'remaining':10,'items':items},
      'current_pdf_scope':{'full_catalogue_cards':65,'approved':55,'revised_pending':10,'unchanged_individuals_indexed':51},
      'individual_roles':{'total':53,'designs_approved':53,'approved_current_versions':51,'remaining_current_versions':2,
                          'remaining_ids':['C01','C11'],'note':'Лица и базовые образы приняты. Повторный просмотр касается только обновлённых звёзд и отсутствия хвоста.'},
      'author_approval_record':'review/approval_2026_12_07_B08.json',
      'visual_audit':'qa/revision_2026_12_07/FINAL_VISUAL_AUDIT.json',
      'counting_rules':['116 — число эталонных листов, не людей, адресов или страниц готового комикса.',
                        '53 принятых индивидуальных образа не аннулированы; 2 их новые версии входят в 10 листов повторного просмотра.',
                        '59 исходных версий B08 приняты сообщением «остальное — согласовано». После связанной и технической правки 8 текущих листов B08 показаны повторно.',
                        'Новые ревизии не утверждены самим фактом генерации или QA.',
                        'Редакционные решения и непоказанные сценические вставки не включаются в визуальный процент.'],
      'editorial':old['editorial'],'conditional_mentions':old['conditional_mentions'],
      'scene_inserts':old['location_audit']['remaining_scene_sketches'],
      'scene_inserts_count':16,'scene_insert_status':'storyboard_stage_not_separate_reference_approval',
      'next_action':'Посмотреть 10 новых версий в коротком PDF. Сохранить принятые материалы; после необходимых визуальных и редакционных решений собрать финальный пакет Codex.',
      'historical_audit_reference':'review/history/before_2026_12_07_author_changes/review/APPROVAL_PROGRESS.json'
    }
    write('review/APPROVAL_PROGRESS.json',result)
    md=['# «Незакрытый счёт»: согласования после правок','',
        'Обновлено: 7 декабря 2026 года. Активный пакет: **INK-B09**.','',
        '**106 текущих визуальных листов приняты; 10 новых версий находятся на повторном просмотре.** Все 53 базовых индивидуальных образа сохраняются. У Артёма и официантки изменены только названные автором детали.','',
        '| Раздел | Согласовано | Новые версии для просмотра | Всего листов |','|---|---:|---:|---:|']
    for x in rows:md.append(f'| {x["name"]} | {x["approved"]} | {x["remaining"]} | {x["total"]} |')
    md+=['','Это счёт эталонных листов, а не процент готовности полного комикса.','',
         '## Что изменено','']
    for e in active['entries']:md.append(f'- **{e["review_id"]} — {e["name"]}:** {e["revision_note"]}')
    md+=['','## Что проверено','',
         'Повторно просмотрены все 116 актуальных листов и 3 пилотные страницы. Весь набор проверен обзорно; подозрительные руки, предметы, архитектура и надписи проверены крупно. Точные методы и хеши находятся в FINAL_VISUAL_AUDIT.json.','',
         'Все исходные рисунки и книга сохранены. Новые версии не перезаписывают прежние. Схема бара получила только обновлённую подпись статуса; геометрия не менялась.','',
         '## Следующий этап','',result['next_action'],'',
         'Редакционные решения D01–D16 сохраняют прежние отдельные статусы. Полный комикс, новые сценические вставки, окончательная печатная подготовка и публикация ещё не выполнены. Их не следует смешивать с утверждением референсов.','']
    (R/'review/APPROVAL_PROGRESS.md').write_text('\n'.join(md))
    dashboard={'reference':'review/APPROVAL_PROGRESS.json','individual_designs_approved':53,'individual_current_versions_approved':51,
               'individual_current_versions_pending':2,'current_batch_pending':10,'reference_sheets_total':116,'reference_sheets_approved':106,
               'location_sheets_pending':2,'prop_sheets_pending':2,'group_sheets_pending':2,'creature_sheets_pending':1,'epilogue_pairs_pending':1,
               'cover_concepts_pending':0,'animal_designs_pending':0,'scene_inserts_for_storyboard':16,'editorial_status_unchanged':True,
               'overall_comic_completion_percentage':None}
    for name in ['progress.json','review/checkpoint.json']:
        d=read(name)
        legacy=d.setdefault('historical_pre_B09',{})
        for key in ['approval_progress','review_set','complete_review','counts']:
            if key in d:legacy.setdefault(key,d.pop(key))
        d['current_review_scope']='Остальные показанные визуальные материалы утверждены. На повторном просмотре 10 новых версий INK-B09; 106 текущих листов приняты.'
        d['approval_dashboard']=dashboard
        d['visual_restyle']={'direction':'xfiles_comic_ink_with_Russian_world_preserved','status':'targeted_revisions_ready_for_author_review',
                            'full_reference_catalogue_restyled':True,'current_master_count':116,'approved_current_master_count':106,
                            'pending_current_master_count':10,'individual_designs_approved':53,
                            'current_manifest':'review/INK_RESTYLE_MANIFEST.json','active_batch':'INK-B09',
                            'comic_pages_generated':3,'full_comic_completed':False}
        if name=='progress.json':
            legacy.setdefault('current_references',d.get('current_references'))
            d['current_references']={
              'artem_candidate':'review/assets/style_tests/C01_xfiles_ink_v02_stars.png',
              'waitress_candidate':'review/assets/style_tests/C11_xfiles_ink_v04_no_tail_celestial.png',
              'bar_approved':'review/assets/style_tests/L01_xfiles_ink_v01.png',
              'anton_approved':'review/assets/style_tests/C03_xfiles_ink_v01.png',
              'water_spirit_approved':'review/assets/style_tests/E03-W_xfiles_ink_v01.png',
              'bartender_approved':'review/assets/style_tests/C12_xfiles_ink_v02_mystic.png',
              'all_current_versions':'review/INK_RESTYLE_MANIFEST.json'}
            d['version']='0.4.0'
            d['latest_image_edits']={e['review_id']:{'file':e['file'],'status':'ready_for_author_review'} for e in active['entries']}
        write(name,d)
    print(json.dumps({'approved':106,'pending':10,'by_category':rows},ensure_ascii=False))

if __name__=='__main__':main()
