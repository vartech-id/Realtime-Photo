from pathlib import Path
from typing import Tuple
from PIL import Image, ImageDraw, ImageFont
import re
from .config import CONFIG
from ..settings import RESULT_DIR
from .files import next_file_id, build_result_name

def _parse_color(val: str) -> Tuple[int,int,int,int]:
    v = val.strip()
    if v.startswith("#") and len(v)==7:
        r=int(v[1:3],16); g=int(v[3:5],16); b=int(v[5:7],16); return (r,g,b,255)
    m = re.match(r"rgba?\(([^)]+)\)", v, re.I)
    if m:
        parts=[x.strip() for x in m.group(1).split(",")]
        r,g,b=[int(float(p)) for p in parts[:3]]
        a=int(float(parts[3])*255) if len(parts)==4 else 255
        return (r,g,b,a)
    return (255,255,255,255)

def _load_font(font_path: Path, size: int):
    try:
        return ImageFont.truetype(str(font_path), size)
    except Exception:
        try:
            return ImageFont.truetype("C:\\Windows\\Fonts\\arialbd.ttf", size)
        except Exception:
            return ImageFont.load_default()

def _autofit(draw: ImageDraw.ImageDraw, text: str, font_path: Path, start: int, max_w: int, min_sz: int):
    s = start
    f = _load_font(font_path, s)
    while s > min_sz and draw.textlength(text, font=f) > max_w:
        s -= 1; f = _load_font(font_path, s)
    return f

def bake_result(src_jpg: Path, choice: str, name_text: str):
    cfg = CONFIG.get()
    overlays = cfg["overlays"]
    tcfg_all = cfg["text"]
    defaults = tcfg_all.get("defaults", {})
    font_path = Path(tcfg_all.get("font_path", "C:\\Windows\\Fonts\\arialbd.ttf"))

    tcfg = tcfg_all[choice]
    x = int(tcfg["x"]); y = int(tcfg["y"])
    max_w = int(tcfg["max_width"])
    font_size = int(tcfg["font_size"])
    color = _parse_color(tcfg["color"])
    stroke_color = _parse_color(tcfg["stroke_color"])
    stroke_w = int(tcfg.get("stroke_width", defaults.get("stroke_width", 3)))
    align = tcfg.get("align", defaults.get("align", "left")).lower()
    min_font = int(defaults.get("min_font_size", 28))
    fit_mode = tcfg.get("fit_mode", defaults.get("fit_mode", "shrink"))

    img = Image.open(src_jpg).convert("RGBA")
    overlay_img = Image.open(Path(overlays[choice])).convert("RGBA")

    canvas = Image.new("RGBA", img.size, (0,0,0,0))
    canvas.alpha_composite(img)
    canvas.alpha_composite(overlay_img)

    draw = ImageDraw.Draw(canvas)
    font = _autofit(draw, name_text, font_path, font_size, max_w, min_font) if fit_mode=="shrink" else _load_font(font_path, font_size)

    tw = draw.textlength(name_text, font=font)
    if align == "left":
        tx = x
    elif align == "center":
        tx = x - int(tw//2)
    else:  # right
        tx = x - int(tw)

    draw.text((tx, y), name_text, font=font, fill=color, stroke_width=stroke_w, stroke_fill=stroke_color)

    file_id = next_file_id()
    out_name = build_result_name(file_id)
    out_path = RESULT_DIR / out_name
    canvas.convert("RGB").save(out_path, "JPEG", quality=93, optimize=True, progressive=True)
    return file_id, out_path
