# -*- coding: utf-8 -*-
"""六爻起卦 wrapper (self-contained).

Uses the bundled `najia/` package (see ./najia) and the corrected 64-hexagram
卦辞 dataset (guaci-fixed.json). render() is called with guaci=False and the
corrected 卦辞 is appended afterwards, keyed by the 本卦 name — so the output is
always clean (no URLs / mojibake) and covers all 64 hexagrams.

Request JSON (--in): {"method": "current"|"datetime"|"manual", ...}
  current : {}  (optional matter/gender)
  datetime: {"year":2025,"month":3,"day":23,"hour":17,"minute":23}
  manual  : {"yao_list":[1,2,3,4,1,2]}  (6 values, 1=少阳 2=少阴 3=老阳 4=老阴)

Result JSON (--out): {"success": true, "text": "...", "method": "...", ...}
"""
import argparse
import json
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).parent


def _load_guaci(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _render(guaci_map, najia_obj):
    text = najia_obj.render()
    guaci = guaci_map.get(najia_obj.data["name"])
    if guaci:
        text = text.rstrip() + "\n\n" + guaci
    return text


def compute(req, guaci_path):
    sys.path.insert(0, str(HERE))
    from najia import Najia

    guaci_map = _load_guaci(guaci_path)
    method = req.get("method", "current")
    title = req.get("matter") or req.get("title") or ""
    gender = req.get("gender") or ""

    if method == "manual":
        params = req.get("yao_list")
        if not isinstance(params, list) or len(params) != 6:
            return {"success": False, "error": "manual 需要 yao_list，长度为 6（每爻取值 1-4）"}
        try:
            params = [int(x) for x in params]
        except Exception:
            return {"success": False, "error": "manual 每爻必须是整数"}
        params = [4 if x == 0 else x for x in params]
        if any(x not in (1, 2, 3, 4) for x in params):
            return {"success": False, "error": "manual 每爻必须是 1/2/3/4（0 视为 4 老阴）"}
        najia = Najia(2).compile(params=params, title=title, gender=gender, guaci=False)
    elif method == "datetime":
        try:
            year = int(req["year"])
            month = int(req["month"])
            day = int(req["day"])
            hour = int(req.get("hour", 0))
            minute = int(req.get("minute", 0))
        except Exception:
            return {"success": False, "error": "datetime 需要 year/month/day（hour/minute 可选）"}
        najia = Najia(2).compile(title=title, gender=gender, date=(year, month, day, hour, minute), guaci=False)
    else:  # current
        najia = Najia(2).compile(title=title, gender=gender, guaci=False)

    return {"success": True, "text": _render(guaci_map, najia), "method": method, "matter": title}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="infile", required=True)
    ap.add_argument("--out", dest="outfile", required=True)
    ap.add_argument("--guaci", dest="guaci", default=None)
    args = ap.parse_args()

    guaci_path = args.guaci or str(HERE / "guaci-fixed.json")

    try:
        req = json.loads(Path(args.infile).read_text(encoding="utf-8-sig"))
        result = compute(req, guaci_path)
    except Exception as e:
        result = {"success": False, "error": repr(e), "traceback": traceback.format_exc()}

    Path(args.outfile).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
