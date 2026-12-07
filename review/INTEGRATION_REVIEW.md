# Независимая проверка интеграции перед сборкой PDF

Дата: 6 декабря 2026 года. Это снимок состояния до завершения адресной правки L12.

## Результат

- Проверены все 79 карточек: изображения, промпты, журналы и SHA256 существуют и согласованы. Ошибок путей/хешей: 0.
- Все 21 ранее принятые записи сохранены; им соответствуют 16 уникальных изображений. Новых утверждений нет.
- Все 27 новых карточек остаются неутверждёнными. Исправленные L07 и L09 уже включены в complete_manifest.
- Все 133 строки учёта персонажей имеют разрешимые ссылки либо явно описанную текстовую/сценическую потребность. V03 — текстовая карта пяти личин одного брата, не новое изображение и не пять людей.
- Проверены 126 локационных строк. 39 ссылаются на новые LA в исходном required_action; ещё закрытую дверь дочери можно дополнительно связать с LA04. Все 11 LA представлены текущими изображениями.
- 16 сценических/условных локационных вставок ещё не отрисованы отдельно. Часть групповых видов также требует вариантов действия. Нельзя обещать, что все сценические состояния уже готовы.

## Точные замечания

### IR01 — needs_text_correction

Примечание ошибочно говорит «E01 не утверждён», хотя взрослые образы E01 уже приняты.

Сохранять лицевую связь с утверждённым E01. Школьное состояние и белый бант отдельно не отрисованы и не утверждены.

Файлы: `review/CAST_COVERAGE_AUDIT.json`, `review/COMPLETE_CAST_COVERAGE.json`.

### IR02 — needs_text_correction

Одной ссылкой P02 ошибочно объединены книги и ритуальный знак.

Книги остаются условными до утверждения P01, ритуальный знак — до утверждения P02; при сборке комикса использовать соответствующие утверждённые эталоны.

Файлы: `review/new_locations_generation_c.json`, `review/complete_manifest.json`.

### IR03 — needs_sync_or_explicit_archival_label

Старые общие файлы сохраняют прежние пути ряда кандидатов, тогда как complete_manifest уже использует исправленные версии.

Для финального PDF использовать complete_manifest. До передачи Codex синхронизировать текущие неутверждённые кандидаты либо явно изолировать исторические манифесты. Не изменять утверждённые мастера.

Файлы: `bible/asset_registry.json`, `review/catalogue_manifest.json`.

### IR04 — needs_current_mapping_in_export

Исходный аудит отражает состояние до генерации: связи с LA живут в required_action, proposed_LA_assets ещё имеют prompt_ready; исправления L07/L09 описаны последующим followup, а не заменой исходного снимка.

При выводе PDF/пакета использовать актуальную карту из location_checks и complete_manifest; сохранить исходную диагностику как историческую. Не объявлять все состояния готовыми.

Файлы: `review/LOCATION_COVERAGE_AUDIT.json`, `review/NEW_LOCATION_PROMPTS.json`.

### IR05 — valid_text_reference_exception

V03 — существующая текстовая карта, а не пропущенное 80-е изображение. Пять масок относятся к одному брату. Все пять ссылок и хешей корректны.

Включить V03 отдельным текстовым разделом и явно отличить его от 79 карточек изображений.

Файлы: `review/V03_mask_map.json`, `prompts/assets/variants/V03_mask_map.md`.

### IR06 — explicit_limitation_needed

G04 даёт общие типажи, но не отдельные изображения каждого перечисленного городского подтипа: в нём нет самостоятельной женщины с собакой, всей группы пассажиров и прочих отдельных лиц.

G04 — общие опорные типажи массовки; перечисленные подтипы не все отрисованы отдельно. Конкретный состав, лица и предметы вводятся в раскадровке по книге.

Файлы: `review/COMPLETE_CAST_COVERAGE.json`.

### IR07 — in_progress_by_other_agent

Локальная правка хлеба и молока в обжитой кухне L12 завершается отдельно. Она не создаёт пустую кухню после отъезда Зои.

После получения правки обновить image/hash в complete_manifest и сохранить подпись «до отъезда». Пустое состояние112 остаётся сценической задачей.

Файлы: `review/assets/locations/L12_parkovaya_house.png`.

### IR08 — corrected_in_own_audit_only

В утверждённом bar_v03_no_paintings окон нет. Ошибочная аудиторская причинная ссылка холодного света на окна удалена.

