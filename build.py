#!/usr/bin/env python3
"""
DesignRenderLab — static site generator.

    python3 build.py                                  # build with the GitHub Pages URL
    SITE_URL=https://designrenderlab.com python3 build.py   # build for the custom domain

Content lives in content/posts/*.md and content/pages/*.md. Adding a post means
dropping one .md file in content/posts/ and running the build again: the home
page, the archive, the article page, sitemap.xml, rss.xml and every internal
link are regenerated from that folder.

Output is plain HTML written next to this script (repo root for GitHub Pages):
    index.html  posts/index.html  posts/<slug>/index.html
    about.html  contact.html  affiliate-disclosure.html  privacy-policy.html
    404.html  robots.txt  sitemap.xml  rss.xml  .nojekyll
"""
from __future__ import annotations

import datetime as dt
import email.utils
import html
import os
import re
import shutil
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "content" / "posts"
PAGES_DIR = ROOT / "content" / "pages"

SITE_NAME = "DesignRenderLab"
SITE_URL = os.environ.get("SITE_URL", "https://designrenderlab.github.io").rstrip("/")
AUTHOR = "Mike Hwang"
EMAIL = "sis00337@gmail.com"
TAGLINE = "Independent tests of AI design, render and virtual staging tools — judged by whether they survive the build."
# Who the tests are written for, and the currency they are priced in. Shown on
# the home page and on About, because a US listing price and an MLS rule only
# mean something to a reader working in that market.
AUDIENCE_NOTE = "Written for US &amp; Canadian stagers and design-build teams · All prices in USD"
DEFAULT_OG = "og-default.png"
CALCULATOR_OG = "calc-staging-cost-og.jpg"
GA4_MEASUREMENT_ID = "G-0VMTD618ZX"
BUILT = dt.date.today()

# Visitor counter. A free third-party counter service backs the Today/Total
# numbers in the footer, because GitHub Pages cannot run a server of its own.
# "Today" is a date key under the same namespace, so it rolls over at 00:00 UTC;
# "Total" is one running key. A page view is counted once per browser session
# (sessionStorage), so moving between pages shows the same numbers.
COUNTER_API = "https://abacus.jasoncameron.dev"
COUNTER_NAMESPACE = "designrenderlab"
COUNTER_TOTAL_KEY = "total-visits"
# Off since 8 Dec 2026: small public numbers read as "nobody comes here", and the
# counter called a third-party server on every page. GA4 already has the visits.
# Set True to bring the footer badge and its script back.
SHOW_VISIT_COUNTER = False
STYLE_VERSION = "2026-12-11d"
# Content-Security-Policy. GitHub Pages cannot set response headers, so it is sent
# as a <meta http-equiv> tag in every page's <head> instead.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' https://www.googletagmanager.com",
    "connect-src 'self' https://*.google-analytics.com https://*.analytics.google.com https://*.googletagmanager.com",
    "img-src 'self' data: https://*.google-analytics.com https://*.googletagmanager.com",
    "style-src 'self'",
    "font-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "upgrade-insecure-requests",
])
# Old post URLs (old slug -> new slug). Each old folder gets a small redirect page.
REDIRECTS = {
    "collov-ai-review-2027": "collov-ai-review",
    "virtual-staging-ai-pricing-2027": "virtual-staging-ai-pricing",
}

NAV = [
    ("index.html", "Home", "home"),
    ("posts/index.html", "Tests", "tests"),
    ("tools/staging-cost-calculator/", "Cost calculator", "tools"),
    ("about.html", "About", "about"),
    ("contact.html", "Contact", "contact"),
]

# "Next on the bench" — the planned posts after the latest one, in publication order.
# Hand-written, but an entry whose slug is already live drops off by itself, so a
# post scheduled with publish_at (see load_posts) leaves the bench on the morning
# it goes live. The home page shows the first two entries still to come.
UPCOMING = [
    ("REimagineHome vs Collov AI: one kitchen, two free tiers", "The same kitchen photo through both free plans, and what each one redrew.", "14 December", "reimaginehome-vs-collov-ai"),
    ("HomeDesignsAI pricing: which plan includes virtual staging", "The plan cards, the FAQ and the support team's written answer, side by side.", "18 December", "homedesignsai-pricing"),
    ("Foyr Neo review: the free trial, three 4K renders and a measured drawing", "What the 14-day trial renders and exports, and how many 4K renders each plan really buys.", "21 December", "foyr-neo-review"),
    ("Virtual staging for new construction and spec homes", "What a builder should check before an AI-staged photo of a new home goes out.", "after 21 December", ""),
]

# Posts go live at 07:30 in Seoul on their publish_date unless the front matter
# sets publish_at (ISO 8601 with an offset). Until then build.py leaves them out
# of every page, the sitemap and the feed; the scheduled deploy in
# .github/workflows/pages.yml rebuilds at that minute. DRL_INCLUDE_FUTURE=1
# builds them anyway, for a local preview.
RELEASE_TZ = dt.timezone(dt.timedelta(hours=9))
RELEASE_TIME = dt.time(7, 30)


# The five sections a reader of a long test looks for first, matched on the
# article's own h2 text to build the jump list at the top of the page.
JUMP_GROUPS = [
    ("Short answer", ("short answer", "quick answer")),
    ("Pricing", ("pricing", "cost per photo", "what a photo costs", "$19 plan")),
    ("Test", ("our test", "what one upload", "our own renders")),
    ("FAQ", ("faq",)),
    ("Verdict", ("verdict",)),
]


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def esc(s: str) -> str:
    return html.escape(s, quote=False)


def attr(s: str) -> str:
    return html.escape(s, quote=True)


def slugify(s: str) -> str:
    s = re.sub(r"[`*_]", "", s).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"


