# Checklist test LM5-MCP-PA 0.3.x

Quy ước test trên LM thật: chỉ dùng object dải **32/7/x** và script tên bắt đầu **MCP-TEST-**; xong phải dọn sạch.
Cột FW: ghi phiên bản firmware đã test. Kết quả: ✅ đạt · ❌ lỗi · ⏳ chưa test.

| # | Hạng mục | Cách test | Mong đợi | FW 20240426 | FW 2026 |
|---|---|---|---|---|---|
| 1 | Cài install.lua | Dán, Run script | Logs in TOKEN, file /www/user/lm5-mcp.lp | ✅ | ⏳ |
| 2 | Chạy lại install.lua | Run lần 2 | Token giữ nguyên | ✅ (LM thật) | ✅ (giữ qua nâng cấp) |
| 3 | Cài .mcpb | Bấm đúp, nhập IP + token | Có tool lm_* trong chat mới | ✅ | ⏳ |
| 4 | lm_info | Gọi | Đúng firmware, read_only=false | ✅ | ⏳ |
| 5 | Sai token | Đổi token trong extension | Báo "Sai token" | ✅ (sandbox) | ⏳ |
| 6 | lm_find_objects | query theo tên, theo địa chỉ | Đúng danh sách | ✅ | ⏳ |
| 7 | lm_save_object tạo mới | 32/7/1 bool, 32/7/2 scale, 32/7/3 float16, 32/7/4 string | Hiện trong Objects LM, đúng kiểu | ✅ | ⏳ |
| 8 | lm_save_object sửa | đổi tên, đơn vị, tag 32/7/2 | LM hiện đúng | ❌→sửa 0.2.1 | ⏳ |
| 9 | lm_write | 32/7/x ghi giá trị (cần cho phép) | Giá trị đổi trên LM | ✅ | ⏳ |
| 10 | lm_write only_if_changed | ghi trùng giá trị | Không gửi telegram mới | ✅ | ⏳ |
| 11 | lm_read | đọc 32/7/x | Đúng giá trị vừa ghi | ✅ | ⏳ |
| 12 | lm_create_script event | MCP-TEST-event trên 32/7/1, tắt | Có trong Scripting, đang tắt | ✅ | ⏳ |
| 13 | lm_create_script resident | MCP-TEST-resident 60s, tắt | Có, đang tắt | ✅ | ⏳ |
| 14 | lm_create_script scheduled | MCP-TEST-sched CRON, tắt | Có, đang tắt | ✅ | ⏳ |
| 15 | lm_update_script | sửa code, mở lại trong editor LM | Editor thấy code mới, có backup | ✅ | ⏳ |
| 16 | lm_set_script_active | bật event test, ghi 32/7/1 | Log in ra, rồi tắt lại | ✅ | ⏳ |
| 17 | lm_logs / errors | script lỗi cố ý | Thấy lỗi trong bảng errors | ✅ | ⏳ |
| 18 | lm_delete_script | xoá 3 script test | Mất khỏi Scripting, có backup | ✅ | ⏳ |
| 19 | lm_delete_object | xoá 32/7/x | Mất khỏi Objects, có backup | ✅ | ⏳ |
| 20 | lm_db_tables / lm_db_query | liệt kê bảng, SELECT scenes | Trả dữ liệu; lệnh ghi bị chặn | ✅ | ⏳ |
| 21 | lm_backup_all_scripts | gọi | Thư mục scripts có đủ file | ✅ | ⏳ |
| 22 | read_only (extension) | bật Chỉ đọc | Chỉ còn tool đọc | ✅ (sandbox) | ⏳ |
| 23 | READ_ONLY (LM) | install.lua READ_ONLY=true | LM từ chối lệnh ghi | ✅ | ⏳ |
| 24 | allow_bus_write=false | tắt | lm_write, run_scene, lm_run_lua (0.3.0) bị từ chối | ✅ (run_lua sửa ở 0.3.0) | ⏳ |
| 25 | /user/ có mật khẩu | bật mật khẩu User directory | Nhập user/pass thì chạy (HTTP Basic) | ✅ (LM thật) | ✅ |
| 26 | uninstall.lua | chạy | File và token bị xoá | ✅ | ⏳ |
| 27 | Dọn dẹp | lm_find_objects "32/7/", list scripts "MCP-TEST" | Không còn gì | ✅ | ⏳ |

