# LM5-MCP-PA

**MCP cho LogicMachine 5**: cho AI (Claude, Codex, Google Antigravity, Cursor…) đọc và lập trình LogicMachine trong mạng LAN: object, script, scene, lập lịch, Modbus, giao diện Visualization / Visu, log và CSDL của LM.

[English](README.md) · Copyright © 2026 Nguyễn Phương Anh - Sebeno · GPLv3 + [điều khoản bổ sung](ADDITIONAL-TERMS.md)

> **Dự án không chính thức**, không liên quan tới Embedded Systems SIA (LogicMachine). LogicMachine là thương hiệu của chủ sở hữu.
> Luôn backup LM trước khi dùng trên công trình thật.

## Làm được gì

Bạn nói với AI bằng lời thường, AI gọi các tool của LM5-MCP-PA, tool nói chuyện với cổng nhỏ cài trên LM.

- *"Object nào điều khiển đèn phòng khách?"* · *"Địa chỉ 1/1/5 đang dùng ở đâu?"* (script, scene, lịch, giao diện, trend)
- *"Viết event script cho 32/1/10 bật 1/1/1…"* · *"Xem lỗi script"*
- *"Tạo scene Xem phim gồm…"* · *"Đổi lịch buổi sáng sang 6:30"*
- *"Thêm thiết bị Modbus RTU ở RS485-1 với profile này…"* · *"Copy plan Tầng 1 và đổi object sang 2/x/x"*
- Nhiều LM (mỗi công trình một LM) trong một danh sách: *"chuyển sang LM Nhà A"*

## Cần có

- LogicMachine 5 (đã thử: LM5 Lite i.MX6, LM5 RA i.MX6UL) cùng mạng LAN với máy tính.
- **Python 3.8+** trên máy tính. Không cần cài thêm thư viện.
- Một trong các AI: Claude Desktop, Codex (app ChatGPT desktop / Codex CLI), Google Antigravity, hoặc phần mềm MCP bất kỳ chạy được server stdio.

## Cài đặt

### 1. Trên LogicMachine (mỗi LM một lần)
1. **Scripting** → tạo script mới (loại nào cũng được), dán toàn bộ [`lm/install.lua`](lm/install.lua).
2. **Save** → **Run script** một lần.
3. Mở **Logs**, copy **TOKEN** vừa in ra. Xoá script cài đặt đi.

Nếu Logs báo `io.writefile call blocked`: tắt *Block unsafe functions in scripts* (*Utilities → General configuration*) rồi chạy lại.

Tuỳ chọn ở đầu `install.lua`:
- `READ_ONLY = true`: LM từ chối mọi lệnh ghi.
- `NEW_TOKEN = true`: tạo token mới (token cũ hết hiệu lực).

Chạy lại `install.lua` để cập nhật cổng, token giữ nguyên. Gỡ bỏ: chạy [`lm/uninstall.lua`](lm/uninstall.lua) một lần.

Bộ cài tạo thêm object ảo **32/7/255** và event script **"LM5-MCP-PA agent (khong xoa)"**. Scene, lịch, giao diện phải chạy trong ngữ cảnh script của LM nên đi qua agent này, đừng xoá. Muốn đổi địa chỉ: sửa `AGENT_ADDR` ở đầu cả hai script.

### 2. Trên máy tính

| AI | Cách cài | Trạng thái |
|---|---|---|
| **Claude Desktop** | Tải `LM5-MCP-PA-x.y.z.mcpb` ở [Releases](../../releases) → bấm đúp (hoặc *Settings → Extensions → Install extension*) | Đã test |
| **Google Antigravity** | Tải mã nguồn (zip), chạy `CAI-CHO-CODEX-ANTIGRAVITY.bat`, chọn `2` | Đã test |
| **Codex** (ChatGPT desktop / CLI) | Cùng file `.bat`, chọn `1` | Có bộ cài, chưa test |
| Cursor, Grok, AI khác | Thêm MCP server kiểu stdio: lệnh `python`, tham số `<thư mục>/server/lm5_mcp.py`, biến môi trường `PYTHONIOENCODING=utf-8` | Cài tay |

Bộ cài `.bat` chỉ chạy trên Windows: tự tìm Python, chạy thử server, sao lưu file cấu hình của AI rồi thêm mục `lm5`. Chi tiết: [`tools/HUONG-DAN-CODEX-ANTIGRAVITY.md`](tools/HUONG-DAN-CODEX-ANTIGRAVITY.md).
macOS / Linux: chưa test, cài tay kiểu stdio.

### 3. Kết nối lần đầu
Ô IP / token để trống cũng được. Mở chat mới, nói:

> *thêm LM Nhà A, IP 192.168.1.10, token …*

AI kiểm tra kết nối rồi lưu. Hỏi *"đang kết nối LM nào?"* để kiểm tra.

Mẹo: token gõ trong chat sẽ nằm lại trong lịch sử chat. An toàn hơn: nhập IP + token trong *Settings → Extensions → LM5-MCP-PA*, rồi nói *"lưu LM đang dùng tên Nhà A"*.