def fmt_date(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{d.day} {d.strftime('%B')} {d.year}"


def latest_cta(post: dict | None) -> str:
    """What the hero button promises, in the words of the post's own category —
    the newest post is a guide as often as a comparison."""
    if not post:
        return "Read the tests →"
    noun = {
        "Guides": "guide",
        "Reviews": "review",
        "Pricing": "pricing test",
        "Comparisons": "comparison",
    }.get(post.get("category", ""), "test")
    return f"Read the latest {noun} →"


def prices_label(post: dict) -> str:
    """The date the prices in a post were last read on the vendor's page.

    A post is often edited later (a new section, a corrected number) without
    every price being re-read, so the article's update date and its price-check
    date are shown separately instead of one date standing for both. A post may
    give prices_checked_label instead of a single date when its prices were read
    from different vendors on different days."""
    if post.get("prices_checked_label"):
        return post["prices_checked_label"]
    return fmt_date(post.get("prices_checked") or post.get("last_checked") or post["publish_date"])


def rel(depth: int, path: str = "") -> str:
    return "../" * depth + path


def email_link(depth: int, keep_text: str | None = None) -> str:
    """The contact address as a link that never puts a working address in the HTML.

    The user and domain parts are written backwards in data attributes and
    assets/js/main.js turns the link into a mailto: showing the address. The
    link's own text is written as "user at domain", which a reader can retype
    even when JavaScript never runs or the mail link does not open, while a
    scraper looking for an address does not find one. keep_text puts a label in
    front of the address ("Email us (user at domain)")."""
    user, _, domain = EMAIL.partition("@")
    readable = f"{user} at {domain}"
    label = f"{keep_text} ({readable})" if keep_text else readable
    return (
        f'<a class="js-email" data-u="{attr(user[::-1])}" data-d="{attr(domain[::-1])}"'
        f' data-label="{attr(keep_text or "")}" href="{attr(rel(depth, "contact.html"))}">'
        f'{esc(label)}</a>'
    )


EMAIL_TOKEN = "{{EMAIL_LINK}}"
_MAILTO_A = re.compile(r'<a\b[^>]*\bhref="mailto:[^"]*"[^>]*>(.*?)</a>', re.S)


def obfuscate_email(html_frag: str, depth: int) -> str:
    """Swap {{EMAIL_LINK}}, any mailto: link and any bare address in rendered
    HTML for email_link(), so markdown pages can write the address normally."""
    html_frag = html_frag.replace(EMAIL_TOKEN, email_link(depth))

    def swap(m: re.Match) -> str:
        text = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        return email_link(depth, None if (not text or "@" in text) else text)

    html_frag = _MAILTO_A.sub(swap, html_frag)
    for form in {EMAIL, esc(EMAIL)}:
        html_frag = html_frag.replace(form, email_link(depth))
    return html_frag


def fix_href(href: str, depth: int) -> str:
    if href.startswith("/") and not href.startswith("//"):
        return rel(depth, href.lstrip("/"))
    return href


# Affiliate tracking parameters used by the programs this site belongs to
# (Rewardful "?via=", FirstPromoter "?fpr=", and Foyr's own portal
# "foyr.com/partners?id="). A link carrying one of them is a paid endorsement:
# mark it sponsored so search engines and readers see it as what it is, on top
# of the disclosure line every post carries.
AFFILIATE_PARAMS = ("?via=", "&via=", "?fpr=", "&fpr=")
AFFILIATE_LINK_PREFIXES = ("https://foyr.com/partners?id=", "https://www.foyr.com/partners?id=")


def link_rel(href: str) -> str:
    if any(p in href for p in AFFILIATE_PARAMS) or href.startswith(AFFILIATE_LINK_PREFIXES):
        return ' rel="sponsored noopener"'
    if href.startswith("http"):
        return ' rel="noopener"'
    return ""


# --------------------------------------------------------------------------- #
# images: real width/height on every <img>, WebP first where a .webp exists
# --------------------------------------------------------------------------- #
IMAGES_DIR = ROOT / "assets" / "images"
LAZY = ' loading="lazy" decoding="async"'
HERO_ATTRS = ' fetchpriority="high"'
_SIZE_CACHE: dict[str, tuple[int, int] | None] = {}


def image_size(name: str) -> tuple[int, int] | None:
    """(width, height) of a PNG or JPEG in assets/images, read from the file
    header so the build needs no imaging library. None when unreadable."""
    if name in _SIZE_CACHE:
        return _SIZE_CACHE[name]
    size = None
    try:
        data = (IMAGES_DIR / name).read_bytes()
    except OSError:
        data = b""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        size = struct.unpack(">II", data[16:24])
    elif data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0x01, 0xFF) or 0xD0 <= marker <= 0xD7:
                i += 2 if marker != 0xFF else 1
                continue
            seg = struct.unpack(">H", data[i + 2:i + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                size = (w, h)
                break
            i += 2 + seg
    _SIZE_CACHE[name] = size
    return size


def image_name(href: str) -> str:
    """'../../assets/images/x.jpg' -> 'x.jpg'; '' for anything else."""
    if "assets/images/" not in href:
        return ""
    return href.split("assets/images/", 1)[1].split("?", 1)[0].split("#", 1)[0]


def webp_href(href: str, suffix: str = "") -> str:
    """Href of the WebP twin (assets/images/<stem><suffix>.webp) if it exists, else ''.
    scripts/make_webp.py writes the twins; JPEG/PNG stay as the fallback."""
    name = image_name(href)
    if not name or name.endswith(".webp"):
        return ""
    stem = name.rsplit(".", 1)[0]
    webp = f"{stem}{suffix}.webp"
    if not (IMAGES_DIR / webp).exists():
        return ""
    return href[: href.rindex(name)] + webp


def modified_date(post: dict) -> str:
    """The later of publish_date and last_checked (a page checked before it
    went live was not updated after it)."""
    return max(str(post["publish_date"]), str(post.get("last_checked", post["publish_date"])))


def picture(href: str, alt: str, extra: str = "", sizes: str = "(max-width: 760px) 92vw, 720px") -> str:
    """<img> with its real width/height, wrapped in <picture> with a WebP
    <source> when one exists. extra is raw attributes, e.g. ' loading="lazy"'."""
    size = image_size(image_name(href))
    dims = f' width="{size[0]}" height="{size[1]}"' if size else ""
    img = f'<img src="{attr(href)}" alt="{attr(alt)}"{dims}{extra}>'
    webp = webp_href(href)
    if not webp:
        return img
    webp800 = webp_href(href, "-800")
    if webp800 and size and size[0] > 1000:
        # Phones and the 720px article column take the 800px twin; wide or
        # dense screens take the full file.
        srcset = f"{attr(webp800)} 800w, {attr(webp)} {size[0]}w"
        return (f'<picture><source type="image/webp" srcset="{srcset}" '
                f'sizes="{sizes}">{img}</picture>')
    return f'<picture><source type="image/webp" srcset="{attr(webp)}">{img}</picture>'


def thumb_picture(depth: int, thumb: str, alt: str, extra: str) -> str:
    """Card / archive thumbnail at 800x450 display size. Serves the 800px WebP
    (and the 1200px one for wide or dense screens) when they exist."""
    full = rel(depth, "assets/images/" + thumb)
    if thumb.endswith(".png"):
        small = rel(depth, "assets/images/" + thumb.replace(".png", "-800.png"))
        img = (f'<img src="{attr(small)}" srcset="{attr(small)} 800w, {attr(full)} 1200w" '
               f'sizes="(max-width: 760px) 92vw, 560px" alt="{attr(alt)}" width="800" height="450"{extra}>')
    else:
        img = f'<img src="{attr(full)}" alt="{attr(alt)}" width="800" height="450"{extra}>'
    w800, w1200 = webp_href(full, "-800"), webp_href(full)
    if not w1200:
        return img
    srcset = f"{attr(w800)} 800w, {attr(w1200)} 1200w" if w800 else attr(w1200)
    return (f'<picture><source type="image/webp" srcset="{srcset}" sizes="(max-width: 760px) 92vw, 560px">'
            f"{img}</picture>")


def plain(s: str) -> str:
    """Markdown-ish text -> plain text (for meta descriptions, JSON-LD)."""
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*`_]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def split_front_matter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    meta: dict = {}
    if not m:
        return meta, text
    for line in m.group(1).splitlines():
        if not line.strip() or ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k] = [x.strip().strip('"\'') for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k] = v.strip('"').strip("'")
    return meta, text[m.end():]


# --------------------------------------------------------------------------- #
# markdown -> html
# --------------------------------------------------------------------------- #
def inline(s: str, depth: int = 0) -> str:
    tokens: list[str] = []

    def stash(html_frag: str) -> str:
        tokens.append(html_frag)
        return f"\x00{len(tokens) - 1}\x00"

    s = re.sub(r"`([^`]+)`", lambda m: stash("<code>" + esc(m.group(1)) + "</code>"), s)
    s = re.sub(
        r"!\[([^\]]*)\]\(([^)\s]+)\)",
        lambda m: stash(picture(fix_href(m.group(2), depth), m.group(1), LAZY)),
        s,
    )
    s = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda m: stash(
            f'<a href="{attr(fix_href(m.group(2), depth))}"'
            f'{link_rel(fix_href(m.group(2), depth))}>{esc(m.group(1))}</a>'
        ),
        s,
    )
    s = esc(s)

    def autolink(m: re.Match) -> str:
        url = m.group(1)
        trail = ""
        while url and url[-1] in ".,;:)":
            trail = url[-1] + trail
            url = url[:-1]
        return stash(f'<a href="{attr(url)}"{link_rel(url)}>{esc(url)}</a>') + trail

    s = re.sub(r"(https?://[^\s<|]+)", autolink, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)

    guard = 0
    while "\x00" in s and guard < 200:
        s = re.sub(r"\x00(\d+)\x00", lambda m: tokens[int(m.group(1))], s)
        guard += 1
    return s


def render_table(rows: list[str], depth: int) -> str:
    def cells(row: str) -> list[str]:
        return [c.strip() for c in row.strip().strip("|").split("|")]

    head = cells(rows[0])
    aligns = []
    if len(rows) > 1 and re.match(r"^[\s|:-]+$", rows[1]):
        for c in cells(rows[1]):
            if c.startswith(":") and c.endswith(":"):
                aligns.append("center")
            elif c.endswith(":"):
                aligns.append("right")
            else:
                aligns.append("left")
        body_rows = rows[2:]
    else:
        body_rows = rows[1:]

    def style(i: int) -> str:
        if i < len(aligns) and aligns[i] != "left":
            return f' style="text-align:{aligns[i]}"'
        return ""

    out = ['<div class="table-block"><div class="table-wrap"><table>', "<thead><tr>"]
    for i, c in enumerate(head):
        out.append(f"<th{style(i)}>{inline(c, depth)}</th>")
    out.append("</tr></thead><tbody>")
    for r in body_rows:
        out.append("<tr>")
        for i, c in enumerate(cells(r)):
            label = re.sub(r"<[^>]+>", "", head[i]) if i < len(head) else ""
            cls = ' class="rowhead"' if i == 0 else ""
            # The cell's inline content sits in one span so the mobile layout can
            # put the label on the left and the whole value on the right; without
            # it, every <a>, <strong> and text node became its own grid item.
            # A no-break space typed in a header ("(4\u00a0renders)") keeps those
            # words together in the phone label; plain() would fold it to a space.
            mlabel = plain(label.replace("\u00a0", "\x00")).replace("\x00", "\u00a0")
            out.append(
                f'<td{style(i)}{cls} data-label="{attr(mlabel)}">'
                f'<span class="cell">{inline(c, depth)}</span></td>'
            )
        out.append("</tr>")
    out.append("</tbody></table></div></div>")
    return "".join(out)


BLOCK_START = re.compile(r"^(#{1,6}\s|\||>\s|:::|[-*]\s|\d+\.\s|---+\s*$)")


def render_md(md: str, depth: int = 0, collect_toc: list | None = None) -> str:
    lines = md.split("\n")
    out: list[str] = []
    toc = collect_toc if collect_toc is not None else []
    i, n = 0, len(lines)

    while i < n:
        line = lines[i]
        s = line.strip()

        if not s:
            i += 1
            continue

        # fenced box :::answer / :::note Title / :::cta
        if s.startswith(":::") and not s.startswith("::::"):
            m = re.match(r":::(\w+)\s*(.*)$", s)
            cls, label = (m.group(1), m.group(2).strip()) if m else ("note", "")
            i += 1
            buf = []
            while i < n and lines[i].strip() != ":::":
                buf.append(lines[i])
                i += 1
            i += 1
            inner_md = "\n".join(buf).strip()
            if cls == "cta":
                links = re.findall(r"\[([^\]]+)\]\(([^)\s]+)\)", inner_md)
                btns = "".join(
                    f'<a class="btn" href="{attr(fix_href(h, depth))}"'
                    f'{link_rel(fix_href(h, depth))}>{esc(t)}</a>'
                    for t, h in links
                )
                out.append(f'<div class="cta-row">{btns}</div>')
            elif cls == "figure":
                # :::figure <image path>  /  caption markdown  /  :::
                # Optional leading lines: "alt: <text>" (descriptive alt text) and
                # "mobile: <image path>" (a one-column version served to phones).
                src = label.strip()
                opts = {}
                body_lines = inner_md.split("\n")
                while body_lines and re.match(r"^(alt|mobile|size):\s", body_lines[0]):
                    k, v = body_lines.pop(0).split(":", 1)
                    opts[k] = v.strip()
                inner_md = "\n".join(body_lines).strip()
                caption = inline(inner_md, depth) if inner_md else ""
                first_sentence = re.split(r"(?<=[.!?])\s", plain(inner_md))[0] if inner_md else ""
                alt_text = opts.get("alt") or re.sub(r"\s+", " ", re.sub(r"[*\u2014\u2013]", " ", first_sentence))[:120].strip() or "Illustration"
                raw_href = fix_href(src, depth)
                href = attr(raw_href)
                if opts.get("mobile"):
                    caption += (f' <a class="figure-full" href="{href}" target="_blank" rel="noopener">'
                                f'Open full size \u2197</a>')
                cap_html = f"<figcaption>{caption}</figcaption>" if caption else ""
                img_html = picture(raw_href, alt_text, LAZY)
                if opts.get("mobile"):
                    m_href = fix_href(opts["mobile"], depth)
                    m_webp = webp_href(m_href)
                    m_size = image_size(image_name(m_href))
                    m_dims = f' width="{m_size[0]}" height="{m_size[1]}"' if m_size else ""
                    phone = ""
                    if m_webp:
                        phone += f'<source media="(max-width: 640px)" type="image/webp" srcset="{attr(m_webp)}"{m_dims}>'
                    phone += f'<source media="(max-width: 640px)" srcset="{attr(m_href)}"{m_dims}>'
                    if img_html.startswith("<picture>"):
                        img_html = "<picture>" + phone + img_html[len("<picture>"):]
                    else:
                        img_html = "<picture>" + phone + img_html + "</picture>"
                fig_cls = "article-figure"
                d_size = image_size(image_name(raw_href))
                if opts.get("size") in ("narrow", "medium"):
                    # UI captures that read better below the full column width on desktop
                    fig_cls += f" fig-{opts['size']}"
                elif d_size and d_size[0] < 720:
                    # never stretch a small capture past its own pixels
                    fig_cls += " fig-native"
                out.append(
                    f'<figure class="{fig_cls}"><a class="figure-zoom" href="{href}" target="_blank" '
                    f'rel="noopener" title="Open the screenshot at full size">'
                    f'{img_html}</a>{cap_html}</figure>'
                )
            elif cls == "details":
                # :::details <summary text>  /  markdown  /  :::  (closed by default; no script needed)
                inner = render_md(inner_md, depth, [])
                out.append(f'<details class="box box-details"><summary>{inline(label or "Show more", depth)}</summary>{inner}</details>')
            else:
                inner = render_md(inner_md, depth, [])
                lab = f'<p class="box-label">{esc(label)}</p>' if label else ""
                out.append(f'<div class="box box-{cls}">{lab}{inner}</div>')
            continue

        # heading
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            level = len(m.group(1))
            text = m.group(2)
            hid = slugify(text)
            base, k = hid, 2
            while any(t[1] == hid for t in toc):
                hid = f"{base}-{k}"
                k += 1
            out.append(f'<h{level} id="{hid}">{inline(text, depth)}</h{level}>')
            if level in (2, 3):
                toc.append((level, hid, plain(text)))
            i += 1
            continue

        # table
        if s.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            out.append(render_table(rows, depth))
            continue

        # blockquote
        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append("<blockquote><p>" + inline(" ".join(buf), depth) + "</p></blockquote>")
            continue

        # horizontal rule
        if re.match(r"^---+$", s):
            out.append("<hr>")
            i += 1
            continue

        # ordered list
        if re.match(r"^\d+\.\s+", s):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline(x, depth)}</li>" for x in items) + "</ol>")
            continue

        # unordered list
        if re.match(r"^[-*]\s+", s):
            items = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip()))
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x, depth)}</li>" for x in items) + "</ul>")
            continue

        # paragraph
        buf = [s]
        i += 1
        while i < n and lines[i].strip() and not BLOCK_START.match(lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline(" ".join(buf), depth) + "</p>")

    return obfuscate_email("\n".join(out), depth)


