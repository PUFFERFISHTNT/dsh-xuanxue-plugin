# -*- coding: utf-8 -*-
"""
jiugong.py —— 由户型图位图计算九宫实测覆盖率与缺口尺寸
（阳宅风水知识库 fengshui-kb / scripts）

原理
----
1. 障碍掩码：暗像素（墙线/文字/深色家具）或高饱和像素（地板/家具色块）。
2. 从图像四边对「非障碍」像素做泛洪填充 —— 能到达的即「外部」。
3. 外部补集 = 户型轮廓（含墙体与室内被围合的空白）→ 取最大连通域，滤掉尺寸标注、指北针等孤立小元素。
4. 轮廓最小外接矩形 → 严式三等分为九宫（北在上：上=北、右=东）→ 逐宫覆盖率。
5. 可选交叉验证：给出水平尺寸链总长（mm）标定比例尺；再给垂直尺寸链总长与房间面积之和做校验。

用法
----
python jiugong.py 户型图.png --mm-width 15751 --mm-height 16805 --area-sum 226.6 --out ./out

输出
----
jiugong.json        全部数据（可复算）
cells_ascii.txt     逐宫缺口形状 ASCII 图与缺口连通域实测尺寸
overlay.png         九宫叠加标注图（含覆盖率与缺口高亮）
"""
import argparse, json, os, sys
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFont

NAMES = [["乾 西北", "坎 正北", "艮 东北"],
         ["兑 正西", "中宫", "震 正东"],
         ["坤 西南", "离 正南", "巽 东南"]]


def load_mask(path, dark=205, sat=18):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    gray = a.mean(axis=2)
    chroma = a.max(axis=2) - a.min(axis=2)
    barrier = (chroma > sat) | (gray < dark)
    return im, barrier


