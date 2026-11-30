# LM5-MCP-PA

**MCP server for LogicMachine 5** – lets an AI assistant (Claude, Codex, Google Antigravity, Cursor, …) read and program a LogicMachine on your LAN: objects, scripts, scenes, schedulers, Modbus, Visualization / Visu, logs and the LM database.

[Tiếng Việt](README.vi.md) · Copyright © 2026 Nguyễn Phương Anh - Sebeno · GPLv3 + [additional terms](ADDITIONAL-TERMS.md)

> **Unofficial project.** Not affiliated with or endorsed by Embedded Systems SIA (LogicMachine). LogicMachine is a trademark of its owner.
> Always back up the LM before using this on a live site.

## What it does

You talk to the AI in plain language; the AI calls LM5-MCP-PA tools, which talk to a small gateway installed on the LM.

- *"Which objects control the living-room lights?"* · *"Where is 1/1/5 used?"* (scripts, scenes, schedulers, visualization, trends)
- *"Write an event script on 32/1/10 that switches 1/1/1…"* · *"Show me the script errors"*
- *"Create a scene 'Movie' with …"* · *"Move the morning scheduler to 6:30"*
- *"Add a Modbus RTU device on RS485-1 with this profile …"* · *"Copy plan 'Floor 1' and remap its objects to 2/x/x"*
- Several LMs (one per site) in one list: *"switch to LM House A"*

## Requirements

- LogicMachine 5 (tested: LM5 Lite i.MX6, LM5 RA i.MX6UL) on the same LAN as the computer.
- **Python 3.8+** on the computer. No extra packages (standard library only).
- One of: Claude Desktop, Codex (ChatGPT desktop app / Codex CLI), Google Antigravity, or any MCP client that can run a stdio server.

## Installation

### 1. On the LogicMachine (once per LM)
1. **Scripting** → create a new script (any type), paste the whole [`lm/install.lua`](lm/install.lua).
2. **Save** → **Run script** once.
3. Open **Logs** and copy the **TOKEN** that was printed. Then delete the install script.

If Logs shows `io.writefile call blocked`, turn off *Block unsafe functions in scripts* (*Utilities → General configuration*) and run again.

Options at the top of `install.lua`:
- `READ_ONLY = true` – the LM refuses every write command.
- `NEW_TOKEN = true` – issue a new token (the old one stops working).

Running `install.lua` again updates the gateway and keeps the token. To remove everything run [`lm/uninstall.lua`](lm/uninstall.lua) once.

The installer also creates a virtual object **32/7/255** and an event script **"LM5-MCP-PA agent (khong xoa)"**. Some actions (scenes, schedulers, visualization) must run inside an LM script context and go through this agent – do not delete it. To use another address, change `AGENT_ADDR` at the top of both scripts.

### 2. On the computer

| AI app | How to install | Status |
|---|---|---|
| **Claude Desktop** | Download `LM5-MCP-PA-x.y.z.mcpb` from [Releases](../../releases) → double-click (or *Settings → Extensions → Install extension*) | Tested |
| **Google Antigravity** | Download the source zip, run `CAI-CHO-CODEX-ANTIGRAVITY.bat`, choose `2` | Tested |
| **Codex** (ChatGPT desktop / CLI) | Same `.bat`, choose `1` | Installer included, not tested yet |
| Cursor, Grok, others | Add a stdio MCP server: command `python`, argument `<folder>/server/lm5_mcp.py`, env `PYTHONIOENCODING=utf-8` | Manual |

The `.bat` installer is Windows-only: it finds Python, test-runs the server, backs up the AI's config file and adds an `lm5` entry. Details: [`tools/HUONG-DAN-CODEX-ANTIGRAVITY.md`](tools/HUONG-DAN-CODEX-ANTIGRAVITY.md).
macOS / Linux: not tested – use the manual stdio setup.

### 3. First connection
The IP / token fields can stay empty. In a new chat say:

> *add LM House A, IP 192.168.1.10, token …*

The AI checks the connection, then saves it. Ask *"which LM am I connected to?"* to confirm.

Tip: a token typed in chat stays in the chat history. Safer: put IP + token in *Settings → Extensions → LM5-MCP-PA*, then say *"save the current LM as House A"*.

## Safety