def reading_time(md: str) -> int:
    md = re.sub(r"^(alt|mobile):\s.*$", "", md, flags=re.M)  # figure options are not read
    words = len(re.findall(r"[A-Za-z0-9$'’]+", plain(re.sub(r"\|", " ", md))))
    return max(1, round(words / 230))


def extract_faq(md: str) -> list[tuple[str, str]]:
    m = re.search(r"^##\s+FAQ\s*$(.*?)(?=^##\s|\Z)", md, re.S | re.M)
    if not m:
        return []
    body = m.group(1)
    pairs = []
    # questions are written as ### headings inside the :::faq block
    for pm in re.finditer(r"^###\s+(.+?)\s*\n+(.+?)(?=\n###\s|\n:::\s*$|\Z)", body, re.S | re.M):
        q, a = plain(pm.group(1)), plain(pm.group(2))
        if q and a:
            pairs.append((q, a))
    if pairs:
        return pairs
    for pm in re.finditer(r"^\*\*(.+?)\*\*\s*\n\n(.+?)(?=\n\n|\Z)", body, re.S | re.M):
        q, a = plain(pm.group(1)), plain(pm.group(2))
        if q and a:
            pairs.append((q, a))
    return pairs


# --------------------------------------------------------------------------- #
# templates
# --------------------------------------------------------------------------- #
MARK_SVG = """<svg class="brand-mark" viewBox="0 0 512 512" width="30" height="30" aria-hidden="true" focusable="false">
<rect width="512" height="512" rx="112" fill="#0F172A"/>
<polygon points="256,96 406,182.6 256,269.2 106,182.6" fill="#34D399" stroke="#0F172A" stroke-width="14" stroke-linejoin="round"/>
<polygon points="106,182.6 256,269.2 256,419 106,332.6" fill="#10B981" stroke="#0F172A" stroke-width="14" stroke-linejoin="round"/>
<polygon points="256,269.2 406,182.6 406,332.6 256,419" fill="#047857" stroke="#0F172A" stroke-width="14" stroke-linejoin="round"/>
</svg>"""


def head(
    title: str,
    description: str,
    canonical: str,
    depth: int = 0,
    og_type: str = "website",
    og_image: str = DEFAULT_OG,
    jsonld: str = "",
    extra_head: str = "",
    title_tag: str | None = None,
) -> str:
    """title_tag, when given, is what goes inside <title> (kept at 60 characters
    or fewer so search results keep it whole); title stays the longer headline
    used for og:title and twitter:title."""
    a = lambda p: attr(rel(depth, p))
    image = og_image if og_image.startswith("http") else f"{SITE_URL}/assets/images/{og_image}"
    og_size = None if og_image.startswith("http") else image_size(og_image)
    og_w, og_h = og_size or (1200, 630)
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{attr(CSP)}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{esc(title_tag or title)}</title>
<meta name="description" content="{attr(description)}">
<meta name="author" content="{attr(AUTHOR)}">
<meta name="robots" content="max-image-preview:large, max-snippet:-1, max-video-preview:-1">
<meta name="google-site-verification" content="Z4xXoZBgJOxOonbFrWPmg0i9NQxK_c56J560SHRtLr4" />
<meta name="p:domain_verify" content="5b7357aaae9c0b8dcd7738cbf7aa1b7e"/>
<meta name="impact-site-verification" value="f18ef4c2-d4f5-4e35-937b-a5ab59919817">
<!-- Google tag (gtag.js) — Google Analytics 4, property DesignRenderLab.
     consent.js loads first (not deferred): it sets the Consent Mode defaults and
     runs the GA4 config. It is a file, not an inline script, because the CSP
     allows no inline scripts. -->
<script src="{a('assets/js/consent.js')}?v={STYLE_VERSION}" data-ga="{GA4_MEASUREMENT_ID}"></script>
<script async src="https://www.googletagmanager.com/gtag/js?id={GA4_MEASUREMENT_ID}"></script>
<link rel="canonical" href="{attr(canonical)}">
<meta property="og:type" content="{attr(og_type)}">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{attr(title)}">
<meta property="og:description" content="{attr(description)}">
<meta property="og:url" content="{attr(canonical)}">
<meta property="og:image" content="{attr(image)}">
<meta property="og:image:width" content="{og_w}">
<meta property="og:image:height" content="{og_h}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{attr(title)}">
<meta name="twitter:description" content="{attr(description)}">
<meta name="twitter:image" content="{attr(image)}">
<meta name="theme-color" content="#0F172A">
<link rel="icon" href="{a('assets/images/favicon.ico')}" sizes="any">
<link rel="icon" type="image/png" href="{a('assets/images/favicon-32x32.png')}" sizes="32x32">
<link rel="icon" type="image/png" href="{a('assets/images/favicon-192x192.png')}" sizes="192x192">
<link rel="apple-touch-icon" href="{a('assets/images/apple-touch-icon.png')}">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME} — RSS" href="{a('rss.xml')}">
<link rel="preload" href="{a('assets/fonts/fraunces-normal-latin.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{a('assets/fonts/inter-normal-latin.woff2')}" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{a('assets/css/style.css')}?v={STYLE_VERSION}">
{jsonld}
{extra_head}"""


def site_header(depth: int, active: str) -> str:
    links = []
    for href, label, key in NAV:
        cls = ' class="is-active"' if key == active else ""
        links.append(f'<a href="{attr(rel(depth, href))}"{cls}>{label}</a>')
    links.append(f'<a class="nav-rss" href="{attr(rel(depth, "rss.xml"))}" aria-label="RSS feed">RSS</a>')
    return f"""<a class="skip" href="#main">Skip to content</a>
<div class="progress" aria-hidden="true"><span id="progress-bar"></span></div>
<header class="site-head">
  <div class="wrap head-inner">
    <a class="brand" href="{attr(rel(depth, 'index.html'))}" aria-label="{SITE_NAME} — home">
      {MARK_SVG}
      <span class="brand-name">DesignRender<span class="brand-accent">Lab</span></span>
    </a>
    <button class="nav-toggle" id="nav-toggle" aria-expanded="false" aria-controls="site-nav">
      <span class="nav-toggle-bar"></span><span class="nav-toggle-bar"></span><span class="nav-toggle-bar"></span>
      <span class="sr-only">Menu</span>
    </button>
    <nav class="nav" id="site-nav" aria-label="Main">
      {''.join(links)}
    </nav>
  </div>
