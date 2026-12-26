"""Draws the certificate text on the uploaded template and turns it into a PDF."""
import glob
import io
import os
import re
import threading
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps

import db
import layout as L

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_SIDE = 3508  # A4 at 300 dpi; larger uploads are scaled down
NOT_A_COLLEGE = {"", "-", "na", "n/a", "none", "other organization not listed here"}

_render_lock = threading.Semaphore(2)  # keeps memory low on small servers
_cache = {}


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def nice_name(name):
    """'KARTIK kumar' -> 'Kartik Kumar'. Initials such as 'M S' stay as they are."""
    return " ".join(w.capitalize() if (w.isupper() and len(w) > 2) or w.islower() else w
                    for w in clean(name).split(" "))


@lru_cache(maxsize=64)
def font(weight, size):
    return ImageFont.truetype(os.path.join(HERE, "fonts", f"Inter-{weight}.otf"), size)


def prepare_template(data):
    """Check an uploaded JPG/PNG and return (bytes, mime) ready to store."""
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ("JPEG", "PNG"):
            raise ValueError
        img.load()
    except Exception:
        raise ValueError("Please upload a valid JPG or PNG image.")
    fmt = img.format
    turned = ImageOps.exif_transpose(img)
    if max(turned.size) <= MAX_SIDE and turned.size == img.size:
        return data, "image/png" if fmt == "PNG" else "image/jpeg"
    turned.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    buf = io.BytesIO()
    turned.convert("RGB").save(buf, "JPEG", quality=95)
    return buf.getvalue(), "image/jpeg"


def _open(data):
    img = Image.open(io.BytesIO(data))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, "white")
        bg.paste(img, mask=img.split()[-1])
        return bg
    return img.convert("RGB")


def template_for(event):
    """The event's own template, else the default one, else a file in backend/template/."""
    row = db.one("SELECT key, updated_at FROM tf_templates WHERE key IN (%s, '') ORDER BY key DESC LIMIT 1", (event,))
    if row:
        tag = (row["key"], row["updated_at"])
        if _cache.get("tag") != tag:
            data = db.one("SELECT data FROM tf_templates WHERE key=%s", (row["key"],))
            _cache.update(img=_open(bytes(data["data"])), tag=tag)
        return _cache["img"].copy()
    files = sorted(f for f in glob.glob(os.path.join(HERE, "template", "*"))
                   if f.lower().endswith((".png", ".jpg", ".jpeg")))
    if not files:
        raise LookupError("No certificate template has been uploaded yet.")
    with open(files[0], "rb") as f:
        return _open(f.read())


def wrap(parts, widths, sx):
    """Split coloured pieces into lines; line n may be as wide as widths[n] (last one repeats)."""
    fonts = {L.BLUE: font(L.BODY_BLUE[0], round(L.BODY_BLUE[1] * sx)),
             L.BLACK: font(L.BODY_BLACK[0], round(L.BODY_BLACK[1] * sx))}
    space = fonts[L.BLUE].getlength(" ")
    lines, line, width = [], [], 0
    for text, color in parts:
        for word in text.split(" "):
            ww = fonts[color].getlength(word)
            limit = (widths[min(len(lines), len(widths) - 1)] + L.BODY_SLACK) * sx
            if line and width + space + ww > limit:
                lines.append((line, width))
                line, width = [], 0
            width += (space if line else 0) + ww
            line.append((word, color, ww))
    if line:
        lines.append((line, width))
    return lines, fonts, space


def render(name, college, event):
    img = template_for(event)
    W, H = img.size
    sx, sy = W / L.BASE_W, H / L.BASE_H
    draw = ImageDraw.Draw(img)

    def baseline(f, ref, top):
        """Y of the baseline that puts the top of `ref` at `top`, so every name sits level."""
        return top * sy - f.getbbox(ref, anchor="ls")[1]

    for item in (L.COP, L.LINE_1):
        f = font(item["font"], round(item["size"] * sx))
        draw.text((sum(item["x"]) / 2 * sx, baseline(f, item["text"], item["y"])), item["text"],
                  font=f, fill=item["color"], anchor="ms")

    n = L.LINE_2
    name, size = nice_name(name), round(n["size"] * sx)
    y = baseline(font(n["font"], size), n["ref"], n["y"])
    while font(n["font"], size).getlength(name) > n["max_width"] * sx and size > 12:
        size -= 1
    draw.text((sum(n["x"]) / 2 * sx, y), name, font=font(n["font"], size), fill=n["color"], anchor="ms")

    college = clean(college)
    if college.lower() in NOT_A_COLLEGE:
        college = ""
    lines, fonts, space = wrap(L.body_parts(college, clean(event)), [b - a for a, b, _ in L.BODY_LINES], sx)
    for i, (words, width) in enumerate(lines):
        x0, x1, top = L.BODY_LINES[min(i, len(L.BODY_LINES) - 1)]
        top += max(0, i - len(L.BODY_LINES) + 1) * L.BODY_STEP
        x, y = (x0 + x1) / 2 * sx - width / 2, baseline(fonts[L.BLUE], "Sg", top)
        for word, color, ww in words:
            draw.text((x, y), word, font=fonts[color], fill=color, anchor="ls")
            x += ww + space
    return img


def pdf(name, college, event):
    with _render_lock:
        img = render(name, college, event)
        buf = io.BytesIO()
        img.save(buf, "PDF", resolution=max(img.size) / 11.69, quality=92)  # A4 size
        return buf.getvalue()


def preview(name, college, event):
    with _render_lock:
        img = render(name, college, event)
        img.thumbnail((1754, 1754))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=88)
        return buf.getvalue()