## Lỗi tìm thấy khi test trên LM thật (20/11/2026, FW 20240426) và đã sửa ở 0.2.1
- Đổi tên object có sẵn không ăn (grp.create không đổi tên) → ghi tên thẳng vào DB rồi kiểm lại.
- `webrequest('scripting','save')` gọi từ .lp trả về nhưng không ghi code (gọi từ script thì chạy) → bỏ, dùng DB + script.save + reloadsingle.
- `lm_db_query` đọc được bảng `users` (mật khẩu) → chặn users, user_logs, user_acl.
- Thư mục dữ liệu mặc định `${DOCUMENTS}` không được Claude thay biến → để trống, mặc định Documents/LM5-MCP-PA.

## Ghi nhận thêm
- Object dải 32/x/x là object ảo, ghi không ra bus KNX: dùng để test an toàn.
- Bảng DB đã xác định: scenes, scene_sequence, schedulers, scheduler_events, scheduler_holidays, modbus_devices, modbus_mapping, modbus_profiles, visbuildings, visfloors, visobjects, trends, objecttags.


## Bổ sung 0.2.2
| # | Hạng mục | Cách test | Mong đợi | FW 20240426 | FW 2026 |
|---|---|---|---|---|---|
| 28 | install.lua 0.2.2 | chạy lại | Logs có "Agent: 32/7/255", có object 32/7/255 + script agent đang bật | ✅ | ⏳ |
| 29 | lm_run_lua | return 1+1 | trả 2 | ✅ | ⏳ |
| 30 | lm_object_usage | 1/1/10 | thấy script scene 1/0/1, 4/0/1 | ✅ | ⏳ |
| 31 | lm_save_scene tạo | MCP-TEST scene, 2 object 32/7/x, kích 32/7/10=3 | thấy trong tab Scenes | ✅ | ⏳ |
| 32 | lm_save_scene sửa | đổi giá trị, thêm object | tab Scenes đúng | ✅ | ⏳ |
| 32b | lm_save_scene sửa thiếu trường (0.3.6) | chỉ truyền id + items (không trigger_address, không active) | object kích hoạt, giá trị kích hoạt, bật/tắt GIỮ NGUYÊN | ✅ FW 20240426 | ⏳ |
| 33 | lm_run_scene + kích bằng object | chạy, ghi 32/7/10=3 | 32/7/x đổi giá trị | ✅ | ⏳ |
| 34 | lm_delete_scene | xoá | mất khỏi tab Scenes, có backup | ✅ | ⏳ |
| 35 | lm_save_scheduler + event | MCP-TEST lich, 18:30 T2-T6 | tab Schedulers đúng giờ, đúng thứ (days bắt đầu từ Thứ 2) | ✅ (0.2.4 thêm ngày hiệu lực mặc định cả năm) | ⏳ |
| 36 | sửa / xoá event, xoá lịch | | đúng, có backup | ✅ | ⏳ |
| 37 | lm_vis_tree / get_plan | | đúng cây Visualization | ✅ | ⏳ |
| 38 | lm_vis_copy_plan + address_map | chép plan test, đổi object | plan mới đúng object | ✅ | ⏳ |
| 39 | lm_vis_remap_plan | | đổi đúng | ✅ | ⏳ |
| 40 | lm_vis_delete_plan | | mất plan + phần tử, có backup | ✅ | ⏳ |
| 41 | lm_update_gateway | | version cổng = bản extension, token giữ nguyên | ✅ | ⏳ |
| 42 | uninstall.lua | | mất cổng, token, agent (object + script) | ✅ | ⏳ |

## Bổ sung 0.2.5 (nhiều LM)
| # | Hạng mục | Cách test | Mong đợi | Kết quả |
|---|---|---|---|---|
| 43 | lm_add_lm from_current | lưu LM đang dùng tên "nha-a" | kiểm tra kết nối rồi lưu, chuyển sang nha-a | ✅ |
| 44 | lm_add_lm sai token | | báo lỗi, không lưu | ✅ (sandbox) |
| 45 | lm_switch_lm | chuyển qua lại | lm_info đúng hostname; LM không kết nối được thì từ chối, giữ LM cũ | ✅ (LM thật) |
| 46 | khởi động lại Claude | | vẫn nhớ LM đang chọn | ✅ (LM thật) |
| 47 | backup riêng từng LM | | Documents/LM5-MCP-PA/lm/<tên>/backups | ✅ (sandbox) |
| 48 | lm_remove_lm | | quay về mac-dinh | ✅ (sandbox) |