Фонари подвешены на цепях; тёплый свет соответствует свечам и фонарям. Окон в утверждённом ракурсе нет; источник слабого заполняющего света рисунком не установлен.

Файлы: `review/PHYSICS_LOCATIONS_AUDIT_A.json`, `review/PHYSICS_LOCATIONS_AUDIT_A.md`, `qa/location_audit/physics_a_inputs.json`.

## Расхождения старого реестра с текущим манифестом

| Запись | ID | Старый путь | Актуальный путь |
|---|---|---|---|
| char_elena | E05 | `review/assets/extra_characters/E05.png` | `review/assets/extra_characters/E05_nastya_canon_v02.png` |
| char_shapeshifter_brother | E05 | `review/assets/extra_characters/E05.png` | `review/assets/extra_characters/E05_nastya_canon_v02.png` |
| char_nastya | E05 | `review/assets/extra_characters/E05.png` | `review/assets/extra_characters/E05_nastya_canon_v02.png` |
| loc_criminal_basement | L07 | `review/assets/locations/L07_vyacheslav_case.png` | `review/assets/locations/L07_vyacheslav_case_v03_physics.png` |
| loc_north_village | L09 | `review/assets/locations/L09_north_village.png` | `review/assets/locations/L09_north_village_v02_book_wrap.png` |
| loc_tower | L19 | `review/assets/locations/L19_water_tower.png` | `review/assets/locations/L19_water_tower_physics_v02.png` |
| prop_p01 | P01 | `review/assets/objects/P01.png` | `review/assets/objects/P01_symbol_consistency_v02.png` |
| prop_p05 | P05 | `review/assets/objects/P05.png` | `review/assets/objects/P05_blades_v03.png` |

## Оставшиеся сценические локационные вставки

| ID | Место/состояние | Что осталось |
|---|---|---|
| bar_fever | Бар в горячечном видении | Сценическое состояние: факелы гаснут; использовать тот же принятый зал. |
| alexey_ward_first | Двор Алексея: первая защитная ночь | Отдельный вариант до появления круга Артёма: соль и мешочки по периметру. |
| department_onboarding | Оформление, фото, отпечатки, медосмотр | Монтаж обычных служебных кабинетов без отдельного полного паспорта. |
| victim_landing | Подъезд и третий этаж первого потерпевшего | Обычный короткий входной ракурс перед квартирой L07. |
| bitten_doorways | Двери четырёх живых покусанных клиентов | Монтаж нескольких бытовых порогов, без четырёх отдельных архитектурных паспортов. |
| anton_rusalka_memory | Старое дело Антона: лесной омут и дерево | Если рассказ показывать: отдельный ночной омут, низкий туман, коряга и дерево; без мельницы. |
| road_gas_station | Заправка перед городком Игоря | Нейтральный короткий дорожный кадр; отдельный паспорт не нужен. |
| leshy_ravine | Старый овраг, поляна вещей и спасённых | Не новый лес; 2–3 монтажных ракурса в существующей среде L10. |
| zaton_inquiries | Дворы, чужие кухни и кладбище Затона | Монтаж: одна типовая кухня, двор и ряд надгробий без текста; не отдельные паспорта каждого адреса. |
| zaton_old_deaths | Места прежних утоплений из рассказов | Решить: только диалоги или короткие отдельные вспышки канала/пляжа/реки/моста. |
| zaton_officer_desk | Стол спящего участкового Затона | Если нужен кадр: нейтральный рабочий стол, без придуманного отдельного фасада участка. |
| zoya_empty | Пустая кухня Зои и уголёк | Нужен вариант существующего интерьера после выноса вещей: старая плита и горшок с золой. |
| anton_home | Подъезд дома Антона | Короткий нейтральный внешний ракурс у машины; новый интерьер не нужен. |
| void_dream | Сон: дом исчезает в темноте | Переход дом→пустая тьма; отдельный архитектурный лист не требуется. |
| lada_route | Железнодорожный мост и Витебская линия | Дорожный переход под мостом; затем существующий L15. |
| fever_montage | Горячечные переходы: порог, коридор, лестница Отдела | Использовать знакомые среды как субъективный монтаж. |

Это перечень 16 строк со статусом needs/conditional без нового LA. Он не означает, что прочие групповые листы уже содержат каждую позу, последствия боя, погоду, состояние света или точный маршрут. Например, разрушение стола Громова, все ранения героев и пустая кухня Зои остаются сценическими вариантами.

