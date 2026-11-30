<?
-- LM5-MCP-PA - Copyright © 2026 Nguyễn Phương Anh - Sebeno
-- Giay phep: GPLv3 kem Dieu khoan bo sung (xem LICENSE va ADDITIONAL-TERMS.md).
-- Bat buoc giu nguyen dong ban quyen nay khi sao chep, sua doi hay bien dich lai.
-- LM5-MCP-PA gateway
-- Duoc tao boi install.lua. Khong sua tay: chay lai install.lua de cap nhat.
require('apps')

local TOKEN = '__TOKEN__'
local READ_ONLY = __READ_ONLY__
local VERSION = '0.2.3'
local COPYRIGHT = 'Copyright © 2026 Nguyễn Phương Anh - Sebeno'
local AGENT = '__AGENT__'

-- ============ tien ich ============
local function fail(msg, extra)
  local r = { ok = false, error = tostring(msg) }
  if extra then for k, v in pairs(extra) do r[k] = v end end
  return r
end

local function num(v) return tonumber(v) end

local function bool01(v)
  if v == nil or v == '' then return nil end
  return (v == '1' or v == 'true') and 1 or 0
end

local function strip_script(row)
  local r = {}
  for k, v in pairs(row) do if k ~= 'script' then r[k] = v end end
  r.script_length = row.script and #row.script or 0
  return r
end

local function get_script_row(id, name)
  if id then return db:getrow('SELECT * FROM scripting WHERE id=?', id) end
  if name then return db:getrow('SELECT * FROM scripting WHERE name=?', name) end
end

local function reload_script(item)
  if pcall(script.reloadsingle, item) then return 'reloadsingle' end
  if pcall(script.reload) then return 'reload_all' end
  return 'reload_failed'
end

local function firmware()
  local info = {}
  local status = io.readfile('/usr/lib/opkg/status') or ''
  for block in (status .. '\n\n'):gmatch('(.-)\n\n') do
    local pkg = block:match('Package: ([^\n]+)')
    local ver = block:match('Version: ([^\n]+)')
    if pkg and ver and (pkg == 'genohm-scada' or pkg == 'base-files' or pkg == 'flashsys2') then info[pkg] = ver end
  end
  return info
end

local function obj_public(o)
  return {
    address = o.address, name = o.name, datatype = o.datatype, value = o.value,
    units = o.units, comment = o.comment, tags = o.tagcache,
  }
end

-- ============ cac action ============
local A = {}
local WRITE = {}  -- action nao la thao tac ghi

function A.ping()
  return { ok = true, version = VERSION, copyright = COPYRIGHT, read_only = READ_ONLY, time = os.time() }
end

function A.info()
  local uptime = (io.readfile('/proc/uptime') or ''):match('^(%S+)')
  return {
    ok = true, version = VERSION, copyright = COPYRIGHT, read_only = READ_ONLY, time = os.time(),
    firmware = firmware(),
    kernel = (io.readfile('/proc/version') or ''):match('^(.-)%s*$'),
    uptime_s = tonumber(uptime),
    hostname = (io.readfile('/proc/sys/kernel/hostname') or ''):match('^(.-)%s*$'),
  }
end

-- ---- doc DB (chi doc) ----
function A.db_tables()
  local rows = db:getall("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name") or {}
  return { ok = true, tables = rows }
end