def flood_outside(free):
    h, w = free.shape
    seen = np.zeros_like(free, bool)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if free[y, x] and not seen[y, x]:
                seen[y, x] = True; dq.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if free[y, x] and not seen[y, x]:
                seen[y, x] = True; dq.append((x, y))
    while dq:
        x, y = dq.popleft()
        for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if 0 <= nx < w and 0 <= ny < h and free[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True; dq.append((nx, ny))
    return seen


def largest_cc(mask):
    h, w = mask.shape
    lab = np.zeros(mask.shape, np.int32)
    best_id = best_n = cur = 0
    for sy, sx in zip(*np.nonzero(mask)):
        if lab[sy, sx]:
            continue
        cur += 1; n = 0
        q = deque([(sx, sy)]); lab[sy, sx] = cur
        while q:
            x, y = q.popleft(); n += 1
            for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
                if 0 <= nx < w and 0 <= ny < h and mask[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = cur; q.append((nx, ny))
        if n > best_n:
            best_n, best_id = n, cur
    return lab == best_id


def cc_boxes(mask, min_px=8):
    """缺失掩码的连通域外接矩形，按面积降序（局部坐标）"""
    hh, ww = mask.shape
    seen = np.zeros_like(mask, bool); out = []
    for sy, sx in zip(*np.nonzero(mask)):
        if seen[sy, sx]:
            continue
        q = deque([(sx, sy)]); seen[sy, sx] = True
        x0 = x1 = sx; y0 = y1 = sy; n = 0
        while q:
            x, y = q.popleft(); n += 1
            x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
            for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
                if 0 <= nx < ww and 0 <= ny < hh and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; q.append((nx, ny))
        if n >= min_px:
            out.append({"px": int(n), "box": [int(x0), int(y0), int(x1), int(y1)]})
    return sorted(out, key=lambda d: -d["px"])


def font(size, bold=False):
    for p in ((r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc"),
              "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--out", default="jiugong_out")
    ap.add_argument("--mm-width", type=float, default=None, help="水平尺寸链总长(mm)，用于标定比例尺")
    ap.add_argument("--mm-height", type=float, default=None, help="垂直尺寸链总长(mm)，用于校验")
    ap.add_argument("--area-sum", type=float, default=None, help="图上各房间标注面积之和(㎡)，用于校验")
    ap.add_argument("--dark", type=int, default=205)
    ap.add_argument("--sat", type=int, default=18)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    im, barrier = load_mask(args.image, args.dark, args.sat)
    W, H = im.size
    outside = flood_outside(~barrier)
    unit = largest_cc(~outside)
    ys, xs = np.nonzero(unit)
    if len(xs) == 0:
        sys.exit("未能提取到户型轮廓——请调整 --dark / --sat，或确认图片四周留白足够")
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    bw, bh = x1 - x0 + 1, y1 - y0 + 1

    diag = {"image_px": [W, H], "bbox_px": [x0, y0, x1, y1, bw, bh], "unit_px": int(unit.sum())}
    pxm = None
    if args.mm_width:
        px_per_mm = bw / args.mm_width
        pxm = px_per_mm * 1000.0
        diag["px_per_mm"] = round(px_per_mm, 5)
        diag["implied_width_m"] = round(bw / pxm, 3)
        diag["implied_depth_m"] = round(bh / pxm, 3)
        diag["implied_bbox_area_m2"] = round((bw / pxm) * (bh / pxm), 2)
        diag["footprint_area_m2"] = round(unit.sum() / (pxm ** 2), 2)
        if args.mm_height:
            diag["vert_chain_check_px"] = round(args.mm_height * px_per_mm, 1)
            diag["vert_chain_dev_pct"] = round(abs(args.mm_height * px_per_mm - bh) / bh * 100, 2)
        if args.area_sum:
            fa = unit.sum() / (pxm ** 2)
            diag["area_sum_check"] = {"pixel_area": round(fa, 2), "declared_sum": args.area_sum,
                                      "dev_pct": round(abs(fa - args.area_sum) / args.area_sum * 100, 2)}

    cw, ch = bw / 3.0, bh / 3.0
    cells, ascii_out = [], []
    for r in range(3):
        for c in range(3):
            cx0 = int(round(x0 + c * cw)); cx1 = int(round(x0 + (c + 1) * cw))
            cy0 = int(round(y0 + r * ch)); cy1 = int(round(y0 + (r + 1) * ch))
            sub = unit[cy0:cy1, cx0:cx1]
            miss = ~sub
            cov = float(sub.sum()) / sub.size
            cell = {"grid": NAMES[r][c], "box": [cx0, cy0, cx1, cy1],
                    "coverage_pct": round(cov * 100, 1), "missing_pct": round(100 - cov * 100, 1)}
            if pxm:
                cell["cell_m"] = [round((cx1 - cx0) / pxm, 2), round((cy1 - cy0) / pxm, 2)]
                cell["missing_m2"] = round(miss.sum() / (pxm ** 2), 2)
                notches = []
                for b in cc_boxes(miss)[:3]:
                    bx0, by0, bx1, by1 = b["box"]
                    notches.append({"size_m": [round((bx1 - bx0 + 1) / pxm, 2), round((by1 - by0 + 1) / pxm, 2)],
                                    "area_m2": round(b["px"] / (pxm ** 2), 2)})
                cell["notches"] = notches
            cells.append(cell)

            rows = []
            for i in range(14):
                s = ""
                for j in range(24):
                    blk = miss[int(i * sub.shape[0] / 14):int((i + 1) * sub.shape[0] / 14),
                               int(j * sub.shape[1] / 24):int((j + 1) * sub.shape[1] / 24)]
                    f = blk.mean() if blk.size else 0
                    s += "#" if f < .25 else ("+" if f < .7 else ".")
                rows.append("   " + s)
            head = "%s  覆盖 %.1f%%  缺 %.1f%%" % (cell["grid"], cell["coverage_pct"], cell["missing_pct"])
            if pxm:
                head += "  (=%.2f㎡)  缺口: %s" % (
                    cell["missing_m2"],
                    " | ".join("%.2f×%.2fm %.2f㎡" % (n["size_m"][0], n["size_m"][1], n["area_m2"])
                               for n in cell.get("notches", [])))
            ascii_out.append(head + "\n" + "\n".join(rows) + "\n")

    cx, cy = x0 + bw / 2.0, y0 + bh / 2.0
    center_cell = NAMES[int((cy - y0) // ch)][int((cx - x0) // cw)]
    result = {"diagnostics": diag, "cells": cells, "taiji_center_px": [round(cx, 1), round(cy, 1)],
              "taiji_center_in_cell": center_cell,
              "judgement_rule": "覆盖率缺失 ≥33.3% 判缺角；<33.3% 判内收（当代通行门槛，非古法）"}
    with open(os.path.join(args.out, "jiugong.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out, "cells_ascii.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(ascii_out))

    S = 3
    big = im.resize((W * S, H * S), Image.LANCZOS).convert("RGBA")
    ov = Image.new("RGBA", big.size, (0, 0, 0, 0))
    miss = ~unit
    miss[:y0, :] = False; miss[y1+1:, :] = False; miss[:, :x0] = False; miss[:, x1+1:] = False
    arr = np.zeros((H, W, 4), np.uint8); arr[miss] = (179, 38, 30, 70)
    ov = Image.alpha_composite(ov, Image.fromarray(arr, "RGBA").resize(big.size, Image.NEAREST))
    d = ImageDraw.Draw(ov)
    for i in range(4):
        d.line([(x0 + i * cw) * S, y0 * S, (x0 + i * cw) * S, y1 * S], fill=(20, 96, 63, 230), width=2)
        d.line([x0 * S, (y0 + i * ch) * S, x1 * S, (y0 + i * ch) * S], fill=(20, 96, 63, 230), width=2)
    d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], outline=(154, 103, 15, 255), width=2)
    for cell in cells:
        px, py = cell["box"][0] * S, cell["box"][1] * S
        d.rectangle([px + 3, py + 3, px + 300, py + 62], fill=(255, 255, 255, 232), outline=(214, 210, 202))
        d.text((px + 10, py + 8), cell["grid"], font=font(19, True), fill=(26, 26, 26))
        col = (179, 38, 30) if cell["missing_pct"] >= 33.3 else (
            (154, 103, 15) if cell["missing_pct"] >= 12 else (20, 96, 63))
        d.text((px + 10, py + 34), "覆盖 %.1f%%  缺 %.1f%%" % (cell["coverage_pct"], cell["missing_pct"]),
               font=font(15), fill=col)
    d.ellipse([cx * S - 8, cy * S - 8, cx * S + 8, cy * S + 8], outline=(20, 96, 63, 255), width=3)
    Image.alpha_composite(big, ov).convert("RGB").save(os.path.join(args.out, "overlay.png"))

    print(json.dumps({"bbox": diag["bbox_px"], "taiji_in": center_cell,
                      "cells": [[c["grid"], c["coverage_pct"], c["missing_pct"]] for c in cells]},
                     ensure_ascii=False))
    if pxm and args.mm_height:
        print("垂直尺寸链校验偏差: %.2f%%" % diag["vert_chain_dev_pct"])
    if pxm and args.area_sum:
        print("面积校验偏差: %.2f%%" % diag["area_sum_check"]["dev_pct"])
    print("输出目录: %s" % os.path.abspath(args.out))


if __name__ == "__main__":
    main()