## Nâng cấp firmware 2025.12 (20251204) – test trên LM thật (LM5 Lite i.MX6), 25/11/2026
| # | Hạng mục | Mong đợi | Kết quả |
|---|---|---|---|
| 49 | Nâng cấp 20240426 → 20251204 | cổng lm5-mcp.lp, token, agent còn nguyên, không cần chạy lại install.lua | ✅ |
| 50 | Object / script / scene / lịch trên 2025.12 | như bản 2024 (bảng scheduler_events thêm cột holiday_category) | ✅ |
| 51 | Giao diện cũ (Visualization + Touch) trên 2025.12 | đọc cây, chép plan + đổi object, đổi object, xoá; plan gốc không đổi | ✅ |
| 52 | Hàm Modbus của LM trên 2025.12 | handler như 2024, thêm mapping-clear | ✅ |

## Bổ sung 0.3.0 / 0.3.1 (test 25/11/2026 trên LM thật, FW 2025.12)
| # | Hạng mục | Cách test | Mong đợi | FW 20240426 | FW 2025.12 |
|---|---|---|---|---|---|
| 53 | lm_modbus_list | gọi | thiết bị, profile (số thiết bị dùng), cổng RS485 1/2 | — | ✅ |
| 54 | lm_modbus_get_device | id thật | mapping kèm object gán + giá trị | — | ✅ |
| 55 | lm_modbus_save_profile | nạp profile JSON test | có trong tab Modbus > Profiles; JSON sai bị LM từ chối | — | ✅ (JSON sai bị từ chối kèm lý do; register cần "datatype") |
| 56 | lm_modbus_save_device | TCP tới 192.0.2.10, tạo + sửa + active=false | đúng trên tab Modbus; tắt thật sự | — | ✅ (0.3.1: bật/tắt ghi trực tiếp + nạp lại; LM vẫn hỏi thiết bị TCP đã tắt) |
| 57 | lm_modbus_link | gán + gỡ object 32/7/x | cột Linked to object đúng | — | ✅ |
| 58 | lm_modbus_errors | thiết bị TCP chết | thấy "connect failed" | — | ✅ |
| 59 | lm_modbus_delete_device / delete_profile | xoá | mất thiết bị + mapping + profile + file; profile khác còn nguyên | — | ✅ (chặn xoá profile đang dùng) |
| 60 | lm_visu_tree / lm_visu_get_plan | gọi | cây trang + widget kèm object | — | ✅ |
| 61 | lm_visu_copy_plan | chép, tên mới, address_map | trang mới trong Visu admin, đúng tên + object; trang gốc không đổi | — | ✅ |
| 62 | lm_visu_remap_plan | đổi object | widget đúng object mới | — | ✅ |
| 63 | lm_visu_delete_plan | xoá | mất trang + tầng con + widget | — | ✅ |
| 64 | lm_run_lua khi allow_bus_write=false | gọi | bị từ chối | ⏳ | ⏳ |
| 65 | Nội dung trả về có "<html" | đọc file .lp bằng lm_run_lua | trả đúng nội dung, không báo "LM đòi đăng nhập" | — | ✅ |

## Lưu ý từ khi thăm dò (không phải lỗi MCP)
- Modbus: device-save phải truyền id=0 khi thêm mới; profile-delete chỉ dùng khoá `profile` (khoá khác → LM xoá sạch profile); "mapping-delete" của LM = gỡ object, không xoá dòng.
- Visu mới: lệnh structure-edit thay cả mục nếu chỉ truyền vài trường → MCP không dùng; thư viện JSON của LM đổi {} thành [] khi lưu → đổi object sửa trực tiếp trên chuỗi JSON.
- read-test Modbus: bỏ (người dùng chốt, dò thiết bị lạ dùng Modbus Poll).
- Modbus: KHÔNG gọi hàm restart() của plugin từ script – nó dừng dịch vụ Modbus rồi lỗi ở bước bật lại (cần ngx). Lỡ dừng: chạy `sh /lib/genohm-scada/plugins/modbus/start.sh`.
- Modbus 2025.12: device-save không ghi trường active khi sửa; thiết bị TCP đã tắt vẫn bị LM hỏi (hành vi của LM).
- Profile 2025.12: thanh ghi register/inputregister bắt buộc có "datatype" (vd uint16, int16, float32).