</header>"""


VISIT_STATS_HTML = """
    <p class="foot-stats" id="visit-stats" aria-label="Page views today and in total" title="Page views, counted once per browser session. Today rolls over at 00:00 UTC.">
      <span class="stat"><span class="stat-label">Today</span><span class="stat-value" data-stat="today">&#8212;</span></span>
      <span class="stat-sep" aria-hidden="true">·</span>
      <span class="stat"><span class="stat-label">Total</span><span class="stat-value" data-stat="total">&#8212;</span></span>
    </p>"""


def site_footer(depth: int) -> str:
    a = lambda p: attr(rel(depth, p))
    return f"""<footer class="site-foot">
  <div class="wrap foot-grid">
    <div class="foot-brand">
      <a class="brand brand-foot" href="{a('index.html')}">{MARK_SVG}<span class="brand-name">DesignRender<span class="brand-accent">Lab</span></span></a>
      <p>{esc(TAGLINE)}</p>
      <p class="foot-disclosure">Some links on this site are affiliate links. If you subscribe through one, we may earn a commission at no extra cost to you. It never decides a ranking. <a href="{a('affiliate-disclosure.html')}">How this works →</a></p>
    </div>
    <div class="foot-col">
      <h3>Site</h3>
      <a href="{a('index.html')}">Home</a>
      <a href="{a('posts/index.html')}">All tests</a>
      <a href="{a('tools/staging-cost-calculator/')}">Staging cost calculator</a>
      <a href="{a('about.html')}">About</a>
      <a href="{a('contact.html')}">Contact</a>
      <a href="{a('rss.xml')}">RSS feed</a>
    </div>
    <div class="foot-col">
      <h3>Legal</h3>
      <a href="{a('affiliate-disclosure.html')}">Affiliate disclosure</a>
      <a href="{a('privacy-policy.html')}">Privacy policy</a>
      <button type="button" class="foot-link-btn" data-consent-open>Cookie settings</button>
      <a href="{a('sitemap.xml')}">Sitemap</a>
      {email_link(depth)}
    </div>
  </div>
  <div class="wrap foot-base">
    <p>© {BUILT.year} {SITE_NAME}. Researched and written by {esc(AUTHOR)}. Prices and plan terms are checked against each vendor's own pages and dated in every article.</p>
    <p class="foot-note">DesignRenderLab is reader-supported. No sponsored posts, no paid rankings.</p>{VISIT_STATS_HTML if SHOW_VISIT_COUNTER else ""}
  </div>
</footer>"""


def counter_script() -> str:
    """Footer visitor counter, inlined so it runs on every generated page.

    Two keys are read from the counter service: today's date key (UTC) and the
    running total. One session-day marker in sessionStorage covers both, so a
    browser counts once a day and only reads after that, whether the reader is
    reloading the page, moving between pages, or coming back later the same
    day. Both keys move together, so Total never falls behind Today. If the
    service is unreachable the badge keeps its em-dash placeholder instead of
    printing a wrong figure.
    """
    return f"""<script>
