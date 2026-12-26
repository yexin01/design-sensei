"""CSS colour parsing and colour maths (standard library only).

Supported syntax: hex (3/4/6/8 digits), named colours, ``transparent``, ``rgb()``/``rgba()``,
``hsl()``/``hsla()``, ``hwb()``, ``oklab()``, ``oklch()``, ``color(srgb ...)`` and
``light-dark()`` (both values). Anything that depends on context (``var()``,
``currentColor``, ``color-mix()``, relative colour syntax) is *unresolvable* here and
returns ``None``; callers must not guess.

Contrast follows WCAG 2.x (relative luminance of sRGB). OKLab/OKLCH conversions use
Bjorn Ottosson's reference matrices. An OKLab/OKLCH colour outside sRGB has two renderings:
Chromium clips each channel, CSS Color 4 asks for chroma reduction (keeping lightness and
hue). Both are kept, and a contrast ratio is always the worse of the two.
"""

from __future__ import annotations

import math
import re
from typing import List, NamedTuple, Optional, Sequence, Tuple


class Color(NamedTuple):
    """An sRGB colour with gamma-encoded channels in 0..1 and alpha in 0..1.

    For a colour outside sRGB, ``r, g, b`` are gamut mapped (chroma reduced) and ``clipped``
    holds the channels clipped one by one; it is None when both are the same 8-bit colour.
    For a ``light-dark()`` value the fields are the light colour and ``dark`` the other one.
    """

    r: float
    g: float
    b: float
    a: float = 1.0
    clipped: Optional[Tuple[float, float, float]] = None
    dark: Optional["Color"] = None


def _of(channels: Sequence[float], alpha: float) -> Color:
    r, g, b = channels
    return Color(r, g, b, alpha)


_NAMED = """
aliceblue f0f8ff antiquewhite faebd7 aqua 00ffff aquamarine 7fffd4 azure f0ffff beige f5f5dc bisque ffe4c4 black 000000
blanchedalmond ffebcd blue 0000ff blueviolet 8a2be2 brown a52a2a burlywood deb887 cadetblue 5f9ea0 chartreuse 7fff00
chocolate d2691e coral ff7f50 cornflowerblue 6495ed cornsilk fff8dc crimson dc143c cyan 00ffff darkblue 00008b darkcyan 008b8b
darkgoldenrod b8860b darkgray a9a9a9 darkgreen 006400 darkgrey a9a9a9 darkkhaki bdb76b darkmagenta 8b008b darkolivegreen 556b2f
darkorange ff8c00 darkorchid 9932cc darkred 8b0000 darksalmon e9967a darkseagreen 8fbc8f darkslateblue 483d8b
darkslategray 2f4f4f darkslategrey 2f4f4f darkturquoise 00ced1 darkviolet 9400d3 deeppink ff1493 deepskyblue 00bfff
dimgray 696969 dimgrey 696969 dodgerblue 1e90ff firebrick b22222 floralwhite fffaf0 forestgreen 228b22 fuchsia ff00ff
gainsboro dcdcdc ghostwhite f8f8ff gold ffd700 goldenrod daa520 gray 808080 green 008000 greenyellow adff2f grey 808080
honeydew f0fff0 hotpink ff69b4 indianred cd5c5c indigo 4b0082 ivory fffff0 khaki f0e68c lavender e6e6fa lavenderblush fff0f5
lawngreen 7cfc00 lemonchiffon fffacd lightblue add8e6 lightcoral f08080 lightcyan e0ffff lightgoldenrodyellow fafad2
lightgray d3d3d3 lightgreen 90ee90 lightgrey d3d3d3 lightpink ffb6c1 lightsalmon ffa07a lightseagreen 20b2aa
lightskyblue 87cefa lightslategray 778899 lightslategrey 778899 lightsteelblue b0c4de lightyellow ffffe0 lime 00ff00
limegreen 32cd32 linen faf0e6 magenta ff00ff maroon 800000 mediumaquamarine 66cdaa mediumblue 0000cd mediumorchid ba55d3
mediumpurple 9370db mediumseagreen 3cb371 mediumslateblue 7b68ee mediumspringgreen 00fa9a mediumturquoise 48d1cc
mediumvioletred c71585 midnightblue 191970 mintcream f5fffa mistyrose ffe4e1 moccasin ffe4b5 navajowhite ffdead navy 000080
oldlace fdf5e6 olive 808000 olivedrab 6b8e23 orange ffa500 orangered ff4500 orchid da70d6 palegoldenrod eee8aa palegreen 98fb98
paleturquoise afeeee palevioletred db7093 papayawhip ffefd5 peachpuff ffdab9 peru cd853f pink ffc0cb plum dda0dd
powderblue b0e0e6 purple 800080 rebeccapurple 663399 red ff0000 rosybrown bc8f8f royalblue 4169e1 saddlebrown 8b4513
salmon fa8072 sandybrown f4a460 seagreen 2e8b57 seashell fff5ee sienna a0522d silver c0c0c0 skyblue 87ceeb slateblue 6a5acd
slategray 708090 slategrey 708090 snow fffafa springgreen 00ff7f steelblue 4682b4 tan d2b48c teal 008080 thistle d8bfd8
tomato ff6347 turquoise 40e0d0 violet ee82ee wheat f5deb3 white ffffff whitesmoke f5f5f5 yellow ffff00 yellowgreen 9acd32
""".split()
NAMED_COLORS = dict(zip(_NAMED[::2], _NAMED[1::2]))

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_FUNC_RE = re.compile(r"^(rgba?|hsla?|hwb|oklab|oklch|color|light-dark)\((.*)\)$", re.IGNORECASE | re.DOTALL)
_NUMBER_RE = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)(%|deg|grad|rad|turn)?$", re.IGNORECASE)


