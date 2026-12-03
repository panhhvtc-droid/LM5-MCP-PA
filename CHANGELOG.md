# Changelog – LM5-MCP-PA

Dates are dd/mm/yyyy.

## 0.3.6 – 02/12/2026
- Fix `lm_save_scene`: editing an existing scene (with `id`) no longer clears the trigger object when `trigger_address`
  is left out, and no longer re-enables a disabled scene when `active` is left out. Fields not given now keep their old value.
- `trigger_address: ""` removes the trigger on purpose; `trigger_value` without a trigger object now gives a clear error.
- `name` is only required when creating a scene. The result now returns the scene state after saving
  (name, active, trigger_address, trigger_value, item count) so the AI can check it.
- Tested on LM firmware 20240426 (11 cases: edit items only, value only, active, rename, remove/re-add trigger, errors).

## 0.3.5 – 30/11/2026 – first public release
- Prepared for GitHub: example names anonymised, repository / support links in `manifest.json`, `tools/dat-phien-ban.py`.
- No functional change compared with 0.3.4.

## Before 0.3.5 (19–28/11/2026, private development)
- 0.3.x: Modbus (profiles, devices, mapping), new Visu (FW 2025.11+), `lm_context`, `lm_huong_dan`, start-up context for any AI,
  object cache, `lm_read_many` / `lm_write_many`, installer for Codex / Antigravity.
- 0.2.x: several LMs per computer, scenes, schedulers, classic Visualization, `lm_object_usage`, agent script, `install.lua` / `uninstall.lua`.
- Tested on LM firmware 20240426, 2025.12 and 20211215 (see README).