## Актуальные связи всех 126 локационных строк

| Строка | Место | Карточки для текущего пакета | Состояние |
|---|---|---|---|
| 1 | Мистический бар: основной зал | L01 | base_or_grouped_candidate_exists |
| 2 | Бар: стойка и появляющаяся дверь | L01b, L01_plan | base_or_grouped_candidate_exists |
| 3 | Внутренний туалет бара | L01b, L01_plan | base_or_grouped_candidate_exists |
| 4 | Бар в горячечном видении | L01 | scene_sketch_not_created |
| 5 | Пустой тёплый бар эпилога | L01, L01b | base_or_grouped_candidate_exists |
| 6 | Узкий переулок после выхода | L02 | base_or_grouped_candidate_exists |
| 7 | Затонск: Кольцевая, перекрёстки и дворы | L02, L06, L19 | base_or_grouped_candidate_exists |
| 8 | Дом Макса и лестничный подъезд | L03, LA07 | new_environment_candidate_exists |
| 9 | Прихожая и комната Макса | L03 | base_or_grouped_candidate_exists |
| 10 | Балкон Макса | L03, LA07 | new_environment_candidate_exists |
| 11 | Ванная Макса | L03, LA07 | new_environment_candidate_exists |
| 12 | Кухня Макса и тайник | L03, LA07 | new_environment_candidate_exists |
| 13 | Дом наблюдения и машина в прошлом | L21 | base_or_grouped_candidate_exists |
| 14 | Узкий коридор и дверь с тёплым светом | L21 | base_or_grouped_candidate_exists |
| 15 | Тёплая память без ясных очертаний | LA06 | new_environment_candidate_exists |
| 16 | Обычное кафе и встреча с Сергеем | LA01 | new_environment_candidate_exists |
| 17 | Дорога к Лихоборам и машина Сергея | P06 | base_or_grouped_candidate_exists |
| 18 | Тропа и пень с требами перед Лихоборами | LA02 | new_environment_candidate_exists |
| 19 | Лихоборы: главная улица, дома, колодец | L04 | base_or_grouped_candidate_exists |
| 20 | Сельский магазин Лихоборов | L04, LA02 | new_environment_candidate_exists |
| 21 | Двор Семёна | L04 | base_or_grouped_candidate_exists |
| 22 | Летний гостевой домик Семёна | LA02 | new_environment_candidate_exists |
| 23 | Основной дом Семёна: чай с Виталием | LA02 | new_environment_candidate_exists |
| 24 | Последний дом Алексея у леса | L04 | base_or_grouped_candidate_exists |
| 25 | Двор Алексея: первая защитная ночь | L04 | scene_sketch_not_created |
| 26 | Двор Алексея: ритуальная ночь | L04 | base_or_grouped_candidate_exists |
| 27 | Среды памяти Алексея | LA03 | new_environment_candidate_exists |
| 28 | Солнечный берег Лихоборов | L04 | base_or_grouped_candidate_exists |
| 29 | Корпус Отдела и стоянка | L05 | base_or_grouped_candidate_exists |
| 30 | Оформление, фото, отпечатки, медосмотр | L05 | scene_sketch_not_created |
| 31 | Пятый этаж Отдела и служебный коридор | L05 | base_or_grouped_candidate_exists |
| 32 | Кабинет Виталия | L05 | base_or_grouped_candidate_exists |
| 33 | Кафе в цоколе Отдела | LA01 | new_environment_candidate_exists |
| 34 | Общий архив в подвале | L05 | base_or_grouped_candidate_exists |
| 35 | Приём книги, опись и сейф | LA09 | new_environment_candidate_exists |
| 36 | Первый этаж Отдела во время прорыва | LA09 | new_environment_candidate_exists |
| 37 | Бухгалтерия и закрытые служебные зоны | Текст/сценическая вставка | mentioned_only_no_image_required_without_adaptation |
| 38 | Номер Артёма и ванная | L06 | base_or_grouped_candidate_exists |
| 39 | Гостиничное кафе и трамвай | L06 | base_or_grouped_candidate_exists |
| 40 | Двор из окна отеля | L06, L02 | base_or_grouped_candidate_exists |
| 41 | Подъезд и третий этаж первого потерпевшего | L07 | scene_sketch_not_created |
| 42 | Однокомнатная квартира жертвы | L07 | base_or_grouped_candidate_exists |
| 43 | Суши-бар снаружи | L07 | base_or_grouped_candidate_exists |
| 44 | Рабочая стойка суши-бара | L07, LA01 | new_environment_candidate_exists |
| 45 | Двери четырёх живых покусанных клиентов | Текст/сценическая вставка | scene_sketch_not_created |
| 46 | Ночной двор встречи с Вячеславом | L07 | base_or_grouped_candidate_exists |
| 47 | Вход в офис застройщика | L07 | base_or_grouped_candidate_exists |
| 48 | Неизвестный подвал плена | L07 | base_or_grouped_candidate_exists |
| 49 | Старый особняк и разрушенный двор | L07 | base_or_grouped_candidate_exists |
| 50 | Машина Антона: разговоры и арсенал | P06, P09 | base_or_grouped_candidate_exists |
| 51 | Старое дело Антона: лесной омут и дерево | Текст/сценическая вставка | scene_sketch_not_created |
| 52 | Сон: бетонный зал под чёрным небом | LA06 | new_environment_candidate_exists |
| 53 | Заправка перед городком Игоря | Текст/сценическая вставка | scene_sketch_not_created |
| 54 | Безымянный городок дела Игоря | L08 | base_or_grouped_candidate_exists |
| 55 | Двухэтажное полицейское отделение | L08 | base_or_grouped_candidate_exists |
| 56 | Дежурный зал участка городка | L08 | base_or_grouped_candidate_exists |
| 57 | Кабинет начальника участка | LA04 | new_environment_candidate_exists |
| 58 | Коттедж мэра снаружи | L08, LA04 | new_environment_candidate_exists |
| 59 | Кабинет мэра | L08 | base_or_grouped_candidate_exists |
| 60 | Дом и двор Игоря и Алёны | L08 | base_or_grouped_candidate_exists |
| 61 | Общая комната и кухня | L08 | base_or_grouped_candidate_exists |
| 62 | Спальня Алёны с книгой | L08, LA04 | new_environment_candidate_exists |
| 63 | Дальняя запертая комната дочери | L08, LA04 | new_environment_candidate_exists |
| 64 | Дом Громова у реки | L08 | base_or_grouped_candidate_exists |
| 65 | Гостиная Громова: обнаружение и бой | L08, LA04 | new_environment_candidate_exists |
| 66 | Восьмичасовая дорога на север | L09, P06 | base_or_grouped_candidate_exists |
| 67 | Северная деревня и бывший магазин | L09 | base_or_grouped_candidate_exists |
| 68 | Кухня хозяйки северного магазина | L09 | base_or_grouped_candidate_exists |
| 69 | Подсобка с раскладушкой | L09 | base_or_grouped_candidate_exists |
| 70 | Лес Лешего: пути, пни и исчезающие тропы | L10 | base_or_grouped_candidate_exists |
| 71 | Старый овраг, поляна вещей и спасённых | L10 | scene_sketch_not_created |
| 72 | Центральный пень и сеть пут | L10 | base_or_grouped_candidate_exists |
| 73 | Сон: пустошь и каменный круг | LA06 | new_environment_candidate_exists |
| 74 | Затон у бывшей мельницы | L11 | base_or_grouped_candidate_exists |
| 75 | Дворы, чужие кухни и кладбище Затона | Текст/сценическая вставка | scene_sketch_not_created |
| 76 | Места прежних утоплений из рассказов | Текст/сценическая вставка | scene_sketch_not_created |
| 77 | Сруб, сухой камень и позиция троса | L11 | base_or_grouped_candidate_exists |
| 78 | Тот же затон утром | L11 | base_or_grouped_candidate_exists |
| 79 | Стол спящего участкового Затона | Текст/сценическая вставка | scene_sketch_not_created |
| 80 | Девятиэтажка на Парковой и двор | L12 | base_or_grouped_candidate_exists |
| 81 | Подъезд/камера и площадка4–5 | L12 | base_or_grouped_candidate_exists |
| 82 | Комната Кости | L12 | base_or_grouped_candidate_exists |
| 83 | Кухня Зои до отъезда | L12 | base_or_grouped_candidate_exists |
| 84 | Пустая кухня Зои и уголёк | L12 | scene_sketch_not_created |
| 85 | Больница Затонска | LA01 | new_environment_candidate_exists |
| 86 | Подъезд дома Антона | Текст/сценическая вставка | scene_sketch_not_created |
| 87 | Малинск: улицы и район банка | L13, L14 | base_or_grouped_candidate_exists |
| 88 | Банк Малинска | L13 | base_or_grouped_candidate_exists |
| 89 | Малинск: вход, стойка и коридор участка | L13, LA05 | new_environment_candidate_exists |
| 90 | Малинск: тёмный кабинет просмотра | L13, LA05 | new_environment_candidate_exists |
| 91 | Малинск: допросная | L13 | base_or_grouped_candidate_exists |
| 92 | Баня/ресепшен проверки алиби Димы | LA05 | new_environment_candidate_exists |
| 93 | Гостиница на окраине Малинска | L13 | base_or_grouped_candidate_exists |
| 94 | Магазин в новом квартале | L13 | base_or_grouped_candidate_exists |
| 95 | Квартира Елены, дача и место работы сына | Текст/сценическая вставка | mentioned_only_no_image_required_without_adaptation |
| 96 | Стройка «Сосновый берег» | L14 | base_or_grouped_candidate_exists |
| 97 | Пень уничтоженного тотема | L14 | base_or_grouped_candidate_exists |
| 98 | Подвал недостроя за вторым краном | L14 | base_or_grouped_candidate_exists |
| 99 | Больница Малинска | LA05 | new_environment_candidate_exists |
| 100 | Сон: дом исчезает в темноте | L21 | scene_sketch_not_created |
| 101 | Железнодорожный мост и Витебская линия | L02, L15 | scene_sketch_not_created |
| 102 | Подъезд и порог квартиры Лады | L15 | base_or_grouped_candidate_exists |
| 103 | Дом бабки Лады и ритуальная комната | L16 | base_or_grouped_candidate_exists |
| 104 | Два дерева — вход в Навь | L16, L17 | base_or_grouped_candidate_exists |
| 105 | Навь: лес, склон, песок, туман | L17 | base_or_grouped_candidate_exists |
| 106 | Засада у крыльца дома Лады | L16, P09, LA08 | new_environment_candidate_exists |
| 107 | Побег через два окна | L16, LA08 | new_environment_candidate_exists |
| 108 | Погоня у дома Лады | L16, LA08 | new_environment_candidate_exists |
| 109 | Лесовозный карман с серой Шкодой | P09, LA08 | new_environment_candidate_exists |
| 110 | Видение почерневшей башни и красной луны | L19 | base_or_grouped_candidate_exists |
| 111 | Горячечные переходы: порог, коридор, лестница Отдела | L08, L05, L01 | scene_sketch_not_created |
| 112 | Видение уничтожения мира | LA06 | new_environment_candidate_exists |
| 113 | Лесная изба-убежище: выздоровление | L18 | base_or_grouped_candidate_exists |
| 114 | Река, лавка и костёр у убежища | L18 | base_or_grouped_candidate_exists |
| 115 | Совет в избе и сени со снаряжением | L18 | base_or_grouped_candidate_exists |
| 116 | Старая переправа на пути к убежищу | LA09 | new_environment_candidate_exists |
| 117 | Пикап, фургон и шестичасовой путь | P09, L18 | base_or_grouped_candidate_exists |
| 118 | Поле перед башней | L19, LA10 | new_environment_candidate_exists |
| 119 | Левый фланг, траншея и проход Семёна | L19, LA10 | new_environment_candidate_exists |
| 120 | Ступени и железная дверь башни | L19, LA10 | new_environment_candidate_exists |
| 121 | Винтовая лестница | L19, LA11 | new_environment_candidate_exists |
| 122 | Внешний люк и вентиляционная галерея | LA11 | new_environment_candidate_exists |
| 123 | Верхний ритуальный зал | L19, LA11 | new_environment_candidate_exists |
| 124 | Зал после разрыва круга | L19, LA11 | new_environment_candidate_exists |
| 125 | Пыльная дорога эпилога | L20 | base_or_grouped_candidate_exists |
| 126 | Дом и неразличимые силуэты | L20 | base_or_grouped_candidate_exists |

## Формулировка для итогового файла

Подготовлен полный реестр книги и 79 иллюстрированных карточек для согласования, плюс текстовая карта личин V03. Базовые образы, окружения и новые варианты сведены в один пакет; сценические состояния и постановка движения, перечисленные отдельно, ещё требуют раскадровки. Новых утверждений без автора нет.

Общие registry/manifest/cast/location-файлы этой проверкой не изменялись. Исправлена только собственная формулировка освещения L01 в PHYSICS_A; изображение принятого бара осталось тем же.
