# Cài LM5-MCP-PA cho Codex và Google Antigravity

Copyright © 2026 Nguyễn Phương Anh - Sebeno · GPLv3 + điều khoản bổ sung

Claude Desktop cài bằng file `.mcpb`. Codex (trong app ChatGPT desktop, Codex CLI) và Google Antigravity
không đọc được `.mcpb`, nên dùng file cài `CAI-CHO-CODEX-ANTIGRAVITY.bat`.

## Cần có
- Windows, **Python 3.8+** (python.org, nhớ tick "Add python.exe to PATH"). Không cần cài thêm thư viện.
- Đã chạy `install.lua` trên LM (giống khi dùng với Claude).
- Giữ nguyên cấu trúc thư mục:
  ```
  LM5-MCP-PA\
    CAI-CHO-CODEX-ANTIGRAVITY.bat
    server\lm5_mcp.py
    server\lm5-mcp.lp
    tools\cai-dat-ai-khac.ps1
  ```

## Cài
1. Bấm đúp `CAI-CHO-CODEX-ANTIGRAVITY.bat`.
2. Chọn: `1` Codex · `2` Antigravity · `3` cả hai · `4` gỡ bỏ.
3. Chọn có bật **chế độ chỉ đọc** không (nên bật khi mới dùng thử: AI chỉ xem, không sửa LM).
4. Script tự: tìm Python, chạy thử server, sao lưu file cấu hình cũ (`.bak-ngày-giờ`), thêm mục `lm5`.
5. Tắt hẳn Codex / Antigravity rồi mở lại. Hỏi: *"đang kết nối LM nhà nào?"*

File cấu hình được sửa:
- Codex: `%USERPROFILE%\.codex\config.toml` (mục `[mcp_servers.lm5]`)
- Antigravity: `%USERPROFILE%\.gemini\config\mcp_config.json` (mục `mcpServers.lm5`)

## Thêm LM
Không cần nhập IP/token vào file cấu hình. Nói với AI:
*"thêm LM tên Nhà A, IP 192.168.1.10, token ..."* (token in trong Logs LM sau khi chạy install.lua).
Danh sách LM dùng chung với Claude: `Documents\LM5-MCP-PA\danh-sach-lm.json` (chứa token – giữ kín).

## Tắt chế độ chỉ đọc
Chạy lại file .bat, chọn lại mục cũ, trả lời `N` ở câu hỏi chỉ đọc.

## Lưu ý
- Mới test kỹ với Claude. AI khác có thể gọi công cụ kém chính xác hơn: kiểm tra trước khi cho sửa/xoá.
- Mỗi thao tác ghi đều tự sao lưu và ghi nhật ký trong `Documents\LM5-MCP-PA\lm\<tên nhà>\`.
- Chạy bằng tay (không qua .bat): `powershell -ExecutionPolicy Bypass -File tools\cai-dat-ai-khac.ps1 -Target codex -ReadOnly -NoPause`
