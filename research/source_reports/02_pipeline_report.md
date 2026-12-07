> Архив исходного исследования. Это текст исходного отчёта, а не утверждённые инструкции проекта. Он может содержать устаревшие сведения, неподтверждённые оценки и примеры сценария. Действующие решения: `../RESEARCH_SYNTHESIS.md` и корневой `AGENTS.md`.
> [Оригинальный отчёт](https://chatgpt.com/library?file_id=libfile_fde3_f-eb75a43cf4208191805cd64b6de3128b_317ef82ee35c8191872b043b5cf52448&account_id=personal). Служебные ссылки преобразованы в обычные ссылки; исходный JSON не изменялся.

# Исследование: лучший конвейер «книга → последовательный комикс» для «Незакрытого счёта»

## Вывод для нашего проекта

Для твоего кейса лучший путь сейчас — **не искать сервис, куда загружаешь 192 страницы и получаешь готовый графический роман**, а построить управляемый конвейер внутри уже имеющихся ChatGPT + Codex. Современные специализированные comic makers действительно умеют разбирать историю на сцены, хранить персонажей, собирать страницы и экспортировать PDF/CBZ, но даже сами разработчики таких сервисов предупреждают о визуальном дрейфе персонажей и необходимости перерисовывать отдельные панели.  ([ComicsMaker - Generate Comics with AI | AI Comic Generator | AI Comic Strip Maker](https://www.comicsmaker.ai/); [What is GenToon? · GenToon Help Center](https://www.gentoon.ai/en/help/getting-started/what-is-gentoon))

Методика из статьи StudyAI в целом правильная: сначала character sheet, затем описание страницы по панелям, постоянные визуальные якоря, продолжение с тем же референсом и локальные исправления вместо полной перегенерации. В их тесте для второй страницы использовалась **только исходная карточка персонажа**, а не первая страница, и автор сообщает, что внешний вид героя сохранился. Статья также прямо рекомендует при сложных сценах с несколькими героями или большим количеством текста генерировать панели отдельно, а не всю страницу сразу.  ([Нейросети для создания комиксов: Как создать комикс с помощью ИИ, промпты и реальный тест / Хабр](https://habr.com/ru/companies/study_ai/articles/1082100/))

Но для **целой книги** этой методики недостаточно. Нам нужно добавить четыре вещи: формализованную story bible, визуальную базу персонажей и локаций, машиночитаемое состояние continuity и отдельный этап lettering. Именно они должны стать ядром будущего **Comic Production Kit**, который потом откроет Codex.

Для «Незакрытого счёта» это особенно важно, потому что у Артёма есть сюжетно значимый визуальный маркер — **пять пентаграмм в ряд на левом запястье**, а первая глава привязана к конкретному интерьеру инфернального бара; эти детали нельзя позволять модели свободно переосмысливать от кадра к кадру.  ([Книга.docx](https://docs.google.com/document/d/121Jr1UXDutM74L70iOXKF-oaV1EgNoSX6ZvdnTsvStw))

Мой итоговый выбор для пилота:

**ChatGPT → адаптация текста → character/location sheets → отдельные панели → сборка страницы → настоящий наборный русский текст поверх изображения.**

Параллельно делаем эксперимент «страница целиком», потому что GPT Image сейчас достаточно силён, чтобы иногда сразу дать хороший результат, но **production workflow всей книги я бы на этом не строил**. Официальное руководство OpenAI тоже рекомендует явно назначать роли референсам, повторять критические ограничения при редактировании и изменять за один проход как можно меньше вещей.  ([Image prompting | OpenAI API](https://developers.openai.com/api/docs/guides/image-prompting))


## Что полезного забираем из StudyAI и улучшаем

В статье используются хорошие базовые промпты. Для карточки героя автор задаёт внешность, одежду, полный рост, 3/4, профиль, спину, крупный портрет, эмоции и отдельный реквизит. Для страницы — сетку 2×2, порядок чтения, референс персонажа, стиль, постоянный предмет, разрешённых персонажей и точное содержание каждой панели.  ([Нейросети для создания комиксов: Как создать комикс с помощью ИИ, промпты и реальный тест / Хабр](https://habr.com/ru/companies/study_ai/articles/1082100/))

Это почти готовая основа, но для длинного произведения её надо сделать **жёстче и модульнее**.

Вместо одного длинного промпта у нас будет:

`GLOBAL_STYLE_BLOCK`

`CHARACTER_IDENTITY_BLOCK`

`LOCATION_BLOCK`

`CONTINUITY_STATE`

`PANEL_DESCRIPTION`

`PRESERVE_BLOCK`

`FORBIDDEN_CHANGES`

То есть модель каждый раз получает не просто «нарисуй Артёма», а, например:

> **IDENTITY LOCK — ARTYOM**  
> Мужчина около 35 лет. Сухое спортивное телосложение. Уставшее взрослое лицо. Тёмные круги под глазами. Сбитые костяшки. Кожаная косуха, футболка, карго, кроссовки.  
>  
> **CRITICAL STORY MARKER:** на ЛЕВОМ запястье ровно ПЯТЬ небольших пентаграмм, выстроенных в один ряд. Не четыре. Не шесть. Не на правой руке. Не менять их форму и положение.  
>  
> Использовать приложенный character sheet как главный identity reference. Не улучшать внешность, не омолаживать, не менять причёску, форму лица, одежду и пропорции.

Такой подход совпадает с официальной рекомендацией OpenAI: для постоянного героя создать переиспользуемый character reference и снова указывать его определяющие особенности при новых сценах. Для редактирования OpenAI отдельно советует перечислять, **что изменить и что обязательно сохранить**, поскольку повторные edits всё равно способны вносить неожиданные изменения.  ([Image prompting | OpenAI API](https://developers.openai.com/api/docs/guides/image-prompting))

Второе улучшение — **не заставлять изображение одновременно хорошо рисовать и хорошо верстать длинный русский диалог**. StudyAI получил удачный русский текст в своём тесте, но это не гарантирует тот же результат на сотнях страниц. Даже специальные open-source проекты для комиксов отдельно решают проблему тем, что вообще не поручают diffusion-модели печатать реплики: после генерации они накладывают текст обычным шрифтовым движком.  ([ComfyUI-IllustriousComicLettering/README.md at main · katorikonoe-ai/ComfyUI-IllustriousComicLettering · GitHub](https://github.com/katorikonoe-ai/ComfyUI-IllustriousComicLettering/blob/main/README.md))

Поэтому мы будем просить модель либо оставить чистые зоны под баблы, либо использовать пустые баблы. Кириллицу добавим детерминированно при сборке страницы.


## Лучшие идеи из open source и исследований

Самый интересный исследовательский проект для нашей задачи — **StoryDiffusion**. Работа была принята как Spotlight на NeurIPS 2024; её основная идея — consistent self-attention для сохранения персонажей в длинной последовательности изображений. Авторы прямо демонстрируют comic generation и рекомендуют несколько последовательных текстовых промптов для работы механизма согласованности. Код опубликован под Apache-2.0.  ([GitHub - HVision-NKU/StoryDiffusion: Accepted as NeurIPS 2024 Spotlight Presentation Paper · GitHub](https://github.com/HVision-NKU/StoryDiffusion/))

Практический урок для нас важнее самого запуска StoryDiffusion: **последовательность нужно проектировать как последовательность связанных сцен, а не как независимые картинки**.

Ещё один полезный источник — IP-Adapter. Популярная реализация ComfyUI_IPAdapter_plus позволяет переносить в генерацию черты референса; автор описывает его как условный «LoRA из одной картинки». Однако этот репозиторий с апреля 2025 года находится в режиме maintenance-only, поэтому я не стал бы строить на нём наш основной production pipeline. Код расширения имеет GPL-3.0.  ([ComfyUI_IPAdapter_plus/README.md at main · cubiq/ComfyUI_IPAdapter_plus · GitHub](https://github.com/cubiq/ComfyUI_IPAdapter_plus/blob/main/README.md?plain=1); [ComfyUI_IPAdapter_plus/pyproject.toml at main · cubiq/ComfyUI_IPAdapter_plus · GitHub](https://github.com/cubiq/ComfyUI_IPAdapter_plus/blob/main/pyproject.toml))

InstantID и PhotoMaker показывают другой важный принцип: **идентичность персонажа должна иметь отдельный канал контроля**, а не полагаться только на текст. InstantID предназначен для identity-preserving generation, но его собственный README предупреждает, что некоторые face-модели InsightFace имеют ограничения на коммерческое использование, а выпущенные checkpoints InstantID обозначены как research-only. Для коммерчески издаваемой книги это существенный нюанс.  ([GitHub - instantX-research/InstantID: InstantID: Zero-shot Identity-Preserving Generation in Seconds 🔥 · GitHub](https://github.com/instantx-research/instantid))

PhotoMaker опубликован под Apache-2.0 и предназначен для быстрой персонализации внешности без отдельного обучения LoRA; разработчики заявляют улучшенную identity fidelity в PhotoMaker V2.  ([PhotoMaker/LICENSE at main · TencentARC/PhotoMaker · GitHub](https://github.com/TencentARC/PhotoMaker/blob/main/LICENSE); [GitHub - TencentARC/PhotoMaker: PhotoMaker CVPR 2024 · GitHub](https://github.com/TencentARC/PhotoMaker))

Полезнейший open-source проект не столько для рисования, сколько для **архитектуры производства** — `sd-comic-ext`. В нём сценарий хранится как структурированные данные: персонажи, сцены, камеры и диалоги; есть набор макетов страниц, генерация нескольких кандидатов для панели, повторное использование ранее утверждённых изображений, отдельный lettering editor и экспорт PDF/CBZ.  ([GitHub - Graceus777/sd-comic-ext: Stable Diffusion WebUI extension for AI comic generation · GitHub](https://github.com/Graceus777/sd-comic-ext))

Именно эту архитектурную идею я перенёс бы в Codex, даже если мы никогда не установим этот проект:

```text
book
 ↓
chapter
 ↓
scene
 ↓
page
 ↓
panel
 ↓
references + continuity state
 ↓
image candidate
 ↓
QA
 ↓
approved panel
 ↓
lettering
 ↓
page
 ↓
PDF
```

Старый **AI Comic Factory** тоже интересен как пример связки LLM + SDXL для комиксов и выпущен под Apache-2.0, но репозиторий был архивирован владельцем 31 октября 2025 года. Поэтому его имеет смысл изучать как источник идей, но не брать основой нового проекта.  ([GitHub - jbilcke-hf/ai-comic-factory: Generate comic panels using a LLM + SDXL. Powered by Hugging Face 🤗 · GitHub](https://github.com/jbilcke-hf/ai-comic-factory); [ai-comic-factory/LICENCE.md at main · jbilcke-hf/ai-comic-factory · GitHub](https://github.com/jbilcke-hf/ai-comic-factory/blob/main/LICENCE.md))


## Что сейчас есть на рынке

Самый зрелый из найденных специализированных сервисов по набору функций — **ComicsMaker.ai**. Он предлагает reusable characters, character training через свои модели, генерацию сцен, редактирование панели, page designer и экспорт в Print PDF, Digital PDF, CBZ, PNG и Webtoon. При этом официальный сайт сам предупреждает, что AI-art всё ещё может отличаться от панели к панели и иногда панель приходится перерисовывать. Есть бесплатный лимит; платные планы на момент проверки начинаются с $12 в месяц на актуальной версии их pricing page.  ([ComicsMaker - Generate Comics with AI | AI Comic Generator | AI Comic Strip Maker](https://www.comicsmaker.ai/))

**Anifusion** ориентирован именно на manga/comic workflow: макеты панелей, генерация изображений, character sheets и lettering. У сервиса есть бесплатный уровень, но полноценный Creator начинается с $9 в месяц; коммерческое использование заявлено для платных планов с оговоркой о наличии прав на входные материалы. У Anifusion также есть интеграции для ChatGPT/Codex через hosted MCP, но они требуют активной платной подписки.  ([Pricing plans - AI manga & anime art | Anifusion](https://anifusion.ai/pricing/); [AI manga generator and comic creator | Anifusion](https://anifusion.ai/))

**GenToon** ближе всего к мечте «вставить текст → получить комикс»: сервис принимает историю, разбивает её на панели, позволяет отредактировать сценарий и затем рисует webtoon. Он также сохраняет созданных персонажей между панелями. Сам сервис, однако, описывает работу как интерактивную: пользователь проверяет сценарий и выбирает результаты, а не просто загружает роман и получает финальный том.  ([What is GenToon? · GenToon Help Center](https://www.gentoon.ai/en/help/getting-started/what-is-gentoon))

Есть и более лёгкие решения вроде **Yume Comic**, которое заявляет текстовый story-to-page workflow, до 12 страниц на один comic project и до четырёх постоянных персонажей. Это полезно для коротких тестов, но само ограничение длины уже делает его неподходящим как основной движок для полноценного романа.  ([Free AI Comic & Manga Maker From Text or Photos | Yume Comic](https://yumecomic.com/))

Поэтому для нас эти продукты полезнее **как лаборатория хороших продуктовых решений**, чем как сервис, который надо покупать:

| Практика рынка | Что забираем себе |
|---|---|
| reusable character | `characters/artyom.md + references` |
| character training | пока заменяем сильным reference sheet |
| scene editor | отдельный файл каждой сцены |
| page templates | фиксированный набор макетов |
| panel regeneration | каждая панель — самостоятельный asset |
| dialogue editor | текст отдельно от рисунка |
| version history | Codex + файловая структура |
| PDF/CBZ export | автоматизируем в конце |
| continuity memory | `continuity.json` |

Таким образом мы получаем почти все преимущества специализированной comic studio, не привязывая книгу к чужому сервису и не создавая дополнительный ежемесячный расход.


## Как должен выглядеть Comic Production Kit

После исследования я бы немного изменил состав пакета, который мы обсуждали раньше.

```text
Nezakryty_Schet_Comic/
│
├── AGENTS.md
├── SKILL.md
├── README.md
│
├── source/
│   ├── book.pdf
│   └── cover.psd
│
├── bible/
│   ├── STORY_BIBLE.md
│   ├── VISUAL_BIBLE.md
│   ├── CHARACTERS.md
│   ├── LOCATIONS.md
│   └── OBJECTS.md
│
├── references/
│   ├── artyom/
│   ├── bartender/
│   ├── waitress/
│   └── infernal_bar/
│
├── continuity/
│   ├── continuity.json
│   └── unresolved_items.md
│
├── script/
│   ├── chapter_01.md
│   └── ...
│
├── pages/
│   ├── page_001/
│   │   ├── page.yaml
│   │   ├── panel_01.png
│   │   ├── panel_02.png
│   │   └── ...
│
├── prompts/
│   ├── character_sheet.md
│   ├── location_sheet.md
│   ├── panel.md
│   ├── full_page.md
│   ├── edit.md
│   └── negative_constraints.md
│
├── qa/
│   ├── checklist.md
│   └── page_review.schema.json
│
└── export/
```

`continuity.json` — один из самых важных новых элементов. Там Codex будет хранить состояние истории после каждой панели:

```json
{
  "page": 3,
  "scene": "infernal_bar",
  "artyom": {
    "clothes": "black leather jacket, dark t-shirt, cargo trousers",
    "left_wrist_pentagrams": 5,
    "injuries": "bruised knuckles",
    "memory_state": "amnesia"
  },
  "props": {
    "letter": "in jacket pocket",
    "glass": "already emptied"
  },
  "location": {
    "exit_visible": false,
    "lighting": "candles and torches",
    "walls": "dark red"
  }
}
```

Это превращает continuity из «модель вроде помнит» в **проверяемые данные**.

`AGENTS.md` должен сказать Codex не менять утверждённые asset'ы, никогда не считать генерацию успешной до проверки QA и вести версионность.

`SKILL.md` описывает сам алгоритм:

**prose → beats → scenes → pages → panels → prompt compile → image → QA → revision → lettering → export.**

`QA` должен проверять как минимум: личность персонажей, возраст, одежду, руки, количество сюжетных меток, реквизит, направление движения, интерьер, освещение, время суток, соответствие реплики говорящему и правильность кириллицы.

Особенно важно различать **visual continuity** и **story continuity**. Красиво нарисованная панель может быть сюжетно неверной.


## Пилот на первой главе и A/B-тест

Для реального пилота я предлагаю не сразу делать три «красивые страницы». Сначала превращаем начало первой главы в **контрольный тест технологии**.

В тексте есть идеальный набор сложностей для этого: Артём приходит в себя в необычном баре, изучает интерьер, обнаруживает амнезию, письмо и пять пентаграмм на левом запястье, а затем обнаруживает отсутствие выхода.  ([Книга.docx](https://docs.google.com/document/d/121Jr1UXDutM74L70iOXKF-oaV1EgNoSX6ZvdnTsvStw))

Это позволяет одновременно проверить лицо, одежду, одну постоянную локацию, реквизит, руку, татуировки, эмоциональные переходы и русский текст.

Сделаем один и тот же материал двумя способами.

**Вариант A — Full Page.**

Одна генерация получает:

- character sheet Артёма;
- reference sheet бара;
- page layout;
- 4 панели;
- реплики;
- continuity constraints.

Это почти точное развитие методики StudyAI. Преимущество — композиционная цельность и скорость. Недостаток — если пентаграмм окажется четыре или испортится один кадр, исправление может повлиять на остальные элементы; OpenAI прямо предупреждает, что повторное редактирование иногда меняет детали, которые требовалось сохранить.  ([Нейросети для создания комиксов: Как создать комикс с помощью ИИ, промпты и реальный тест / Хабр](https://habr.com/ru/companies/study_ai/articles/1082100/); [Image prompting | OpenAI API](https://developers.openai.com/api/docs/guides/image-prompting))

**Вариант B — Panel First.**

Каждая панель создаётся отдельно с одним и тем же character reference и location reference. Затем четыре картинки собираются в макет, а текст накладывается независимо.

Это соответствует рекомендации самой статьи для страниц с более сложным действием и создаёт ту же архитектуру, которую используют специализированные comic pipelines с отдельным panel regeneration и lettering.  ([Нейросети для создания комиксов: Как создать комикс с помощью ИИ, промпты и реальный тест / Хабр](https://habr.com/ru/companies/study_ai/articles/1082100/); [GitHub - Graceus777/sd-comic-ext: Stable Diffusion WebUI extension for AI comic generation · GitHub](https://github.com/Graceus777/sd-comic-ext))

Оценка будет не субъективной «нравится / не нравится», а по матрице из 100 баллов:

| Критерий | Вес |
|---|---:|
| лицо Артёма | 20 |
| пять пентаграмм, левая рука | 15 |
| одежда и телосложение | 10 |
| постоянство бара | 15 |
| правильное действие | 15 |
| композиция/читабельность | 10 |
| русский текст | 10 |
| отсутствие случайных объектов | 5 |

Критические ошибки — отдельные. Если пентаграмм не пять, они на неправильной руке, персонаж перепутан, реплика принадлежит не тому человеку или ломается сюжетная причинность — панель считается **failed независимо от общего балла**.

Для каждого метода нужно минимум несколько повторов одного и того же задания, потому что единичная удачная генерация ничего не говорит о воспроизводимости. Официальное руководство OpenAI также рекомендует повторять одинаковые тесты и сравнивать сохранение identity, instruction following и text accuracy, а не оценивать модель по единственному красивому примеру.  ([Image prompting | OpenAI API](https://developers.openai.com/api/docs/guides/image-prompting))

Моя предварительная гипотеза: **Full Page может выиграть визуально на первых трёх страницах, но Panel First выиграет как production architecture для всей книги.** Это именно гипотеза — пилот ещё не создан и результат теста мы пока не знаем.


## Что я бы реально использовал для «Незакрытого счёта»

Основной инструмент — **этот ChatGPT** для режиссуры, adaptation script, визуальной разработки, image generation и правок.

Codex — не художник, а **production manager**: хранит структуру, компилирует промпты, следит за состоянием персонажей, именует файлы, проверяет пропуски, собирает страницы и в дальнейшем PDF.

Из StudyAI берём character sheets, page-by-page prompts и local editing.  ([Нейросети для создания комиксов: Как создать комикс с помощью ИИ, промпты и реальный тест / Хабр](https://habr.com/ru/companies/study_ai/articles/1082100/))

Из официального OpenAI workflow берём role-based references, explicit preserve constraints и одно изменение за один edit.  ([Image prompting | OpenAI API](https://developers.openai.com/api/docs/guides/image-prompting))

Из StoryDiffusion берём принцип long-range consistency и последовательного набора сцен.  ([GitHub - HVision-NKU/StoryDiffusion: Accepted as NeurIPS 2024 Spotlight Presentation Paper · GitHub](https://github.com/HVision-NKU/StoryDiffusion/))

Из ComicsMaker и open-source comic pipelines берём reusable characters, независимую регенерацию панелей, структурированный сценарий, макеты и отдельный lettering/export.  ([ComicsMaker - Generate Comics with AI | AI Comic Generator | AI Comic Strip Maker](https://www.comicsmaker.ai/); [GitHub - Graceus777/sd-comic-ext: Stable Diffusion WebUI extension for AI comic generation · GitHub](https://github.com/Graceus777/sd-comic-ext))

Из специализированных lettering-инструментов берём главное правило: **не доверять финальную кириллицу генератору изображения, если мы готовим материал к печати**; текст лучше хранить как текст и накладывать детерминированно.  ([ComfyUI-IllustriousComicLettering/README.md at main · katorikonoe-ai/ComfyUI-IllustriousComicLettering · GitHub](https://github.com/katorikonoe-ai/ComfyUI-IllustriousComicLettering/blob/main/README.md))

ComfyUI, StoryDiffusion, IP-Adapter, InstantID, PhotoMaker и специализированные платные сервисы я **не предлагаю устанавливать сейчас**. Они подтвердили правильность архитектуры и дали нам полезные методы, но твой исходный критерий остаётся главным: дополнительный бюджет €0, сложных установок нет, работа начинается с того, что уже есть — ChatGPT и затем Codex.

Следующий production-артефакт поэтому должен быть не ZIP «когда-нибудь потом», а сначала **Character & World Bible v0.1 + два A/B-промпта первой страницы**. После этого уже можно реально сгенерировать варианты и на фактическом результате решить, какой из двух способов станет стандартом всей книги. Ни пилотные страницы, ни Comic Production Kit, ни ZIP на данный момент ещё не созданы; исследование определило технологию, но не подменяет практический тест.
