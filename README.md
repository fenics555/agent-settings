# AGENT_SETTINGS — единая настройка локальных моделей Ollama

Одна папка = одно место правды: параметры моделей + правила поведения.
Скрипт **обновляет модели на месте** (пересоздаёт тот же тег), поэтому двойников нет.

> **Направление (git):** `D:\AI\tools\agent_settings\` — **отдельное направление**, а не часть дома.
> У него **свои скиллы рядом** (`skills\`) — поэтому они лежат здесь, а не в `D:\AI\repo\` со скиллами дома.
> В git дома (`D:\AI`, репозиторий `AI_AGENT_SETTINGS`) эта папка **не входит**: в нём отслеживаются только `.clinerules`, `.gitignore` и `repo` (остальное — вне индекса по `.gitignore` дома).
> Дорожная карта перехода стенда на базу — `ПЛАН_ПЕРЕХОДА_НА_БД.md`; эстафета — `D:\AI\ЭСТАФЕТЫ\ESTAFETA_AGENT_SETTINGS.md`.

```
D:\AI\tools\agent_settings\
├── ЧТЕНИЕ.md           <- СПИСОК ЧТЕНИЯ: что читать для полной работы (читать вторым после закона)
├── ПРАВИЛА_СТЕНДА.md   <- ЗАКОН СТЕНДА: запуск, формат вывода, время/токены, входы/выходы
├── config\
│   ├── behavior.json   <- ВСЕ параметры (пресеты strict/balanced/creative, skip-листы, overrides)
│   ├── behavior.md     <- правила поведения + (опционально) системный промпт между SYS-маркерами
│   └── paths.ps1       <- ЕДИНЫЙ источник путей/настроек стенда (рекомендуется)
├── skills\             <- ЕДИНОЕ место скиллов (SKILL_*.md; сведено из PROMPT\ + NOGA\ 15.10.2026)
├── tools\
│   └── Apply-AgentParams.ps1
├── backup\             <- pristine Modelfile каждой модели (первый прогон) - для -Restore
├── checks\             <- СТЕНД дома: поведение (Python) + `agentic\` (РЕАЛЬНЫЕ инструменты: check_1..5, run_tests.ps1, report.ps1, chart.ps1)
├── probes\             <- тестовые пробы канала: probe_0..9 (тестовые файлы и операции)
├── laws\               <- копии закона для прогонов: law_<ключ>.md (живой закон = D:\AI\.clinerules)
├── tmp\                <- рабочая свалка; каждый прогон -> tmp\tmp_<дата>\
└── log\                <- журнал применений
```
> **16.10.2026:** добавлены `ЧТЕНИЕ.md` (список чтения) и `ПРАВИЛА_СТЕНДА.md` (закон стенда).
> **15.10.2026:** папка причёсана: скиллы сведены в `skills\` (было `PROMPT\` + `NOGA\`),
> пробы `probe_*.ps1` — в `probes\`, рабочий мусор убран в `tmp\tmp_2026-10-15\`.
> **13.10.2026:** агентные тесты перенесены из `think_probe` в `checks\agentic\`. Живой закон = `G`.
> Индексатор «поиск по смыслу» — `D:\AI\tools\agent\skills_index\` (переезд завершён 15.10.2026).

## Запуск

```powershell
cd D:\AI\tools\agent_settings\tools

# посмотреть, что будет сделано (ничего не меняет)
powershell -ExecutionPolicy Bypass -File .\Apply-AgentParams.ps1 -DryRun

# применить пресет strict из конфига ко ВСЕМ моделям
powershell -ExecutionPolicy Bypass -File .\Apply-AgentParams.ps1

# другое поведение
powershell -ExecutionPolicy Bypass -File .\Apply-AgentParams.ps1 -Preset creative
powershell -ExecutionPolicy Bypass -File .\Apply-AgentParams.ps1 -Preset balanced

# одна модель
powershell -ExecutionPolicy Bypass -File .\Apply-AgentParams.ps1 -Model gemma4:12b -Preset strict

# вернуть авторские дефолты
powershell -ExecutionPolicy Bypass -File .\Apply-AgentParams.ps1 -Restore -Model gemma4:12b
powershell -ExecutionPolicy Bypass -File .\Apply-AgentParams.ps1 -Restore

