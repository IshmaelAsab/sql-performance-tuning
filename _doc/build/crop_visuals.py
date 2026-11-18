r"""Cut each report visual out of the full-page captures in img\report, using the visual's position in the PBIR
page definition, so the decision-science report can show every chart large.

    py -3.12 -I crop_visuals.py      ->  img\visuals\<page>_<nn>.png, data\visuals.json
The captures are 1280 x 720 pages rendered at about 1.9x; the canvas is located from the red header band.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PAGES = ROOT / "PBIReport.Report" / "definition" / "pages"
SRC, OUT = HERE / "img" / "report", HERE / "img" / "visuals"
SLUG = {"Executive": "executive", "Scaling": "scaling", "Index lab": "index_lab", "Composite": "composite", "Rewrites": "rewrites",
        "Subscribers": "subscribers", "Households": "households", "Prices": "prices", "Data quality": "data_quality",
        "Glossary": "glossary", "Pattern detail": "pattern_detail"}
FRAME = {"shape", "pageNavigator", "actionButton"}


def canvas(img):
    a = np.asarray(img.convert("RGB")).astype(int)
    row = a[20]
    red = np.where((row[:, 0] > 200) & (row[:, 1] < 40) & (row[:, 2] < 40))[0]
    x0, x1 = red.min(), red.max()
    s = (x1 - x0 + 1) / 1280
    col = a[:, (x0 + x1) // 2]
    redy = np.where((col[:, 0] > 200) & (col[:, 1] < 40) & (col[:, 2] < 40))[0]
    y0 = max(0, redy.max() + 1 - round(62 * s))
    return x0, y0, s


def title_of(v):
    try:
        return v["visual"]["visualContainerObjects"]["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"].strip("'").replace("''", "'")
    except (KeyError, IndexError):
        return ""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.png"):
        f.unlink()
    order = json.loads((PAGES / "pages.json").read_text(encoding="utf-8"))["pageOrder"]
    result = []
    for pid in order:
        page = json.loads((PAGES / pid / "page.json").read_text(encoding="utf-8"))
        slug = SLUG[page["displayName"]]
        img = Image.open(SRC / f"{slug}.png")
        x0, y0, s = canvas(img)
        vis = []
        for vf in (PAGES / pid / "visuals").glob("*/visual.json"):
            v = json.loads(vf.read_text(encoding="utf-8"))
            t, p = v["visual"]["visualType"], v["position"]
            if t in FRAME or p["y"] < 60 or p["y"] >= 680:
                continue  # header band, navigator, footer note and as-of card
            if t == "textbox" and slug != "glossary":
                continue
            fields = [pr["queryRef"] for role in v["visual"].get("query", {}).get("queryState", {}).values() for pr in role.get("projections", [])]
            vis.append(dict(type=t, title=title_of(v), fields=fields, x=p["x"], y=p["y"], w=p["width"], h=p["height"]))
        vis.sort(key=lambda d: (d["y"], d["x"]))
        for i, d in enumerate(vis, 1):
            box = (int(x0 + d["x"] * s) - 2, int(y0 + d["y"] * s) - 2, int(x0 + (d["x"] + d["w"]) * s) + 2, int(y0 + (d["y"] + d["h"]) * s) + 2)
            name = f"{slug}_{i:02d}.png"
            img.crop(box).save(OUT / name)
            d.update(page=page["displayName"], slug=slug, file=name, role=("headline" if d["y"] < 150 else "kpi" if d["h"] <= 90 else "core"))
            result.append(d)
    (HERE / "data" / "visuals.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    from collections import Counter
    print(len(result), "visuals cropped", Counter(r["role"] for r in result))


if __name__ == "__main__":
    main()
