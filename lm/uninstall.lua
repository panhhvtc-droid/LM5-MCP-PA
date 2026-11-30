-- LM5-MCP-PA - Copyright © 2026 Nguyễn Phương Anh - Sebeno
-- Giay phep: GPLv3 kem Dieu khoan bo sung (xem LICENSE va ADDITIONAL-TERMS.md).
-- Bat buoc giu nguyen dong ban quyen nay khi sao chep, sua doi hay bien dich lai.
-- LM5-MCP-PA - script GO BO. Dan vao 1 script moi, bam Run script 1 lan, roi xoa script nay.
AGENT_ADDR = '32/7/255'
os.remove('/www/user/lm5-mcp.lp')
os.remove('/www/user/lm-mcp.lp')
storage.delete('lm5mcp_token')
local row = db:getrow('SELECT * FROM scripting WHERE name=?', 'LM5-MCP-PA agent (khong xoa)')
if row then
  db:update('scripting', { active = 0 }, { id = row.id })
  row.active = 0
  pcall(script.reloadsingle, row)
  db:delete('scripting', { id = row.id })
  pcall(script.reload)
end
if grp.find(AGENT_ADDR) then grp.delete(AGENT_ADDR) end
log('LM5-MCP-PA (Copyright © 2026 Nguyễn Phương Anh - Sebeno) da go bo (cong, token, agent). Token cu khong con dung duoc.')
