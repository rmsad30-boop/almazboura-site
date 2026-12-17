"""Build the Al Mazboura site: content files -> plain static HTML (no dependencies).

Usage (from anywhere):  python _src/build.py
Reads   _src/content/site.toml       shared text, contact data, navigation, photos, equipment
        _src/content/pages/*.toml    one file per page, Arabic and English side by side
        _src/images.json             photo sizes (written by _src/images.py)
Writes  index.html, <slug>/index.html, en/<slug>/index.html, 404.html, sitemap.xml
        (Arabic at the root, English under /en/, same slugs). Nothing else is touched.

A page file needs: id, slug, template ("page"), parent (breadcrumb parent id or ""),
[ar] and [en] tables with title, description, h1, crumb, and a list of [[ar.blocks]] /
[[en.blocks]]. Block types are the render_* functions below (see BLOCKS at the end).
Set draft = true to keep a page out of the build (used for content slots that still
need facts from the owner).
"""
import datetime
import hashlib
import html
import itertools
import json
import os
import re
import sys
import tomllib
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONTENT = os.path.join(HERE, "content")
LANGS = ("ar", "en")
OTHER = {"ar": "en", "en": "ar"}
LOCALE = {"ar": "ar_SA", "en": "en_US"}
def _asset_version():
    """Short hash of site.css + site.js, so browsers fetch new copies after every change."""
    h = hashlib.md5()
    for rel in ("assets/css/site.css", "assets/js/site.js"):
        with open(os.path.join(ROOT, rel), "rb") as f:
            h.update(f.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:8]


CSS_VERSION = _asset_version()


def esc(s):
    return html.escape(str(s), quote=True)


