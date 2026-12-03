#!/usr/bin/env python3
# LM5-MCP-PA - Copyright © 2026 Nguyễn Phương Anh - Sebeno
# Giay phep: GPLv3 kem Dieu khoan bo sung (xem LICENSE va ADDITIONAL-TERMS.md).
# Bat buoc giu nguyen dong ban quyen nay khi sao chep, sua doi hay bien dich lai.
"""LM5-MCP-PA - MCP server cho LogicMachine 5.

Khong can cai thu vien ngoai: chi dung thu vien chuan cua Python (>= 3.8).
Noi chuyen voi cong /user/lm5-mcp.lp tren LM (cai bang install.lua).

Cau hinh (uu tien bien moi truong, sau do config.json canh file nay):
  LM_URL, LM_TOKEN, LM_USERNAME, LM_PASSWORD,
  LM_READ_ONLY (true/false), LM_ALLOW_BUS_WRITE (true/false),
  LM_DATA_DIR (thu muc luu backup + nhat ky), LM_VERIFY_SSL, LM_TIMEOUT
"""
import base64
import datetime
import json
import os
import re
import ssl
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

SERVER_NAME = "LM5-MCP-PA"
SERVER_VERSION = "0.3.6"
COPYRIGHT = "Copyright © 2026 Nguyễn Phương Anh - Sebeno"
LICENSE_NAME = "GPLv3 + Dieu khoan bo sung (giu nguyen dong ban quyen)"
LP_PATH = "/user/lm5-mcp.lp"
HERE = os.path.dirname(os.path.abspath(__file__))


# ----------------------------------------------------------------- cau hinh
def _truthy(v, default=False):
    if v is None or v == "" or str(v).startswith("${"):
        return default
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def load_config():
    cfg = {}
    for p in (os.path.join(HERE, "config.json"), os.path.join(os.path.dirname(HERE), "config.json")):
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                cfg.update(json.load(f))
            break

    def pick(env, key, default=None):
        v = os.environ.get(env)
        if v is not None and v != "" and not v.startswith("${"):
            return v
        return cfg.get(key, default)

    url = (pick("LM_URL", "lm_url", "") or "").strip().rstrip("/")
    if url and not re.match(r"^https?://", url):
        url = "http://" + url
    data_dir = pick("LM_DATA_DIR", "data_dir") or os.path.join(os.path.expanduser("~"), "Documents", "LM5-MCP-PA")
    return {
        "url": url,
        "token": (pick("LM_TOKEN", "token", "") or "").strip(),
        "username": pick("LM_USERNAME", "username", "") or "",
        "password": pick("LM_PASSWORD", "password", "") or "",
        "read_only": _truthy(pick("LM_READ_ONLY", "read_only"), False),
        "allow_bus_write": _truthy(pick("LM_ALLOW_BUS_WRITE", "allow_bus_write"), True),
        "verify_ssl": _truthy(pick("LM_VERIFY_SSL", "verify_ssl"), False),
        "timeout": float(pick("LM_TIMEOUT", "timeout", 20) or 20),
        "data_dir": data_dir,
        "lm_name": (pick("LM_NAME", "lm_name", "") or "").strip(),
    }


CFG = load_config()
BASE = {k: CFG[k] for k in ("url", "token", "username", "password")}   # LM trong cau hinh extension
DEFAULT_NAME = CFG["lm_name"] or "mac-dinh"
ACTIVE = {"name": DEFAULT_NAME}


