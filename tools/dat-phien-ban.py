#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LM5-MCP-PA - Copyright © 2026 Nguyễn Phương Anh - Sebeno
# Giay phep: GPLv3 kem Dieu khoan bo sung (xem LICENSE va ADDITIONAL-TERMS.md).
# Bat buoc giu nguyen dong ban quyen nay khi sao chep, sua doi hay bien dich lai.
"""Dat phien ban + ngay cho LM5-MCP-PA (manifest.json + server/lm5_mcp.py) trong mot lan.

Cach dung: python tools/dat-phien-ban.py <x.y.z> [dd/mm/yyyy]
- display_name dung dau CHAM cho ngay (Claude Desktop coi display_name la duong dan,
  co '/' -> loi "path escape", extension Failed).
"""
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORBIDDEN = set('/\\:*?"<>|')


def main():
    if len(sys.argv) < 2 or not re.match(r"^\d+\.\d+\.\d+$", sys.argv[1]):
        print("Cach dung: python tools/dat-phien-ban.py <x.y.z> [dd/mm/yyyy]")
        return 2
    ver = sys.argv[1]
    date = sys.argv[2] if len(sys.argv) > 2 else time.strftime("%d/%m/%Y")
    if not re.match(r"^\d{2}/\d{2}/\d{4}$", date):
        print("Ngay phai dang dd/mm/yyyy")
        return 2
    mp = os.path.join(ROOT, "manifest.json")
    with open(mp, "r", encoding="utf-8") as f:
        m = json.load(f)
    m["version"] = ver
    m["display_name"] = "LM5-MCP-PA (LogicMachine) v%s - %s" % (ver, date.replace("/", "."))
    bad = [c for c in m["display_name"] if c in FORBIDDEN]
    if bad:
        print("display_name co ky tu cam: %s" % "".join(bad))
        return 1
    m["description"] = re.sub(r"^Phien ban [\d.]+ \(sua doi [\d/]+\)\.", "Phien ban %s (sua doi %s)." % (ver, date),
                              m["description"])
    with open(mp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
        f.write("\n")
    sp = os.path.join(ROOT, "server", "lm5_mcp.py")
    with open(sp, "r", encoding="utf-8") as f:
        s = f.read()
    s = re.sub(r'SERVER_VERSION = "[^"]+"', 'SERVER_VERSION = "%s"' % ver, s, count=1)
    with open(sp, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    print("Da dat phien ban %s (%s)\n  display_name: %s" % (ver, date, m["display_name"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