# добавить в модель системный промпт из behavior.md (по умолчанию выключено)
powershell -ExecutionPolicy Bypass -File .\Apply-AgentParams.ps1 -SystemPrompt
```

## Папки стенда — что где лежит

| Папка | Что внутри |
|---|---|
| `config\` | `behavior.json` (параметры сэмплинга), `behavior.md` (текст SYSTEM-слоя, `enabled=false`), **`paths.ps1` — единый источник путей И настроек (`$CFG`)**: все прогонные параметры (`NumCtx`, `NumPredictMain/Ask`, `MaxTurns*`, `ReadLimit`, `Seed`) описаны в шапке файла |
| `skills\` | **единое место скиллов** `SKILL_*.md` (было `PROMPT\` + `NOGA\`) + `README.md`-витрина |
| `probes\` | **тестовые пробы канала** `probe_0..9.ps1` — тестовые файлы и операции |
| `checks\` | стенд поведения: Python-тесты (`strict_test.py`, `speed_check.py`, `stand_audit.py`, …) + `RUN_*.bat` |
| `checks\agentic\` | **агентный канон: 6 тестов** (5 канон + 1 из старого) `check_1_law` · `check_2_read` · `check_3_skills_avail` · `check_4_skills_read` · `check_5_creo` · `check_4_write` + `run_tests.ps1`, `report.ps1`, `chart.ps1`, `log\ sandbox\ fixtures\` |
| `checks\tests\` | регрессия чекеров: `checkers_regression.py`, `rescore_run.py` |
| `laws\` | копии закона для прогонов: `law_<ключ>.md` (живой закон — `D:\AI\.clinerules`, его не правим) |
| `backup\` | pristine `Modelfile` каждой модели (для `-Restore`) |
| `tmp\` | рабочая свалка; каждый прогон → `tmp\tmp_<дата>\` |
| `log\` | журнал применений параметров |

## Пути — только из `paths.ps1`

```powershell
. 'D:\AI\tools\agent_settings\config\paths.ps1'   # -> доступен $CFG
$CFG.SkillsDir    # D:\AI\tools\agent_settings\skills
$CFG.ProbesDir    # D:\AI\tools\agent_settings\probes
$CFG.AgenticDir   # D:\AI\tools\agent_settings\checks\agentic
```

Правило: пути/папки/модели/правила **не хардкодить** в скриптах — брать из `$CFG`.

## Программы проверки моделей

Лежат рядом с настройками, в `checks\`:

| Файл | Что делает |
|---|---|
| `checks\strict_test.py` | 10 вопросов (6 фактов + 4 ловушки) по каждой модели: поведение + t/s |
| `checks\verify_prompt_test.py` | A/B: обычный промпт против правила «нет источника — нет утверждения», 3 ловушки + контроль (реальный ГОСТ 2.106-96) |
| `checks\speed_check.py` | скорость на заданном окне контекста (по умолчанию 202752): load, prompt t/s, gen t/s |
| `checks\RUN_*.bat` | готовые лаунчеры (`RUN_strict_test.bat`, `RUN_verify_test.bat`, `RUN_speed_check.bat`, `RUN_all_checks.bat`) |
| `probes\probe_0..9.ps1` | тестовые пробы канала (тестовые файлы и операции; пишут в `checks\agentic\log\`) |
| `checks\agentic\check_1..5.ps1` | агентный канон: закон · чтение · видимость скиллов · применение скиллов · Creo (+ `check_4_write.ps1` — запись, старый канон) |

### 🎛 ПУЛЬТ СТЕНДА + КАНАЛ + БАТАРЕЯ (24.11.2026)

| Файл | Что делает |
|---|---|
| **`ЗАПУСК_ПУЛЬТА.bat`** (корень) | **двойной клик → GUI-пульт** (модели × тесты, очередь, результаты) |
| `КАНАЛ.bat` (корень) | показать события канала агент↔человек + забрать команду |
| `checks\stand_gui.py` | **ПУЛЬТ** (Tkinter, без агента): сетка «модели × тесты» с галочками, очередь (▲▼), параметры (ctx/predict/temp/think/доп.вопросы), живой лог, таблица результатов (**время · токены · t/s · thinking · класс**), «Вся база (матрица)», вкладка КАНАЛ |
| `checks\stand_agent.py` | **ПУЛЬТ АГЕНТА** (CLI, такой же): `models` · `tests` · `laws` · `run --model X --items a,b --modes house --law laws\law_lite.md` · `wait` · `report` · `check` |
| `checks\stand_channel.py` | **ОБЩИЙ КАНАЛ** агент↔человек: `stand_channel.jsonl` (журнал) + `stand_control.json` (команда). Обе стороны пишут и читают |
| `checks\loop_revive_test.py` | **БАТАРЕЯ**: 15 тестов × 2 режима. Env: `LR_ITEMS` (какие тесты), `LR_MODES` (plain/house), `LR_FOLLOWUP` (5 доп. вопросов), `LR_NUM_CTX`, `LR_NUM_PREDICT`, `LR_TEMP`, `LR_THINK`, `HOUSE_RULES` (**подмена правил**), `CHECKS_OUT` |
| `checks\runs\` | **артефакты прогонов**: `results_*.json`, `loop_revive_*.md`, `optimizer_*.md`, `loop_revive_progress.log` (НЕ среди основных файлов) |

**Что такое plain / house:** `plain` = БЕЗ правил дома (контроль, модель видит только вопрос);
`house` = С правилами дома (закон ~6,5к токенов: REVIVE, анти-петля, НЕТ ДАННЫХ). Разница plain/house
показывает **ценность закона** (пример: REVIVE-тесты R — plain 0/3, house 3/3).

**Разные правила:** `laws\` содержит 70+ копий закона; прогон с другим законом —
`stand_agent.py run ... --law D:\AI\tools\agent_settings\laws\law_lite.md` (живой `.clinerules` НЕ править!).

**Окно-наблюдатель:** `tmp\watch_battery.ps1` — читает `runs\loop_revive_progress.log` в реальном времени
(можно передать свой лог: `-Log '<путь>'`). Открывается из GUI кнопкой или `cmd /c start "STEND LIVE" ...`.

### 🗄 БАЗА ДАННЫХ + ОТЧЁТЫ КАЧЕСТВА (27.11.2026)

**Прогон пишет НАПРЯМУЮ В БД** (`BD_AGENT_SETTINGS`), а не только в `results_*.json`.

| что | путь | зачем |
|---|---|---|
| **база** | `BD_AGENT_SETTINGS\db\agent_settings.db` | связка: закон → прогон → результат → followup |
| схема/доступ | `bd_schema.py`, `bd_database.py` | 5 таблиц; `doctor`, `backup`, `version_save`, `repair` |
| импорт старых | `bd_import.py` | `results_*.json` → база |
| сводка | `db_summary.py` | список прогонов, `--backfill` режимов |
| **КАЧЕСТВО по прогону** | `db_report.py` | `db_report.py 41` — по семьям + по тестам + разбор провалов |

**В пульте (`ЗАПУСК_ПУЛЬТА_V2.bat`) — две вкладки:**
- **«БАЗА ДАННЫХ»** — просмотр таблиц, SQL (SELECT), doctor, бэкап, версия, импорт, удаление прогона, repair, сводка, **ОТЧЁТ КАЧЕСТВА** (последний / по №);
- **«ВЫГРУЗКА БД -> .md»** — список последних прогонов с **галочками** → выгрузка выбранных в `.md`.

**🔴 Главное правило:** сумма PASS по всем прогонам — МУСОР (разные тесты/правила). Нужно
**КАЧЕСТВО по одному прогону**: что именно модель прошла/провалила и чем. Отчёты — `checks\runs\ОТЧЁТ_КАЧЕСТВА_<N>.md`.

### 🌉 МОСТ «Cline-как-модель» (27.11.2026)

`D:\AI\PROBA\cline_bridge\cline_bridge.py` — притворяется Ollama (`/api/chat`, `/api/tags`), модель **`cline:self`**;
очередь `queue\req_<n>.json → resp_<n>.json`; авто-ответчик `bridge_answer.py`; запуск `run_bridge_test.ps1`.
Обращение к `Z:` не требуется (мост локальный). Подробно — `ПРАВИЛА_СТЕНДА.md` §11.

### 🔀 ЕДИНЫЙ ШЛЮЗ ВХОДОВ (01.12.2026)

> 🔴 **Старый механизм — требует правки (17.12.2026):** порт 11510 теперь занимает **штатный шлюз дома
> `D:\AI\tools\llm_router`** (программа №20, по `AGENTS.md`). Он уже отдаёт `/gateway/status`
> (`"program": "llm_router"`) и `/v1/models` с префиксами `ollama:`/`strata:`/`aitunnel:`, то есть
> функцию единого входа выполняет он. `stand_gateway.py` **дублирует** его и при живом `llm_router`
> порт занять не может. Правильное решение — **свести стенд к `llm_router`** (одно место правды),
> `stand_gateway.py` вывести из эксплуатации. До этого этапа `stand_gateway.py` не запускать,
> если `llm_router` уже слушает 11510 (`Get-NetTCPConnection -LocalPort 11510`).

`D:\AI\tools\agent_settings\checks\stand_gateway.py` — **один управляемый порт** для всех входов стенда.
Движок всегда ходит в шлюз (`OLLAMA_HOST=127.0.0.1:11510`), а шлюз по префиксу модели выбирает
бэкенд: `strata:*` → Strata serve (`/v1`, 8080), `cline:*` → мост Cline (11500), без префикса →
Ollama (11434). Формат переводится там, где отличается (Ollama ↔ OpenAI: `reasoning_content`→
`thinking`, `tool_calls`, NDJSON↔SSE).

**Новый вход = ОДНО место:** класс-бэкенд + строка в `REGISTRY` внутри `stand_gateway.py`.
**Управление через АПИ:** `GET /gateway/status` (дефолт, бэкенды, доступность),
`GET /gateway/backends`, `POST /gateway/select {"backend":"strata"}` (сменить дефолт).
Запуск — `start_stand_gateway.bat`.

> **28.11.2026 — МОСТ ВОССТАНОВЛЕН И ИСПРАВЛЕН:** комплект пересоздан (`cline_bridge.py` + `bridge_answer.py`
> + `probe_bridge.py` + `run_bridge_test.ps1`). **Убран ДУБЛЬ закона** в `req` (был 71 КБ → стал 35 КБ:
> закон шёл дважды в `system` и `raw`). Механизм — как Cline: ОДИН system. См. `ГРАБЛИ\ГРАБЛИ.md` №39.

### 🔌 ПУЛЬТ-API + РЕЦЕПТ «ТЕСТ НА СЕБЕ» (27–28.11.2026)

Агент управляет стендом через `pult_api\in|out` (JSON) — **без программ/скриптов**. 14 команд:
`ping`/`status`/`start`/`stop`/`reload`/`refresh`/`runs`/`run_detail`/`report`/`sql`/`diagnose` +
**мост: `bridge_state`/`bridge_wait`/`bridge_reply`**. Рецепт «тест на себе» —
`skills\SKILL_stand_ops.md` §6в.1. **API вынесен в отдельный поток** (не блокируется прогоном).
⚠️ Пульт запускать **С ОКНОМ** (Hidden → API не работает). Грабли — `ГРАБЛИ\ГРАБЛИ.md` №40–42.

### 🧬 HOUSE_SYSTEM = ИМИТАЦИЯ CLINE (27.11.2026)
`system`-промпт движка повторяет шаблон Cline (12 блоков: роль+обряд+окружение+REMEMBER+СТАРТ+правила).
Эталон шаблона — `config\cline_template_reference.md`; индекс направления — `repo\CLINE\SKILL_cline_index.md`.
Подробно — `skills\SKILL_stand_ops.md` §6д.


Вывод прогонов: `D:\AI\tmp\log\ollama_checks\` (срок хранения 56 дней, ключ добавлен в `retention.json`),
сводные отчёты — в `D:\AI\tmp\log\reports\`. Подробности и как читать результаты — `checks\README.md`.

Внимание: `OLLAMA_MAX_LOADED_MODELS=1`, поэтому любая проверка загружает модель и **вытесняет**
ту, с которой вы работаете. Запускать, когда работа не идёт.

## Почему скорость не падает

Скрипт берёт `ollama show <model> --modelfile` и переписывает **только строки `PARAMETER`**
из `manageParams`. Остальное (`FROM` на блоб весов, `DRAFT` = MTP-драфт, `TEMPLATE`,
`RENDERER`, `PARSER`, `LICENSE`, проектор) остаётся байт-в-байт. Веса, квант, оффлоад
на GPU и спекулятивное декодирование не затрагиваются.

Проверка после применения:

```powershell
ollama show gemma4:26b            # в блоке Parameters: temperature 0.3, top_p 0.9, ...
ollama ps
Select-String -Path "$env:LOCALAPPDATA\Ollama\server.log" -Pattern 'offloaded|spec-type|tg =' | Select-Object -Last 10
```

## Что НЕ решается этим скриптом

- `num_ctx` (окно контекста) приходит из Cline: поле **Context Window** модели Ollama
  (`contextWindow ?? maxInputTokens`), в логе это `llama-server ... -c 202752`.
  Хочешь окно 200k и скорость — бери MoE+MTP модель, а не плотную.
- `.clinerules` / `MANIFEST.md` — текст в промпт, параметры API не задают;
  правила честности оттуда лежат в `config\behavior.md` (раздел 1).

## INBOX-КРАХ: самолечение через сторожа (25.11.2026)

**Проблема:** нога зацикливается, а модель **в моменте петлю не видит** (каждый ход для неё «первый»).
Сторож `D:\AI\tools\agent\loop_watch.py` петлю видит (7 признаков), но раньше только писал файл ALERT.

**Решение — инъекция КРАХА в INBOX:**
1. Сторож при петле пишет в `D:\AI\INBOX.md`: `КРАХ — признак <kind> (повторов N)`.
2. Правило `.clinerules` (КРАСНЫЕ ЛИНИИ): **первым действием хода** проверить INBOX →
   `REVIVE:` (4 пункта) → **разбор причины по признаку** → действие (инструмент / смена метода) → очистить INBOX.
3. Признаки: `tool-loop` (вызов падал дважды), `text-loop` (текст ×3), `cycle-loop` (A-B-A),
   `error-loop` (≥3 одинаковых ошибки), `stall` (сессия не растёт), `aborted` (ход прерван).

**Проверено тестом:** «КРАХ» **посередине** диалога → модель открывает REVIVE ✅; **с признаком** — даёт
разбор + действие ✅; без признака REVIVE формальный (признак обязателен).

**Запуск сторожа:** `loop_watch_hide.bat` (фоном) или `loop_watch.bat` (видимое окно). Без запуска — INBOX не пишется.

## Модельный шортлист и инструменты замера (24.11.2026)

**Замер модели = два инструмента:**
- `tools\agent\bench_telemetry.ps1` — скорость (load / read t/s / gen t/s), `think`, `Native JSON`, детект `num_ctx`;
- `checks\loop_revive_test.py` — батарея 15 заданий (5 «дом» + 10 «plain»), `LR_TEMP=0` (температура фиксирована!),
  отчёт в `D:\AI\tmp\log\ollama_checks\loop_revive_*.md`.

Шортлист с числами и правилами — `skills\SKILL_models_stack.md`, раздел **«ШОРТЛИСТ И ЗАМЕРЫ 24.11.2026»**.
Грабли по закачке/выбору моделей — `ГРАБЛИ\ГРАБЛИ.md` (разделы «скачал модель — а она не та», «3.8 ≠ новая
архитектура», «TURBO без MTP-файла», «flagship не влезает»).

**Закачка с HuggingFace** (когда `ollama pull hf.co/<repo>` не работает — кастомные имена файлов, шины):

```powershell
python -X utf8 D:\AI\tools\agent\hf_search.py  --q Qwen3.8 --author Qwen --limit 20   # поиск репозиториев
python -X utf8 D:\AI\tools\agent\hf_info.py    --repo <owner>/<repo>                   # arch, ctx, кванты (+шины)
python -X utf8 D:\AI\tools\agent\hf_download.py --repo <owner>/<repo> --file <точное имя> --out D:\AI\ollama\gguf\<папка>
```

**Потолок карты (16 ГБ VRAM):** берём кванты ≤ ~22 ГБ (частичный спил в RAM). Флагманские новые архитектуры
(`qwen4exp` = Qwen3.8-Flash-Next, `glm5-next` = GLM-5.3-Flash) **не влезают**: минимальные кванты 66–77 ГБ.
В классе «влезает» лучший результат — `unsloth Qwen3.6-35B-A3B-MTP UD-IQ4_XS` (10/15, 81,4 t/s).

**Как искать НОВЫЕ архитектуры (приём):** индекс `https://recipes.vllm.ai/` — рецепты по провайдерам (~236)
с точными параметрами и активными; карточка провайдера — `https://recipes.vllm.ai/<owner>`.
Влезающие находки 24.11.2026: `GLM-4.7-Flash` (31,2B, `deepseek2`, IQ4_XS 16,27 / UD-Q3_K_XL 13,78),
`GLM-4.7-Flash-REAP-23B-A3B` (IQ4_XS 12,58), `Inkling-2-Mini` (26B/3,5B, `inkling2_loop`, UD-Q3_K_XL 13,63).
Метод целиком — `D:\AI\repo\OLAMA\SKILL_model_size_and_arch_selection.md`.