function A.db_query()
  local sql = getvar('sql') or ''
  local s = sql:gsub('^%s+', ''):gsub(';%s*$', '')
  local head = s:sub(1, 7):upper()
  if not (head:find('^SELECT') or head:find('^WITH') or head:find('^PRAGMA')) then
    return fail('chi cho phep SELECT / WITH / PRAGMA')
  end
  if s:find(';') then return fail('chi duoc 1 cau lenh') end
  local low = s:lower()
  for _, bad in ipairs({ 'insert ', 'update ', 'delete ', 'drop ', 'alter ', 'create ', 'replace ', 'attach ' }) do
    if low:find(bad, 1, true) then return fail('cau lenh co tu khoa ghi: ' .. bad) end
  end
  if head:find('^PRAGMA') and s:find('=') then return fail('PRAGMA ghi bi chan') end
  for _, t in ipairs({ 'users', 'user_logs', 'user_acl' }) do
    if low:find('%f[%w_]' .. t .. '%f[^%w_]') then return fail('bang ' .. t .. ' chua thong tin dang nhap, khong cho doc') end
  end
  local maxrows = math.min(num(getvar('max_rows')) or 500, 5000)
  local rows = db:getall(s) or {}
  local out = {}
  for i = 1, math.min(#rows, maxrows) do out[i] = rows[i] end
  return { ok = true, count = #rows, truncated = #rows > maxrows, rows = out }
end

-- ---- object ----
function A.objects()
  local list = {}
  for _, o in ipairs(grp.all() or {}) do list[#list + 1] = obj_public(o) end
  return { ok = true, objects = list }
end

function A.object_get()
  local o = grp.find(getvar('address') or '')
  if not o then return fail('khong tim thay object') end
  local r = obj_public(o)
  r.id = o.id
  return { ok = true, object = r }
end

function A.read()
  local addr = getvar('address') or ''
  if not grp.find(addr) then return fail('khong tim thay object ' .. addr) end
  return { ok = true, address = addr, value = grp.getvalue(addr) }
end

WRITE.write = true
function A.write()
  local addr = getvar('address') or ''
  if not grp.find(addr) then return fail('khong tim thay object ' .. addr) end
  local value = json.pdecode(getvar('value') or '')
  if value == nil then return fail('value phai la JSON hop le (vd true, 50, "text")') end
  local mode = getvar('mode') or 'write'
  local res
  if mode == 'checkwrite' then res = grp.checkwrite(addr, value)  -- chi gui khi gia tri khac hien tai
  else res = grp.write(addr, value) end
  return { ok = res ~= false, address = addr, value = value, mode = mode }
end

WRITE.object_save = true
function A.object_save()
  local addr = getvar('address') or ''
  if addr == '' then return fail('thieu address') end
  local existing = grp.find(addr)
  local cfg = { address = addr }
  if existing then
    cfg.name = existing.name
    cfg.datatype = existing.datatype
    cfg.units = existing.units
    cfg.comment = existing.comment
  end
  local dtname = getvar('datatype')
  if dtname and dtname ~= '' then
    local d = dt[dtname] or tonumber(dtname)
    if not d then return fail('datatype khong hop le: ' .. dtname .. ' (vd bool, scale, uint8, float16, float32, string)') end
    cfg.datatype = d
  end
  if not cfg.datatype then return fail('object moi can datatype') end
  for _, k in ipairs({ 'name', 'units', 'comment' }) do
    local v = getvar(k)
    if v then cfg[k] = v end
  end
  local tags = getvar('tags')
  if tags then
    local t = {}
    for tag in tags:gmatch('[^,]+') do t[#t + 1] = tag:gsub('^%s+', ''):gsub('%s+$', '') end
    cfg.tags = t
  end
  local okc, res, err = pcall(grp.create, cfg)
  if not okc then return fail(res) end
  if not res then return fail(err or 'grp.create that bai') end
  local o = grp.find(addr)
  -- grp.create khong doi ten object co san -> ghi thang DB
  if o and existing and cfg.name and o.name ~= cfg.name then
    db:update('objects', { name = cfg.name }, { id = o.id })
    o = grp.find(addr)
  end
  return { ok = o ~= nil and (not cfg.name or o.name == cfg.name), created = existing == nil, object = o and obj_public(o) }
end

WRITE.object_delete = true
function A.object_delete()
  local addr = getvar('address') or ''
  local o = grp.find(addr)
  if not o then return fail('khong tim thay object ' .. addr) end
  local okd, res, err = pcall(grp.delete, addr)
  if not okd then return fail(res) end
  return { ok = grp.find(addr) == nil, address = addr, result = res, err = err }
end

-- ---- script ----
function A.scripts()
  local rows = db:getall('SELECT * FROM scripting ORDER BY type, name') or {}
  local list = {}
  for _, r in ipairs(rows) do list[#list + 1] = strip_script(r) end
  return { ok = true, scripts = list }
end

function A.script_get()
  local row = get_script_row(num(getvar('id')), getvar('name'))
  if not row then return fail('khong tim thay script') end
  return { ok = true, script = row }
end

WRITE.script_update = true
function A.script_update()
  local item = get_script_row(num(getvar('id')))
  local code = getvar('script')
  if not item then return fail('khong tim thay script') end
  if not code then return fail('thieu noi dung script') end
  local steps = {}
  -- ghi DB + luu file + reload (webrequest khong co tac dung khi goi tu .lp)
  db:update('scripting', { script = code }, { id = item.id })
  item.script = code
  local oksave, errsave = pcall(script.save, item, true)
  steps[#steps + 1] = 'script.save: ' .. (oksave and 'ok' or tostring(errsave))
  steps[#steps + 1] = reload_script(item)
  local now = get_script_row(item.id)
  local ok = now and now.script == code or false
  return { ok = ok, id = item.id, name = item.name, method = 'db', steps = steps }
end

WRITE.script_create = true
function A.script_create()
  local name = getvar('name')
  if not name or name == '' then return fail('thieu ten script') end
  if get_script_row(nil, name) then return fail('da co script trung ten') end
  local stype = getvar('type') or 'event'
  if stype ~= 'event' and stype ~= 'resident' and stype ~= 'scheduled' then
    return fail('type phai la event / resident / scheduled')
  end
  local data = {
    name = name, type = stype,
    params = getvar('params') or '',
    subparams = num(getvar('subparams')) or 0,
    active = bool01(getvar('active')) or 0,
    script = getvar('script') or '',
    category = getvar('category') or '',
    description = getvar('description') or '',
  }
  db:insert('scripting', data)
  data.id = db:getlastautoid()
  local oksave, errsave = pcall(script.save, data, true)
  local reload = reload_script(data)
  if not oksave then return fail(errsave, { id = data.id }) end
  return { ok = true, id = data.id, reload = reload }
end

WRITE.script_delete = true
function A.script_delete()
  local item = get_script_row(num(getvar('id')))
  if not item then return fail('khong tim thay script') end
  do
    item.active = 0
    db:update('scripting', { active = 0 }, { id = item.id })
    reload_script(item)
    db:delete('scripting', { id = item.id })
    pcall(script.reload)
  end
  return { ok = get_script_row(item.id) == nil, id = item.id, name = item.name }
end

WRITE.script_active = true
function A.script_active()
  local item = get_script_row(num(getvar('id')))
  if not item then return fail('khong tim thay script') end
  local on = bool01(getvar('active')) == 1
  local okc = pcall(on and script.enable or script.disable, item.name)
  if not okc then
    db:update('scripting', { active = on and 1 or 0 }, { id = item.id })
    item.active = on and 1 or 0
    reload_script(item)
  end
  local now = get_script_row(item.id)
  return { ok = now and tonumber(now.active) == (on and 1 or 0), id = item.id, name = item.name, active = now and now.active }
end

-- ---- cau noi agent (chay code trong ngu canh script cua LM) ----
local function fwrite(path, data)
  local f = io.open(path, 'wb')
  if not f then return false end
  f:write(data) f:close()
  return true
end

local function fread(path)
  local f = io.open(path, 'rb')
  if not f then return nil end
  local d = f:read('*a') f:close()
  return d
end

local function sleep(s)
  if pcall(os.sleep, s) then return end
  local ok, socket = pcall(require, 'socket')
  if ok and socket and socket.sleep then socket.sleep(s) end
end

WRITE.run = true
function A.run()
  if not grp.find(AGENT) then return fail('chua co agent (' .. AGENT .. '): chay lai install.lua ban moi') end
  local code = getvar('code') or ''
  local args = json.pdecode(getvar('args') or '') or {}
  math.randomseed(os.time() + math.floor((os.clock() * 1000000) % 100000))
  local id = (os.time() % 100000) * 10000 + math.random(0, 9999)
  local jf = '/tmp/lm5mcp-job-' .. id .. '.json'
  local rf = '/tmp/lm5mcp-res-' .. id .. '.json'
  if not fwrite(jf, json.encode({ code = code, args = args })) then return fail('khong ghi duoc ' .. jf) end
  grp.write(AGENT, id)
  local timeout = math.min(num(getvar('timeout')) or 25, 55)
  local t0 = os.time()
  while os.time() - t0 <= timeout do
    sleep(0.1)
    local raw = fread(rf)
    if raw and #raw > 0 then
      os.remove(rf)
      local r = json.pdecode(raw)
      if type(r) ~= 'table' then return fail('ket qua agent khong doc duoc') end
      return r
    end
  end
  os.remove(jf)
  return fail('agent khong tra loi sau ' .. timeout .. ' giay (script agent co dang bat khong?)')
end

-- ---- log ----
function A.logs()
  local n = math.floor(math.min(num(getvar('limit')) or 50, 1000))
  local tbl = (getvar('table') == 'errors') and 'errors' or 'logs'
  local okq, rows = pcall(db.getall, db, 'SELECT * FROM ' .. tbl .. ' ORDER BY id DESC LIMIT ' .. n)
  if not okq then return fail(rows) end
  return { ok = true, table = tbl, rows = rows }
end

-- ============ dieu phoi ============
local function main()
  if getvar('token') ~= TOKEN then return fail('unauthorized') end
  local action = getvar('action') or ''
  local fn = A[action]
  if not fn then return fail('action khong hop le: ' .. action) end
  if WRITE[action] and READ_ONLY then return fail('LM dang o che do chi doc (READ_ONLY)') end
  return fn()
end

local okm, result = pcall(main)
if not okm then result = fail(result) end
print(json.encode(result))
?>