def load_toml(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


# ---------------------------------------------------------------- owner switches (_src/settings.toml)
# In the content files, any table (a block, a list item, an FAQ entry) may carry
#   when = "name"    keep it only while switch `name` is true
#   when = "!name"   keep it only while switch `name` is false
# and any text may carry {?name:text when on|text when off} and {email}.
# Empty strings left in a list by a switch are dropped (for example a hero chip).
SETTINGS = load_toml(os.path.join(HERE, "settings.toml"))
SWITCHES = {k: v for k, v in SETTINGS.items() if isinstance(v, bool)}
_SWITCH_TEXT = re.compile(r"\{\?([a-z0-9_]+):([^|{}]*)\|([^{}]*)\}")


def switch(name):
    if name not in SWITCHES:
        sys.exit(f"unknown switch {name!r}: add it to _src/settings.toml")
    return SWITCHES[name]


def apply_settings(x):
    if isinstance(x, dict):
        w = x.get("when")
        if w is not None and switch(w.lstrip("!")) == w.startswith("!"):
            return None
        out = {}
        for k, v in x.items():
            if k != "when":
                v = apply_settings(v)
                if v is not None:
                    out[k] = v
        return out
    if isinstance(x, list):
        return [v for v in map(apply_settings, x) if v is not None and v != ""]
    if isinstance(x, str):
        s = _SWITCH_TEXT.sub(lambda m: m.group(2) if switch(m.group(1)) else m.group(3), x)
        if "{?" in s:
            sys.exit(f"bad switch text: {x[:80]!r}")
        return s.replace("{email}", SETTINGS["email"])
    return x


SITE = apply_settings(load_toml(os.path.join(CONTENT, "site.toml")))
SITE["email"] = SETTINGS["email"]
DOMAIN = SITE["domain"].rstrip("/")
with open(os.path.join(HERE, "images.json"), encoding="utf-8") as f:
    IMAGES = json.load(f)

PAGES = {}
for name in sorted(os.listdir(os.path.join(CONTENT, "pages"))):
    if name.endswith(".toml"):
        p = load_toml(os.path.join(CONTENT, "pages", name))
        if p.get("draft"):
            continue
        p = apply_settings(p)
        if p["id"] in PAGES:
            sys.exit(f"duplicate page id {p['id']}")
        PAGES[p["id"]] = p


def path_of(pid, lang):
    slug = PAGES[pid]["slug"]
    return ("/" if lang == "ar" else "/en/") + slug


def url_of(pid, lang):
    return DOMAIN + path_of(pid, lang)


def t(lang, key):
    """Shared interface text from site.toml [ar]/[en]."""
    return SITE[lang][key]


# ---------------------------------------------------------------- icons
ICONS = {
    "phone": '<path d="M5.5 3.5h4l2 5-2.5 1.6a12.5 12.5 0 005 5l1.6-2.5 5 2v4a2 2 0 01-2.1 2A16.5 16.5 0 013.5 5.6a2 2 0 012-2.1z"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 7.5l8.5 5.6 8.5-5.6"/>',
    "pin": '<path d="M12 21.5S5 15.8 5 10a7 7 0 1114 0c0 5.8-7 11.5-7 11.5z"/><circle cx="12" cy="10" r="2.6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 6.8V12l3.4 2"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "play": '<path d="M8 5.5l11 6.5-11 6.5z" fill="currentColor"/>',
    "doc": '<path d="M6 2.8h8.6L19 7.2v14H6z"/><path d="M14.4 2.8v4.6H19"/><path d="M9 12h7M9 15.6h7"/>',
    "whatsapp": '<path fill="currentColor" stroke="none" d="M12.04 2.5c-5.37 0-9.75 4.38-9.75 9.75 0 1.72.45 3.4 1.3 4.88l-1.4 5.12 5.27-1.38a9.73 9.73 0 004.58 1.17c5.37 0 9.75-4.38 9.75-9.75 0-2.6-1.02-5.05-2.86-6.89a9.7 9.7 0 00-6.89-2.9zm.01 1.66c2.16 0 4.2.85 5.73 2.38a8.08 8.08 0 012.37 5.75c0 4.47-3.64 8.1-8.11 8.1a8.1 8.1 0 01-4.13-1.13l-.3-.17-3.07.8.82-3-.19-.3a8.08 8.08 0 01-1.24-4.31c0-4.47 3.64-8.11 8.12-8.11zm3.54 11.04c-.19-.1-1.15-.62-1.33-.69-.18-.07-.31-.1-.44.1-.13.19-.5.68-.61.82-.11.13-.23.15-.42.05s-.82-.32-1.55-1c-.57-.54-.96-1.2-1.07-1.4-.11-.19-.01-.3.08-.4.09-.09.19-.23.29-.35a1.3 1.3 0 00.19-.31.35.35 0 00-.02-.34c-.05-.1-.44-1.1-.61-1.5-.16-.39-.33-.34-.45-.34h-.38c-.13 0-.34.05-.52.25-.18.2-.68.68-.68 1.65s.7 1.92.8 2.05c.1.13 1.37 2.18 3.31 3.06.46.2.82.32 1.1.41.46.15.89.13 1.22.08.37-.06 1.15-.49 1.32-.96.16-.47.16-.87.11-.95-.05-.08-.18-.13-.37-.23z"/>',
    "linkedin": '<path fill="currentColor" stroke="none" d="M6.2 4.7a1.9 1.9 0 11-3.8 0 1.9 1.9 0 013.8 0zM2.6 8.6h3.4V21H2.6zM8.6 8.6h3.3v1.7h.05c.46-.87 1.58-1.8 3.26-1.8 3.48 0 4.12 2.3 4.12 5.27V21h-3.43v-5.73c0-1.37-.03-3.13-1.9-3.13-1.91 0-2.2 1.49-2.2 3.03V21H8.6z"/>',
}


def icon(name, cls="ic"):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" '
            f'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


# ---------------------------------------------------------------- images
def srcset(pid, fmt):
    return ", ".join(f"/assets/img/v3/{pid}-{w}.{fmt} {w}w" for w, h in IMAGES[pid]["sizes"])


def fallback(pid):
    sizes = IMAGES[pid]["sizes"]
    w, h = min(sizes, key=lambda s: abs(s[0] - 800))
    return f"/assets/img/v3/{pid}-{w}.webp", w, h


def picture(pid, alt, sizes, eager=False, cls=""):
    src, w, h = fallback(pid)
    load = 'loading="eager" fetchpriority="high"' if eager else 'loading="lazy"'
    c = f' class="{cls}"' if cls else ""
    return (f'<picture{c}><source type="image/avif" srcset="{srcset(pid, "avif")}" sizes="{sizes}">'
            f'<img src="{src}" srcset="{srcset(pid, "webp")}" sizes="{sizes}" width="{w}" height="{h}" '
            f'alt="{esc(alt)}" {load} decoding="async"></picture>')


def photo_text(pid, lang, field="alt"):
    return SITE["photos"][pid][lang][field]


# ---------------------------------------------------------------- schematics (drawn, labelled, both languages)
SX_IDS = itertools.count(1)


def steel_coil(cx, cy, r, deck, top, pad, reach):
    """A steel coil lying with its eye crosswise, resting in a cradle, chained through the eye down to the deck."""
    dx = (r * r - (top - cy) ** 2) ** 0.5
    x1, x2 = round(cx - dx, 1), round(cx + dx, 1)
    return (f'<g class="sx-cradle"><path d="M{round(x1 - pad, 1)} {deck} V{top} H{x1} A{r} {r} 0 0 0 {x2} {top} '
            f'H{round(x2 + pad, 1)} V{deck} Z"/></g>'
            f'<g class="sx-coil"><circle cx="{cx}" cy="{cy}" r="{r}"/><circle cx="{cx}" cy="{cy}" r="{round(r * 0.72)}" class="sx-thin"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{round(r * 0.37)}" class="sx-eye"/></g>'
            f'<g class="sx-chain"><path d="M{cx} {cy} L{cx - reach} {deck} M{cx} {cy} L{cx + reach} {deck}"/></g>')


def schematic_tile(kind, L, uid):
    """4:3 drawing for service tiles (no text labels): end view of trailer and load; steel is a side close-up."""
    rig = ('<g class="sx-line"><path d="M20 284 H380" class="sx-thin"/>'
           '<rect x="56" y="218" width="288" height="14"/>'
           '<path d="M130 232 V246 M270 232 V246 M130 258 H270" class="sx-thin"/></g>'
           '<g class="sx-tyre">'
           + "".join(f'<rect x="{x}" y="236" width="30" height="46" rx="6"/>' for x in (64, 98, 272, 306))
           + '</g>')
    if kind == "containers":
        load = ('<g class="sx-box"><rect x="90" y="22" width="220" height="196"/></g>'
                '<g class="sx-ribs"><path d="M200 26 V214"/>'
                + "".join(f'<path d="M{x} 30 V210"/>' for x in (124, 166, 234, 276)) + '</g>'
                '<g class="sx-line">'
                + "".join(f'<rect x="{x - 4}" y="{y}" width="8" height="14"/>' for x in (124, 166, 234, 276) for y in (96, 132))
                + "".join(f'<rect x="{x}" y="{y}" width="14" height="12"/>' for x in (90, 296) for y in (22, 206))
                + '</g>')
    elif kind == "pipes":
        load = ('<g class="sx-end"><circle cx="135" cy="155" r="62"/><circle cx="135" cy="155" r="50" class="sx-thin"/>'
                '<circle cx="265" cy="155" r="62"/><circle cx="265" cy="155" r="50" class="sx-thin"/></g>'
                '<g class="sx-strap"><path d="M64 218 V155 A71 71 0 0 1 135 84 H265 A71 71 0 0 1 336 155 V218"/></g>')
    elif kind == "rebar":  # side close-up: tied bar bundles stacked along the deck on dunnage, strapped
        rig = ('<g class="sx-line"><path d="M20 284 H380" class="sx-thin"/><rect x="20" y="214" width="360" height="12"/></g>'
               '<g class="sx-wheel">' + "".join(f'<circle cx="{x}" cy="258" r="24"/>' for x in (262, 320)) + '</g>')
        load = ('<g class="sx-dunnage">' + "".join(f'<rect x="{x}" y="204" width="16" height="10"/>' for x in (44, 192, 340)) + '</g>'
                '<g class="sx-plate">' + "".join(f'<rect x="28" y="{y}" width="344" height="7" rx="3"/>' for y in range(194, 130, -9)) + '</g>'
                '<g class="sx-strap"><path d="M104 126 V214 M200 126 V214 M296 126 V214"/></g>')
    else:  # steel, side close-up: a coil lying eye-crosswise in its cradle, chained; plates flat on dunnage
        rig = ('<g class="sx-line"><path d="M20 284 H380" class="sx-thin"/><rect x="20" y="214" width="360" height="12"/></g>'
               '<g class="sx-wheel">' + "".join(f'<circle cx="{x}" cy="258" r="24"/>' for x in (262, 320)) + '</g>')
        load = (steel_coil(120, 132, 70, 214, 170, 16, 92)
                + '<g class="sx-dunnage">' + "".join(f'<rect x="{x}" y="204" width="16" height="10"/>' for x in (236, 292, 348)) + '</g>'
                '<g class="sx-plate">' + "".join(f'<rect x="228" y="{y}" width="144" height="12"/>' for y in (192, 180, 168, 156)) + '</g>'
                '<g class="sx-strap"><path d="M262 150 V214 M338 150 V214"/></g>')
    return (f'<svg class="sx sx--tile sx--{kind}" viewBox="0 0 400 300" role="img" aria-labelledby="{uid}" xmlns="http://www.w3.org/2000/svg">'
            f'<title id="{uid}">{esc(L["title"])}</title>{rig}{load}</svg>')


def schematic(kind, lang, tile=False):
    L = SITE["schematics"][kind][lang]
    def lbl(x, y, s, cls="sx-t", anchor="middle"):
        return f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{esc(s)}</text>'
    # Common: trailer deck from x=150 to x=650 (12-13 m), tractor on the left, wheels.
    truck = ('<g class="sx-line">'
             '<path d="M40 150 V92 a8 8 0 0 1 8 -8 H96 l28 28 V150 Z"/>'
             '<path d="M60 92 h30 l18 18 h-48 Z" class="sx-thin"/>'
             '<path d="M124 150 H150"/>'
             '<rect x="150" y="140" width="500" height="10"/>'
             '</g>'
             '<g class="sx-wheel">'
             + "".join(f'<circle cx="{x}" cy="162" r="12"/>' for x in (66, 110, 136, 560, 590, 620))
             + '</g>')
    dim_deck = ('<g class="sx-dim"><path d="M150 205 H650"/><path d="M150 197 v16 M650 197 v16"/></g>'
                + lbl(400, 228, L["deck"]))
    body = ""
    if kind == "containers":
        body = ('<g class="sx-box"><rect x="156" y="78" width="240" height="62"/><rect x="402" y="78" width="240" height="62"/></g>'
                '<g class="sx-ribs">' + "".join(f'<path d="M{x} 82 V136"/>' for x in range(172, 396, 16))
                + "".join(f'<path d="M{x} 82 V136"/>' for x in range(418, 642, 16)) + '</g>'
                '<g class="sx-dim"><path d="M156 52 H396 M402 52 H642"/><path d="M156 44 v16 M396 44 v16 M402 44 v16 M642 44 v16"/></g>'
                + lbl(276, 40, L["box"]) + lbl(522, 40, L["box"]))
    elif kind == "pipes":
        body = ('<g class="sx-box"><rect x="160" y="96" width="480" height="44" rx="22"/></g>'
                '<g class="sx-strap">' + "".join(f'<path d="M{x} 92 V146"/>' for x in (230, 330, 470, 570)) + '</g>'
                '<g class="sx-end"><circle cx="760" cy="104" r="38"/><circle cx="760" cy="104" r="30" class="sx-thin"/>'
                '<circle cx="840" cy="104" r="38"/><circle cx="840" cy="104" r="30" class="sx-thin"/>'
                '<rect x="712" y="142" width="176" height="8"/></g>'
                + lbl(800, 178, L["end"]) + lbl(400, 72, L["side"]))
    elif kind == "steel":  # side view: two coils in cradles, a flat plate stack; on the right a larger coil detail
        body = (steel_coil(230, 100, 34, 140, 118, 9, 52) + steel_coil(350, 100, 34, 140, 118, 9, 52)
                + '<g class="sx-dunnage">' + "".join(f'<rect x="{x}" y="132" width="14" height="8"/>' for x in (452, 533, 614)) + '</g>'
                '<g class="sx-plate">' + "".join(f'<rect x="440" y="{y}" width="200" height="10"/>' for y in (122, 112, 102, 92)) + '</g>'
                '<g class="sx-strap">' + "".join(f'<path d="M{x} 88 V146"/>' for x in (480, 600)) + '</g>'
                '<g class="sx-line"><rect x="704" y="142" width="172" height="8"/></g>'
                + steel_coil(790, 82, 52, 142, 112, 16, 76)
                + lbl(790, 178, L["end"]) + lbl(400, 44, L["side"]))
    elif kind == "rebar":  # side view: tied bar bundles along the deck on dunnage, strapped; on the right a bundle end view
        bars = "".join(f'<circle cx="{790 + dx}" cy="{y}" r="7"/>'
                       for y, xs in ((128, (-42, -28, -14, 0, 14, 28, 42)), (116, (-35, -21, -7, 7, 21, 35)),
                                     (104, (-28, -14, 0, 14, 28)), (92, (-21, -7, 7, 21)))
                       for dx in xs)
        body = ('<g class="sx-dunnage">' + "".join(f'<rect x="{x}" y="132" width="14" height="8"/>' for x in (170, 393, 616)) + '</g>'
                '<g class="sx-plate">' + "".join(f'<rect x="156" y="{y}" width="488" height="6" rx="3"/>' for y in (125, 118, 111, 104, 97)) + '</g>'
                '<g class="sx-strap">' + "".join(f'<path d="M{x} 92 V146"/>' for x in (240, 400, 560)) + '</g>'
                '<g class="sx-line"><rect x="704" y="142" width="172" height="8"/></g>'
                '<g class="sx-dunnage"><rect x="740" y="135" width="14" height="7"/><rect x="826" y="135" width="14" height="7"/></g>'
                '<g class="sx-end">' + bars + '</g>'
                '<g class="sx-strap"><path d="M740 135 L760 82 H820 L840 135"/></g>'
                + lbl(790, 178, L["end"]) + lbl(400, 72, L["side"]))
    uid = f"sx-{kind}-{lang}-{next(SX_IDS)}"
    vbw = 680 if kind == "containers" else 900
    if tile:
        return schematic_tile(kind, L, uid)
    return (f'<svg class="sx sx--{kind}" viewBox="0 0 {vbw} 240" role="img" aria-labelledby="{uid}" xmlns="http://www.w3.org/2000/svg">'
            f'<title id="{uid}">{esc(L["title"])}</title>{truck}{body}{dim_deck}</svg>')


# ---------------------------------------------------------------- blocks
def head_block(b, lang, ctx):
    """Inner page head: breadcrumb is rendered by the shell; here h1, lead, actions, media."""
    media = ""
    if b.get("photo"):
        pid = b["photo"]
        media = (f'<figure class="ph-media">{picture(pid, photo_text(pid, lang), "(min-width: 1080px) 46vw, 100vw", eager=True)}'
                 f'<figcaption>{esc(photo_text(pid, lang, "cap"))}</figcaption></figure>')
    elif b.get("schematic"):
        k = b["schematic"]
        media = (f'<figure class="ph-media ph-media--sx">{schematic(k, lang)}'
                 f'<figcaption>{esc(SITE["schematics"][k][lang]["cap"])}</figcaption></figure>')
    facts = ""
    if b.get("facts"):
        facts = '<dl class="ph-facts">' + "".join(
            f'<div><dt>{esc(f["k"])}</dt><dd>{esc(f["v"])}</dd></div>' for f in b["facts"]) + "</dl>"
    acts = actions(lang, b.get("cargo", "")) if b.get("cta", True) else ""
    cls = " ph--media ph--sx" if b.get("schematic") and not b.get("photo") else (" ph--media" if media else "")
    return (f'<section class="ph{cls}" aria-labelledby="h1">'
            f'<div class="wrap ph-in"><div class="ph-text">{ctx["crumbs"]}'
            f'<h1 id="h1">{esc(ctx["h1"])}</h1><p class="ph-lead">{esc(b["lead"])}</p>{acts}</div>{media}</div>'
            f'{'<div class="wrap">' + facts + "</div>" if facts else ""}</section>')


def actions(lang, cargo=""):
    q = path_of("quote", lang) + (f"?cargo={cargo}" if cargo else "") + "#quote"
    wa = f'https://wa.me/{SITE["whatsapp"]}?text={quote(t(lang, "wa_hello"))}'
    return (f'<div class="acts"><a class="btn btn--red" href="{q}">{esc(t(lang, "cta_quote"))}</a>'
            f'<a class="btn btn--line" href="{wa}" rel="noopener">{icon("whatsapp")}<span>{esc(t(lang, "cta_wa"))}</span></a>'
            f'<a class="acts-tel" href="tel:{SITE["phone1"]}">{icon("phone")}<span dir="ltr">{SITE["phone1_display"]}</span></a></div>')


def home_hero(b, lang, ctx):
    pic = (f'<picture class="hh-photo">'
           f'<source media="(max-width: 699px)" type="image/avif" srcset="{srcset("hero-tall", "avif")}" sizes="100vw">'
           f'<source media="(max-width: 699px)" type="image/webp" srcset="{srcset("hero-tall", "webp")}" sizes="100vw">'
           f'<source type="image/avif" srcset="{srcset("hero-wide", "avif")}" sizes="100vw">')
    src, w, h = fallback("hero-wide")
    pic += (f'<img src="{src}" srcset="{srcset("hero-wide", "webp")}" sizes="100vw" width="{w}" height="{h}" '
            f'alt="{esc(photo_text("hero-wide", lang))}" loading="eager" fetchpriority="high" decoding="async"></picture>')
    chips = ""
    if b.get("chips"):
        chips = '<ul class="hh-chips">' + "".join(f"<li>{esc(c)}</li>" for c in b["chips"]) + "</ul>"
    badge = f'<p class="hh-badge">{esc(b["badge"])}</p>' if b.get("badge") else ""
    ids = b.get("alias", [])
    alias = "".join(f'<span class="alias" id="{i}"></span>' for i in ([ids] if isinstance(ids, str) else ids))
    return (f'<section class="hh" id="{b.get("anchor", "home")}" aria-labelledby="h1">{alias}{pic}'
            f'<div class="wrap hh-wrap"><div class="hh-plate">{badge}'
            f'<h1 id="h1">{b["h1_html"]}</h1><p class="hh-lead">{esc(b["lead"])}</p>{actions(lang)}{chips}</div></div></section>')


def section(b, inner, extra_cls=""):
    a = f' id="{b["anchor"]}"' if b.get("anchor") else ""
    tone = " sec--steel" if b.get("tone") == "steel" else (" sec--ink" if b.get("tone") == "ink" else "")
    hid = f'h-{b["anchor"]}' if b.get("anchor") else "h-" + hashlib.md5(b.get("heading", "").encode()).hexdigest()[:8]
    head = ""
    if b.get("heading"):
        head = f'<div class="sec-head"><h2 id="{hid}">{esc(b["heading"])}</h2>'
        if b.get("intro"):
            head += f'<p>{esc(b["intro"])}</p>'
        head += "</div>"
    lab = f' aria-labelledby="{hid}"' if b.get("heading") else ""
    ids = b.get("alias", [])
    alias = "".join(f'<span class="alias" id="{i}"></span>' for i in ([ids] if isinstance(ids, str) else ids))
    return f'<section class="sec{tone}{extra_cls}"{a}{lab}>{alias}<div class="wrap">{head}{inner}</div></section>'


def render_tiles(b, lang, ctx):
    items = []
    for it in b["items"]:
        pid = it["page"]
        p = PAGES[pid][lang]
        media = ""
        if it.get("photo"):
            media = picture(it["photo"], photo_text(it["photo"], lang), "(min-width: 1080px) 25vw, (min-width: 700px) 50vw, 100vw")
        elif it.get("schematic"):
            media = f'<div class="tile-sx">{schematic(it["schematic"], lang, tile=True)}</div>'
        items.append(f'<li class="tile"><a href="{path_of(pid, lang)}"><div class="tile-media">{media}</div>'
                     f'<h3>{esc(it.get("title", p["crumb"]))}</h3><p>{esc(it["text"])}</p></a></li>')
    more = ""
    if b.get("more"):
        more = f'<p class="sec-more">{b["more_html"] if b.get("more_html") else esc(b["more"])}</p>'
    return section(b, f'<ul class="tiles">{"".join(items)}</ul>{more}')


def render_stats(b, lang, ctx):
    items = "".join(f'<div><dt>{esc(s["label"])}</dt><dd>{esc(s["n"])}</dd></div>' for s in b["items"])
    return section(b, f'<dl class="stats">{items}</dl>', " sec--stats")


def render_clients(b, lang, ctx):
    def logo(c):
        img = (f'<img src="/assets/img/{c["img"]}" alt="{esc(c["name"])}" width="{c["w"]}" height="{c["h"]}" '
               f'loading="lazy" decoding="async">')
        webp = os.path.join(ROOT, "assets", "img", "v3", os.path.splitext(c["img"])[0] + ".webp")
        if c["img"].endswith(".png") and os.path.exists(webp):  # made by images.py --small
            img = f'<picture><source type="image/webp" srcset="/assets/img/v3/{os.path.basename(webp)}">{img}</picture>'
        return img
    items = "".join(f'<li>{logo(c)}<span>{esc(c["name"])}</span></li>' for c in b["items"])
    return section(b, f'<ul class="clients">{items}</ul>')


def render_text(b, lang, ctx):
    side = ""
    if b.get("photo"):
        pid = b["photo"]
        side = (f'<figure class="tx-fig">{picture(pid, photo_text(pid, lang), "(min-width: 1080px) 40vw, 100vw")}'
                f'<figcaption>{esc(photo_text(pid, lang, "cap"))}</figcaption></figure>')
    elif b.get("schematic"):
        k = b["schematic"]
        side = (f'<figure class="tx-fig tx-fig--sx">{schematic(k, lang)}'
                f'<figcaption>{esc(SITE["schematics"][k][lang]["cap"])}</figcaption></figure>')
    body = f'<div class="prose">{b["html"]}</div>'
    if side:
        split = "split split--sx" if b.get("schematic") and not b.get("photo") else "split"
        return section(b, f'<div class="{split}">{body}{side}</div>')
    return section(b, body)


def render_list(b, lang, ctx):
    items = "".join(f'<li><h3>{esc(i["t"])}</h3><p>{i["p"] if b.get("rich") else esc(i["p"])}</p></li>' for i in b["items"])
    cols = b.get("cols", 2)
    return section(b, f'<ul class="facts facts--{cols}">{items}</ul>')


def render_checklist(b, lang, ctx):
    items = "".join(f"<li>{esc(i)}</li>" for i in b["items"])
    btn = ""
    if b.get("cta"):
        q = path_of("quote", lang) + (f'?cargo={b["cargo"]}' if b.get("cargo") else "") + "#quote"
        btn = f'<p><a class="btn btn--red" href="{q}">{esc(b["cta"])}</a></p>'
    return section(b, f'<div class="check"><ul class="checklist">{items}</ul>{btn}</div>')


def render_steps(b, lang, ctx):
    items = "".join(f'<li><h3>{esc(i["t"])}</h3>{"<p>" + esc(i["p"]) + "</p>" if i.get("p") else ""}</li>' for i in b["items"])
    return section(b, f'<ol class="steps">{items}</ol>')


def render_photos(b, lang, ctx):
    figs = []
    for i, pid in enumerate(b["items"]):
        figs.append(f'<figure class="pg-{i}">{picture(pid, photo_text(pid, lang), "(min-width: 1080px) 33vw, 100vw")}'
                    f'<figcaption>{esc(photo_text(pid, lang, "cap"))}</figcaption></figure>')
    more = f'<p class="sec-more"><a href="{path_of(b["more_page"], lang)}">{esc(b["more"])}</a></p>' if b.get("more") else ""
    return section(b, f'<div class="photos photos--{len(figs)}">{"".join(figs)}</div>{more}')


def render_gallery(b, lang, ctx):
    figs = []
    for pid in b["items"]:
        big = IMAGES[pid]["sizes"][-1][0]
        figs.append(f'<li><a class="gal-a" href="/assets/img/v3/{pid}-{big}.webp" data-cap="{esc(photo_text(pid, lang, "cap"))}">'
                    f'{picture(pid, photo_text(pid, lang), "(min-width: 900px) 33vw, 50vw")}</a>'
                    f'<p>{esc(photo_text(pid, lang, "cap"))}</p></li>')
    dlg = (f'<dialog class="lb" id="lb" aria-label="{esc(t(lang, "lb_label"))}"><div class="lb-in">'
           f'<img alt="" id="lbImg"><p id="lbCap"></p><span id="lbCount"></span>'
           f'<button type="button" class="lb-btn lb-prev" id="lbPrev">{esc(t(lang, "lb_prev"))}</button>'
           f'<button type="button" class="lb-btn lb-next" id="lbNext">{esc(t(lang, "lb_next"))}</button>'
           f'<button type="button" class="lb-close" id="lbClose" aria-label="{esc(t(lang, "lb_close"))}">{icon("close")}</button></div></dialog>')
    return section(b, f'<ul class="gallery">{"".join(figs)}</ul>{dlg}')


def render_video(b, lang, ctx):
    poster = picture("video-poster", b["poster_alt"], "(min-width: 700px) 360px, 80vw")
    inner = (f'<div class="vid"><div class="vid-text"><p>{esc(b["text"])}</p></div>'
             f'<div class="vid-box" data-src="/assets/media/xl-loads.mp4">{poster}'
             f'<a class="vid-play" href="/assets/media/xl-loads.mp4">{icon("play")}<span>{esc(b["play"])}</span></a></div></div>')
    return section(b, inner)


def render_equipment(b, lang, ctx):
    rows = []
    for e in SITE["equipment"][:b.get("limit", 99)]:
        L = e[lang]
        spec = f' <span class="eq-spec">{esc(L["spec"])}</span>' if L.get("spec") else ""
        rows.append(f'<li><h3>{esc(L["t"])}{spec}</h3><p>{esc(L["p"])}</p></li>')
    more = f'<p class="sec-more"><a href="{path_of("fleet", lang)}">{esc(b["more"])}</a></p>' if b.get("more") else ""
    return section(b, f'<ul class="equip">{"".join(rows)}</ul>{more}')


def render_faq(b, lang, ctx):
    if b.get("schema"):
        ctx["faq"].extend(b["items"])
    items = "".join(f'<details class="qa"><summary>{esc(i["q"])}</summary><div class="qa-a"><p>{esc(i["a"])}</p></div></details>'
                    for i in b["items"])
    more = f'<p class="sec-more"><a href="{path_of(b["more_page"], lang)}">{esc(b["more"])}</a></p>' if b.get("more") else ""
    return section(b, f'<div class="qas">{items}</div>{more}')


def render_links(b, lang, ctx):
    items = "".join(f'<li><a href="{path_of(i["page"], lang)}{i.get("hash", "")}">{esc(i["text"])}</a></li>' for i in b["items"])
    return section(b, f'<ul class="links">{items}</ul>')


def render_cta(b, lang, ctx):
    inner = (f'<div class="cta"><div><h2 id="h-cta-{ctx["n"]}">{esc(b["heading"])}</h2><p>{esc(b["text"])}</p></div>'
             f'{actions(lang, b.get("cargo", ""))}</div>')
    return f'<section class="sec sec--cta" aria-labelledby="h-cta-{ctx["n"]}"><div class="wrap">{inner}</div></section>'


def render_contact(b, lang, ctx):
    c = SITE
    inner = (f'<ul class="channels">'
             f'<li>{icon("phone")}<div><b>{esc(t(lang, "phone"))}</b><a href="tel:{c["phone1"]}" dir="ltr">{c["phone1_display"]}</a>'
             f'<a href="tel:{c["phone2"]}" dir="ltr">{c["phone2_display"]}</a></div></li>'
             f'<li>{icon("whatsapp")}<div><b>{esc(t(lang, "whatsapp"))}</b><a href="https://wa.me/{c["whatsapp"]}" rel="noopener" dir="ltr">{c["phone1_display"]}</a></div></li>'
             f'<li>{icon("mail")}<div><b>{esc(t(lang, "email"))}</b><a href="mailto:{c["email"]}">{esc(c["email"]).replace("@", "<wbr>@")}</a></div></li>'
             f'<li>{icon("clock")}<div><b>{esc(t(lang, "hours_label"))}</b><span>{esc(t(lang, "hours"))}</span></div></li>'
             f'<li>{icon("pin")}<div><b>{esc(t(lang, "location_label"))}</b><span>{esc(t(lang, "location"))}</span><span class="addr">{esc(t(lang, "address"))}</span>'
             f'<a href="{c["map_url"]}&amp;hl={lang}" rel="noopener">{esc(t(lang, "map_open"))}</a></div></li></ul>')
    inner += (f'<div class="map-embed"><iframe src="{c["map_embed"].replace("{lang}", lang)}" '
              f'title="{esc(t(lang, "location_label"))}" loading="lazy" allowfullscreen '
              f'referrerpolicy="strict-origin-when-cross-origin"></iframe></div>')
    if b.get("button"):
        inner += f'<p class="sec-more"><a class="btn btn--red" href="{path_of("quote", lang)}#quote">{esc(b["button"])}</a></p>'
    return section(b, inner)


def render_quote_form(b, lang, ctx):
    F = SITE["form"][lang]
    opts = "".join(f'<option value="{esc(k)}">{esc(v)}</option>' for k, v in F["cargo_options"])
    cities = "".join(f'<option value="{esc(c)}"></option>' for c in F["cities"])

    def field(fid, label, inp, hint="", req=False):
        star = f' <span class="req">{esc(F["required_mark"])}</span>' if req else f' <span class="opt">{esc(F["optional_mark"])}</span>'
        h = f'<p class="hint" id="{fid}-hint">{esc(hint)}</p>' if hint else ""
        desc = f"{fid}-err" + (f" {fid}-hint" if hint else "")
        inp = inp.replace("{desc}", desc)
        return (f'<div class="f" data-f="{fid}"><label for="{fid}">{esc(label)}{star}</label>{inp}{h}'
                f'<p class="err" id="{fid}-err" hidden></p></div>')

    rows = [
        '<fieldset><legend>' + esc(F["group_load"]) + '</legend>',
        field("q-cargo", F["cargo"], f'<select id="q-cargo" name="cargo" required aria-describedby="{{desc}}"><option value="">{esc(F["choose"])}</option>{opts}</select>', req=True),
        field("q-desc", F["desc"], '<textarea id="q-desc" name="desc" rows="3" maxlength="1000" aria-describedby="{desc}"></textarea>', F["desc_hint"]),
        '<div class="f-row">',
        field("q-dims", F["dims"], '<input id="q-dims" name="dims" type="text" maxlength="120" aria-describedby="{desc}">', F["dims_hint"]),
        field("q-weight", F["weight"], '<input id="q-weight" name="weight" type="text" maxlength="40" inputmode="decimal" aria-describedby="{desc}">', F["weight_hint"]),
        field("q-qty", F["qty"], '<input id="q-qty" name="qty" type="text" maxlength="40" inputmode="numeric" aria-describedby="{desc}">'),
        '</div></fieldset>',
        '<fieldset><legend>' + esc(F["group_route"]) + '</legend><div class="f-row">',
        field("q-from", F["from"], '<input id="q-from" name="from" type="text" maxlength="120" list="q-cities" required autocomplete="off" aria-describedby="{desc}">', F["from_hint"], req=True),
        field("q-to", F["to"], '<input id="q-to" name="to" type="text" maxlength="120" list="q-cities" required autocomplete="off" aria-describedby="{desc}">', F["to_hint"], req=True),
        field("q-date", F["date"], '<input id="q-date" name="date" type="date" aria-describedby="{desc}">'),
        f'</div><datalist id="q-cities">{cities}</datalist></fieldset>',
        '<fieldset><legend>' + esc(F["group_contact"]) + '</legend><div class="f-row">',
        field("q-name", F["name"], '<input id="q-name" name="name" type="text" maxlength="120" autocomplete="name" required aria-describedby="{desc}">', req=True),
        field("q-company", F["company"], '<input id="q-company" name="company" type="text" maxlength="120" autocomplete="organization" aria-describedby="{desc}">'),
        field("q-phone", F["phone"], '<input id="q-phone" name="phone" type="tel" maxlength="40" inputmode="tel" autocomplete="tel" required dir="ltr" aria-describedby="{desc}">', F["phone_hint"], req=True),
        field("q-email", F["email"], '<input id="q-email" name="email" type="email" maxlength="200" autocomplete="email" dir="ltr" aria-describedby="{desc}">'),
        '</div>',
        field("q-notes", F["notes"], '<textarea id="q-notes" name="notes" rows="3" maxlength="1000" aria-describedby="{desc}"></textarea>'),
        '</fieldset>',
    ]
    form = (f'<form class="qf" id="quote-form" action="mailto:{SITE["email"]}" method="post" enctype="text/plain" '
            f'data-lang="{lang}" data-wa="{SITE["whatsapp"]}" data-email="{SITE["email"]}">'
            f'<div class="qf-summary" id="qf-summary" role="alert" tabindex="-1" hidden></div>'
            f'{"".join(rows)}'
            f'<div class="qf-send"><button type="submit" class="btn btn--red" name="via" value="wa">{icon("whatsapp")}<span>{esc(F["send_wa"])}</span></button>'
            f'<button type="submit" class="btn btn--line" name="via" value="email">{icon("mail")}<span>{esc(F["send_email"])}</span></button></div>'
            f'<p class="qf-note">{esc(F["note"])}</p><p class="qf-status" id="qf-status" role="status"></p></form>'
            f'<script type="application/json" id="qf-text">{json.dumps(F["js"], ensure_ascii=False)}</script>')
    return section(b, form, " sec--form")


def render_prose(b, lang, ctx):
    return section(b, f'<div class="prose prose--doc">{b["html"]}</div>')


BLOCKS = {
    "page_head": head_block, "home_hero": home_hero, "tiles": render_tiles, "stats": render_stats,
    "clients": render_clients, "text": render_text, "list": render_list, "checklist": render_checklist,
    "steps": render_steps, "photos": render_photos, "gallery": render_gallery, "video": render_video,
    "equipment": render_equipment, "faq": render_faq, "links": render_links, "cta": render_cta,
    "contact": render_contact, "quote_form": render_quote_form, "prose": render_prose,
}


# ---------------------------------------------------------------- page shell
def breadcrumbs(pid, lang):
    chain = []
    cur = pid
    while cur:
        chain.append(cur)
        cur = PAGES[cur].get("parent", "")
    if chain[-1] != "home":
        chain.append("home")
    chain.reverse()
    return chain


def crumbs_html(chain, lang):
    if len(chain) < 2:
        return ""
    lis = []
    for i, c in enumerate(chain):
        name = esc(PAGES[c][lang]["crumb"])
        if i == len(chain) - 1:
            lis.append(f'<li aria-current="page">{name}</li>')
        else:
            lis.append(f'<li><a href="{path_of(c, lang)}">{name}</a></li>')
    return f'<nav class="crumbs" aria-label="{esc(t(lang, "crumbs_label"))}"><ol>{"".join(lis)}</ol></nav>'


def org_node(lang):
    return {
        "@type": "Organization",
        "@id": DOMAIN + "/#org",
        "name": SITE["name_ar"],
        "alternateName": SITE["name_en"],
        "url": DOMAIN + "/",
        "logo": DOMAIN + "/assets/img/logo-512.png",
        "image": DOMAIN + "/assets/img/v3/og-home.jpg",
        "email": SITE["email"],
        "telephone": SITE["phone1"],
        "vatID": SITE["vat_number"],
        "address": {"@type": "PostalAddress", "streetAddress": t(lang, "address").split(t(lang, "city"))[0].rstrip("، ,"),
                    "addressLocality": t(lang, "city"), "postalCode": "14322", "addressCountry": "SA"},
        "areaServed": {"@type": "Country", "name": t(lang, "country")},
        "contactPoint": [{"@type": "ContactPoint", "telephone": SITE["phone1"], "contactType": "sales",
                          "areaServed": "SA", "availableLanguage": ["ar", "en"]},
                         {"@type": "ContactPoint", "telephone": SITE["phone2"], "contactType": "customer service",
                          "areaServed": "SA", "availableLanguage": ["ar"]}],
        "sameAs": [SITE["linkedin"]],
    }


def jsonld(pid, lang, chain, ctx):
    p = PAGES[pid]
    L = p[lang]
    graph = []
    if pid in ("home", "about"):
        graph.append(org_node(lang))
    if pid == "home":
        graph.append({"@type": "WebSite", "@id": DOMAIN + "/#website", "url": DOMAIN + "/",
                      "name": SITE["name_ar"], "alternateName": SITE["name_en"],
                      "inLanguage": ["ar", "en"], "publisher": {"@id": DOMAIN + "/#org"}})
    page = {"@type": "WebPage", "@id": url_of(pid, lang) + "#page", "url": url_of(pid, lang),
            "name": L["title"], "description": L["description"], "inLanguage": lang,
            "isPartOf": {"@id": DOMAIN + "/#website"}}
    if p.get("og"):
        page["primaryImageOfPage"] = DOMAIN + f'/assets/img/v3/og-{p["og"]}.jpg'
    graph.append(page)
    if p.get("service"):
        graph.append({"@type": "Service", "@id": url_of(pid, lang) + "#service", "name": L["h1"],
                      "serviceType": L.get("service_type", L["h1"]), "description": L["description"],
                      "url": url_of(pid, lang),
                      "provider": {"@type": "Organization", "@id": DOMAIN + "/#org", "name": SITE["name_ar"], "url": DOMAIN + "/"},
                      "areaServed": {"@type": "Country", "name": t(lang, "country")}})
    if len(chain) > 1:
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": PAGES[c][lang]["crumb"], "item": url_of(c, lang)}
            for i, c in enumerate(chain)]})
    if ctx["faq"]:
        graph.append({"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in ctx["faq"]]})
    data = {"@context": "https://schema.org", "@graph": graph}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"


def fonts(lang):
    return SITE["fonts"][lang]


def header(pid, lang):
    nav = []
    for nid in SITE["nav"]:
        cur = ' aria-current="page"' if nid == pid or PAGES[pid].get("parent") == nid else ""
        nav.append(f'<li><a href="{path_of(nid, lang)}"{cur}>{esc(PAGES[nid][lang]["nav"])}</a></li>')
    nav = "".join(nav)
    other = OTHER[lang]
    switch = (f'<a class="lang" href="{path_of(pid, other)}" hreflang="{other}" lang="{other}">'
              f'{esc(t(other, "lang_name"))}</a>')
    quote_btn = f'<a class="btn btn--red btn--sm" href="{path_of("quote", lang)}#quote">{esc(t(lang, "cta_quote_short"))}</a>'
    return (f'<header class="hdr"><div class="wrap hdr-in">'
            f'<a class="brand" href="{path_of("home", lang)}"><img src="/assets/img/v3/logo-96.png" alt="" width="32" height="48">'
            f'<span><b>{esc(t(lang, "brand"))}</b><small>{esc(t(lang, "brand_sub"))}</small></span></a>'
            f'<nav class="nav" aria-label="{esc(t(lang, "nav_label"))}"><ul>{nav}</ul></nav>'
            f'<div class="hdr-tools"><a class="hdr-tel" href="tel:{SITE["phone1"]}">{icon("phone")}<span dir="ltr">{SITE["phone1_display"]}</span></a>'
            f'{switch}{quote_btn}'
            f'<details class="mnav"><summary aria-label="{esc(t(lang, "menu"))}">{icon("menu", "ic ic-open")}{icon("close", "ic ic-close")}'
            f'<span class="mnav-label">{esc(t(lang, "menu"))}</span></summary>'
            f'<div class="mnav-panel"><nav aria-label="{esc(t(lang, "nav_label"))}"><ul>{nav}'
            f'<li><a href="{path_of("quote", lang)}">{esc(PAGES["quote"][lang]["nav"])}</a></li></ul></nav>'
            f'<p class="mnav-lang">{switch}</p></div></details></div></div></header>')


def footer(lang):
    svc = "".join(f'<li><a href="{path_of(s, lang)}">{esc(PAGES[s][lang]["crumb"])}</a></li>' for s in SITE["footer_services"])
    co = "".join(f'<li><a href="{path_of(s, lang)}">{esc(PAGES[s][lang]["crumb"])}</a></li>' for s in SITE["footer_company"])
    year = datetime.date.today().year
    return (f'<footer class="ftr"><div class="wrap ftr-in">'
            f'<div class="ftr-brand"><img src="/assets/img/v3/logo-96.png" alt="" width="32" height="48" loading="lazy">'
            f'<p><b>{esc(t(lang, "name_full"))}</b></p><p>{esc(t(lang, "footer_desc"))}</p></div>'
            f'<div><h2>{esc(t(lang, "footer_services"))}</h2><ul>{svc}</ul></div>'
            f'<div><h2>{esc(t(lang, "footer_company"))}</h2><ul>{co}</ul></div>'
            f'<div><h2>{esc(t(lang, "footer_contact"))}</h2><ul>'
            f'<li><a href="tel:{SITE["phone1"]}" dir="ltr">{SITE["phone1_display"]}</a></li>'
            f'<li><a href="tel:{SITE["phone2"]}" dir="ltr">{SITE["phone2_display"]}</a></li>'
            f'<li><a href="mailto:{SITE["email"]}">{SITE["email"]}</a></li>'
            f'<li>{esc(t(lang, "hours"))}</li><li>{esc(t(lang, "address"))}</li>'
            f'<li><a href="{SITE["linkedin"]}" rel="noopener">{icon("linkedin")}<span>LinkedIn</span></a></li></ul></div>'
            f'</div><div class="wrap ftr-base"><p>© {year} {esc(t(lang, "name_full"))}. {esc(t(lang, "rights"))}</p>'
            f'<p class="ftr-ids"><span>{esc(t(lang, "cr_label"))}: <bdi dir="ltr">{SITE["cr_number"]}</bdi></span>'
            f'<span>{esc(t(lang, "vat_label"))}: <bdi dir="ltr">{SITE["vat_number"]}</bdi></span></p></div></footer>'
            f'<nav class="abar" aria-label="{esc(t(lang, "abar_label"))}">'
            f'<a href="tel:{SITE["phone1"]}">{icon("phone")}<span>{esc(t(lang, "abar_call"))}</span></a>'
            f'<a href="https://wa.me/{SITE["whatsapp"]}" rel="noopener">{icon("whatsapp")}<span>{esc(t(lang, "abar_wa"))}</span></a>'
            f'<a href="{path_of("quote", lang)}#quote">{icon("doc")}<span>{esc(t(lang, "abar_quote"))}</span></a></nav>')


def render_page(pid, lang):
    p = PAGES[pid]
    L = p[lang]
    chain = breadcrumbs(pid, lang)
    ctx = {"faq": [], "crumbs": crumbs_html(chain, lang), "h1": L["h1"], "n": 0}
    body = []
    for b in L["blocks"]:
        ctx["n"] += 1
        body.append(BLOCKS[b["type"]](b, lang, ctx))
    other = OTHER[lang]
    og_img = DOMAIN + f'/assets/img/v3/og-{p.get("og", "home")}.jpg'
    alt_links = (f'<link rel="alternate" hreflang="ar" href="{url_of(pid, "ar")}">'
                 f'<link rel="alternate" hreflang="en" href="{url_of(pid, "en")}">'
                 f'<link rel="alternate" hreflang="x-default" href="{url_of(pid, "ar")}">')
    redirect = ""
    if pid == "home" and lang == "ar":
        # Old one-page site used ?lang=en; send those links to the English page.
        redirect = "<script>if(/[?&]lang=en\\b/.test(location.search))location.replace('/en/')</script>"
    head = (f'<!DOCTYPE html>\n<html lang="{lang}" dir="{"rtl" if lang == "ar" else "ltr"}">\n<head>\n'
            f'<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{esc(L["title"])}</title>\n<meta name="description" content="{esc(L["description"])}">\n'
            f'<link rel="canonical" href="{url_of(pid, lang)}">\n{alt_links}\n{redirect}'
            f'<meta name="theme-color" content="#1A1D21">\n'
            f'<link rel="icon" href="/favicon.ico" sizes="any">\n'
            f'<link rel="icon" type="image/png" sizes="96x96" href="/assets/img/favicon-96.png">\n'
            f'<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">\n'
            f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="{esc(t(lang, "name_full"))}">\n'
            f'<meta property="og:title" content="{esc(L["title"])}">\n<meta property="og:description" content="{esc(L["description"])}">\n'
            f'<meta property="og:url" content="{url_of(pid, lang)}">\n<meta property="og:image" content="{og_img}">\n'
            f'<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta property="og:locale" content="{LOCALE[lang]}">\n<meta property="og:locale:alternate" content="{LOCALE[other]}">\n'
            f'<meta name="twitter:card" content="summary_large_image">\n'
            f'<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            f'<link rel="stylesheet" href="{fonts(lang)}">\n'
            f'<link rel="stylesheet" href="/assets/css/site.css?v={CSS_VERSION}">\n'
            f'{jsonld(pid, lang, chain, ctx)}\n</head>\n')
    page = (f'{head}<body class="pg-{pid}">\n<a class="skip" href="#main">{esc(t(lang, "skip"))}</a>\n'
            f'{header(pid, lang)}\n<main id="main">\n' + "\n".join(body) + f'\n</main>\n{footer(lang)}\n'
            f'<script src="/assets/js/site.js?v={CSS_VERSION}" defer></script>\n</body>\n</html>\n')
    return page


def render_404():
    a, e = SITE["ar"], SITE["en"]
    links_ar = "".join(f'<li><a href="{path_of(s, "ar")}">{esc(PAGES[s]["ar"]["crumb"])}</a></li>' for s in ["home"] + SITE["nav"] + ["quote"])
    links_en = "".join(f'<li><a href="{path_of(s, "en")}">{esc(PAGES[s]["en"]["crumb"])}</a></li>' for s in ["home"] + SITE["nav"] + ["quote"])
    return (f'<!DOCTYPE html>\n<html lang="ar" dir="rtl">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<meta name="robots" content="noindex">\n'
            f'<title>{esc(a["nf_title"])} | {esc(e["nf_title"])}</title>\n'
            f'<link rel="icon" href="/favicon.ico" sizes="any">\n'
            f'<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            f'<link rel="stylesheet" href="{fonts("ar")}">\n<link rel="stylesheet" href="{fonts("en")}">\n'
            f'<link rel="stylesheet" href="/assets/css/site.css?v={CSS_VERSION}">\n</head>\n<body class="pg-404">\n'
            f'<header class="hdr"><div class="wrap hdr-in"><a class="brand" href="/"><img src="/assets/img/v3/logo-96.png" alt="" width="32" height="48">'
            f'<span><b>{esc(a["brand"])}</b><small>{esc(a["brand_sub"])}</small></span></a></div></header>\n'
            f'<main id="main" class="nf"><div class="wrap nf-in">'
            f'<section aria-labelledby="h1"><h1 id="h1">{esc(a["nf_title"])}</h1><p>{esc(a["nf_text"])}</p><ul class="links">{links_ar}</ul></section>'
            f'<section lang="en" dir="ltr" aria-labelledby="h1en"><h2 id="h1en">{esc(e["nf_title"])}</h2><p>{esc(e["nf_text"])}</p><ul class="links">{links_en}</ul></section>'
            f'</div></main>\n</body>\n</html>\n')


# ---------------------------------------------------------------- sitemap with stable lastmod
def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    stamp_file = os.path.join(HERE, "lastmod.json")
    stamps = {}
    if os.path.exists(stamp_file):
        with open(stamp_file, encoding="utf-8") as f:
            stamps = json.load(f)
    today = datetime.date.today().isoformat()
    built = []
    for pid in PAGES:
        for lang in LANGS:
            html_text = render_page(pid, lang)
            rel = path_of(pid, lang).lstrip("/")
            out = os.path.join(ROOT, rel, "index.html")
            write(out, html_text)
            # lastmod only moves when the page text changes (footer year and asset version ignored)
            digest = hashlib.sha256(re.sub(r"© \d{4}|\?v=[0-9a-f]+", "", html_text).encode()).hexdigest()
            key = path_of(pid, lang)
            if stamps.get(key, {}).get("hash") != digest:
                stamps[key] = {"hash": digest, "date": today}
            built.append((pid, lang))
    write(os.path.join(ROOT, "404.html"), render_404())
    with open(stamp_file, "w", encoding="utf-8", newline="\n") as f:
        json.dump(stamps, f, indent=1, sort_keys=True)
        f.write("\n")
    # sitemap: every page in both languages, with alternates and images
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml" '
             'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    for pid in PAGES:
        if PAGES[pid].get("noindex"):
            continue
        for lang in LANGS:
            lines.append("  <url>")
            lines.append(f"    <loc>{url_of(pid, lang)}</loc>")
            lines.append(f'    <lastmod>{stamps[path_of(pid, lang)]["date"]}</lastmod>')
            for l2 in LANGS:
                lines.append(f'    <xhtml:link rel="alternate" hreflang="{l2}" href="{url_of(pid, l2)}"/>')
            lines.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{url_of(pid, "ar")}"/>')
            for pic in PAGES[pid].get("images", []):
                big = IMAGES[pic]["sizes"][-1][0]
                lines.append(f"    <image:image><image:loc>{DOMAIN}/assets/img/v3/{pic}-{big}.webp</image:loc></image:image>")
            lines.append("  </url>")
    lines.append("</urlset>")
    write(os.path.join(ROOT, "sitemap.xml"), "\n".join(lines) + "\n")
    print(f"built {len(built)} pages + 404.html + sitemap.xml")


if __name__ == "__main__":
    main()
