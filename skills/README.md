# skills — ЕДИНОЕ место скиллов стенда/дома

Дата: **28.11.2026.** Сведено из `AGENT_SETTINGS\PROMPT\` (14) + `AGENT_SETTINGS\NOGA\` (1).
Прежние папки `PROMPT\` и `NOGA\` удалены — все скиллы уровня `AGENT_SETTINGS` теперь здесь.

## 🆕 ОБНОВЛЕНО 27–28.11.2026 (API, мост, схема Cline)
- **`SKILL_stand_ops.md` §6в/§6в.1** — ПУЛЬТ-API (14 команд) + **рецепт «тест на себе»** через `bridge_wait`/`bridge_reply`;
- **`SKILL_stand_ops.md` §6г** — движок: 15 tool-чекеров, `tool_code`/`tool_state`, запись в БД, health-check, классы;
- **`SKILL_stand_ops.md` §6д** — **HOUSE_SYSTEM = имитация Cline** (12 блоков);
- **Мост восстановлен** (комплект `cline_bridge.py` + `bridge_answer.py` + `probe_bridge.py` + `run_bridge_test.ps1`),
  **убран дубль закона** (71 КБ → 35 КБ);
- **Грабли** `ГРАБЛИ\ГРАБЛИ.md` №33–42 (обрыв моста, утрата, моргание, схема Cline, ложный FAIL чекера,
  зависание пульта, дубль закона, смерть poll, hidden-пульт, однопоточный API);
- **Индекс направления Cline** — `repo\CLINE\SKILL_cline_index.md`; эталон шаблона — `config\cline_template_reference.md`.


## Что здесь (19 файлов)

| Скилл | О чём | было |
|---|---|---|
| `SKILL_criterion_needs_baseline.md` | критерий сравнивать с базой | PROMPT |
| `SKILL_ctx_limit_vs_section_limit.md` | потолок = `num_ctx`, не секция | PROMPT |
| `SKILL_fewshot_as_template.md` | few-shot как шаблон | PROMPT |
| `SKILL_full_block_noise_for_weak_model.md` | полный блок = шум для слабой модели | PROMPT |
| `SKILL_l6_checker_false_positive.md` | ложные срабатывания чекера | PROMPT |
| `SKILL_learning_new_direction.md` | как заводить новое направление | PROMPT |
| `SKILL_models_stack.md` | паспорт моделей (MoE, контекст, скорость) | 24.11 |
| `SKILL_noga_health.md` | здоровье «ноги» (агентного канала) | **NOGA** |
| `SKILL_patch_fanout_anchor_first.md` | правки: сначала якорь | PROMPT |
| `SKILL_prompt_position_from_window.md` | позиция блока от окна (в токенах) | PROMPT |
| `SKILL_section_cut_silently.md` | раздел режется молча | PROMPT |
| `SKILL_seed_vs_temperature.md` | `temperature` меняет текст, не класс | PROMPT |
| `SKILL_stack_characterization.md` | характеризация стека моделей | PROMPT |
| `SKILL_stand_ops.md` | **операции стенда**: запуск (пульт), **ПУЛЬТ-API §6в/§6в.1**, движок/чекеры §6г, **HOUSE_SYSTEM=Cline §6д**, окно, БД, мост, качество, грабли/рычаги | обновлён 28.11 |
| `SKILL_stand_single_and_seed.md` | один прогон + фиксированный seed | PROMPT |
| `SKILL_tool_use_three_failures.md` | три типа провала вызова инструмента | PROMPT |
| `SKILL_verify_metric_on_known_answer.md` | метрику проверять на известном ответе | PROMPT |

## Что здесь НЕ лежит (и почему)

- **Скиллы стенда как документы** — остаются рядом с кодом тестов: `checks\agentic\SKILL_think_probe.md`, `checks\agentic\SKILL_cline_scheme.md`.
- **Тестовые пробы** — `AGENT_SETTINGS\probes\probe_0..9.ps1` (тестовые файлы и операции канала, папка отдельная).
- **Скиллы памяти дома** — `D:\AI\repo\PROMPT\` и `repo\agents\*`, `repo\AUDIT\*` (другой репозиторий, вне AGENT_SETTINGS).
- **Индекс по смыслу** — `D:\AI\tools\agent\skills_index\` (читает эти файлы, но базой не владеет).

## Правила
- Путь к папке — только из `config\paths.ps1` → `$CFG.SkillsDir` (не хардкодить).
- После правки скилла — пересобрать индекс: `python -X utf8 D:\AI\tools\agent\skills_index\skills_index.py build`.

## Утилиты базы BD_AGENT_SETTINGS (27.11.2026)

| файл | что делает |
|---|---|
| `BD_AGENT_SETTINGS\bd_schema.py` | DDL схемы (5 таблиц: laws, runs, results, followup, tests) |
| `BD_AGENT_SETTINGS\bd_database.py` | доступ к базе: `counts`, `doctor`, `backup`, `version_save`, `repair` |
| `BD_AGENT_SETTINGS\bd_import.py` | импорт старых `results_*.json` в базу |
| `BD_AGENT_SETTINGS\db_summary.py` | сводка прогонов (`--list`, `--backfill` режимов) |
| `BD_AGENT_SETTINGS\db_report.py` | **КАЧЕСТВО по одному прогону** (`db_report.py 41`, `--list`) |

**Ход работ:** `loop_revive_test.py` пишет **напрямую в БД**. В пульте — вкладки **«БАЗА ДАННЫХ»** (операции)
и **«ВЫГРУЗКА БД -> .md»** (список прогонов с галочками). Подробно — `ПРАВИЛА_СТЕНДА.md` §§2.3, 11.