/* Visitor counter — count this visit once per browser session, then read. */
(function () {{
  "use strict";
  var API = "{COUNTER_API}";
  var NS = "{COUNTER_NAMESPACE}";
  var TOTAL_KEY = "{COUNTER_TOTAL_KEY}";
  var SEEN = "drl.seen.";

  function utcDay() {{
    var d = new Date();
    var p = function (n) {{ return n < 10 ? "0" + n : "" + n; }};
    return d.getUTCFullYear() + "-" + p(d.getUTCMonth() + 1) + "-" + p(d.getUTCDate());
  }}

  function seen(key) {{
    try {{ return window.sessionStorage.getItem(SEEN + key) === "1"; }} catch (e) {{ return false; }}
  }}

  function mark(key) {{
    try {{ window.sessionStorage.setItem(SEEN + key, "1"); }} catch (e) {{}}
  }}

  function read(path) {{
    return fetch(API + path, {{ cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer" }})
      .then(function (r) {{
        if (r.status === 404) return {{ value: 0 }};
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      }});
  }}

  function paint(name, value) {{
    var el = document.querySelector('[data-stat="' + name + '"]');
    if (!el) return;
    if (typeof value === "number" && isFinite(value) && value >= 0) {{
      el.textContent = value.toLocaleString("en-US");
      el.classList.add("is-live");
    }} else {{
      el.textContent = "\u2014";
    }}
  }}

  function count(name, key, marker) {{
    var already = seen(marker);
    return read((already ? "/get/" : "/hit/") + NS + "/" + key).then(function (data) {{
      if (!already && data && typeof data.value === "number") mark(marker);
      return data.value;
    }});
  }}

  function run() {{
    var day = utcDay();
    count("today", day, "today." + day).then(function (v) {{ paint("today", v); }}, function () {{ paint("today", null); }});
    count("total", TOTAL_KEY, "today." + day).then(function (v) {{ paint("total", v); }}, function () {{ paint("total", null); }});
  }}

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run);
  else run();
}})();
</script>"""


def page_shell(title, description, canonical, body, depth=0, active="", og_type="website", og_image=DEFAULT_OG, jsonld="", body_class="", extra_head="", title_tag=None) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
{head(title, description, canonical, depth, og_type, og_image, jsonld, extra_head, title_tag)}
</head>
<body class="{body_class}">
{site_header(depth, active)}
<main id="main">
{body}
</main>
{site_footer(depth)}
<script src="{attr(rel(depth, 'assets/js/main.js'))}?v={STYLE_VERSION}" defer></script>
{counter_script() if SHOW_VISIT_COUNTER else ""}
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# content loading
# --------------------------------------------------------------------------- #
def release_at(meta: dict) -> dt.datetime | None:
    """When a post may appear on the site, as an aware datetime (or None)."""
    raw = str(meta.get("publish_at") or "").strip()
    if raw:
        return dt.datetime.fromisoformat(raw)
    day = str(meta.get("publish_date") or "").strip()
    if not day:
        return None
    return dt.datetime.combine(dt.date.fromisoformat(day), RELEASE_TIME, RELEASE_TZ)


def bench_entries(posts: list[dict]) -> list[tuple[str, str, str]]:
    """The bench entries still to come: an entry whose slug is live is dropped."""
    live = {p.get("slug") for p in posts}
    return [(t, s, d) for t, s, d, slug in UPCOMING if not (slug and slug in live)]


def load_posts() -> list[dict]:
    posts = []
    for path in sorted(POSTS_DIR.glob("*.md")):
        meta, body = split_front_matter(path.read_text(encoding="utf-8"))
        meta["body"] = body
        meta.setdefault("slug", path.stem)
        meta.setdefault("category", "Comparisons")
        meta.setdefault("tags", [])
        meta.setdefault("last_checked", meta.get("publish_date", "2026-01-01"))
        release = release_at(meta)
        if release and release > dt.datetime.now(dt.timezone.utc) and os.environ.get("DRL_INCLUDE_FUTURE") != "1":
            print(f"  scheduled, not built yet: {meta['slug']} goes live {release.isoformat()}")
            continue
        posts.append(meta)
    live = {p["slug"] for p in posts}
    for p in posts:
        p["body"] = resolve_live_blocks(p["body"], live)
    posts.sort(key=lambda p: p.get("publish_date", ""), reverse=True)
    return posts


LIVE_BLOCK = re.compile(r"^:::live[ \t]+([\w-]+)[ \t]*\n(.*?)^:::[ \t]*$\n?", re.M | re.S)


def resolve_live_blocks(body: str, live: set) -> str:
    """`:::live <slug>` ... `:::` keeps its lines only once that post is on the site.

    Lets an older post carry a link to a scheduled one: the link appears with the
    build that releases the target (the release cron rebuilds every page), never before.
    """
    return LIVE_BLOCK.sub(lambda m: m.group(2) if m.group(1) in live else "", body)


def check_upcoming(posts: list[dict]) -> None:
    """Warn when the hand-written "Next on the bench" plan has gone stale.

    The card is editorial, so its two entries are typed in by hand, but the
    build is the only moment that plan meets the published posts. A card that
    still advertises an article already on the site — or a date already gone —
    is a false claim on the home page, so it is reported here instead of
    waiting for someone to notice.
    """
    today = dt.date.today()
    published = [f"{p.get('title', '')} {p.get('slug', '')}".lower() for p in posts]
    for title, _sub, label in bench_entries(posts):
        try:
            planned = dt.datetime.strptime(f"{label} {today.year}", "%d %B %Y").date()
        except ValueError:
            planned = None
        if planned and planned < today:
            print(f"  ! bench: '{title}' was planned {label}, which has passed — move the bench forward.")
        words = [w for w in re.findall(r"[a-z0-9]+", title.lower()) if len(w) >= 4 and w != "2027"]
        if words and any(all(w in t for w in words) for t in published):
            print(f"  ! bench: '{title}' looks already published — replace it with the next planned post.")


def img_alt(post: dict, limit: int = 160) -> str:
    """A real, descriptive alt for a card thumbnail.

    Search engines and screen readers both want text that says what the picture
    shows, so the post's own thumb_alt is used where it has one, then the
    excerpt, then the title. Text longer than the limit is cut at a sentence
    end, or at a word boundary when the sentence is longer still.
    """
    alt = post.get("thumb_alt") or post.get("excerpt") or post.get("title", "")
    alt = re.sub(r"\s+", " ", alt).strip()
    if len(alt) > limit:
        sentence = re.match(r".*[.!?](?=\s|$)", alt[:limit])
        if sentence and len(sentence.group(0)) >= 60:
            alt = sentence.group(0)
        else:
            alt = alt[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:\u2014-")
    return alt or f"{post.get('title', 'Design render')} \u2014 cover image"


def card(post: dict, depth: int, big: bool = False) -> str:
    thumb = post.get("thumb", "")
    media = (
        f'<a class="card-media" href="{attr(rel(depth, "posts/" + post["slug"] + "/"))}" tabindex="-1">'
        f'{thumb_picture(depth, thumb, img_alt(post), LAZY)}</a>'
        if thumb
        else ""
    )
    cls = "card card-feature" if big else "card"
    # The featured card sits straight under the home page h1, so it is an h2;
    # the other cards sit under a section h2 and stay h3.
    hx = "h2" if big else "h3"
    return f"""<article class="{cls}">
  {media}
  <div class="card-body">
    <p class="card-kicker">{esc(post.get('category', 'Test'))} <span>·</span> {post['read']} min read</p>
    <{hx} class="card-title"><a href="{attr(rel(depth, f"posts/{post['slug']}/"))}">{esc(post['title'])}</a></{hx}>
    <p class="card-desc">{esc(post.get('excerpt', post.get('meta_description', '')))}</p>
    <p class="card-meta">Updated {fmt_date(modified_date(post))} <span>·</span> Prices checked {prices_label(post)}</p>
  </div>
</article>"""


# --------------------------------------------------------------------------- #
# pages
# --------------------------------------------------------------------------- #
def build_home(posts: list[dict]) -> str:
    lead = posts[0] if posts else None
    # Every published test appears in the bench grid, the newest first, so the
    # home page's article list is the whole site rather than everything but the
    # featured card. The newest is still repeated above as the hero card; the
    # section line tells the reader why it appears twice.
    rest = posts
    depth = 0

    upcoming = "".join(
        f'<li><span class="up-title">{esc(t)}</span><span class="up-sub">{esc(s)}</span><span class="up-date">Planned {esc(d)}</span></li>'
        for t, s, d in bench_entries(posts)[:2]
    )

    featured = card(lead, depth, big=True) if lead else ""

    if rest:
        latest_title = "Latest tests"
        latest_sub = (
            f'<p class="section-sub">All {len(posts)} tests, newest first — the newest one is also the card '
            'at the top of this page. The next two are in build below.</p>'
        )
        latest_inner = (
            '<div class="grid-2">'
            + "".join(card(p, depth) for p in rest)
            + '<article class="card card-queue"><div class="card-body">'
            '<p class="card-kicker">In the works</p>'
            '<h3 class="card-title">Next on the bench</h3>'
            f'<ul class="upcoming">{upcoming}</ul>'
            '<p class="card-meta">Dates are the editorial plan and can move.</p>'
            "</div></article></div>"
        )
    else:
        latest_title = "Next on the bench"
        latest_sub = (
            '<p class="section-sub">The first comparison is live. These are the next tests being built '
            'from the same set of vendor pages — dates are the editorial plan and can move.</p>'
        )
        latest_inner = (
            '<div class="grid-2 queue-grid">'
            + "".join(
                f'<article class="card card-queue"><div class="card-body">'
                f'<p class="card-kicker">Planned <span>·</span> {esc(d)}</p>'
                f'<h3 class="card-title">{esc(t)}</h3>'
                f'<p class="card-desc">{esc(s2)}</p></div></article>'
                for t, s2, d in bench_entries(posts)[:2]
            )
            + "</div>"
        )

    tools_section = f"""<section class="section section-tint" id="tools">
  <div class="wrap">
    <div class="section-head">
      <div>
        <p class="kicker">Tool</p>
        <h2 class="section-title">Price the month before you pick a plan</h2>
      </div>
      <a class="section-link" href="{attr(rel(depth, CALCULATOR_PATH + '/'))}">Open the calculator →</a>
    </div>
    <div class="tool-teaser">
      <div class="tool-teaser-text">
        <p class="card-kicker">Free · no sign-up · runs in the browser</p>
        <h3 class="tool-teaser-title">AI virtual staging cost calculator</h3>
        <p>Enter the photos you stage a month, the rooms and what you need done. It picks the smallest plan that fits on Collov AI and Virtual Staging AI, prices it per photo, and flags the free tiers and entry plans that stop you.</p>
      </div>
      <div class="tool-teaser-cta">
        <a class="btn" href="{attr(rel(depth, CALCULATOR_PATH + '/'))}">Price a month →</a>
        <p class="card-meta">Prices checked {fmt_date(CALCULATOR_CHECKED)}</p>
      </div>
    </div>
  </div>
</section>"""

    latest_section = f"""<section class="section" id="latest">
  <div class="wrap">
    <div class="section-head">
      <div>
        <p class="kicker">The bench</p>
        <h2 class="section-title">{latest_title}</h2>
      </div>
      <a class="section-link" href="{attr(rel(depth, 'posts/index.html'))}">All tests →</a>
    </div>
    {latest_sub}
    {latest_inner}
  </div>
</section>"""

    body = f"""<section class="hero">
  <div class="wrap hero-grid">
    <div class="hero-copy">
      <p class="kicker">Independent tests · design &amp; render tools</p>
      <h1>We test the render the way a <em>cabinet shop</em> would.</h1>
      <p class="hero-lede">AI staging and interior design tools all produce a pretty room. The question that decides a subscription is whether the room survives the client meeting, the listing deadline and the cabinet order. That is what we measure — with the vendor's own prices, terms and dates on the table.</p>
      <div class="cta-row">
        <a class="btn" href="{attr(rel(depth, 'posts/' + lead['slug'] + '/')) if lead else '#'}">{latest_cta(lead)}</a>
        <a class="btn btn-ghost" href="{attr(rel(depth, CALCULATOR_PATH + '/'))}">Price a month of staging →</a>
      </div>
      <p class="hero-meta">Prices read from vendor pages · Prices checked {prices_label(lead) if lead else fmt_date(BUILT.isoformat())} · No paid placement</p>
      <p class="hero-audience">{AUDIENCE_NOTE}</p>
    </div>
    <div class="hero-aside">
      {featured}
    </div>
  </div>
</section>

{tools_section}

{latest_section}

<section class="section section-tint">
  <div class="wrap">
    <div class="section-head">
      <div>
        <p class="kicker">Method</p>
        <h2 class="section-title">Three rules, every article</h2>
      </div>
    </div>
    <div class="grid-3">
      <div class="rule">
        <p class="rule-num">01</p>
        <h3>Vendor pages, dated</h3>
        <p>Prices, credits, licences and refunds are read on the vendor's own pages, and the date is printed in the article. If something is unpublished, the article says so instead of guessing.</p>
      </div>
      <div class="rule">
        <p class="rule-num">02</p>
        <h3>One photo, both tools</h3>
        <p>Tool trials run side by side on the same empty-room photo — one file, the same room type and the same style for each tool, so the difference is the tool and not the picture. Where a visual test is still pending, the page says that plainly.</p>
      </div>
      <div class="rule">
        <p class="rule-num">03</p>
        <h3>Judged by the build</h3>
        <p>Not by how the render looks in a thumbnail. Walls, door swings, cabinet dimensions, light direction — the things that decide whether a client meeting survives.</p>
      </div>
    </div>
  </div>
</section>

<section class="section">
  <div class="wrap author-band">
    <div class="author-band-text">
      <p class="kicker">Who writes this</p>
      <h2 class="section-title">Six years in Canada, two and a half of them building these rooms.</h2>
      <p>{esc(AUTHOR)} spent six years in Canada, two and a half of them installing kitchens, custom furniture and built-in closets with renovation crews, and holds a diploma from BCIT. Every price, licence term and claim on this site is set against what those rooms actually demand — the wall that is really there, the door swing, the 24-inch base cabinet, and the gap between a drawing and a finished room. Every review is written from the side of the transaction that has to build the picture.</p>
      <a class="btn btn-ghost" href="{attr(rel(depth, 'about.html'))}">About DesignRenderLab →</a>
    </div>
    <div class="author-band-card">
      <p class="big-quote">“Will this survive the build?”</p>
      <p class="big-quote-src">The first question asked of every tool on this site.</p>
    </div>
  </div>
</section>
"""

    jsonld = f"""{jsonld_script({
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": SITE_NAME,
        "url": SITE_URL + "/",
        "description": TAGLINE,
        "publisher": {"@type": "Organization", "name": SITE_NAME, "logo": f"{SITE_URL}/assets/images/logo-header.png"},
    })}"""

    title = "DesignRenderLab — Independent tests of AI design & virtual staging tools"
    desc = "Independent tests of AI interior design, render and virtual staging tools: real prices, credit rules and licence terms, checked on each vendor's own pages."
    return page_shell(
        title,
        desc,
        SITE_URL + "/",
        body,
        depth,
        "home",
        jsonld=jsonld,
        og_image=DEFAULT_OG,
        # The hero headline has an italic <em>: preload that face too, or it swaps in late and shifts the page.
        extra_head=f'<link rel="preload" href="{attr(rel(depth, "assets/fonts/fraunces-italic-latin.woff2"))}" as="font" type="font/woff2" crossorigin>',
        title_tag="DesignRenderLab — AI Design & Virtual Staging Tool Tests",
    )


def build_posts_index(posts: list[dict]) -> str:
    depth = 1
    items = "".join(
        f"""<li class="archive-item">
  <a class="archive-thumb" href="{attr(p['slug'] + '/')}" tabindex="-1">{thumb_picture(depth, p["thumb"], img_alt(p), LAZY) if p.get('thumb') else ''}</a>
  <div class="archive-body">
    <p class="card-kicker">{esc(p.get('category', 'Test'))} <span>·</span> {p['read']} min read</p>
    <h2 class="archive-title"><a href="{attr(p['slug'] + '/')}">{esc(p['title'])}</a></h2>
    <p class="card-desc">{esc(p.get('excerpt', ''))}</p>
    <p class="card-meta">Published {fmt_date(p['publish_date'])} · Updated {fmt_date(modified_date(p))} · Prices checked {prices_label(p)}</p>
  </div>
</li>"""
        for p in posts
    )
    body = f"""<section class="page-head">
  <div class="wrap">
    <p class="kicker">The bench</p>
    <h1>Every test, in one place</h1>
    <p class="page-lede">Comparisons and reviews of the software design-build firms, stagers and kitchen dealers actually buy — with the vendor's own terms quoted and dated.</p>
  </div>
</section>
<section class="section">
  <div class="wrap">
    <ol class="archive-list">{items}</ol>
  </div>
</section>"""
    return page_shell(
        f"All tests — {SITE_NAME}",
        "Every comparison and review on DesignRenderLab: AI virtual staging, interior design and rendering software for design-build professionals.",
        f"{SITE_URL}/posts/",
        body,
        depth,
        "tests",
    )


def software_about(post: dict) -> dict:
    """An "about" SoftwareApplication for a review or pricing article.

    Driven by optional front matter: software_name, software_url (the vendor's
    homepage, no affiliate parameters), price_low and price_high (monthly USD
    plan prices quoted in the article). Deliberately carries no rating or
    review score: the site does not score tools."""
    name = post.get("software_name")
    if not name or post.get("category") not in ("Reviews", "Pricing"):
        return {}
    app: dict = {
        "@type": "SoftwareApplication",
        "name": name,
        "applicationCategory": "DesignApplication",
        "operatingSystem": "Web",
    }
    if post.get("software_url"):
        app["url"] = post["software_url"]
    if post.get("price_low") and post.get("price_high"):
        app["offers"] = {
            "@type": "AggregateOffer",
            "priceCurrency": "USD",
            "lowPrice": post["price_low"],
            "highPrice": post["price_high"],
        }
    return {"about": app}


def jsonld_script(obj: dict) -> str:
    import json

    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "</script>"


def build_post(post: dict, others: list[dict] | None = None) -> str:
    depth = 2
    slug = post["slug"]
    canonical = f"{SITE_URL}/posts/{slug}/"
    toc: list = []
    body_html = render_md(post["body"], depth, toc)
    rt = reading_time(post["body"])
    disclosure_href = attr(rel(depth, "affiliate-disclosure.html"))
    chip_html = (f'<a class="disclosure-chip" href="{disclosure_href}">Affiliate links</a>'
                 if any(k in str(post) for k in AFFILIATE_PARAMS + tuple(AFFILIATE_LINK_PREFIXES)) else "")
    # Show "Updated" unless the page was last checked before it went live.
    updated_html = ""
    if str(post.get("last_checked", post["publish_date"])) >= str(post["publish_date"]):
        updated_html = (f'        <span class="meta-dot" aria-hidden="true">·</span>\n'
                        f'        <time datetime="{modified_date(post)}">Updated {fmt_date(modified_date(post))}</time>')
    faq = extract_faq(post["body"])
    thumb = post.get("thumb", DEFAULT_OG)

    # table of contents: h2 always, h3 nested under the preceding h2
    toc_items = []
    for level, hid, text in toc:
        if level == 2:
            toc_items.append([hid, text, []])
        elif level == 3 and toc_items:
            toc_items[-1][2].append((hid, text))
    toc_html = "".join(
        f'<li><a href="#{hid}">{esc(text)}</a>'
        + (f'<ol class="toc-sub">{"".join(f"<li><a href=#{h}>{esc(t)}</a></li>" for h, t in subs)}</ol>' if subs else "")
        + "</li>"
        for hid, text, subs in toc_items
    )

    faq_html = ""

    # Jump links at the top of a long article: the sections a reader arrives
    # wanting first, found by their headings rather than typed in by hand, so a
    # renamed section cannot leave a dead link. Rendered only when at least
    # three of them exist, and as ordinary anchors (the CSP allows no scripts).
    jump_html = ""
    found = []
    for label, needles in JUMP_GROUPS:
        for level, hid, text in toc:
            low = text.lower()
            if level == 2 and any(n in low for n in needles) and all(hid != h for _, h, _ in found):
                found.append((label, hid, text))
                break
    # A post can point a chip at a different heading: front matter
    # "jump_pricing: five-seats-priced-four-ways" (label lower-cased).
    toc_ids = {h: t for _, h, t in toc}
    for idx, (label, hid, text) in enumerate(found):
        want = str(post.get("jump_" + label.lower().replace(" ", "_"), "")).strip()
        if want in toc_ids:
            found[idx] = (label, want, toc_ids[want])
    # Or replace the chips entirely: front matter
    # "jump: Short answer=the-short-answer; Five-step routine=the-five-step-routine"
    if post.get("jump"):
        custom = []
        for part in str(post["jump"]).split(";"):
            if "=" in part:
                lab, want = (x.strip() for x in part.split("=", 1))
                if want in toc_ids:
                    custom.append((lab, want, toc_ids[want]))
        if len(custom) >= 3:
            found = custom
    if len(found) >= 3:
        jump_html = (
            '<nav class="jump" aria-label="Jump to a section">\n'
            '  <span class="jump-label">Jump to</span>\n'
            + "".join(f'  <a href="#{hid}">{esc(label)}</a>\n' for label, hid, _ in found)
            + "</nav>"
        )

    # Related posts are generated from the posts that actually exist on this
    # build, so a link here can never point at a page that was never written.
    related_title = "Related reading" if post.get("category") == "Guides" else "More tests"
    others = [p for p in (others or []) if p.get("slug") != slug]
    # Closest first: posts that share the most tags, then the newest.
    mine = {str(t).lower() for t in post.get("tags", [])}
    others = sorted(others, key=lambda p: (-len(mine & {str(t).lower() for t in p.get("tags", [])}),
                                           "" if not p.get("publish_date") else -int(str(p["publish_date"]).replace("-", ""))))
    related = others[:3]
    related_html = (
        f'<nav class="related" aria-label="{related_title}">\n'
        f'  <h2 class="related-title">{related_title}</h2>\n  <ul class="related-list">\n'
        + "".join(
            f'    <li><a href="{attr(rel(depth, "posts/" + p["slug"] + "/"))}">{esc(p["title"])}</a>'
            f'<span class="related-meta">{esc(p.get("category", "Test"))} · prices checked {esc(prices_label(p))}</span></li>\n'
            for p in related
        )
        + "  </ul>\n</nav>"
        if related
        else ""
    )

    jsonld = jsonld_script(
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": post["title"],
            "description": post.get("meta_description", ""),
            "datePublished": post["publish_date"],
            "dateModified": modified_date(post),
            "author": {"@type": "Person", "name": AUTHOR, "url": f"{SITE_URL}/about.html"},
            "publisher": {
                "@type": "Organization",
                "name": SITE_NAME,
                "logo": {"@type": "ImageObject", "url": f"{SITE_URL}/assets/images/logo-header.png"},
            },
            "image": [f"{SITE_URL}/assets/images/{thumb}"],
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
            "articleSection": post.get("category", ""),
            "keywords": ", ".join(post.get("tags", [])),
            "isAccessibleForFree": True,
            **software_about(post),
        }
    )
    if faq:
        jsonld += jsonld_script(
            {
                "@context": "https://schema.org",
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in faq
                ],
            }
        )
    jsonld += jsonld_script(
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL + "/"},
                {"@type": "ListItem", "position": 2, "name": "Articles" if post.get("category") == "Guides" else "Tests", "item": f"{SITE_URL}/posts/"},
                {"@type": "ListItem", "position": 3, "name": post.get("category", "Test")},
            ],
        }
    )

    # End-of-article box. Written per post in front matter (end_title / end_body /
    # end_cta1_label + end_cta1_url / end_cta2_label + end_cta2_url), so a comparison
    # and a single-tool review each end with advice that fits the article. The
    # fallback is tool-neutral: it names no vendor, because a post that discusses
    # one tool should not close by selling another.
    end_kicker = post.get("end_kicker") or "Before you pay"
    end_title = post.get("end_title") or "Use the free test before you buy a plan"
    end_body = post.get("end_body") or (
        "Every tool in this category gives you a free upload and a refund window measured "
        "in days, not weeks. Use the free upload on a real room, compare the output to the "
        "original wall by wall, and pay for one month before you commit to a year."
    )
    end_links = []
    for n in (1, 2):
        label = post.get(f"end_cta{n}_label")
        url = post.get(f"end_cta{n}_url")
        if label and url:
            href = fix_href(url, depth) if url.startswith("/") else url
            ext = "" if url.startswith("/") else link_rel(url)
            cls = "btn" if n == 1 else "btn btn-ghost"
            end_links.append(f'<a class="{cls}" href="{attr(href)}"{ext}>{esc(label)}</a>')
    end_html = (
        '<div class="end-cta">\n'
        f'          <p class="kicker">{esc(end_kicker)}</p>\n'
        f'          <h2>{esc(end_title)}</h2>\n'
        f'          <p>{esc(end_body)}</p>\n'
    )
    if end_links:
        end_html += '          <div class="cta-row">\n            ' + "\n            ".join(end_links) + "\n          </div>\n"
    end_html += "        </div>"

    body = f"""<article class="article">
  <div class="wrap">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="{attr(rel(depth, 'index.html'))}">Home</a><span aria-hidden="true">/</span>
      <a href="{attr(rel(depth, 'posts/index.html'))}">{"Articles" if post.get("category") == "Guides" else "Tests"}</a><span aria-hidden="true">/</span>
      <span class="breadcrumb-current">{esc(post.get('category', 'Comparison'))}</span>
    </nav>

    <header class="article-head">
      <p class="kicker">{esc(post.get('category', 'Comparison'))}</p>
      <h1 class="article-title">{re.sub(r"(\d{4}[–-]\d{2,4})", r'<span class="nowrap">\1</span>', esc(post['title']))}</h1>
      <p class="article-standfirst">{esc(post.get('excerpt', ''))}</p>
      <div class="article-meta">
        <span class="avatar" aria-hidden="true">MH</span>
        <span class="meta-author">By {esc(AUTHOR)}</span>
        <span class="meta-dot" aria-hidden="true">·</span>
        <time datetime="{post['publish_date']}">Published {fmt_date(post['publish_date'])}</time>
{updated_html}
        <span class="meta-dot" aria-hidden="true">·</span>
        <span class="meta-check">{esc(post.get("check_label", "Prices checked"))} {prices_label(post)}</span>
        <span class="meta-dot" aria-hidden="true">·</span>
        <span>{rt} min read</span>
        {chip_html}
      </div>
    </header>

    {jump_html}

    <figure class="article-hero">
      {picture(rel(depth, 'assets/images/' + thumb), post.get('thumb_alt', 'Interior render used as the illustration for this comparison'), HERO_ATTRS, "(max-width: 760px) 92vw, (max-width: 1080px) calc(100vw - 48px), 640px")}
      <figcaption>{esc(post.get('thumb_caption', 'Illustration: a rendered living room and kitchen of the kind these tools are asked to stage.'))}</figcaption>
    </figure>

    <div class="article-grid">
      <aside class="article-aside">
        <nav class="toc" aria-label="On this page">
          <button class="toc-title" type="button" aria-expanded="false" aria-controls="toc-list">On this page</button>
          <ol id="toc-list">{toc_html}</ol>
        </nav>
      </aside>
      <div class="article-body">
        {body_html}
        {faq_html}
        {related_html}
        <div class="author-card">
          <span class="avatar avatar-lg" aria-hidden="true">MH</span>
          <div>
            <p class="author-name">Written by {esc(AUTHOR)}</p>
            <p class="author-bio">{esc(AUTHOR)} spent six years in Canada, two and a half of them installing kitchens, custom furniture and built-in closets with renovation crews. He reads each vendor's own pricing page and terms, says in each post which free plans he ran and which he did not, and judges every one of them by the question a contractor asks first: <em>will this survive the build?</em><br><a href="{attr(rel(depth, 'about.html'))}">About DesignRenderLab →</a></p>
          </div>
        </div>
        {end_html}
      </div>
    </div>
  </div>
</article>"""

    return page_shell(
        f"{post['title']} — {SITE_NAME}",
        post.get("meta_description", ""),
        canonical,
        body,
        depth,
        "tests",
        og_type="article",
        og_image=thumb if post.get("thumb") else DEFAULT_OG,
        jsonld=jsonld,
        body_class="is-article",
        extra_head=(
            f'<meta property="article:published_time" content="{attr(post["publish_date"])}">\n'
            f'<meta property="article:modified_time" content="{attr(modified_date(post))}">\n'
            f'<meta property="article:author" content="{attr(SITE_URL + "/about.html")}">'
        ),
        title_tag=post.get("seo_title") or None,
    )


def build_page(meta: dict, body_md: str) -> str:
    depth = 0
    slug = meta.get("slug", "page")
    toc: list = []
    body_html = render_md(body_md, depth, toc)
    title = meta.get("title", slug)
    desc = meta.get("description", "")
    updated = meta.get("updated", BUILT.isoformat())

    intro = ""
    if meta.get("lede"):
        intro = f'<p class="page-lede">{esc(meta["lede"])}</p>'

    body = f"""<section class="page-head">
  <div class="wrap">
    <p class="kicker">{esc(meta.get('kicker', 'DesignRenderLab'))}</p>
    <h1>{esc(title)}</h1>
    {intro}
    <p class="page-updated">Last updated {fmt_date(updated)}</p>
  </div>
</section>
<section class="section section-page">
  <div class="wrap prose">
    {body_html}
  </div>
</section>"""
    active = {"about": "about", "contact": "contact"}.get(slug, "")
    return page_shell(f"{title} — {SITE_NAME}", desc, f"{SITE_URL}/{slug}.html", body, depth, active)


# --------------------------------------------------------------------------- #
# tools
# --------------------------------------------------------------------------- #
CALCULATOR_PATH = "tools/staging-cost-calculator"
# The newest "checked" date among the reviews the calculator's prices come from.
# Re-check the reviews, update assets/js/staging-calculator.js, then move this.
CALCULATOR_CHECKED = "2026-12-10"

CALCULATOR_METHOD_MD = """## How the numbers are worked out

Every price and credit rule comes from our own reviews, which quote each vendor's pricing page, FAQ and terms on the date shown. Prices are in USD and exclude tax. Nothing here is an estimate of a price a vendor has not published: where a number is not public, the calculator says so instead of guessing.

### Collov AI — checked 10 December 2026

| Plan | Yearly billing | Month to month | Photo credits/month | Per credit (yearly) |
|---|---|---|---|---|
| Standard | $19/mo | $27 | 60 | $0.32 |
| Advanced | $49/mo | $59 | 150 | $0.33 |
| Premium | $79/mo | $99 | 263 | $0.30 |
| Enterprise | $127/mo | $170 | 526 | $0.24 |

- **One credit = one uploaded photo.** It returns four renders, and re-running the same photo in another style is free.
- **Multi-angle is two products, not one price.** **AI multi-angle** (instant, Advanced and above) is **3 credits per image** on the pricing table. **Human-assisted multi-angle** (Premium and above, delivered by Collov's team in about 3 business days) is **20 credits per image with a 3-image minimum** — the only multi-angle price the terms name. A three-angle set is 9 credits on the AI feature or 60 on the human one.
- **Extra photos above the plan** are sold only on Enterprise: $0.24 each yearly, $0.32 monthly.
- **Free trial:** no account and no card, **5 free photo credits** — one upload and four renders each, so up to 20 watermarked images — with Kitchen, Bathroom, Outdoor and Kids Room locked.

### Virtual Staging AI — checked 10 December 2026

| Plan | Yearly billing | Month to month | Photos/month | Per photo (yearly) |
|---|---|---|---|---|
| Basic | $16/mo | $25 | 6 | $2.67 |
| Standard | $19/mo | $35 | 20 | $0.95 |
| Professional | $39/mo | $79 | 60 | $0.65 |
| Enterprise | $79/mo | $139 | 150 | $0.53 |
| Enterprise, 500 photos | $229/mo | $249 | 500 | $0.46 |
| Enterprise, 1,000 photos | $439/mo | $499 | 1,000 | $0.44 |
| Enterprise, 2,000 photos | $879/mo | $979 | 2,000 | $0.44 |
| Enterprise, 5,000 photos | $1,999/mo | $2,299 | 5,000 | $0.40 |
| Enterprise, 7,500 photos | $2,999/mo | $3,299 | 7,500 | $0.40 |
| Enterprise, 10,000 photos | $3,999/mo | $4,199 | 10,000 | $0.40 |

- **One credit = one upload**, with several renders back. A second angle of the same room is a second upload.
- **No finish editing and no multi-angle plan feature**, so the calculator marks it "not available" for that option.
- **Above 150 photos** Enterprise uses a slider up to 10,000 photos. The four plan cards were first read on 4 December 2026; the slider steps were read on 7 December 2026 and re-read on 10 December 2026: 500 photos at $229/mo yearly, 1,000 at $439, 2,000 at $879, 5,000 at $1,999, 7,500 at $2,999, and the 10,000 end at $3,999/mo yearly ($0.40 a photo) or $4,199 month to month. The slider sets a step, not a per-photo add-on, so the calculator prices 151–500 photos at the 500 step, 501–1,000 at 1,000, 1,001–2,000 at 2,000, 2,001–5,000 at 5,000, 5,001–7,500 at 7,500 and 7,501–10,000 at 10,000.
- **Free demo: none since 9 December 2026.** The no-account upload that returned three watermarked renders on 4 December had gone by 9 December — the guest library showed 0 photos and no upload control, and the homepage now only leads to "Go to my photos", which asks for an account. Buttons, plan prices and the slider above were re-read on 10 December 2026.

### What "subscription" and "credits" mean here

Neither tool sells one-off credit packs: both sell monthly photo credits that reset every month and do not roll over. **Yearly subscription** is the lowest monthly rate in exchange for a twelve-month commitment; **pay monthly** is the month-to-month price, which you can stop at the end of any month. The calculator always picks the smallest plan that covers your month, because a bigger plan's unused credits expire.

### Read the full tests

- [Collov AI review 2027: where $19/mo is enough](/posts/collov-ai-review/)
- [Virtual Staging AI pricing 2027: what a photo really costs](/posts/virtual-staging-ai-pricing/)
- [Collov AI vs Virtual Staging AI: one room, both free plans](/posts/collov-ai-vs-virtual-staging-ai/)

*Prices, plan names and credit rules change without notice. If this page and a vendor's site disagree, trust the vendor and [tell us](/contact.html).*
"""


def build_calculator() -> str:
    depth = 2
    canonical = f"{SITE_URL}/{CALCULATOR_PATH}/"
    title = "AI virtual staging cost calculator: Collov AI vs Virtual Staging AI"
    desc = (
        "Enter your photos per month, room type, features and billing to see the plan, "
        "monthly cost and per-photo price on Collov AI and Virtual Staging AI."
    )
    method = render_md(CALCULATOR_METHOD_MD, depth, [])
    jsonld = jsonld_script(
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "AI virtual staging cost calculator",
            "url": canonical,
            "description": desc,
            "applicationCategory": "BusinessApplication",
            "operatingSystem": "Any (runs in the browser)",
            "browserRequirements": "Requires JavaScript",
            "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "image": f"{SITE_URL}/assets/images/{CALCULATOR_OG}",
            "author": {"@type": "Person", "name": AUTHOR, "url": SITE_URL + "/about.html"},
            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL + "/"},
            "dateModified": CALCULATOR_CHECKED,
        }
    ) + jsonld_script(
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL + "/"},
                {"@type": "ListItem", "position": 2, "name": "AI virtual staging cost calculator"},
            ],
        }
    )

    def radio(name: str, value: str, label: str, hint: str, checked: bool = False) -> str:
        c = " checked" if checked else ""
        return (
            f'<label class="calc-choice"><input type="radio" name="{name}" value="{value}"{c}>'
            f'<span class="calc-choice-text"><span class="calc-choice-label">{esc(label)}</span>'
            f'<span class="calc-choice-hint">{esc(hint)}</span></span></label>'
        )

    body = f"""<section class="page-head">
  <div class="wrap">
    <p class="kicker">Tool</p>
    <h1>AI virtual staging cost calculator</h1>
    <p class="page-lede">Tell it how many photos you stage a month, which rooms and what you need done. It picks the smallest plan that fits on each tool, prices it per photo, and flags where a free tier or entry plan stops you.</p>
    <p class="page-updated">Prices checked 10 December 2026 (Collov AI, Virtual Staging AI including its Enterprise slider steps, and HomeDesignsAI's plan line, answered by its support team), from our own reviews</p>
  </div>
</section>
<section class="section section-calc">
  <div class="wrap">
    <div class="calc" id="staging-calc" data-posts="{attr(rel(depth, 'posts/'))}" data-disclosure="{attr(rel(depth, 'affiliate-disclosure.html'))}">
      <form class="calc-form" aria-label="Your staging month" novalidate>
        <fieldset class="calc-field">
          <legend>Photos you stage a month</legend>
          <div class="calc-photos">
            <input type="range" id="calc-photos" min="1" max="300" step="1" value="20" aria-label="Photos per month (slider)">
            <input type="number" id="calc-photos-num" min="1" max="10000" step="1" value="20" inputmode="numeric" aria-label="Photos per month">
          </div>
          <p class="calc-help">Count every upload: second angles and re-runs after removing furniture are separate photos. Slider up to 300; type up to 10,000.</p>
        </fieldset>
        <fieldset class="calc-field">
          <legend>Room type</legend>
          {radio("room", "living", "Living room or bedroom", "Open on both free tiers", True)}
          {radio("room", "kitchen", "Kitchen or bathroom", "Locked on both free tiers")}
        </fieldset>
        <fieldset class="calc-field">
          <legend>What you need done</legend>
          {radio("feature", "place", "Furniture on an empty room", "Standard virtual staging", True)}
          {radio("feature", "remove", "Remove existing furniture first", "Furnished or cluttered rooms")}
          {radio("feature", "advanced", "Multi-angle or finish changes", "Matching angles; walls, floors, cabinets")}
        </fieldset>
        <fieldset class="calc-field">
          <legend>How you prefer to pay</legend>
          {radio("billing", "yearly", "Yearly subscription", "Lowest rate, 12-month commitment", True)}
          {radio("billing", "monthly", "Pay monthly for credits", "Month-to-month, stop any month")}
        </fieldset>
      </form>
      <div class="calc-results" aria-live="polite">
        <p class="calc-summary" id="calc-summary">Your result appears here.</p>
        <p class="calc-share"><button type="button" class="btn btn-ghost calc-share-btn" id="calc-share" hidden>Copy link to this result</button> <span class="calc-share-status" id="calc-share-status" role="status" aria-live="polite"></span></p>
        <div class="calc-picks" id="calc-picks">
          <noscript><p>This calculator needs JavaScript. The plan tables below hold every number it uses.</p></noscript>
        </div>
        <h2 class="calc-subtitle">Plan and cost on each tool</h2>
        <div class="calc-tools" id="calc-tools"></div>
      </div>
    </div>
  </div>
</section>
<section class="section section-page section-calc-method">
  <div class="wrap prose">
    {method}
  </div>
</section>
<script src="{attr(rel(depth, 'assets/js/staging-calculator.js'))}?v={STYLE_VERSION}" defer></script>"""
    return page_shell(
        title,
        desc,
        canonical,
        body,
        depth,
        "tools",
        og_image=CALCULATOR_OG,
        jsonld=jsonld,
        title_tag="AI virtual staging cost calculator — DesignRenderLab",
    )


def build_404() -> str:
    import urllib.parse

    base = urllib.parse.urlparse(SITE_URL).path.rstrip("/")
    body = f"""<section class="page-head page-404">
  <div class="wrap">
    <p class="kicker">404</p>
    <h1>That page is not on the bench.</h1>
    <p class="page-lede">The link may be old, or the test may not be published yet. Start from the full list of tests.</p>
    <div class="cta-row">
      <a class="btn" href="{base}/posts/index.html">All tests →</a>
      <a class="btn btn-ghost" href="{base}/index.html">Home</a>
    </div>
  </div>
</section>"""
    return page_shell(
        "Page not found — DesignRenderLab",
        "That page is not on the bench.",
        SITE_URL + "/404.html",
        body,
        0,
        "",
        extra_head=f'<base href="{attr(SITE_URL)}/">',
    )


# --------------------------------------------------------------------------- #
# feeds
# --------------------------------------------------------------------------- #
def post_images(post: dict) -> list[str]:
    """Absolute URLs of a post's own images, cover first, for the image sitemap:
    the thumbnail plus every :::figure and ![](...) image under assets/images."""
    names: list[str] = []
    if post.get("thumb"):
        names.append(post["thumb"])
    for m in re.finditer(r"^:::figure\s+(\S+)|!\[[^\]]*\]\((\S+?)\)", post["body"], re.M):
        name = image_name(m.group(1) or m.group(2))
        if name and name not in names:
            names.append(name)
    return [f"{SITE_URL}/assets/images/{n}" for n in names]


def build_sitemap(posts: list[dict], pages: list[dict]) -> str:
    # (loc, lastmod, priority, changefreq, [image URLs])
    urls = [(SITE_URL + "/", BUILT.isoformat(), "1.0", "weekly", [])]
    urls.append((f"{SITE_URL}/posts/", BUILT.isoformat(), "0.8", "weekly", []))
    urls.append((f"{SITE_URL}/{CALCULATOR_PATH}/", CALCULATOR_CHECKED, "0.8", "monthly",
                 [f"{SITE_URL}/assets/images/{CALCULATOR_OG}"]))
    for p in posts:
        urls.append((f"{SITE_URL}/posts/{p['slug']}/", modified_date(p), "0.9", "monthly",
                     post_images(p)))
    for pg in pages:
        urls.append((f"{SITE_URL}/{pg.get('slug')}.html", pg.get("updated", BUILT.isoformat()), "0.5", "yearly", []))
    items = "".join(
        f"  <url>\n    <loc>{html.escape(loc)}</loc>\n    <lastmod>{lm}</lastmod>\n"
        f"    <changefreq>{cf}</changefreq>\n    <priority>{pr}</priority>\n"
        + "".join(f"    <image:image><image:loc>{html.escape(i)}</image:loc></image:image>\n" for i in imgs)
        + "  </url>\n"
        for loc, lm, pr, cf, imgs in urls
    )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + items + "</urlset>\n")


def build_rss(posts: list[dict]) -> str:
    def rfc(iso: str) -> str:
        d = dt.datetime.fromisoformat(iso + "T09:00:00+09:00")
        return email.utils.format_datetime(d)

    items = []
    for p in posts[:20]:
        link = f"{SITE_URL}/posts/{p['slug']}/"
        # Cover image: media:content for feed readers (Feedly, Inoreader) and an
        # <img> at the top of the description for readers that only show HTML.
        media = desc_img = ""
        if p.get("thumb"):
            img = f"{SITE_URL}/assets/images/{p['thumb']}"
            size = image_size(p["thumb"])
            wh = f' width="{size[0]}" height="{size[1]}"' if size else ""
            mime = "image/png" if p["thumb"].endswith(".png") else "image/jpeg"
            media = f'      <media:content url="{html.escape(img)}" medium="image" type="{mime}"{wh}/>\n'
            desc_img = f'<p><img src="{html.escape(img)}" alt="{html.escape(img_alt(p))}"{wh}></p>'
        desc = desc_img + f"<p>{html.escape(p.get('excerpt', ''))}</p>" if desc_img else p.get("excerpt", "")
        items.append(
            "    <item>\n"
            f"      <title>{html.escape(p['title'])}</title>\n"
            f"      <link>{link}</link>\n"
            f"      <guid isPermaLink=\"true\">{link}</guid>\n"
            f"      <pubDate>{rfc(p['publish_date'])}</pubDate>\n"
            f"      <category>{html.escape(p.get('category', 'Test'))}</category>\n"
            f"      <description>{html.escape(desc)}</description>\n"
            + media
            + "    </item>\n"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">\n'
        "  <channel>\n"
        f"    <title>{SITE_NAME}</title>\n"
        f"    <link>{SITE_URL}/</link>\n"
        f"    <description>{html.escape(TAGLINE)}</description>\n"
        "    <language>en</language>\n"
        f"    <atom:link href=\"{SITE_URL}/rss.xml\" rel=\"self\" type=\"application/rss+xml\"/>\n"
        f"    <lastBuildDate>{email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))}</lastBuildDate>\n"
        + "".join(items)
        + "  </channel>\n</rss>\n"
    )


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #
def write(path: Path, content: str) -> None:
    # The contact address must only ever reach a page through email_link().
    if EMAIL in content or "mailto:" in content:
        raise SystemExit(f"build stopped: {path.name} would contain the contact address or a mailto: link")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"  wrote {path.relative_to(ROOT)}")


def build_redirect(new_slug: str) -> str:
    """A minimal page that sends an old post URL on to its new one."""
    target = attr(f"{SITE_URL}/posts/{new_slug}/")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Moved — {SITE_NAME}</title>
<meta name="description" content="This page has moved to {target}">
<meta name="robots" content="noindex">
<link rel="canonical" href="{target}">
<meta http-equiv="refresh" content="0; url={target}">
</head>
<body>
<p>This page has moved to <a href="{target}">{target}</a>.</p>
</body>
</html>
"""


def main() -> None:
    print(f"Building {SITE_NAME} for {SITE_URL}")
    posts = load_posts()
    for p in posts:
        p["read"] = reading_time(p["body"])
    check_upcoming(posts)

    pages = []
    for path in sorted(PAGES_DIR.glob("*.md")):
        meta, body = split_front_matter(path.read_text(encoding="utf-8"))
        meta.setdefault("slug", path.stem)
        meta["_body"] = body
        pages.append(meta)

    write(ROOT / "index.html", build_home(posts))
    write(ROOT / "posts" / "index.html", build_posts_index(posts))
    for p in posts:
        write(ROOT / "posts" / p["slug"] / "index.html", build_post(p, posts))
    for pg in pages:
        write(ROOT / f"{pg['slug']}.html", build_page(pg, pg["_body"]))
    write(ROOT / CALCULATOR_PATH / "index.html", build_calculator())
    write(ROOT / "404.html", build_404())
    for old, new in REDIRECTS.items():
        write(ROOT / "posts" / old / "index.html", build_redirect(new))

    write(ROOT / "sitemap.xml", build_sitemap(posts, pages))
    write(ROOT / "rss.xml", build_rss(posts))
    write(
        ROOT / "robots.txt",
        "User-agent: *\nAllow: /\n\n"
        f"Sitemap: {SITE_URL}/sitemap.xml\n",
    )
    write(ROOT / ".nojekyll", "")

    # root copies so /favicon.ico resolves even for clients that request it directly
    for name in ("favicon.ico", "favicon.png"):
        src = ROOT / "assets" / "images" / name
        if src.exists():
            shutil.copyfile(src, ROOT / name)
            print(f"  copied assets/images/{name} -> {name}")

    print(f"Done: {len(posts)} post(s), {len(pages)} page(s).")


if __name__ == "__main__":
    main()