- Before changing or deleting a script / object, the old version is backed up locally; every write is logged.
- New scripts are created **disabled**.
- Read-only mode (Claude settings or `READ_ONLY` on the LM) and a separate switch for **writing to the KNX bus**.
- **Anyone with the token can change the LM.** Keep tokens private and use LM5-MCP-PA only inside the local network.

Local data (`Documents/LM5-MCP-PA/`): `danh-sach-lm.json` (LM list **with tokens** – keep private), `DANG-KET-NOI.txt` (current LM), per-LM backups and logs in `lm/<name>/`.

## Tools (57)

| Group | Tools |
|---|---|
| Context | `lm_info`, `lm_context`, `lm_huong_dan` |
| Objects | `lm_find_objects`, `lm_get_object`, `lm_read`, `lm_read_many`, `lm_write`, `lm_write_many`, `lm_save_object`, `lm_delete_object`, `lm_object_usage` |
| Scripts | `lm_list_scripts`, `lm_get_script`, `lm_create_script`, `lm_update_script`, `lm_delete_script`, `lm_set_script_active`, `lm_logs`, `lm_backup_all_scripts` |
| Scenes | `lm_list_scenes`, `lm_get_scene`, `lm_save_scene`, `lm_delete_scene`, `lm_run_scene` |
| Schedulers | `lm_list_schedulers`, `lm_get_scheduler`, `lm_save_scheduler`, `lm_save_scheduler_event`, `lm_delete_scheduler_event`, `lm_delete_scheduler` |
| Modbus | `lm_modbus_list`, `lm_modbus_get_device`, `lm_modbus_save_profile`, `lm_modbus_delete_profile`, `lm_modbus_save_device`, `lm_modbus_delete_device`, `lm_modbus_link`, `lm_modbus_errors` |
| Visualization (classic) | `lm_vis_tree`, `lm_vis_get_plan`, `lm_vis_copy_plan`, `lm_vis_remap_plan`, `lm_vis_delete_plan` |
| Visu (FW 2025.11+) | `lm_visu_tree`, `lm_visu_get_plan`, `lm_visu_copy_plan`, `lm_visu_remap_plan`, `lm_visu_delete_plan` |
| Database (read-only) | `lm_db_tables`, `lm_db_query` |
| Advanced | `lm_run_lua`, `lm_update_gateway` |
| Several LMs | `lm_list_lms`, `lm_add_lm`, `lm_switch_lm`, `lm_remove_lm` |

Tool descriptions and results are in Vietnamese without diacritics, which every AI model handles.

## Tested

| LM firmware | Result |
|---|---|
| 20240426 | Full checklist passed ([`docs/CHECKLIST.md`](docs/CHECKLIST.md)) |
| 2025.12 (20251204) | Full checklist passed, incl. Modbus and new Visu |
| 20211215 | Works, except saving/deleting schedulers and deleting classic plans (this firmware has no `webrequest`) |

## Known limitations
- LAN only. Remote access (VPN / domain + HTTPS) is not tested.
- Firmware updates can change the LM's internal functions this tool relies on. After upgrading an LM, test read-only first.
- Weak / fast AI models may not call `lm_context` on their own – ask *"show me the context"* first.

## Development
- Single file server: `server/lm5_mcp.py` (+ LM gateway `server/lm5-mcp.lp`, embedded in `lm/install.lua`).
- Set version: `python tools/dat-phien-ban.py <x.y.z> [dd/mm/yyyy]`.
- Pack for Claude: `npx @anthropic-ai/mcpb pack . LM5-MCP-PA-<x.y.z>.mcpb` (files excluded by `.mcpbignore`).

## Feedback
Bug reports and questions: [Issues](../../issues). Please include LM firmware, AI app/model and the error text.
Security problems: see [SECURITY.md](SECURITY.md). Contact: panhhvtc@gmail.com

## License
Copyright © 2026 Nguyễn Phương Anh - Sebeno. Released under the **GNU GPLv3** ([LICENSE](LICENSE)) with [additional terms](ADDITIONAL-TERMS.md):
you may use, copy, modify and redistribute it under the GPLv3, but you **must keep the copyright notices** (file headers and the notice shown by the program),
and modified versions **must not be called LM5-MCP-PA** and must be marked as modified.