def say(msg):
    """Ghi ra View logs cua extension (stderr)."""
    try:
        sys.stderr.write(f"[LM5-MCP-PA {datetime.datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        sys.stderr.flush()
    except Exception:
        pass


def _lms_path():
    return os.path.join(CFG["data_dir"], "danh-sach-lm.json")


def _load_lms():
    try:
        with open(_lms_path(), encoding="utf-8") as f:
            d = json.load(f)
        d.setdefault("lms", {})
        return d
    except (OSError, ValueError):
        return {"current": None, "lms": {}}


def _save_lms(d):
    os.makedirs(CFG["data_dir"], exist_ok=True)
    with open(_lms_path(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def _norm_url(url):
    url = (url or "").strip().rstrip("/")
    if url and not re.match(r"^https?://", url):
        url = "http://" + url
    return url


def _apply_profile(name):
    if name in (None, "", "mac-dinh", DEFAULT_NAME):
        CFG.update(BASE)
        ACTIVE["name"] = DEFAULT_NAME
        return
    d = _load_lms()
    p = d["lms"].get(name)
    if not p:
        raise LMError(f"Khong co LM ten '{name}' trong danh sach")
    CFG.update({"url": _norm_url(p.get("url")), "token": p.get("token", ""),
                "username": p.get("username", ""), "password": p.get("password", "")})
    ACTIVE["name"] = name


def _base_sig():
    import hashlib
    return hashlib.sha256((BASE["url"] + "|" + BASE["token"]).encode()).hexdigest()[:16] if BASE["url"] else ""


def _report(prefix="Khoi dong"):
    d = _load_lms()
    names = []
    if BASE["url"]:
        names.append(f"{DEFAULT_NAME} ({BASE['url']}, cau hinh Settings)")
    for n, p in sorted(d["lms"].items()):
        names.append(f"{n} ({_norm_url(p.get('url'))})")
    say(f"{prefix}. DANG KET NOI: {ACTIVE['name']} ({CFG['url'] or 'chua co dia chi'})")
    say("Danh sach LM: " + ("; ".join(names) if names else "(trong - them LM bang cach noi voi Claude)"))
    # file trang thai de nguoi dung mo xem nhanh
    try:
        os.makedirs(CFG["data_dir"], exist_ok=True)
        lines = [
            "LM5-MCP-PA - TRANG THAI KET NOI   (" + COPYRIGHT + ")",
            "Cap nhat luc: " + datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S") + "  (" + prefix + ")",
            "",
            "DANG KET NOI:  " + ACTIVE["name"] + "   " + (CFG["url"] or "(chua co dia chi)"),
            "",
            "DANH SACH LM CO THE CHUYEN:",
        ]
        lines += ["  - " + n + (" <== dang dung" if n.split(" (")[0] == ACTIVE["name"] else "") for n in names] or ["  (trong)"]
        lines += ["", "Chuyen LM: noi voi Claude 'chuyen sang LM <ten>'. Them LM: 'them LM <ten>, IP ..., token ...'."]
        with open(os.path.join(CFG["data_dir"], "DANG-KET-NOI.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except OSError:
        pass


try:
    _d = _load_lms()
    _cur = _d.get("current")
    # nguoi dung vua doi LM trong Settings -> uu tien LM trong Settings
    if BASE["url"] and _d.get("base_sig") != _base_sig():
        _cur = None
        _d["base_sig"] = _base_sig()
        _d["current"] = None
        try:
            _save_lms(_d)
        except OSError:
            pass
    if not _cur and not BASE["url"] and _d["lms"]:
        _cur = sorted(_d["lms"])[0]
    _apply_profile(_cur)
except Exception:
    _apply_profile(None)


class LMError(Exception):
    pass


# ----------------------------------------------------------------- goi LM
def lm_call(action, **params):
    if not CFG["url"]:
        raise LMError("Chua chon LM nao. Them LM: lm_add_lm (ten, IP, token in trong Logs LM sau khi chay install.lua), "
                      "hoac chon LM da luu: lm_switch_lm. Xem danh sach: lm_list_lms")
    if not CFG["token"]:
        raise LMError("Thieu token cho LM nay. Token in ra trong Logs cua LM sau khi chay install.lua")
    url = CFG["url"] + LP_PATH
    data = {"token": CFG["token"], "action": action}
    for k, v in params.items():
        if v is None:
            continue
        if isinstance(v, bool):
            v = "1" if v else "0"
        data[k] = str(v)
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded; charset=utf-8")
    if CFG["username"]:
        cred = base64.b64encode(f"{CFG['username']}:{CFG['password']}".encode()).decode()
        req.add_header("Authorization", "Basic " + cred)
    ctx = None
    if url.startswith("https://") and not CFG["verify_ssl"]:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(req, timeout=CFG["timeout"], context=ctx) as r:
            text = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise LMError("LM tra ve 401: thu muc /user/ dang bat mat khau. Nhap username/password LM khi cau hinh.")
        if e.code == 404:
            raise LMError(f"Khong thay {url}. Da chay install.lua tren LM chua?")
        raise LMError(f"LM tra ve loi HTTP {e.code}")
    except (urllib.error.URLError, OSError) as e:
        raise LMError(f"Khong ket noi duoc LM ({CFG['url']}): {getattr(e, 'reason', e)}")
    res = None
    stripped = text.lstrip()
    if stripped.startswith("{"):
        try:
            res = json.loads(stripped)
        except ValueError:
            res = None
    if res is None:
        low = text[:400].lower()
        if "<html" in low or "<!doctype" in low:
            raise LMError("LM doi dang nhap (thu muc /user/ bat mat khau): can nhap user/mat khau LM cho LM nay.")
        start = text.find("{")
        if start < 0:
            raise LMError("LM tra ve khong phai JSON: " + text[:300])
        try:
            res = json.loads(text[start:])
        except ValueError:
            raise LMError("LM tra ve JSON loi: " + text[:300])
    if not res.get("ok") and res.get("error"):
        if res["error"] == "unauthorized":
            raise LMError("Sai token. Kiem tra token trong Logs cua LM (chay lai install.lua neu can).")
        raise LMError("LM bao loi: " + str(res["error"]))
    return res


# ----------------------------------------------------------------- tien ich
def _ts():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def _safe(name):
    return re.sub(r'[\\/:*?"<>|]+', "_", str(name or "noname")).strip()[:80]


def _ensure(sub=""):
    root = CFG["data_dir"] if ACTIVE["name"] == "mac-dinh" else os.path.join(CFG["data_dir"], "lm", _safe(ACTIVE["name"]))
    p = os.path.join(root, sub) if sub else root
    os.makedirs(p, exist_ok=True)
    return p


def backup_text(kind, name, text, ext="lua"):
    path = os.path.join(_ensure("backups"), f"{_ts()}_{kind}_{_safe(name)}.{ext}")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text if isinstance(text, str) else json.dumps(text, ensure_ascii=False, indent=2))
    return path


def audit(tool, args, ok, note=""):
    try:
        short = {k: (v[:200] + "...") if isinstance(v, str) and len(v) > 200 else v for k, v in args.items()}
        line = json.dumps({"time": datetime.datetime.now().isoformat(timespec="seconds"), "lm": ACTIVE["name"], "tool": tool,
                           "args": short, "ok": ok, "note": note}, ensure_ascii=False)
        with open(os.path.join(_ensure(), "nhat-ky.jsonl"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def need_write():
    if CFG["read_only"]:
        raise LMError("Dang o che do CHI DOC (read_only). Tat read_only trong cau hinh extension de cho phep ghi.")


def _match(obj, keys, q):
    hay = " ".join(str(obj.get(k) or "") for k in keys).lower()
    return all(t in hay for t in q.lower().split())


# ----------------------------------------------------------------- cac tool
TOOLS = {}


def tool(name, description, props=None, required=None, write=False, destructive=False):
    def deco(fn):
        TOOLS[name] = {
            "fn": fn, "write": write,
            "schema": {
                "name": name, "description": description,
                "inputSchema": {"type": "object", "properties": props or {}, "required": required or []},
                "annotations": {"readOnlyHint": not write, "destructiveHint": destructive},
            },
        }
        return fn
    return deco


S = {"type": "string"}
I = {"type": "integer"}
B = {"type": "boolean"}


# ------------------------------------------------- doc ket qua de hieu hon
# ten kieu du lieu de doc (theo so datatype cua LM / so DPT KNX)
_DT = {
    1: "1 bit (bool)", 2: "2 bit", 3: "4 bit", 5: "uint8 (0-255)",
    5001: "scale (0-100%)", 5003: "goc (0-360)", 6: "int8", 7: "uint16",
    8: "int16", 9: "float16", 9001: "nhiet do (C)", 9004: "do sang (lux)",
    9005: "toc do gio (m/s)", 10: "gio (time)", 11: "ngay (date)",
    12: "uint32", 13: "int32", 14: "float32", 16: "chuoi (string)",
    17: "scene", 232: "mau RGB",
}


def _dt_name(dt):
    if dt is None:
        return None
    try:
        dt = int(dt)
    except (TypeError, ValueError):
        return str(dt)
    if dt in _DT:
        return _DT[dt]
    if 1000 <= dt < 2000:
        return "1 bit (bool)"
    if 5000 <= dt < 6000:
        return "8 bit / scale"
    if 9000 <= dt < 10000:
        return "float16"
    if 14000 <= dt < 15000:
        return "float32"
    return "dt " + str(dt)


def _is_bool_dt(dt):
    try:
        dt = int(dt)
    except (TypeError, ValueError):
        return False
    return dt == 1 or (1000 <= dt < 2000)


def _enrich_obj(o):
    """Them 'kieu' (ten kieu du lieu) va 'trang_thai' Bat/Tat cho object de AI doc de hieu."""
    if not isinstance(o, dict):
        return o
    dt = o.get("datatype")
    name = _dt_name(dt)
    if name is not None:
        o["kieu"] = name
    if _is_bool_dt(dt):
        v = o.get("value")
        if v is True or v == 1 or v == "1":
            o["trang_thai"] = "Bat (1)"
        elif v is False or v == 0 or v == "0":
            o["trang_thai"] = "Tat (0)"
    return o


@tool("lm_info", "Kiem tra ket noi va xem thong tin LogicMachine: phien ban cong, firmware, uptime, che do chi doc.")
def t_info(a):
    r = lm_call("info")
    r["lm_dang_dung"] = ACTIVE["name"]
    r["url"] = CFG["url"]
    r["copyright"] = COPYRIGHT
    r["license"] = LICENSE_NAME
    r["mcp"] = {"version": SERVER_VERSION, "read_only": CFG["read_only"],
                "allow_bus_write": CFG["allow_bus_write"], "data_dir": CFG["data_dir"]}
    return r


def _count(table, where=""):
    try:
        rows = lm_call("db_query", sql=f"SELECT COUNT(*) AS n FROM {table}{where}", max_rows=1).get("rows", [])
        return rows[0]["n"] if rows else 0
    except LMError:
        return None


@tool("lm_context",
      "Boi canh nhanh cua LM dang ket noi: ten cong trinh, firmware, so luong object/script/scene/lich/Modbus/giao dien, "
      "va cac nhom dia chi chinh (main group) kem so object. Nen goi dau phien de nam tong quan truoc khi thao tac.")
def t_context(a):
    info = lm_call("info")
    so_luong = {
        "object": _count("objects"),
        "script": _count("scripting"),
        "script_dang_bat": _count("scripting", " WHERE active=1"),
        "scene": _count("scenes"),
        "lich": _count("schedulers"),
        "modbus_thiet_bi": _count("modbus_devices"),
        "giao_dien_cu_plan": _count("visfloors"),
    }
    try:
        groups = lm_call("db_query",
                         sql="SELECT (id/2048) AS nhom, COUNT(*) AS so_object FROM objects GROUP BY nhom ORDER BY nhom",
                         max_rows=64).get("rows", [])
    except LMError:
        groups = None
    return {
        "lm_dang_dung": ACTIVE["name"],
        "url": CFG["url"],
        "hostname": info.get("hostname"),
        "firmware": info.get("firmware"),
        "che_do": {"read_only": CFG["read_only"], "allow_bus_write": CFG["allow_bus_write"]},
        "so_luong": so_luong,
        "nhom_dia_chi_chinh": groups,
        "goi_y": "Tim thiet bi cu the bang lm_find_objects (theo ten hoac dia chi). Chua chac dung tool nao: lm_huong_dan.",
    }


@tool("lm_huong_dan",
      "Goi y nen dung tool nao cho tung viec tren LM (doc, dieu khien, script, scene, lich, Modbus, giao dien, nhieu LM). "
      "Goi khi chua chac chon tool.")
def t_guide(a):
    return {
        "nam_boi_canh": "lm_context (tong quan), lm_info (ket noi/firmware), lm_find_objects (tim object theo ten/dia chi)",
        "doc_gia_tri": "lm_read (1 object, kem ten+trang thai), lm_get_object (chi tiet object)",
        "dieu_khien_bat_tat": "lm_write (gui gia tri xuong bus - tac dong thiet bi that; chi khi nguoi dung yeu cau)",
        "script": "lm_list_scripts, lm_get_script, lm_create_script (mac dinh tat), lm_update_script, lm_set_script_active, lm_delete_script",
        "scene": "lm_list_scenes, lm_get_scene, lm_save_scene, lm_run_scene (chay that), lm_delete_scene",
        "lich_hen_gio": "lm_list_schedulers, lm_get_scheduler, lm_save_scheduler, lm_save_scheduler_event, lm_delete_scheduler_event, lm_delete_scheduler",
        "modbus": "lm_modbus_list, lm_modbus_get_device, lm_modbus_save_profile, lm_modbus_save_device, lm_modbus_link, lm_modbus_errors, lm_modbus_delete_*",
        "giao_dien_cu": "lm_vis_tree, lm_vis_get_plan, lm_vis_copy_plan, lm_vis_remap_plan, lm_vis_delete_plan",
        "giao_dien_visu_moi": "lm_visu_tree, lm_visu_get_plan, lm_visu_copy_plan, lm_visu_remap_plan, lm_visu_delete_plan",
        "object": "lm_save_object (tao/sua), lm_delete_object, lm_object_usage (xem object dung o dau truoc khi xoa)",
        "co_so_du_lieu": "lm_db_tables, lm_db_query (chi doc), lm_run_lua (chay Lua - manh nhung can than)",
        "nhieu_lm": "lm_list_lms, lm_switch_lm, lm_add_lm, lm_remove_lm - luon noi ro dang thao tac LM nao",
        "luu_y": "Truoc khi sua/xoa: doc va cho nguoi dung xem. Viec nhieu buoc (viet script, doi dia chi hang loat, copy giao dien) nen dung model manh.",
    }


@tool("lm_find_objects",
      "Tim object/group address tren LM theo tu khoa (khop dia chi, ten, tag, ghi chu; nhieu tu = phai khop het). "
      "query rong = tat ca. Tra ve address, name, datatype, value, units, tags.",
      {"query": S, "limit": I})
def t_find(a):
    objs = _objects()
    q = (a.get("query") or "").strip()
    if q:
        objs = [o for o in objs if _match(o, ("address", "name", "tags", "comment"), q)]
    lim = int(a.get("limit") or 300)
    objs = [_enrich_obj(dict(o)) for o in objs[:lim]]
    return {"count": len(objs), "objects": objs}


@tool("lm_get_object", "Xem chi tiet mot object theo dia chi nhom (vd 32/1/1) hoac ten.", {"address": S}, ["address"])
def t_get_obj(a):
    return _enrich_obj(lm_call("object_get", address=a["address"])["object"])


@tool("lm_read",
      "Doc gia tri hien tai cua object; kem ten, kieu du lieu, don vi va trang thai Bat/Tat neu la bool.",
      {"address": S}, ["address"])
def t_read(a):
    addr = a["address"]
    live = lm_call("read", address=addr)
    out = {"address": live.get("address", addr), "value": live.get("value"), "ok": live.get("ok", True)}
    meta = None
    try:
        for o in _objects():
            if o.get("address") == addr or o.get("name") == addr:
                meta = o
                break
    except LMError:
        meta = None
    if meta:
        m = dict(meta)
        m["value"] = out["value"]
        _enrich_obj(m)
        out["name"] = meta.get("name")
        if meta.get("units"):
            out["units"] = meta["units"]
        if m.get("kieu"):
            out["kieu"] = m["kieu"]
        if "trang_thai" in m:
            out["trang_thai"] = m["trang_thai"]
    else:
        v = out["value"]
        if v is True or v is False:
            out["trang_thai"] = "Bat (1)" if v else "Tat (0)"
    return out


@tool("lm_write",
      "Gui gia tri xuong bus KNX qua LM (tac dong thiet bi THAT). value la JSON: true/false, so (vd 50), chuoi (\"abc\"). "
      "only_if_changed=true thi chi gui khi khac gia tri hien tai. Chi dung khi nguoi dung yeu cau.",
      {"address": S, "value": S, "only_if_changed": B}, ["address", "value"], write=True)
def t_write(a):
    need_write()
    if not CFG["allow_bus_write"]:
        raise LMError("Ghi xuong bus dang bi tat (allow_bus_write=false).")
    return lm_call("write", address=a["address"], value=a["value"],
                   mode="checkwrite" if a.get("only_if_changed") else "write")


_READ_MANY_LUA = """
local out = {}
for _, a in ipairs(args.addresses or {}) do
  local o = grp.find(a)
  if o then
    out[#out + 1] = {address = a, name = o.name, value = o.value, datatype = o.datatype, units = o.units}
  else
    out[#out + 1] = {address = a, error = "khong thay object"}
  end
end
return out
"""

_WRITE_MANY_LUA = """
local out = {}
for _, it in ipairs(args.items or {}) do
  local ok, err = pcall(function() grp.write(it.address, it.value) end)
  out[#out + 1] = {address = it.address, value = it.value, ok = ok, error = (not ok) and tostring(err) or nil}
end
return out
"""


@tool("lm_read_many",
      "Doc gia tri nhieu object trong MOT lan goi (nhanh hon goi lm_read tung cai). addresses = danh sach dia chi/ten. "
      "Moi object tra ve ten, gia tri, kieu, trang thai Bat/Tat neu la bool.",
      {"addresses": {"type": "array", "items": {"type": "string"}}}, ["addresses"])
def t_read_many(a):
    addrs = a.get("addresses") or []
    if not addrs:
        raise LMError("addresses rong")
    res, _ = run_lua(_READ_MANY_LUA, {"addresses": addrs})
    rows = res if isinstance(res, list) else []
    for r in rows:
        if isinstance(r, dict) and "datatype" in r:
            _enrich_obj(r)
    return {"count": len(rows), "objects": rows}


@tool("lm_write_many",
      "Gui gia tri xuong bus KNX cho NHIEU object trong mot lan goi (tac dong thiet bi THAT). "
      "items = [{address: '1/1/1', value: true}, {address: '1/2/2', value: 50}]. value: true/false, so, chuoi. "
      "Chi dung khi nguoi dung yeu cau.",
      {"items": {"type": "array", "items": {"type": "object"}}}, ["items"], write=True)
def t_write_many(a):
    need_write()
    if not CFG["allow_bus_write"]:
        raise LMError("Ghi xuong bus dang bi tat (allow_bus_write=false).")
    items = a.get("items") or []
    if not items:
        raise LMError("items rong")
    for it in items:
        if not isinstance(it, dict) or "address" not in it or "value" not in it:
            raise LMError("moi item can co 'address' va 'value'")
    res, _ = run_lua(_WRITE_MANY_LUA, {"items": items})
    rows = res if isinstance(res, list) else []
    return {"count": len(rows), "ket_qua": rows, "ok": all(r.get("ok") for r in rows) if rows else False}


@tool("lm_save_object",
      "Tao object moi hoac sua object co san tren LM (ten, kieu du lieu, don vi, ghi chu, tag). "
      "datatype dung ten cua LM: bool (1bit), bit2, bit4, uint8, scale (0-100%), angle, int8, uint16, int16, "
      "float16, time, date, uint32, int32, float32, string, rgb... Object moi bat buoc co datatype. "
      "tags cach nhau bang dau phay (thay toan bo tag cu).",
      {"address": S, "datatype": S, "name": S, "units": S, "comment": S, "tags": S}, ["address"], write=True)
def t_save_obj(a):
    need_write()
    try:
        old = lm_call("object_get", address=a["address"]).get("object")
        backup_text("object", a["address"], old, "json")
    except LMError:
        old = None
    r = lm_call("object_save", **{k: a.get(k) for k in ("address", "datatype", "name", "units", "comment", "tags")})
    _cache_clear()
    return r


@tool("lm_delete_object", "Xoa object khoi LM (khong anh huong thiet bi KNX). Tu sao luu thong tin object truoc khi xoa.",
      {"address": S}, ["address"], write=True, destructive=True)
def t_del_obj(a):
    need_write()
    old = lm_call("object_get", address=a["address"]).get("object")
    path = backup_text("object", a["address"], old, "json")
    r = lm_call("object_delete", address=a["address"])
    _cache_clear()
    r["backup"] = path
    return r


@tool("lm_list_scripts",
      "Liet ke script tren LM (id, ten, loai event/resident/scheduled, params = dia chi/chu ky/lich, active, category). "
      "Loc theo tu khoa va loai.", {"query": S, "type": S})
def t_list_scripts(a):
    rows = lm_call("scripts").get("scripts", [])
    if a.get("query"):
        rows = [r for r in rows if _match(r, ("name", "description", "params", "category"), a["query"])]
    if a.get("type"):
        rows = [r for r in rows if r.get("type") == a["type"]]
    return {"count": len(rows), "scripts": rows}


@tool("lm_get_script", "Lay day du mot script (kem code) theo id hoac ten.", {"id": I, "name": S})
def t_get_script(a):
    return lm_call("script_get", id=a.get("id") or None, name=a.get("name") or None)["script"]


@tool("lm_update_script",
      "Thay toan bo code cua script co san. Tu sao luu code cu truoc khi ghi. "
      "Nen doc script truoc va cho nguoi dung xem thay doi.", {"id": I, "code": S}, ["id", "code"], write=True)
def t_update_script(a):
    need_write()
    cur = lm_call("script_get", id=a["id"])["script"]
    path = backup_text("script", f"{cur.get('id')}_{cur.get('name')}", cur.get("script") or "")
    r = lm_call("script_update", id=a["id"], script=a["code"])
    r["backup"] = path
    return r


@tool("lm_create_script",
      "Tao script moi. type: event (params = dia chi nhom hoac tag kich hoat), resident (params = thoi gian nghi 0-60 giay), "
      "scheduled (params = lich kieu CRON, vd '0 6 * * 1-5'). Mac dinh TAT (active=false) de nguoi dung kiem tra truoc.",
      {"name": S, "code": S, "type": S, "params": S, "active": B, "run_on_read": B, "category": S, "description": S},
      ["name", "code", "type", "params"], write=True)
def t_create_script(a):
    need_write()
    return lm_call("script_create", name=a["name"], script=a["code"], type=a["type"], params=a["params"],
                   active=bool(a.get("active")), subparams=1 if a.get("run_on_read") else 0,
                   category=a.get("category") or "", description=a.get("description") or "")


@tool("lm_delete_script", "Xoa script khoi LM. Tu sao luu code truoc khi xoa.", {"id": I}, ["id"],
      write=True, destructive=True)
def t_delete_script(a):
    need_write()
    cur = lm_call("script_get", id=a["id"])["script"]
    path = backup_text("script", f"{cur.get('id')}_{cur.get('name')}", cur.get("script") or "")
    r = lm_call("script_delete", id=a["id"])
    r["backup"] = path
    return r


@tool("lm_set_script_active", "Bat (active=true) hoac tat script theo id.", {"id": I, "active": B}, ["id", "active"],
      write=True)
def t_active(a):
    need_write()
    return lm_call("script_active", id=a["id"], active=bool(a["active"]))


@tool("lm_logs", "Doc log moi nhat cua LM (lenh log() trong script). errors=true de doc bang loi script.",
      {"limit": I, "errors": B})
def t_logs(a):
    return lm_call("logs", limit=a.get("limit") or 50, table="errors" if a.get("errors") else "logs")


@tool("lm_backup_all_scripts", "Tai toan bo script tren LM ve may tinh (moi script 1 file .lua) de luu tru hoac doi chieu.")
def t_backup_all(a):
    folder = _ensure(os.path.join("scripts", _ts()))
    rows = lm_call("scripts").get("scripts", [])
    for r in rows:
        full = lm_call("script_get", id=r["id"])["script"]
        fn = f"{r.get('type')}_{r['id']}_{_safe(r.get('name'))}.lua"
        with open(os.path.join(folder, fn), "w", encoding="utf-8", newline="\n") as f:
            f.write(full.get("script") or "")
    return {"folder": folder, "count": len(rows)}


@tool("lm_db_tables", "Liet ke cac bang trong CSDL SQLite cua LM kem cau truc (chi doc). Dung de tim hieu cach LM luu du lieu.")
def t_db_tables(a):
    return lm_call("db_tables")


@tool("lm_db_query",
      "Chay 1 cau SELECT/WITH/PRAGMA chi doc tren CSDL cua LM (vd SELECT * FROM scenes). Toi da max_rows dong (mac dinh 500). "
      "Luu y: dia chi nhom trong DB o dang so: X/Y/Z = X*2048 + Y*256 + Z.",
      {"sql": S, "max_rows": I}, ["sql"])
def t_db_query(a):
    return lm_call("db_query", sql=a["sql"], max_rows=a.get("max_rows") or 500)



# ----------------------------------------------------------------- 0.2.2: agent, scene, lich, giao dien
def ga2id(addr):
    m = re.match(r"^\s*(\d+)/(\d+)/(\d+)\s*$", str(addr))
    if not m:
        raise LMError(f"Dia chi nhom khong hop le: {addr} (dang X/Y/Z)")
    a, b, c = map(int, m.groups())
    return a * 2048 + b * 256 + c


def id2ga(i):
    try:
        i = int(i)
    except (TypeError, ValueError):
        return None
    if i <= 0:
        return None
    return f"{i // 2048}/{(i // 256) % 8}/{i % 256}"


def q(sql, max_rows=5000):
    return lm_call("db_query", sql=sql, max_rows=max_rows).get("rows", [])


# bo nho dem danh sach object (giam tai: nha 400-900 object khong phai keo ca cuc moi lan tim/doc)
_OBJ_CACHE = {"ts": 0.0, "lm": None, "objs": []}


def _objects(ttl=15):
    now = time.time()
    c = _OBJ_CACHE
    if c["lm"] == ACTIVE["name"] and c["objs"] and (now - c["ts"]) < ttl:
        return c["objs"]
    objs = lm_call("objects").get("objects", [])
    c.update(ts=now, lm=ACTIVE["name"], objs=objs)
    return objs


def _cache_clear():
    _OBJ_CACHE.update(ts=0.0, lm=None, objs=[])


def run_lua(code, args=None, timeout=25):
    # bo cac gia tri None: json null trong Lua la gia tri "co" (truthy), de lai se lam sai logic
    args = {k: v for k, v in (args or {}).items() if v is not None}
    r = lm_call("run", code=code, args=json.dumps(args, ensure_ascii=False), timeout=timeout)
    if not r.get("ok"):
        raise LMError("Loi khi chay tren LM: " + str(r.get("error")))
    return r.get("result"), r.get("out") or []


def _sqlnum(v):
    return str(int(v))


def _sqlstr(v):
    return "'" + str(v).replace("'", "''") + "'"


@tool("lm_run_lua",
      "Chay mot doan Lua trong ngu canh script cua LM (co grp, db, storage, lmscenes, require('webrequest')...). "
      "Bien args = tham so (JSON), out(...) de in ket qua phu, 'return x' de tra ve. Dung cho viec chua co tool rieng. "
      "Tac dong that len LM: chi dung khi can va noi ro cho nguoi dung.",
      {"code": S, "args_json": S, "timeout": I}, ["code"], write=True, destructive=True)
def t_run_lua(a):
    need_write()
    if not CFG["allow_bus_write"]:
        raise LMError("Dang tat ghi xuong bus (allow_bus_write=false): lm_run_lua bi chan vi Lua co the ghi ra bus.")
    args = json.loads(a["args_json"]) if a.get("args_json") else {}
    res, out = run_lua(a["code"], args, a.get("timeout") or 25)
    return {"result": res, "out": out}


@tool("lm_object_usage",
      "Xem mot object (dia chi nhom) dang duoc dung o dau tren LM: script (kich hoat hoac trong code), scene, lich, giao dien. "
      "Nen goi truoc khi xoa hay doi dia chi.", {"address": S}, ["address"])
def t_usage(a):
    addr = a["address"].strip()
    oid = ga2id(addr)
    like = _sqlstr("%'" + addr + "'%") + " OR script LIKE " + _sqlstr('%"' + addr + '"%')
    res = {"address": addr}
    res["scripts"] = q(f"SELECT id, name, type, params, active FROM scripting WHERE params = {_sqlstr(addr)} "
                       f"OR script LIKE {like}")
    res["scenes_trigger"] = q(f"SELECT id, name FROM scenes WHERE trig_object = {oid}")
    res["scenes_item"] = q(f"SELECT s.id, s.name, q.value FROM scene_sequence q JOIN scenes s ON s.id = q.scene "
                           f"WHERE q.object = {oid} OR q.statusobject = {oid}")
    res["schedulers"] = q(f"SELECT id, name FROM schedulers WHERE object = {oid} OR controlobject = {oid}")
    res["vis"] = q(f"SELECT v.id, v.floor, f.name AS plan, v.name FROM visobjects v LEFT JOIN visfloors f ON f.id = v.floor "
                   f"WHERE v.type <> 2 AND (v.object = {oid} OR v.statusobject = {oid})")
    res["trends"] = q(f"SELECT id, name FROM trends WHERE object = {oid}")
    return res


# ---- giao dien (Visualization cu) ----
@tool("lm_vis_tree", "Liet ke cay giao dien Visualization: building va cac plan (id, ten, thu tu, an/hien Usermode/Touch).")
def t_vis_tree(a):
    b = q("SELECT id, name, parent, sortorder FROM visbuildings ORDER BY parent, sortorder")
    f = q("SELECT f.id, f.building, f.name, f.sortorder, f.usermode_param, f.touch_param, "
          "(SELECT COUNT(*) FROM visobjects v WHERE v.floor = f.id) AS elements FROM visfloors f ORDER BY f.building, f.sortorder")
    for x in b:
        x["plans"] = [p for p in f if p["building"] == x["id"]]
    return {"buildings": b}


@tool("lm_vis_get_plan", "Xem cac phan tu tren mot plan giao dien: ten, kieu, object dieu khien / trang thai (dia chi + ten), vi tri, an tren Touch.",
      {"plan_id": I}, ["plan_id"])
def t_vis_get(a):
    pid = _sqlnum(a["plan_id"])
    plan = q(f"SELECT * FROM visfloors WHERE id = {pid}")
    if not plan:
        raise LMError("Khong co plan id " + pid)
    rows = q(f"SELECT v.id, v.type, v.sortorder, v.name, v.object, v.statusobject, v.locx, v.locy, v.readonly, v.notouch, "
             f"o.name AS object_name, s.name AS status_name FROM visobjects v "
             f"LEFT JOIN objects o ON o.id = v.object LEFT JOIN objects s ON s.id = v.statusobject "
             f"WHERE v.floor = {pid} ORDER BY v.sortorder, v.id")
    for r in rows:
        if r.get("type") == 2:
            r["link_to_plan"] = r.get("object")
        else:
            r["address"] = id2ga(r.get("object"))
            r["status_address"] = id2ga(r.get("statusobject"))
    return {"plan": plan[0], "elements": rows}


COPY_PLAN_LUA = r"""
local src = db:getrow('SELECT * FROM visfloors WHERE id=?', args.plan_id)
if not src then error('khong co plan nguon ' .. tostring(args.plan_id)) end
local name = args.new_name or (src.name .. ' (copy)')
if db:getone('SELECT id FROM visfloors WHERE name=? AND building=?', name, src.building) then error('da co plan ten: ' .. name) end
local map = {}
for k, v in pairs(args.map or {}) do map[tonumber(k)] = tonumber(v) end
local building = args.building or src.building
local maxsort = tonumber(db:getone('SELECT MAX(sortorder) FROM visfloors WHERE building=?', building)) or 0
src.id = nil
src.name = name
src.building = building
src.sortorder = maxsort + 1
db:insert('visfloors', src)
local newid = db:getlastautoid()
local n, remapped = 0, 0
for _, it in ipairs(db:getall('SELECT * FROM visobjects WHERE floor=? ORDER BY id', args.plan_id)) do
  it.id = nil
  it.floor = newid
  if tonumber(it.type) ~= 2 then
    if map[tonumber(it.object)] then it.object = map[tonumber(it.object)] remapped = remapped + 1 end
    if map[tonumber(it.statusobject)] then it.statusobject = map[tonumber(it.statusobject)] end
  end
  db:insert('visobjects', it)
  n = n + 1
end
return { plan_id = newid, name = name, elements = n, remapped = remapped }
"""

REMAP_PLAN_LUA = r"""
local map = {}
for k, v in pairs(args.map or {}) do map[tonumber(k)] = tonumber(v) end
local n = 0
for _, it in ipairs(db:getall('SELECT * FROM visobjects WHERE floor=?', args.plan_id)) do
  if tonumber(it.type) ~= 2 then
    local upd = {}
    if map[tonumber(it.object)] then upd.object = map[tonumber(it.object)] end
    if map[tonumber(it.statusobject)] then upd.statusobject = map[tonumber(it.statusobject)] end
    if next(upd) then db:update('visobjects', upd, { id = it.id }) n = n + 1 end
  end
end
return { changed = n }
"""


def _addr_map(m):
    out = {}
    for k, v in (m or {}).items():
        out[str(ga2id(k))] = ga2id(v)
    return out


def _check_objects_exist(addrs):
    missing = []
    for ad in addrs:
        try:
            lm_call("object_get", address=ad)
        except LMError:
            missing.append(ad)
    if missing:
        raise LMError("Chua co object: " + ", ".join(missing) + " (tao bang lm_save_object truoc)")


@tool("lm_vis_copy_plan",
      "Chep mot plan giao dien thanh plan moi (cuoi danh sach). address_map: doi object khi chep, "
      "vd {\"2/3/0\": \"2/4/0\", \"3/3/2\": \"3/4/2\"} (ca object dieu khien lan trang thai). Object dich phai co san.",
      {"plan_id": I, "new_name": S, "address_map": {"type": "object"}, "building_id": I}, ["plan_id", "new_name"], write=True)
def t_vis_copy(a):
    need_write()
    amap = a.get("address_map") or {}
    _check_objects_exist(set(amap.values()))
    res, _ = run_lua(COPY_PLAN_LUA, {"plan_id": int(a["plan_id"]), "new_name": a["new_name"],
                                     "map": _addr_map(amap), "building": a.get("building_id")})
    res["note"] = "Bam F5 tren trang LM de thay plan moi"
    return res


@tool("lm_vis_remap_plan",
      "Doi object cho cac phan tu tren mot plan theo bang address_map {\"dia chi cu\": \"dia chi moi\"}. Tu sao luu plan truoc.",
      {"plan_id": I, "address_map": {"type": "object"}}, ["plan_id", "address_map"], write=True)
def t_vis_remap(a):
    need_write()
    amap = a.get("address_map") or {}
    _check_objects_exist(set(amap.values()))
    backup_text("plan", f"{a['plan_id']}", t_vis_get({"plan_id": a["plan_id"]}), "json")
    res, _ = run_lua(REMAP_PLAN_LUA, {"plan_id": int(a["plan_id"]), "map": _addr_map(amap)})
    return res


@tool("lm_vis_delete_plan", "Xoa mot plan giao dien va moi phan tu tren do (dung ham xoa cua LM). Tu sao luu plan truoc.",
      {"plan_id": I}, ["plan_id"], write=True, destructive=True)
def t_vis_delete(a):
    need_write()
    plan = t_vis_get({"plan_id": a["plan_id"]})
    path = backup_text("plan", f"{a['plan_id']}_{plan['plan'].get('name')}", plan, "json")
    code = r"""
local wr = require('webrequest')
local res, err = wr('buildings', 'delete', { data = { id = args.id, mode = 'floor' } })
return { left = tonumber(db:getone('SELECT COUNT(*) FROM visfloors WHERE id=?', args.id)),
         elements_left = tonumber(db:getone('SELECT COUNT(*) FROM visobjects WHERE floor=?', args.id)), err = err }
"""
    res, _ = run_lua(code, {"id": int(a["plan_id"])})
    res["ok"] = res.get("left") == 0 and res.get("elements_left") == 0
    res["backup"] = path
    return res


# ---- scene ----
def _scene_rows(where):
    rows = q("SELECT s.id, s.name, s.active, s.trig_object, s.trig_value, "
             "(SELECT COUNT(*) FROM scene_sequence q WHERE q.scene = s.id) AS items FROM scenes s " + where + " ORDER BY s.name")
    for r in rows:
        r["trigger_address"] = id2ga(r.pop("trig_object", None))
    return rows


@tool("lm_list_scenes", "Liet ke scene tren LM (id, ten, bat/tat, object kich hoat + gia tri, so object trong scene).", {"query": S})
def t_list_scenes(a):
    rows = _scene_rows("")
    if a.get("query"):
        rows = [r for r in rows if _match(r, ("name", "trigger_address"), a["query"])]
    return {"count": len(rows), "scenes": rows}


@tool("lm_get_scene", "Xem chi tiet mot scene: danh sach object, gia tri, do tre, co gui bus hay khong.", {"id": I, "name": S})
def t_get_scene(a):
    if a.get("id"):
        rows = _scene_rows(f"WHERE s.id = {_sqlnum(a['id'])}")
    else:
        rows = _scene_rows(f"WHERE s.name = {_sqlstr(a.get('name') or '')}")
    if not rows:
        raise LMError("Khong tim thay scene")
    sc = rows[0]
    items = q(f"SELECT q.id, q.object, q.statusobject, q.value, q.delay, q.bus_write, q.sortorder, o.name AS object_name "
              f"FROM scene_sequence q LEFT JOIN objects o ON o.id = q.object WHERE q.scene = {sc['id']} ORDER BY q.sortorder")
    for it in items:
        it["address"] = id2ga(it.pop("object"))
        it["status_address"] = id2ga(it.pop("statusobject"))
        try:
            it["value"] = json.loads(it["value"])
        except (TypeError, ValueError):
            pass
    sc["items"] = items
    return sc


SAVE_SCENE_LUA = r"""
local function oid(addr)
  if not addr or addr == '' then return 0 end
  local o = grp.find(addr)
  if not o then error('khong co object ' .. addr) end
  return o.id
end
local id = tonumber(args.id)
local old = nil
if id then
  old = db:getrow('SELECT * FROM scenes WHERE id=?', id)
  if not old then error('khong co scene id ' .. id) end
end
-- Chi ghi truong nao duoc truyen vao. Sua scene co san (co id): truong bo trong giu nguyen gia tri cu
-- (truoc 0.3.6 bo trong trigger_address lam MAT object kich hoat, bo trong active lam BAT lai scene dang tat).
local data = {}
if args.name ~= nil then data.name = args.name end
if args.active ~= nil then data.active = args.active and 1 or 0 end
if args.trigger_address ~= nil then
  data.trig_object = oid(args.trigger_address)
  if data.trig_object == 0 then data.trig_value = nil end
end
if args.trigger_value ~= nil then
  if tonumber(data.trig_object or (old and old.trig_object) or 0) == 0 then
    error('trigger_value can object kich hoat: truyen kem trigger_address')
  end
  data.trig_value = tonumber(args.trigger_value)
end
local name = data.name or (old and old.name)
if not name or name == '' then error('thieu ten scene') end
local dupe = db:getone('SELECT id FROM scenes WHERE name=? AND id!=?', name, id or -1)
if dupe then error('da co scene ten: ' .. name) end
if id then
  if next(data) then db:update('scenes', data, { id = id }) end
  if args.trigger_address == '' then db:query('UPDATE scenes SET trig_value=NULL WHERE id=?', id) end
else
  if data.active == nil then data.active = 1 end
  if data.trig_object == nil then data.trig_object = 0 end
  data.tagcache = ''
  db:insert('scenes', data)
  id = db:getlastautoid()
end
if args.items then
  local rows = {}
  for i, it in ipairs(args.items) do
    rows[i] = { scene = id, object = oid(it.address), statusobject = oid(it.status_address),
      value = json.encode(it.value), sortorder = i,
      bus_write = (it.bus_write == false) and 0 or 1, delay = tonumber(it.delay) or 0 }
  end
  db:query('DELETE FROM scene_sequence WHERE scene=?', id)
  for _, r in ipairs(rows) do db:insert('scene_sequence', r) end
end
lmscenes.reload()
local sc = db:getrow('SELECT id, name, active, trig_object, trig_value FROM scenes WHERE id=?', id)
return { id = id, name = sc.name, active = tonumber(sc.active) == 1, trig_object = tonumber(sc.trig_object) or 0,
  trigger_value = tonumber(sc.trig_value),
  items = tonumber(db:getone('SELECT COUNT(*) FROM scene_sequence WHERE scene=?', id)) }
"""


@tool("lm_save_scene",
      "Tao scene moi (khong co id) hoac sua scene co san (co id). "
      "SUA scene: chi truyen truong muon doi, truong bo trong GIU NGUYEN (ten, bat/tat, object kich hoat, gia tri kich hoat, danh sach). "
      "items = danh sach [{\"address\": \"1/7/45\", \"value\": 80, \"delay\": 0, \"bus_write\": true}] - thay TOAN BO danh sach cu. "
      "trigger_address + trigger_value: object/gia tri kich hoat scene (vd '10/0/0' va 1); "
      "trigger_address = '' (chuoi rong) de BO object kich hoat. "
      "TAO moi: name bat buoc, active mac dinh true. value dung kieu cua object: true/false, so, chuoi. "
      "Ket qua tra ve trang thai scene sau khi ghi (ten, active, trigger_address, trigger_value, so object) de doi chieu.",
      {"name": S, "id": I, "active": B, "trigger_address": S, "trigger_value": I,
       "items": {"type": "array", "items": {"type": "object"}}}, [], write=True)
def t_save_scene(a):
    need_write()
    if a.get("id") is None and not (a.get("name") or "").strip():
        raise LMError("Tao scene moi can 'name' (sua scene co san thi truyen 'id').")
    if a.get("id") is not None:
        backup_text("scene", f"{a['id']}", t_get_scene({"id": a["id"]}), "json")
    args = {"id": a.get("id"), "name": a.get("name"), "active": a.get("active"),
            "trigger_address": a.get("trigger_address"), "trigger_value": a.get("trigger_value"),
            "items": a.get("items")}
    if args["trigger_address"] is not None:
        args["trigger_address"] = str(args["trigger_address"]).strip()
    res, _ = run_lua(SAVE_SCENE_LUA, args)
    if isinstance(res, dict) and "trig_object" in res:
        t = res.pop("trig_object")
        res["trigger_address"] = id2ga(t) if t else None
    return res


@tool("lm_delete_scene", "Xoa scene (dung ham xoa cua LM). Tu sao luu scene truoc.", {"id": I}, ["id"], write=True, destructive=True)
def t_delete_scene(a):
    need_write()
    sc = t_get_scene({"id": a["id"]})
    path = backup_text("scene", f"{a['id']}_{sc.get('name')}", sc, "json")
    code = r"""
local wr = require('webrequest')
wr('scenes', 'delete', { data = { id = args.id } })
pcall(lmscenes.reload)
return { left = tonumber(db:getone('SELECT COUNT(*) FROM scenes WHERE id=?', args.id)) }
"""
    res, _ = run_lua(code, {"id": int(a["id"])})
    res["ok"] = res.get("left") == 0
    res["backup"] = path
    return res


@tool("lm_run_scene", "Chay scene ngay (gui gia tri xuong cac object trong scene - tac dong thiet bi THAT).", {"id": I}, ["id"], write=True)
def t_run_scene(a):
    need_write()
    if not CFG["allow_bus_write"]:
        raise LMError("Ghi xuong bus dang bi tat (allow_bus_write=false).")
    res, _ = run_lua("lmscenes.run(args.id) return true", {"id": int(a["id"])})
    return {"ran": res}


# ---- lap lich ----
DAYS_NOTE = ("days: chuoi 7 ky tu 0/1 tu Thu 2 den Chu nhat, vd '1111100' = T2-T6 (mac dinh '1111111' = moi ngay); "
             "months: 12 ky tu; daysofmonth: 31 ky tu; dayweeknrs: 6 ky tu (tuan 1-5 + tuan cuoi).")


@tool("lm_list_schedulers", "Liet ke lich hen gio (scheduler): id, ten, object dieu khien, bat/tat, so su kien.", {"query": S})
def t_list_sch(a):
    rows = q("SELECT s.id, s.name, s.active, s.object, s.controlobject, s.category, "
             "(SELECT COUNT(*) FROM scheduler_events e WHERE e.scheduler = s.id) AS events FROM schedulers s ORDER BY s.sortorder")
    for r in rows:
        r["address"] = id2ga(r.pop("object"))
        r["control_address"] = id2ga(r.pop("controlobject"))
    if a.get("query"):
        rows = [r for r in rows if _match(r, ("name", "address", "category"), a["query"])]
    return {"count": len(rows), "schedulers": rows}


@tool("lm_get_scheduler", "Xem mot lich hen gio va tat ca su kien cua no (gio, ngay, gia tri).", {"id": I}, ["id"])
def t_get_sch(a):
    sid = _sqlnum(a["id"])
    rows = q(f"SELECT * FROM schedulers WHERE id = {sid}")
    if not rows:
        raise LMError("Khong co lich id " + sid)
    sch = rows[0]
    sch["address"] = id2ga(sch.get("object"))
    sch["control_address"] = id2ga(sch.get("controlobject"))
    sch["events"] = q(f"SELECT * FROM scheduler_events WHERE scheduler = {sid} ORDER BY start_hour, start_min")
    return sch


SAVE_SCH_LUA = r"""
local wr = require('webrequest')
local function oid(addr)
  if not addr or addr == '' then return 0 end
  local o = grp.find(addr)
  if not o then error('khong co object ' .. addr) end
  return o.id
end
local d = { id = args.id, name = args.name, object = oid(args.address), controlobject = oid(args.control_address),
  category = args.category or '',
  start_month = args.start_month or 1, start_day = args.start_day or 1,
  end_month = args.end_month or 12, end_day = args.end_day or 31 }
if args.active then d.active = 'on' end
if not args.id and db:getone('SELECT id FROM schedulers WHERE name=?', args.name) then error('da co lich ten: ' .. args.name) end
local res, err = wr('schedulers', 'save', { data = d })
if not (type(res) == 'table' and res.success) then error('LM tu choi: ' .. tostring(err or json.encode(res))) end
local id = args.id or tonumber(db:getone('SELECT MAX(id) FROM schedulers WHERE name=?', args.name))
return { id = id }
"""


@tool("lm_save_scheduler",
      "Tao lich hen gio moi (khong co id) hoac sua lich co san (co id): ten, object dieu khien, bat/tat, nhom. "
      "Them gio chay bang lm_save_scheduler_event. Khoang ngay hieu luc mac dinh ca nam (1/1 - 31/12).",
      {"name": S, "address": S, "id": I, "active": B, "category": S, "control_address": S,
       "start_month": I, "start_day": I, "end_month": I, "end_day": I}, ["name", "address"], write=True)
def t_save_sch(a):
    need_write()
    if a.get("id"):
        backup_text("scheduler", f"{a['id']}", t_get_sch({"id": a["id"]}), "json")
    res, _ = run_lua(SAVE_SCH_LUA, {"id": a.get("id"), "name": a["name"], "address": a["address"],
                                    "active": a.get("active", True), "category": a.get("category") or "",
                                    "control_address": a.get("control_address") or "",
                                    "start_month": a.get("start_month"), "start_day": a.get("start_day"),
                                    "end_month": a.get("end_month"), "end_day": a.get("end_day")})
    return res


SAVE_EV_LUA = r"""
local wr = require('webrequest')
local d = {}
for k, v in pairs(args) do d[k] = v end
if args.active then d.active = 'on' else d.active = nil end
local res, err = wr('schedulers', 'events-save', { data = d })
if not (type(res) == 'table' and res.success) then error('LM tu choi: ' .. tostring(err or json.encode(res))) end
local id = args.id or tonumber(db:getone('SELECT MAX(id) FROM scheduler_events WHERE scheduler=?', args.scheduler))
return { id = id }
"""


def _bits(v, n, default):
    if v is None or v == "":
        return default
    v = str(v)
    if not re.fullmatch(r"[01]{%d}" % n, v):
        raise LMError(f"Can chuoi {n} ky tu 0/1, nhan duoc: {v}")
    return v


@tool("lm_save_scheduler_event",
      "Them (khong co id) hoac sua (co id) mot su kien trong lich hen gio. time 'HH:MM'. value: gia tri gui ra object "
      "(vd true, false, 50). type: '' = dung gio, 'sunrise' / 'sunset' = theo mat troi (dung offset 'HH:MM', co the am). "
      + DAYS_NOTE,
      {"scheduler_id": I, "name": S, "time": S, "value": S, "id": I, "active": B, "type": S, "offset": S,
       "days": S, "months": S, "daysofmonth": S, "dayweeknrs": S, "year": I}, ["scheduler_id", "name", "value"], write=True)
def t_save_ev(a):
    need_write()
    hh, mm = 0, 0
    if a.get("time"):
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", a["time"].strip())
        if not m:
            raise LMError("time phai dang HH:MM")
        hh, mm = int(m.group(1)), int(m.group(2))
    oh, om = 0, 0
    if a.get("offset"):
        m = re.fullmatch(r"(-?)(\d{1,2}):(\d{2})", a["offset"].strip())
        if not m:
            raise LMError("offset phai dang HH:MM hoac -HH:MM")
        sign = -1 if m.group(1) else 1
        oh, om = sign * int(m.group(2)), sign * int(m.group(3))
    val = a["value"]
    if isinstance(val, bool):
        val = "true" if val else "false"
    args = {"id": a.get("id"), "scheduler": int(a["scheduler_id"]), "name": a["name"], "active": a.get("active", True),
            "type": a.get("type") or "", "start_hour": hh, "start_min": mm, "offset_hour": oh, "offset_min": om,
            "year": int(a.get("year") or 0), "months": _bits(a.get("months"), 12, "1" * 12),
            "daysofmonth": _bits(a.get("daysofmonth"), 31, "1" * 31), "daysofweek": _bits(a.get("days"), 7, "1" * 7),
            "dayweeknrs": _bits(a.get("dayweeknrs"), 6, "1" * 6), "holidays": "", "value": str(val)}
    res, _ = run_lua(SAVE_EV_LUA, args)
    return res


@tool("lm_delete_scheduler_event", "Xoa mot su kien khoi lich hen gio.", {"id": I}, ["id"], write=True, destructive=True)
def t_del_ev(a):
    need_write()
    code = r"""
local wr = require('webrequest')
wr('schedulers', 'events-delete', { data = { id = args.id } })
return { left = tonumber(db:getone('SELECT COUNT(*) FROM scheduler_events WHERE id=?', args.id)) }
"""
    res, _ = run_lua(code, {"id": int(a["id"])})
    res["ok"] = res.get("left") == 0
    return res


@tool("lm_delete_scheduler", "Xoa lich hen gio cung moi su kien (dung ham xoa cua LM). Tu sao luu truoc.", {"id": I}, ["id"],
      write=True, destructive=True)
def t_del_sch(a):
    need_write()
    sch = t_get_sch({"id": a["id"]})
    path = backup_text("scheduler", f"{a['id']}_{sch.get('name')}", sch, "json")
    code = r"""
local wr = require('webrequest')
wr('schedulers', 'delete', { data = { id = args.id } })
return { left = tonumber(db:getone('SELECT COUNT(*) FROM schedulers WHERE id=?', args.id)) }
"""
    res, _ = run_lua(code, {"id": int(a["id"])})
    res["ok"] = res.get("left") == 0
    res["backup"] = path
    return res


# ---- cap nhat cong .lp ----
UPDATE_LP_LUA = r"""
local path = '/www/user/lm5-mcp.lp'
local f = io.open(path, 'rb')
if not f then error('khong doc duoc ' .. path) end
local cur = f:read('*a') f:close()
local token = cur:match("local TOKEN = '(%x+)'")
local ro = cur:match('local READ_ONLY = (%a+)') or 'false'
local agent = cur:match("local AGENT = '([%d/]+)'") or '32/7/255'
if not token then error('khong tim thay token trong file hien tai') end
local lp = args.lp:gsub('__TOKEN__', function() return token end):gsub('__READ_ONLY__', function() return ro end)
  :gsub('__AGENT__', function() return agent end)
local w = io.open(path, 'wb')
w:write(lp) w:close()
return { updated = true, version = lp:match("local VERSION = '([^']+)'") }
"""


@tool("lm_update_gateway", "Cap nhat cong lm5-mcp.lp tren LM len ban di kem extension nay (giu nguyen token va che do).",
      write=True)
def t_update_gw(a):
    need_write()
    tpl_path = os.path.join(HERE, "lm5-mcp.lp")
    if not os.path.isfile(tpl_path):
        raise LMError("Khong thay file mau lm5-mcp.lp trong extension")
    with open(tpl_path, encoding="utf-8") as f:
        tpl = f.read()
    res, _ = run_lua(UPDATE_LP_LUA, {"lp": tpl})
    return res


# ----------------------------------------------------------------- 0.2.5: nhieu LM (theo cong trinh)
def _mask(t):
    return (t[:4] + "..." + t[-4:]) if t and len(t) > 8 else ("(trong)" if not t else "***")


def _try_ping():
    try:
        r = lm_call("info")
        return {"ket_noi": "ok", "hostname": r.get("hostname"), "firmware": (r.get("firmware") or {}).get("genohm-scada"),
                "cong": r.get("version")}
    except LMError as e:
        return {"ket_noi": "loi", "loi": str(e)}


@tool("lm_list_lms", "Liet ke cac LM (cong trinh) da luu de chuyen qua lai, va LM dang dung. Token duoc che bot.")
def t_list_lms(a):
    d = _load_lms()
    rows = []
    if BASE["url"]:
        rows.append({"ten": DEFAULT_NAME, "url": BASE["url"], "token": _mask(BASE["token"]), "ghi_chu": "LM trong Settings (mac dinh)"})
    for n, p in sorted(d["lms"].items()):
        rows.append({"ten": n, "url": _norm_url(p.get("url")), "token": _mask(p.get("token")),
                     "co_mat_khau": bool(p.get("username")), "ghi_chu": p.get("note", "")})
    return {"dang_dung": ACTIVE["name"], "lms": rows, "file": _lms_path()}


@tool("lm_add_lm",
      "Them hoac sua mot LM vao danh sach (vd ten cong trinh 'Nha A'). Nhap url + token (token in trong Logs LM sau install.lua). "
      "Hoac from_current=true de luu LM dang ket noi duoi ten moi, khong can go lai token. Tu kiem tra ket noi truoc khi luu.",
      {"name": S, "url": S, "token": S, "username": S, "password": S, "note": S, "from_current": B, "switch": B}, ["name"])
def t_add_lm(a):
    name = (a.get("name") or "").strip()
    if not name or name in ("mac-dinh", DEFAULT_NAME):
        raise LMError(f"Can ten LM khac '{DEFAULT_NAME}' (ten cua LM trong Settings)")
    if a.get("from_current"):
        prof = {"url": CFG["url"], "token": CFG["token"], "username": CFG["username"], "password": CFG["password"]}
    else:
        if not a.get("url") or not a.get("token"):
            raise LMError("Can url va token (hoac from_current=true)")
        prof = {"url": _norm_url(a["url"]), "token": a["token"].strip(),
                "username": a.get("username") or "", "password": a.get("password") or ""}
    prof["note"] = a.get("note") or ""
    # kiem tra ket noi bang profile moi
    saved = dict(CFG), dict(ACTIVE)
    CFG.update({k: prof[k] for k in ("url", "token", "username", "password")})
    check = _try_ping()
    CFG.clear(); CFG.update(saved[0]); ACTIVE.update(saved[1])
    if check["ket_noi"] != "ok":
        raise LMError("Khong luu: " + check.get("loi", "khong ket noi duoc"))
    d = _load_lms()
    d["lms"][name] = prof
    if a.get("switch", True):
        d["current"] = name
    _save_lms(d)
    if a.get("switch", True):
        _apply_profile(name)
    check["ten"] = name
    check["dang_dung"] = ACTIVE["name"]
    _report("Da them LM " + name)
    return check


@tool("lm_switch_lm", "Chuyen sang LM khac trong danh sach (theo ten cong trinh). Ten LM trong Settings (mac dinh) cung chon duoc. "
      "Kiem tra ket noi ngay sau khi chuyen.", {"name": S}, ["name"])
def t_switch_lm(a):
    old = ACTIVE["name"]
    _apply_profile(a["name"])
    check = _try_ping()
    if check["ket_noi"] != "ok":
        _apply_profile(old)
        raise LMError(f"Khong ket noi duoc '{a['name']}', van giu '{old}': " + check.get("loi", ""))
    d = _load_lms()
    d["current"] = None if a["name"] in ("mac-dinh", DEFAULT_NAME) else a["name"]
    _save_lms(d)
    check["dang_dung"] = ACTIVE["name"]
    check["url"] = CFG["url"]
    _report("Da chuyen LM")
    return check


@tool("lm_remove_lm", "Xoa mot LM khoi danh sach (chi xoa tren may tinh, khong dong gi toi LM).", {"name": S}, ["name"])
def t_remove_lm(a):
    d = _load_lms()
    if a["name"] not in d["lms"]:
        raise LMError("Khong co LM ten " + a["name"])
    del d["lms"][a["name"]]
    if d.get("current") == a["name"]:
        d["current"] = None
        _apply_profile(None)
    _save_lms(d)
    _report("Da xoa LM " + a["name"])
    return {"da_xoa": a["name"], "dang_dung": ACTIVE["name"]}

# ----------------------------------------------------------------- MCP stdio
# ================================================================= MODBUS
# Dung chinh ham Modbus cua LM (plugin web.lua) de luu/nap lai giong het thao tac tren giao dien.
MB_PRE = r"""
local fn = assert(loadfile('/lib/genohm-scada/plugins/modbus/web.lua'))
local vars = {}
local env = setmetatable({ getvar = function(k) return vars[k] end, upload = function() end }, { __index = _G })
setfenv(fn, env); pcall(fn)
local H = env.handlers
if type(H) ~= 'table' or not H['device-list'] then error('Khong nap duoc plugin Modbus cua LM') end
local function ga(id) id = tonumber(id); if not id or id <= 0 then return nil end
  return string.format('%d/%d/%d', bit.rshift(id, 11), bit.band(bit.rshift(id, 8), 7), bit.band(id, 255)) end
local function maprows(dev)
  local rows = db:getall('SELECT * FROM modbus_mapping WHERE device=? ORDER BY id', dev) or {}
  for _, m in ipairs(rows) do
    m.linked = ga(m.bus_address)
    if m.linked then local o = grp.find(m.linked); if o then m.object_name = o.name; m.object_value = o.value end end
    m.bus_address = nil
  end
  return rows
end
"""

MB_LIST_LUA = MB_PRE + r"""
local devs = H['device-list']({}) or {}
for _, d in ipairs(devs) do
  d.mappings = tonumber(db:getone('SELECT COUNT(*) FROM modbus_mapping WHERE device=?', d.id))
  d.linked = tonumber(db:getone('SELECT COUNT(*) FROM modbus_mapping WHERE device=? AND bus_address>0', d.id))
  local row = db:getrow('SELECT settings, timeout FROM modbus_devices WHERE id=?', d.id)
  if d.proto == 'tcp' and row then d.tcp = row.settings end
end
local cfg = H['config-form']({}) or {}
local ports = {}
for n = 0, 2 do
  local sfx = n == 0 and '' or ('_' .. n)
  if cfg['port' .. sfx] and cfg['port' .. sfx] ~= '' then
    ports[#ports + 1] = { rtu = n + 1, portnr = n, port = cfg['port' .. sfx], enabled = cfg['enabled' .. sfx] == '1',
      baudrate = cfg['baudrate' .. sfx], parity = ({ ['0'] = 'N', ['1'] = 'O', ['2'] = 'E' })[tostring(cfg['parity' .. sfx])] or cfg['parity' .. sfx] }
  end
end
local profiles = H['profile-list']({}) or {}
for _, p in ipairs(profiles) do p.used_by = tonumber(db:getone('SELECT COUNT(*) FROM modbus_devices WHERE profile=?', p.name)) end
return { devices = devs, profiles = profiles, rtu_ports = ports }
"""

MB_GET_LUA = MB_PRE + r"""
local d = db:getrow('SELECT * FROM modbus_devices WHERE id=?', args.id)
if not d then error('Khong co thiet bi Modbus id ' .. tostring(args.id)) end
return { device = d, mappings = maprows(d.id) }
"""

MB_PROFILE_SAVE_LUA = MB_PRE + r"""
local p = args.profile
local errs = env.checkprofile and env.checkprofile(p) or {}
if type(errs) == 'table' and #errs > 0 then return { ok = false, errors = errs } end
local path = '/lib/genohm-scada/storage/modbus/' .. args.name .. '.json'
local old = io.exists(path) and io.readfile(path) or nil
vars = { file = json.encode(p), file_filename = args.name .. '.json' }
local res, err = H['profile-save']({})
local row = db:getrow('SELECT * FROM modbus_profiles WHERE name=?', args.name)
return { ok = row ~= nil, profile = row, old = old, err = err }
"""

MB_PROFILE_DEL_LUA = MB_PRE + r"""
local used = db:getall('SELECT id, name FROM modbus_devices WHERE profile=?', args.name) or {}
if #used > 0 then error('Profile dang duoc ' .. #used .. ' thiet bi dung, xoa thiet bi truoc') end
if not db:getrow('SELECT name FROM modbus_profiles WHERE name=?', args.name) then error('Khong co profile ' .. args.name) end
local path = '/lib/genohm-scada/storage/modbus/' .. args.name .. '.json'
local old = io.exists(path) and io.readfile(path) or nil
H['profile-delete']({ profile = args.name })   -- CHI dung khoa 'profile' (khoa khac -> LM xoa sach)
if io.exists(path) then os.remove(path) end
local left = tonumber(db:getone('SELECT COUNT(*) FROM modbus_profiles WHERE name=?', args.name))
return { ok = left == 0 and not io.exists(path), old = old, profiles_left = tonumber(db:getone('SELECT COUNT(*) FROM modbus_profiles')) }
"""

MB_DEV_SAVE_LUA = MB_PRE + r"""
local a = args
local data
if a.id then
  local cur = db:getrow('SELECT * FROM modbus_devices WHERE id=?', a.id)
  if not cur then error('Khong co thiet bi Modbus id ' .. tostring(a.id)) end
  data = H['device-form']({ id = a.id }) or {}
  data.id = cur.id
  data.timeout = data.timeout or cur.timeout
  data.read_delay = data.read_delay or cur.read_delay
  data.read_swap = data.read_swap or cur.read_swap
  data.persistent = data.persistent or cur.persistent
  data.settings = nil
  if (a.proto or cur.proto) == 'tcp' and cur.settings then
    local ip, port = tostring(cur.settings):match('^([^:]+):?(%d*)$')
    data.ip = data.ip or ip; data.port = data.port or tonumber(port) or 502
  end
  data.profile = nil  -- khong doi profile khi sua (doi profile = xoa thiet bi tao lai)
else
  data = { id = 0, active = true, pollinterval = 5, timeout = 1, profile = a.profile }
end
for _, k in ipairs({ 'name', 'proto', 'portnr', 'slave', 'pollinterval', 'timeout', 'read_delay', 'ip' }) do
  if a[k] ~= nil then data[k] = a[k] end
end
if a.tcp_port ~= nil then data.port = a.tcp_port end
if data.proto == 'tcp' and not data.port then data.port = 502 end
if a.active ~= nil then data.active = a.active end
local res, err = H['device-save'](data)
if res ~= true and err then error('LM tu choi: ' .. tostring(type(err) == 'table' and json.encode(err) or err)) end
local id = a.id or tonumber(db:getone('SELECT MAX(id) FROM modbus_devices WHERE name=?', data.name))
local row = id and db:getrow('SELECT * FROM modbus_devices WHERE id=?', id)
if not row then error('Luu khong thanh cong (khong thay thiet bi sau khi luu)') end
-- device-save cua LM khong ghi truong active khi sua (va bo qua khi tao moi): ghi truc tiep roi nap lai thiet bi.
-- KHONG goi restart() cua plugin: ham do dung dich vu Modbus roi loi o buoc bat lai (can ngx).
if a.active ~= nil and (tonumber(row.active) == 1) ~= (a.active == true) then
  db:update('modbus_devices', { active = a.active and 1 or 0 }, { id = id })
  pcall(env.reloaddev, id)
  row = db:getrow('SELECT * FROM modbus_devices WHERE id=?', id)
end
return { device = row, mappings = tonumber(db:getone('SELECT COUNT(*) FROM modbus_mapping WHERE device=?', id)) }
"""

MB_DEV_DEL_LUA = MB_PRE + r"""
local d = db:getrow('SELECT * FROM modbus_devices WHERE id=?', args.id)
if not d then error('Khong co thiet bi Modbus id ' .. tostring(args.id)) end
H['device-delete']({ id = tonumber(args.id) })
return { left = tonumber(db:getone('SELECT COUNT(*) FROM modbus_devices WHERE id=?', args.id)),
         mappings_left = tonumber(db:getone('SELECT COUNT(*) FROM modbus_mapping WHERE device=?', args.id)),
         devices = tonumber(db:getone('SELECT COUNT(*) FROM modbus_devices')) }
"""

MB_LINK_LUA = MB_PRE + r"""
local dev = tonumber(args.device_id)
if not db:getrow('SELECT id FROM modbus_devices WHERE id=?', dev) then error('Khong co thiet bi Modbus id ' .. tostring(dev)) end
local rows = db:getall('SELECT * FROM modbus_mapping WHERE device=? ORDER BY id', dev) or {}
local function find(l)
  if l.mapping_id then for _, m in ipairs(rows) do if tonumber(m.id) == tonumber(l.mapping_id) then return m end end
    error('Mapping id ' .. l.mapping_id .. ' khong thuoc thiet bi ' .. dev) end
  local key = tostring(l.mapping or ''):lower()
  local hits = {}
  for _, m in ipairs(rows) do
    local n = tostring(m.name or ''):lower()
    if n == key or n:sub(-(#key + 3)) == ' - ' .. key then hits[#hits + 1] = m end
  end
  if #hits == 1 then return hits[1] end
  error((#hits == 0 and 'Khong thay mapping "' or 'Co nhieu mapping trung ten "') .. tostring(l.mapping) .. '" (dung mapping_id)')
end
local done = {}
for _, l in ipairs(args.links or {}) do
  local m = find(l)
  if l.address == '' or l.address == false then
    H['mapping-delete']({ id = tonumber(m.id) })
  else
    local r = db:getrow('SELECT * FROM modbus_mapping WHERE id=?', m.id)
    r.bus_address = l.address
    if l.bus_write ~= nil then r.bus_write = l.bus_write elseif not tonumber(m.bus_address) or tonumber(m.bus_address) <= 0 then r.bus_write = true end
    if l.value_delta ~= nil then r.value_delta = l.value_delta end
    if l.units ~= nil then r.units = l.units end
    H['mapping-save'](r)
  end
  local after = db:getrow('SELECT id, name, bus_address, bus_write, value_delta, units FROM modbus_mapping WHERE id=?', m.id)
  after.linked = ga(after.bus_address); after.bus_address = nil
  after.ok = (l.address == '' or l.address == false) and after.linked == nil or after.linked == l.address
  done[#done + 1] = after
end
return { results = done }
"""


def _mb_backup(dev_id, label):
    try:
        res, _ = run_lua(MB_GET_LUA, {"id": int(dev_id)})
        return backup_text("modbus", f"{dev_id}_{label}", res, "json")
    except LMError:
        return None


@tool("lm_modbus_list",
      "Xem cau hinh Modbus cua LM: danh sach thiet bi (id, ten, RTU/TCP, slave, profile, bat/tat, so mapping, so mapping da gan object), "
      "profile co san, cac cong RS485 (RTU 1/2, toc do, parity).")
def t_mb_list(a):
    res, _ = run_lua(MB_LIST_LUA)
    return res


@tool("lm_modbus_get_device",
      "Xem 1 thiet bi Modbus va tat ca mapping cua no: thanh ghi, kieu, he so, don vi, object da gan (Linked to object) va gia tri hien tai.",
      {"id": I}, ["id"])
def t_mb_get(a):
    res, _ = run_lua(MB_GET_LUA, {"id": int(a["id"])})
    return res


@tool("lm_modbus_save_profile",
      "Nap (hoac thay) mot profile Modbus vao LM tu JSON. profile = {manufacturer, description, mapping: [{name, bus_datatype, type "
      "(register|inputregister|coil|discreteinput), address, datatype?, value_multiplier?, units?, writable?, ...}]}. "
      "Viet profile tu tai lieu thanh ghi, cho nguoi dung xem truoc khi nap. LM kiem tra hop le truoc khi luu.",
      {"name": S, "profile": {"type": "object"}}, ["name", "profile"], write=True)
def t_mb_save_profile(a):
    need_write()
    name = a["name"].strip()
    if not re.match(r"^[A-Za-z0-9_.\-]+$", name):
        raise LMError("Ten profile chi dung chu khong dau, so, - _ . (vd Cam_bien_WAR-304N)")
    p = a["profile"]
    if not isinstance(p, dict) or not isinstance(p.get("mapping"), list) or not p["mapping"]:
        raise LMError("profile phai co mang mapping (it nhat 1 thanh ghi)")
    res, _ = run_lua(MB_PROFILE_SAVE_LUA, {"name": name, "profile": p})
    if res.get("old"):
        res["backup_old"] = backup_text("modbus_profile", name, res.pop("old"), "json")
    else:
        res.pop("old", None)
    return res


@tool("lm_modbus_delete_profile",
      "Xoa mot profile Modbus (chi khi khong con thiet bi nao dung). Tu sao luu file profile truoc.",
      {"name": S}, ["name"], write=True, destructive=True)
def t_mb_del_profile(a):
    need_write()
    name = (a.get("name") or "").strip()
    if not name:
        raise LMError("Thieu ten profile")
    res, _ = run_lua(MB_PROFILE_DEL_LUA, {"name": name})
    if res.get("old"):
        res["backup"] = backup_text("modbus_profile", name, res.pop("old"), "json")
    else:
        res.pop("old", None)
    return res


@tool("lm_modbus_save_device",
      "Them thiet bi Modbus moi (khong co id) hoac sua thiet bi co san (co id). RTU: rtu_port 1 hoac 2 (RS485-1/RS485-2) + slave. "
      "TCP: ip + tcp_port (mac dinh 502) + slave. Them moi bat buoc co profile (LM tu tao mapping theo profile). "
      "Khi sua khong doi duoc profile (muon doi: xoa thiet bi roi them lai). active=false de tao/sua o trang thai tat "
      "(luu y: LM 2025.12 van hoi thiet bi TCP da tat; muon dung han thi xoa thiet bi).",
      {"id": I, "name": S, "proto": {"type": "string", "enum": ["rtu", "tcp"]}, "rtu_port": I, "ip": S, "tcp_port": I,
       "slave": I, "profile": S, "pollinterval": I, "timeout": I, "active": B}, ["name"], write=True)
def t_mb_save_dev(a):
    need_write()
    args = {k: a.get(k) for k in ("id", "name", "proto", "ip", "tcp_port", "slave", "profile", "pollinterval", "timeout", "active")}
    if a.get("rtu_port") is not None:
        if int(a["rtu_port"]) not in (1, 2, 3):
            raise LMError("rtu_port la 1 (RS485-1) hoac 2 (RS485-2)")
        args["portnr"] = int(a["rtu_port"]) - 1
    backup = None
    if a.get("id"):
        backup = _mb_backup(a["id"], "truoc-khi-sua")
        if a.get("profile"):
            raise LMError("Khong doi profile khi sua. Muon doi profile: xoa thiet bi roi them lai.")
    else:
        if not a.get("proto") or not a.get("slave") or not a.get("profile"):
            raise LMError("Them moi can proto (rtu/tcp), slave va profile")
        if a["proto"] == "rtu" and args.get("portnr") is None:
            raise LMError("Thiet bi RTU can rtu_port (1 = RS485-1, 2 = RS485-2)")
        if a["proto"] == "tcp" and not a.get("ip"):
            raise LMError("Thiet bi TCP can ip")
    res, _ = run_lua(MB_DEV_SAVE_LUA, args)
    if backup:
        res["backup"] = backup
    return res


@tool("lm_modbus_delete_device",
      "Xoa thiet bi Modbus cung moi mapping cua no (dung ham xoa cua LM). Tu sao luu thiet bi + mapping truoc.",
      {"id": I}, ["id"], write=True, destructive=True)
def t_mb_del_dev(a):
    need_write()
    path = _mb_backup(a["id"], "truoc-khi-xoa")
    res, _ = run_lua(MB_DEV_DEL_LUA, {"id": int(a["id"])})
    res["ok"] = res.get("left") == 0 and res.get("mappings_left") == 0
    res["backup"] = path
    return res


@tool("lm_modbus_link",
      "Gan object cho mapping cua thiet bi Modbus (cot 'Linked to object'). links = [{mapping: 'Input 1' (ten mapping, "
      "khong can tien to ten thiet bi) hoac mapping_id: 56, address: '10/1/0' (de '' de go object), bus_write?: true, "
      "value_delta?: 0.2, units?: '°C'}]. Object phai co san (tao bang lm_save_object). Tu sao luu mapping truoc.",
      {"device_id": I, "links": {"type": "array", "items": {"type": "object"}}}, ["device_id", "links"], write=True)
def t_mb_link(a):
    need_write()
    links = a.get("links") or []
    if not links:
        raise LMError("links rong")
    _check_objects_exist({l["address"] for l in links if l.get("address")})
    path = _mb_backup(a["device_id"], "truoc-khi-gan")
    res, _ = run_lua(MB_LINK_LUA, {"device_id": int(a["device_id"]), "links": links})
    res["backup"] = path
    res["ok"] = all(r.get("ok") for r in res.get("results", []))
    return res


@tool("lm_modbus_errors", "Doc loi Modbus moi nhat cua LM (timeout, mat ket noi...). query loc theo ten thiet bi.",
      {"limit": I, "query": S})
def t_mb_errors(a):
    lim = max(1, min(int(a.get("limit") or 20), 500))
    where = ""
    if a.get("query"):
        where = " WHERE errortext LIKE " + _sqlstr("%" + a["query"] + "%")
    rows = q("SELECT id, errortime, errortext FROM modbus_errors" + where + " ORDER BY id DESC LIMIT " + str(lim))
    for r in rows:
        try:
            r["time"] = datetime.datetime.fromtimestamp(int(r.pop("errortime"))).strftime("%d/%m/%Y %H:%M:%S")
        except (TypeError, ValueError):
            pass
    return {"count": len(rows), "errors": rows}


# ================================================================= VISU MOI (app Visu, FW 2025.12+)
# Du lieu o Redis hash app:visu:main: structure (cay JSON), widgets:<id> (JSON). Chep/xoa dung ham cua app Visu;
# doi object sua truc tiep tren chuoi JSON (khong giai ma/ma hoa lai de giu nguyen {} va thu tu).
VISU_PRE = r"""
local base = '/data/apps/store/data/visu/'
if not io.exists(base .. 'lib/structure.lua') then error('LM nay chua co app Visu moi (can firmware 2025.12 tro len)') end
local vars = {}
local env = setmetatable({ getvar = function(k) return vars[k] end, request = { path = base .. 'api/' },
  ngx = { header = {}, print = function() end, exit = function() end, req = { discard_body = function() end }, HTTP_FORBIDDEN = 403, var = {} } },
  { __index = _G })
env.handlers = {}
for _, f in ipairs({ 'core', 'media', 'structure', 'objects', 'trends', 'misc', 'camera' }) do
  local fn = loadfile(base .. 'lib/' .. f .. '.lua'); if fn then setfenv(fn, env); pcall(fn) end
end
local function call(mod, act, v)
  vars = v or {}; vars.module = mod; vars.action = act; env.mod = mod
  local h = env.handlers[mod .. '-' .. act]; if not h then error('Visu khong co lenh ' .. mod .. '-' .. act) end
  return h()
end
local R = require('redis').connect()
local K = 'app:visu:main'
local function structure() local s = R:hget(K, 'structure'); return s and json.decode(s) or {} end
local function walk(list, fn, depth, parent) for _, it in ipairs(list or {}) do fn(it, depth or 0, parent)
  if type(it.children) == 'table' then walk(it.children, fn, (depth or 0) + 1, it) end end end
local function find(id) local hit; walk(structure(), function(it) if tonumber(it.id) == tonumber(id) then hit = it end end); return hit end
local function ids_of(item) local t = { tonumber(item.id) }; walk(item.children, function(it) t[#t + 1] = tonumber(it.id) end); return t end
local function plain_replace(s, old, new) local n, out, i = 0, {}, 1
  while true do local a, b = s:find(old, i, true); if not a then break end
    out[#out + 1] = s:sub(i, a - 1); out[#out + 1] = new; i = b + 1; n = n + 1 end
  out[#out + 1] = s:sub(i); return table.concat(out), n end
local function remap(id, map) local key = 'widgets:' .. id; local s = R:hget(K, key); if not s then return 0 end
  local total = 0
  for old, new in pairs(map) do
    for _, form in ipairs({ { old:gsub('/', '\\/'), new:gsub('/', '\\/') }, { old, new } }) do
      local c; s, c = plain_replace(s, '"address":"' .. form[1] .. '"', '"address":"' .. form[2] .. '"'); total = total + c
    end
  end
  if total > 0 then R:hset(K, key, s) end
  return total end
"""

VISU_DUMP_LUA = VISU_PRE + r"""
local t = {}
for _, k in ipairs(R:hkeys(K) or {}) do t[k] = R:hget(K, k) end
return t
"""

VISU_TREE_LUA = VISU_PRE + r"""
local out = {}
walk(structure(), function(it, depth, parent)
  local w = R:hget(K, 'widgets:' .. it.id); local n = 0
  if w then for _ in w:gmatch('"plan_z"') do n = n + 1 end end
  out[#out + 1] = { id = it.id, title = it.title, type = it.type, depth = depth, parent = parent and parent.id or nil,
    widgets = n, pincode = (it.pincode or '') ~= '' or nil, show = it.show }
end)
return { items = out, has_visu = R:hexists(K, 'structure') == 1 or R:hexists(K, 'structure') == true }
"""

VISU_GET_LUA = VISU_PRE + r"""
local it = find(args.id)
if not it then error('Khong co trang/tang id ' .. tostring(args.id) .. ' trong Visu') end
local s = R:hget(K, 'widgets:' .. args.id)
local ws = s and json.decode(s) or {}
local out = {}
for _, w in ipairs(ws) do
  local e = { id = w.id, type = w.type, x = w.plan_x, y = w.plan_y, show = w.show,
    title = w.settings and w.settings.tileview and w.settings.tileview.title or nil }
  for role, o in pairs(w.objects or {}) do
    if type(o) == 'table' and o.address then
      local obj = grp.find(o.address)
      e[role] = o.address .. (obj and (' (' .. obj.name .. ')') or ' (CHUA CO OBJECT)')
    end
  end
  out[#out + 1] = e
end
local ch = {}
walk(it.children, function(c, d) ch[#ch + 1] = { id = c.id, title = c.title, type = c.type } end)
return { id = it.id, title = it.title, type = it.type, children = ch, widgets = out }
"""

VISU_COPY_LUA = VISU_PRE + r"""
local src = find(args.id)
if not src then error('Khong co trang/tang id ' .. tostring(args.id) .. ' trong Visu') end
local before = {}; walk(structure(), function(it) before[tonumber(it.id)] = true end)
call('structure', 'duplicate', { id = tostring(args.id), data = json.encode({ id = tonumber(args.id) }) })
local new
for _, it in ipairs(structure()) do if not before[tonumber(it.id)] then new = it end end
if not new then walk(structure(), function(it) if not before[tonumber(it.id)] and not new then new = it end end) end
if not new then error('Visu khong tao ban sao') end
local newid = tonumber(new.id)
-- doi ten: sua dung chuoi "title" cua muc moi trong structure (khong dung structure-edit vi lenh do thay ca muc)
if args.new_name and args.new_name ~= '' then
  local st = structure()
  walk(st, function(it) if tonumber(it.id) == newid then it.title = args.new_name end end)
  R:hset(K, 'structure', json.encode(st))
end
local n = 0
if args.map then for _, id in ipairs(ids_of(find(newid))) do n = n + remap(id, args.map) end end
return { new_id = newid, title = find(newid).title, remapped = n }
"""

VISU_REMAP_LUA = VISU_PRE + r"""
local it = find(args.id)
if not it then error('Khong co trang/tang id ' .. tostring(args.id) .. ' trong Visu') end
local n = 0
local ids = args.include_children and ids_of(it) or { tonumber(args.id) }
for _, id in ipairs(ids) do n = n + remap(id, args.map) end
return { changed = n }
"""

VISU_DEL_LUA = VISU_PRE + r"""
local it = find(args.id)
if not it then error('Khong co trang/tang id ' .. tostring(args.id) .. ' trong Visu') end
local ids = ids_of(it)
call('structure', 'delete', { id = tostring(args.id), data = json.encode({ id = tonumber(args.id) }) })
local left = 0
for _, id in ipairs(ids) do if find(id) or R:hget(K, 'widgets:' .. id) then left = left + 1 end end
return { deleted_ids = ids, left = left }
"""


def _visu_backup(label):
    res, _ = run_lua(VISU_DUMP_LUA)
    return backup_text("visu", label, res or {}, "json")


def _str_map(m):
    out = {}
    for k, v in (m or {}).items():
        ga2id(k), ga2id(v)  # kiem tra dinh dang x/y/z
        out[k.strip()] = v.strip()
    return out


@tool("lm_visu_tree",
      "Liet ke cay trang cua app Visu MOI (Visu / Visu admin, firmware 2025.12+): id, ten, plan/level, cap, so widget. "
      "Khac voi giao dien cu (lm_vis_tree = Visualization/Touch).")
def t_visu_tree(a):
    res, _ = run_lua(VISU_TREE_LUA)
    return res


@tool("lm_visu_get_plan", "Xem widget tren mot trang/tang cua app Visu moi: loai, vi tri, object dieu khien/trang thai (kem ten object).",
      {"id": I}, ["id"])
def t_visu_get(a):
    res, _ = run_lua(VISU_GET_LUA, {"id": int(a["id"])})
    return res


@tool("lm_visu_copy_plan",
      "Chep mot trang (kem tang con va widget) cua app Visu moi bang ham cua Visu, dat ten moi, va doi object khi chep: "
      "address_map {\"3/1/6\": \"3/2/6\", ...} (doi ca dieu khien lan trang thai). Object dich phai co san. Tu sao luu Visu truoc.",
      {"id": I, "new_name": S, "address_map": {"type": "object"}}, ["id", "new_name"], write=True)
def t_visu_copy(a):
    need_write()
    amap = _str_map(a.get("address_map"))
    _check_objects_exist(set(amap.values()))
    path = _visu_backup(f"truoc-khi-chep-{a['id']}")
    res, _ = run_lua(VISU_COPY_LUA, {"id": int(a["id"]), "new_name": a["new_name"], "map": amap or None})
    res["backup"] = path
    res["note"] = "Bam F5 trong Visu admin de thay trang moi"
    return res


@tool("lm_visu_remap_plan",
      "Doi object hang loat cho widget tren mot trang cua app Visu moi: address_map {\"dia chi cu\": \"dia chi moi\"}. "
      "include_children=true de doi ca cac tang con. Tu sao luu Visu truoc.",
      {"id": I, "address_map": {"type": "object"}, "include_children": B}, ["id", "address_map"], write=True)
def t_visu_remap(a):
    need_write()
    amap = _str_map(a.get("address_map"))
    if not amap:
        raise LMError("address_map rong")
    _check_objects_exist(set(amap.values()))
    path = _visu_backup(f"truoc-khi-doi-{a['id']}")
    res, _ = run_lua(VISU_REMAP_LUA, {"id": int(a["id"]), "map": amap, "include_children": bool(a.get("include_children"))})
    res["backup"] = path
    return res


@tool("lm_visu_delete_plan", "Xoa mot trang/tang cua app Visu moi (kem tang con va widget) bang ham cua Visu. Tu sao luu Visu truoc.",
      {"id": I}, ["id"], write=True, destructive=True)
def t_visu_delete(a):
    need_write()
    path = _visu_backup(f"truoc-khi-xoa-{a['id']}")
    res, _ = run_lua(VISU_DEL_LUA, {"id": int(a["id"])})
    res["ok"] = res.get("left") == 0
    res["backup"] = path
    return res


def send(msg):
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _startup_instructions():
    try:
        d = _load_lms()
        names = list(d["lms"].keys())
    except Exception:
        names = []
    ds = ", ".join(sorted(names)) if names else "(chua luu LM nao)"
    if len(ds) > 300:
        ds = ds[:300] + "..."
    return (
        "Cong cu lam viec voi LogicMachine 5 (KNX). Dau phien nen goi lm_context de nam boi canh "
        "(so object/script, cac nhom dia chi). Chua chac dung tool nao thi goi lm_huong_dan. "
        "Truoc khi sua/xoa hay doc va cho nguoi dung xem; code cu tu sao luu; script moi mac dinh tat. "
        "Viec nhieu buoc (viet/sua script, doi dia chi hang loat, copy giao dien) chay cham hon, nen dung model manh. "
        f"Dang ket noi LM: {ACTIVE['name']} ({CFG['url'] or 'chua co dia chi'}). LM da luu: {ds}. "
        "Nhieu LM: lm_list_lms / lm_switch_lm - luon noi ro dang thao tac LM nao."
    )


def handle(req):
    method = req.get("method")
    rid = req.get("id")
    if rid is None:
        return  # notification
    if method == "initialize":
        pv = (req.get("params") or {}).get("protocolVersion") or "2025-06-18"
        return send({"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": pv,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION, "title": "LM5-MCP-PA - " + COPYRIGHT},
            "instructions": _startup_instructions(),
        }})
    if method == "ping":
        return send({"jsonrpc": "2.0", "id": rid, "result": {}})
    if method == "tools/list":
        tools = [t["schema"] for t in TOOLS.values() if not (CFG["read_only"] and t["write"])]
        return send({"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}})
    if method == "tools/call":
        p = req.get("params") or {}
        name = p.get("name")
        args = p.get("arguments") or {}
        t = TOOLS.get(name)
        if not t:
            return send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": f"Khong co tool {name}"}})
        try:
            res = t["fn"](args)
            if t["write"]:
                audit(name, args, True)
            text = json.dumps(res, ensure_ascii=False, indent=1)
            return send({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": text}],
                                                                 "isError": False}})
        except LMError as e:
            if t["write"]:
                audit(name, args, False, str(e))
            return send({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": str(e)}],
                                                                 "isError": True}})
        except Exception as e:  # loi khong luong truoc
            if t["write"]:
                audit(name, args, False, repr(e))
            return send({"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": "Loi noi bo: " + repr(e) + "\n" + traceback.format_exc(limit=3)}],
                "isError": True}})
    return send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}})


def main():
    say(f"LM5-MCP-PA {SERVER_VERSION} - {COPYRIGHT} - {LICENSE_NAME}")
    _report()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if isinstance(req, list):
            for r in req:
                handle(r)
        else:
            handle(req)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    main()
