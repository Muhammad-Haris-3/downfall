"""Draw the two page backgrounds (sidebar, icon tiles, card frames, titles).
Power BI visuals sit on top with transparent backgrounds. Run: python powerbi/background.py
Layout is in 1280x720 canvas units; drawn at 2x for sharpness.
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2
BG, SIDE, CARD, LINE = "#0B0F1E", "#0F1427", "#131A2E", "#232B45"
TEXT, MUTED, ACCENT = "#E8EBF5", "#8A93AD", "#7C5CFF"
FONT, BOLD, EMOJI = "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/seguiemj.ttf"
f = lambda path, size: ImageFont.truetype(path, size * S)

KPI_X = [216, 428, 640, 852, 1064]            # 5 cards, 200 wide, y 80-168
TILES = {"A": (216, 180, 628, 264), "B": (856, 180, 408, 264),
         "C": (216, 456, 388, 248), "D": (616, 456, 648, 248)}

PAGES = {
    "ridership": dict(
        title="Ridership · How New York Rides",
        sub="130.2M bike-share trips · Jan 2024 – Oct 2026",
        kpis=[("🚲", "#7C5CFF", "Total Trips"), ("📅", "#4F8EF7", "Avg Trips / Day"),
              ("⚡", "#F5A524", "E-bike Share"), ("🎫", "#2EC4B6", "Member Share"),
              ("📍", "#E5484D", "Stations")],
        tiles={"A": "Monthly Trips · 2024 vs 2025 vs 2026", "B": "Where New York Rides",
               "C": "Rain Cuts Ridership · Avg Trips / Day", "D": "When New York Rides · Hour × Weekday"}),
    "stockouts": dict(
        title="Stockouts · When Stations Run Dry",
        sub="Every empty station logged live · 21 Aug – 22 Nov 2026",
        kpis=[("🚫", "#E5484D", "Empty Episodes"), ("📍", "#7C5CFF", "Stations Ran Empty"),
              ("⏳", "#F5A524", "Total Empty Hours"), ("🕒", "#4F8EF7", "Avg Minutes Empty"),
              ("🕕", "#2EC4B6", "Peak Hour")],
        tiles={"A": "Stockouts by Hour of Day", "B": "Where Stations Run Dry",
               "C": "Top 8 Stations by Empty Hours", "D": "Quiet ≠ Unwanted · Avg Empty Hours by Traffic Level"}),
}


def box(d, x, y, w, h, fill=CARD, r=12, outline=LINE):
    d.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], r * S, fill=fill, outline=outline, width=S)


def draw(name, p):
    im = Image.new("RGB", (1280 * S, 720 * S), BG)
    # Soft accent glows behind the header and lower-left, so the page is not flat.
    glow = Image.new("RGB", im.size, BG)
    g = ImageDraw.Draw(glow)
    g.ellipse([780 * S, -260 * S, 1400 * S, 260 * S], fill="#2A1F6B")
    g.ellipse([120 * S, 520 * S, 620 * S, 900 * S], fill="#14294F")
    im = Image.blend(im, glow.filter(ImageFilter.GaussianBlur(120 * S)), 0.9)
    d = ImageDraw.Draw(im)

    # Sidebar: brand, nav, footer.
    d.rectangle([0, 0, 196 * S, 720 * S], fill=SIDE)
    d.line([196 * S, 0, 196 * S, 720 * S], fill=LINE, width=S)
    box(d, 20, 22, 36, 36, fill=ACCENT, r=10, outline=None)
    d.text((38 * S, 40 * S), "🚲", font=f(EMOJI, 18), embedded_color=True, anchor="mm")
    d.text((66 * S, 24 * S), "Downfall", font=f(BOLD, 17), fill=TEXT)
    d.text((66 * S, 45 * S), "NYC bike-share", font=f(FONT, 10), fill=MUTED)
    d.text((20 * S, 96 * S), "DASHBOARD", font=f(BOLD, 9), fill=MUTED)
    for i, (key, icon, label) in enumerate([("ridership", "📈", "Ridership"), ("stockouts", "🚫", "Stockouts")]):
        y = 116 + i * 44
        if key == name:
            box(d, 12, y, 172, 36, fill="#1E1A3F", r=10, outline=None)
            d.rectangle([12 * S, (y + 8) * S, 15 * S, (y + 28) * S], fill=ACCENT)
        d.text((36 * S, (y + 18) * S), icon, font=f(EMOJI, 13), embedded_color=True, anchor="mm")
        d.text((54 * S, (y + 18) * S), label, font=f(BOLD if key == name else FONT, 12),
               fill=TEXT if key == name else MUTED, anchor="lm")
    box(d, 12, 600, 172, 104, fill="#141A33", r=12)
    d.text((24 * S, 614 * S), "“A station with no bikes\nrecords no demand.”", font=f(FONT, 10), fill=TEXT, spacing=4 * S)
    d.text((24 * S, 660 * S), "Data: GBFS feed + trip files\nBuilt by Muhammad Haris", font=f(FONT, 9), fill=MUTED, spacing=3 * S)

    # Header.
    d.text((216 * S, 18 * S), p["title"], font=f(BOLD, 20), fill=TEXT)
    d.text((216 * S, 46 * S), p["sub"], font=f(FONT, 11), fill=MUTED)
    box(d, 1064, 18, 200, 44, fill=CARD, r=10)            # slicer slot

    # KPI cards: icon tile + label; the value is a Power BI card at (x+64, y+34).
    for x, (icon, color, label) in zip(KPI_X, p["kpis"]):
        box(d, x, 80, 200, 88)
        tint = Image.new("RGB", (1, 1), color).getpixel((0, 0))
        tint = "#%02x%02x%02x" % tuple(int(c * 0.28 + b * 0.72) for c, b in zip(tint, (19, 26, 46)))
        box(d, x + 14, 104, 40, 40, fill=tint, r=10, outline=color)
        d.rounded_rectangle([(x + 14) * S, 164 * S, (x + 186) * S, 166 * S], S, fill=color)
        d.text(((x + 34) * S, 124 * S), icon, font=f(EMOJI, 18), embedded_color=True, anchor="mm")
        d.text(((x + 66) * S, 94 * S), label, font=f(FONT, 11), fill=MUTED)

    # Chart tiles with baked titles; the visual goes at (x+8, y+36, w-16, h-44).
    for key, (x, y, w, h) in TILES.items():
        box(d, x, y, w, h)
        d.text(((x + 16) * S, (y + 12) * S), p["tiles"][key], font=f(BOLD, 13), fill=TEXT)

    # Power BI shows the image at its pixel size, so save it at exactly the canvas size.
    im.resize((1280, 720), Image.LANCZOS).save(f"powerbi/bg_{name}.png", dpi=(96, 96))


for name, page in PAGES.items():
    draw(name, page)
print("ok")
