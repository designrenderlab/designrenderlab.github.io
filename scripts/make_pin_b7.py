"""Build the Pinterest pin for Coohom vs Foyr Neo (B7), 1000 x 1500.

Layout: a crop of the article's own thumbnail across the top, then the one
number the article turns on — five seats on each side — on a navy panel.
Run from designrenderlab-site/:  python3 scripts/make_pin_b7.py
"""
from PIL import Image, ImageDraw, ImageFont

W, H = 1000, 1500
NAVY = (15, 23, 42)
WHITE = (246, 248, 251)
GREY = (148, 163, 184)
MINT = (52, 211, 153)
FAINT = (30, 41, 59)

BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def centered(draw, y, text, fnt, fill):
    bbox = draw.textbbox((0, 0), text, font=fnt)
    draw.text(((W - bbox[2]) / 2, y), text, font=fnt, fill=fill)
    return y + bbox[3]


canvas = Image.new("RGB", (W, H), NAVY)

# --- photo strip -----------------------------------------------------------
photo = Image.open("assets/images/b7-thumb.jpg").convert("RGB")
scale = W / photo.width
photo = photo.resize((W, int(photo.height * scale)), Image.LANCZOS)
top_h = 560
top = photo.crop((0, max(0, (photo.height - top_h) // 2), W, max(0, (photo.height - top_h) // 2) + top_h))
canvas.paste(top, (0, 0))

draw = ImageDraw.Draw(canvas)

# soft fade under the photo
for i in range(80):
    y = top_h + i
    alpha = int(255 * i / 80)
    draw.line([(0, y), (W, y)], fill=tuple(int(NAVY[c] * alpha / 255 + photo.getpixel((10, top_h - 1))[c] * (1 - alpha / 255)) for c in range(3)))

draw = ImageDraw.Draw(canvas)

# --- text ----------------------------------------------------------------
y = top_h + 46
y = centered(draw, y, "FIVE SEATS, TWO PRICES", font(BOLD, 40), MINT) + 16
y = centered(draw, y, "What a five-person design-build", font(BOLD, 62), WHITE) + 6
y = centered(draw, y, "firm pays for design software", font(BOLD, 62), WHITE) + 54

# two price blocks
left = (60, y, 480, y + 330)
right = (520, y, 940, y + 330)

def block(box, label, price, note, accent):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=28, fill=FAINT, outline=accent, width=3)
    draw.text((x0 + 30, y0 + 28), label, font=font(BOLD, 30), fill=GREY)
    draw.text((x0 + 30, y0 + 92), price, font=font(BOLD, 92), fill=accent)
    draw.text((x0 + 30, y0 + 210), note, font=font(REG, 26), fill=WHITE)

block(left, "COOHOM ELITE × 5", "$5,000", "a year, $83 a seat", MINT)
block(right, "FOYR PREMIUM × 5", "$1,236", "a year, five users", (248, 113, 113))

y = left[3] + 56
y = centered(draw, y, "The cheaper one cannot hand a", font(REG, 40), WHITE) + 4
y = centered(draw, y, "construction drawing to the crew.", font(REG, 40), WHITE) + 40

# rule + footer
draw.line([(120, y), (W - 120, y)], fill=FAINT, width=2)
y += 34
y = centered(draw, y, "Read the plan-by-plan breakdown", font(BOLD, 32), WHITE)
y = centered(draw, y + 6, "designrenderlab.github.io", font(REG, 32), MINT)

canvas.save("pins/pin-coohom-vs-foyr-neo-1000x1500.jpg", "JPEG", quality=90, optimize=True)
print("saved pins/pin-coohom-vs-foyr-neo-1000x1500.jpg", canvas.size)