def _split_top(text: str) -> List[str]:
    """Split on top-level commas."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return [p.strip() for p in parts]


_HUGE = 1e6  # far beyond any channel or angle; larger numbers overflow the matrix maths


def _number(token: str, percent_of: float) -> Optional[float]:
    """A number or percentage (``100%`` = ``percent_of``); ``none`` is 0."""
    if token.lower() == "none":
        return 0.0
    m = _NUMBER_RE.match(token)
    if not m:
        return None
    value = float(m.group(1))
    unit = (m.group(2) or "").lower()
    if not abs(value) <= _HUGE:
        return None
    if unit == "%":
        return value * percent_of / 100.0
    return value if not unit else None


def _hue(token: str) -> Optional[float]:
    if token.lower() == "none":
        return 0.0
    m = _NUMBER_RE.match(token)
    if not m:
        return None
    value = float(m.group(1))
    if not abs(value) <= _HUGE:
        return None
    unit = (m.group(2) or "deg").lower()
    scale = {"deg": 1.0, "grad": 0.9, "rad": 180.0 / math.pi, "turn": 360.0}.get(unit)
    return None if scale is None else (value * scale) % 360.0


def _clamp01(v: float) -> float:
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def parse_color(text: str) -> Optional[Color]:
    """Parse a CSS colour; ``None`` when it is not a colour or cannot be resolved statically."""
    if not isinstance(text, str):
        return None
    s = text.strip()
    low = s.lower()
    if not s:
        return None
    if low == "transparent":
        return Color(0.0, 0.0, 0.0, 0.0)
    if low in NAMED_COLORS:
        s = "#" + NAMED_COLORS[low]
    m = _HEX_RE.match(s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        channels = [int(h[i:i + 2], 16) / 255.0 for i in range(0, len(h), 2)]
        return Color(channels[0], channels[1], channels[2], channels[3] if len(channels) == 4 else 1.0)
    m = _FUNC_RE.match(s)
    if not m:
        return None
    name, body = m.group(1).lower(), m.group(2).strip()
    if name == "light-dark" and "light-dark(" not in body.lower():  # nesting says nothing more and recurses without end
        parts = _split_top(body)
        light, dark = (parse_color(parts[0]), parse_color(parts[1])) if len(parts) == 2 else (None, None)
        if light is None or dark is None:
            return None
        return light if light == dark else light._replace(dark=dark)
    if name == "light-dark" or "(" in body or body.lower().startswith("from "):
        return None  # var(), calc() and relative colours depend on context
    alpha = 1.0
    if "/" in body:
        body, _, raw_alpha = body.partition("/")
        value = _number(raw_alpha.strip(), 1.0)
        if value is None:
            return None
        alpha = _clamp01(value)
    tokens = [t for t in re.split(r"[\s,]+", body.strip()) if t]
    if name == "color":
        if not tokens or tokens[0].lower() != "srgb":
            return None
        tokens = tokens[1:]
    if len(tokens) == 4 and name in ("rgb", "rgba", "hsl", "hsla"):
        value = _number(tokens[3], 1.0)
        if value is None:
            return None
        alpha, tokens = _clamp01(value), tokens[:3]
    if len(tokens) != 3:
        return None
    if name in ("rgb", "rgba"):
        values = [v for v in (_number(t, 255.0) for t in tokens) if v is not None]
        return _of([_clamp01(v / 255.0) for v in values], alpha) if len(values) == 3 else None
    if name == "color":
        values = [v for v in (_number(t, 1.0) for t in tokens) if v is not None]
        return _of([_clamp01(v) for v in values], alpha) if len(values) == 3 else None
    if name in ("hsl", "hsla", "hwb"):
        hue = _hue(tokens[0])
        first = _number(tokens[1], 100.0)
        second = _number(tokens[2], 100.0)
        if hue is None or first is None or second is None:
            return None
        if name == "hwb":
            return _hwb(hue, first / 100.0, second / 100.0, alpha)
        return _hsl(hue, _clamp01(first / 100.0), _clamp01(second / 100.0), alpha)
    lightness = _number(tokens[0], 1.0)
    if name == "oklab":
        a_ = _number(tokens[1], 0.4)
        b_ = _number(tokens[2], 0.4)
        if lightness is None or a_ is None or b_ is None:
            return None
        return oklab_to_color(_clamp01(lightness), a_, b_, alpha)
    chroma = _number(tokens[1], 0.4)
    hue = _hue(tokens[2])
    if lightness is None or chroma is None or hue is None:
        return None
    return oklch_to_color(_clamp01(lightness), max(0.0, chroma), hue, alpha)


def _hsl(h: float, s: float, light: float, alpha: float) -> Color:
    def channel(n: float) -> float:
        k = (n + h / 30.0) % 12
        return light - s * min(light, 1 - light) * max(-1.0, min(k - 3, 9 - k, 1.0))

    return Color(_clamp01(channel(0)), _clamp01(channel(8)), _clamp01(channel(4)), alpha)


def _hwb(h: float, white: float, black: float, alpha: float) -> Color:
    if white + black >= 1:
        gray = white / (white + black)
        return Color(gray, gray, gray, alpha)
    base = _hsl(h, 1.0, 0.5, alpha)
    factor = 1 - white - black
    return _of([_clamp01(c * factor + white) for c in base[:3]], alpha)


# --- sRGB <-> OKLab ---------------------------------------------------------

def linearize(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def delinearize(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def _cbrt(v: float) -> float:
    return math.copysign(abs(v) ** (1.0 / 3.0), v)


def color_to_oklab(color: Color) -> Tuple[float, float, float]:
    r, g, b = linearize(color.r), linearize(color.g), linearize(color.b)
    long = _cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = _cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = _cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (0.2104542553 * long + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * long - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * long + 0.7827717662 * m - 0.8086757660 * s)


def color_to_oklch(color: Color) -> Tuple[float, float, float]:
    """(lightness 0..1, chroma, hue in degrees); the hue of a neutral colour is reported as 0."""
    lightness, a, b = color_to_oklab(color)
    chroma = math.hypot(a, b)
    if chroma < 4e-5:
        return lightness, 0.0, 0.0
    return lightness, chroma, math.degrees(math.atan2(b, a)) % 360.0


def _oklab_to_linear(lightness: float, a: float, b: float) -> Tuple[float, float, float]:
    long = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * long - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * long + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * long - 0.7034186147 * m + 1.7076147010 * s)


def _in_gamut(linear: Tuple[float, float, float]) -> bool:
    return all(-1e-4 <= c <= 1.0 + 1e-4 for c in linear)


def _encode(linear: Tuple[float, float, float], alpha: float) -> Color:
    """Each channel clipped to 0..1 on its own, then gamma encoded."""
    return _of([_clamp01(delinearize(_clamp01(c))) for c in linear], alpha)


def _bytes(channels: Tuple[float, ...]) -> Tuple[int, ...]:
    return tuple(int(round(_clamp01(c) * 255)) for c in channels)


def _with_clipped(mapped: Tuple[float, ...], clipped: Tuple[float, ...], alpha: float) -> Color:
    """A colour that remembers its clipped rendering only when the two differ on an 8-bit screen."""
    r, g, b = mapped
    if _bytes(mapped) == _bytes(clipped):
        return Color(r, g, b, alpha)
    cr, cg, cb = clipped
    return Color(r, g, b, alpha, (cr, cg, cb))


def oklab_to_color(lightness: float, a: float, b: float, alpha: float = 1.0) -> Color:
    linear = _oklab_to_linear(lightness, a, b)
    if _in_gamut(linear):
        return _encode(linear, alpha)
    low, high = 0.0, 1.0  # fraction of the requested chroma that still fits in sRGB
    for _ in range(20):
        mid = (low + high) / 2
        if _in_gamut(_oklab_to_linear(lightness, a * mid, b * mid)):
            low = mid
        else:
            high = mid
    mapped = _encode(_oklab_to_linear(lightness, a * low, b * low), alpha)
    return _with_clipped(mapped[:3], _encode(linear, alpha)[:3], alpha)


def oklch_to_color(lightness: float, chroma: float, hue: float, alpha: float = 1.0) -> Color:
    radians = math.radians(hue)
    return oklab_to_color(lightness, chroma * math.cos(radians), chroma * math.sin(radians), alpha)


# --- contrast ----------------------------------------------------------------

def quantize(color: Color) -> Color:
    """Round to 8 bits per channel, the precision of a hex colour (which has one rendering only)."""
    return _of([round(c * 255) / 255.0 for c in color[:3]], color.a)


def out_of_srgb(color: Color) -> bool:
    return color.clipped is not None


def renderings(color: Color) -> Tuple[Color, Color]:
    """The (gamut mapped, channel clipped) 8-bit colours; the same one twice inside sRGB."""
    mapped = quantize(color)
    if color.clipped is None:
        return mapped, mapped
    r, g, b = color.clipped
    return mapped, quantize(Color(r, g, b, color.a))


def to_hex(color: Color) -> str:
    text = "#%02x%02x%02x" % _bytes(color[:3])
    if color.a < 1:
        text += "%02x" % int(round(color.a * 255))
    return text


def composite(top: Color, bottom: Color) -> Color:
    """``top`` painted over an opaque ``bottom``; scheme by scheme when either has a dark value."""
    if top.dark is not None or bottom.dark is not None:
        light = composite(top._replace(dark=None), bottom._replace(dark=None))
        return light._replace(dark=composite(top.dark or top, bottom.dark or bottom))
    a = top.a

    def over(one: Tuple[float, ...], two: Tuple[float, ...]) -> Tuple[float, ...]:
        return tuple(one[i] * a + two[i] * (1 - a) for i in range(3))

    mapped = over(top[:3], bottom[:3])
    if top.clipped is None and bottom.clipped is None:
        r, g, b = mapped
        return Color(r, g, b)
    return _with_clipped(mapped, over(top.clipped or top[:3], bottom.clipped or bottom[:3]), 1.0)


def relative_luminance(color: Color) -> float:
    return 0.2126 * linearize(color.r) + 0.7152 * linearize(color.g) + 0.0722 * linearize(color.b)


def rendering_ratios(one: Color, two: Color) -> Tuple[float, float]:
    """WCAG ratios of the (gamut mapped, channel clipped) pixels of two opaque colours."""
    out = []
    for a, b in zip(renderings(one), renderings(two)):
        x, y = relative_luminance(a), relative_luminance(b)
        out.append((max(x, y) + 0.05) / (min(x, y) + 0.05))
    return out[0], out[1]


def contrast_ratio(one: Color, two: Color) -> float:
    """WCAG contrast ratio of two opaque colours, from 1 to 21; the worse rendering outside sRGB."""
    return min(rendering_ratios(one, two))


def display_ratio(ratio: float) -> float:
    """Two decimals, never rounded *up* across a WCAG threshold (4.4999 shows as 4.49, not 4.5)."""
    shown = round(ratio, 2)
    for threshold in (3.0, 4.5, 7.0):
        if ratio < threshold <= shown:
            return math.floor(ratio * 100) / 100.0
    return shown


def suggest_foreground(foreground: Color, background: Color, target: float) -> Optional[Color]:
    """The 8-bit colour closest in OKLCH lightness to ``foreground`` (same hue and chroma) reaching ``target``.

    ``background`` must be opaque. ``None`` when neither direction can reach the target.
    """
    lightness, chroma, hue = color_to_oklch(foreground)
    best = None  # type: Optional[Tuple[float, Color]]
    for direction in (-1.0, 1.0):
        step = 0
        while True:
            candidate_l = lightness + direction * step * 0.001
            clamped = _clamp01(candidate_l)
            color = quantize(oklch_to_color(clamped, chroma, hue))
            if contrast_ratio(color, background) >= target:
                distance = abs(clamped - lightness)
                if best is None or distance < best[0]:
                    best = (distance, color)
                break
            if candidate_l <= 0.0 or candidate_l >= 1.0:
                # Gamut mapping can leave a tint at the extremes; fall back to pure black or white.
                extreme = Color(0.0, 0.0, 0.0) if direction < 0 else Color(1.0, 1.0, 1.0)
                if contrast_ratio(extreme, background) >= target and best is None:
                    best = (abs(clamped - lightness), extreme)
                break
            step += 1
    return None if best is None else best[1]