## An toàn

- Trước khi sửa/xoá script hay object, bản cũ được tự sao lưu trên máy; mọi lệnh ghi đều ghi nhật ký.
- Script mới tạo mặc định **tắt**.
- Chế độ chỉ đọc (trong Settings của Claude hoặc `READ_ONLY` trên LM) và công tắc riêng cho **ghi xuống bus KNX**.
- **Ai có token là sửa được LM.** Giữ kín token, chỉ dùng trong mạng nội bộ.

Dữ liệu trên máy (`Documents/LM5-MCP-PA/`): `danh-sach-lm.json` (danh sách LM **kèm token**, giữ kín), `DANG-KET-NOI.txt` (LM đang dùng), backup và nhật ký từng LM trong `lm/<tên>/`.

## Tool (57)

| Nhóm | Tool |
|---|---|
| Bối cảnh | `lm_info`, `lm_context`, `lm_huong_dan` |
| Object | `lm_find_objects`, `lm_get_object`, `lm_read`, `lm_read_many`, `lm_write`, `lm_write_many`, `lm_save_object`, `lm_delete_object`, `lm_object_usage` |
| Script | `lm_list_scripts`, `lm_get_script`, `lm_create_script`, `lm_update_script`, `lm_delete_script`, `lm_set_script_active`, `lm_logs`, `lm_backup_all_scripts` |
| Scene | `lm_list_scenes`, `lm_get_scene`, `lm_save_scene`, `lm_delete_scene`, `lm_run_scene` |
| Lập lịch | `lm_list_schedulers`, `lm_get_scheduler`, `lm_save_scheduler`, `lm_save_scheduler_event`, `lm_delete_scheduler_event`, `lm_delete_scheduler` |
| Modbus | `lm_modbus_list`, `lm_modbus_get_device`, `lm_modbus_save_profile`, `lm_modbus_delete_profile`, `lm_modbus_save_device`, `lm_modbus_delete_device`, `lm_modbus_link`, `lm_modbus_errors` |
| Visualization (cũ) | `lm_vis_tree`, `lm_vis_get_plan`, `lm_vis_copy_plan`, `lm_vis_remap_plan`, `lm_vis_delete_plan` |
| Visu (FW 2025.11+) | `lm_visu_tree`, `lm_visu_get_plan`, `lm_visu_copy_plan`, `lm_visu_remap_plan`, `lm_visu_delete_plan` |
| CSDL (chỉ đọc) | `lm_db_tables`, `lm_db_query` |
| Nâng cao | `lm_run_lua`, `lm_update_gateway` |
| Nhiều LM | `lm_list_lms`, `lm_add_lm`, `lm_switch_lm`, `lm_remove_lm` |

## Đã test

| Firmware LM | Kết quả |
|---|---|
| 20240426 | Đạt toàn bộ danh sách kiểm tra ([`docs/CHECKLIST.md`](docs/CHECKLIST.md)) |
| 2025.12 (20251204) | Đạt toàn bộ, gồm Modbus và Visu mới |
| 20211215 | Chạy được, trừ lưu/xoá lịch và xoá plan giao diện cũ (firmware này không có `webrequest`) |

## Giới hạn
- Chỉ dùng trong LAN. Chưa test truy cập từ xa (VPN / tên miền + HTTPS).
- Nâng firmware có thể đổi các hàm nội bộ của LM mà tool đang dùng. Sau khi nâng LM, thử chế độ chỉ đọc trước.
- Model AI yếu/nhanh có thể không tự gọi `lm_context`: hãy bảo *"cho xem bối cảnh"* trước.

## Phát triển
- Server một file: `server/lm5_mcp.py` (+ cổng trên LM `server/lm5-mcp.lp`, đã nhúng trong `lm/install.lua`).
- Đặt phiên bản: `python tools/dat-phien-ban.py <x.y.z> [dd/mm/yyyy]`.
- Đóng gói cho Claude: `npx @anthropic-ai/mcpb pack . LM5-MCP-PA-<x.y.z>.mcpb` (file loại trừ trong `.mcpbignore`).

## Góp ý
Báo lỗi, hỏi đáp: [Issues](../../issues). Ghi kèm firmware LM, AI/model đang dùng và nội dung lỗi.
Lỗi bảo mật: xem [SECURITY.md](SECURITY.md). Liên hệ: panhhvtc@gmail.com

## Bản quyền
Copyright © 2026 Nguyễn Phương Anh - Sebeno. Phát hành theo **GNU GPLv3** ([LICENSE](LICENSE)) kèm [điều khoản bổ sung](ADDITIONAL-TERMS.md):
được dùng, sao chép, sửa đổi, phân phối lại theo GPLv3, nhưng **bắt buộc giữ nguyên dòng bản quyền** (đầu mỗi file và dòng chương trình hiển thị);
bản sửa đổi **không được mang tên LM5-MCP-PA** và phải ghi rõ là đã sửa đổi.
