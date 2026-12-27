"""WCAG 2.x contrast ratios of the design-system text and signal tokens on each background, light and dark
(overnight phase 7). Not a test: prints a table. Text needs 4.5:1 (1.4.3); borders and focus rings 3:1 (1.4.11).
Usage: python token_contrast.py <theme.css>"""
import re
import sys


def lum(h):
    h = h.lstrip("#")[:6]
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


css = open(sys.argv[1]).read()
blocks = {"light": re.search(r":root\{([^}]*)\}", css).group(1), "dark": re.search(r':root\[data-theme="dark"\]\{([^}]*)\}', css).group(1)}
FG = {"ink": 4.5, "ink-muted": 4.5, "ink-faint": 4.5, "accent": 4.5, "signal-amber": 4.5, "signal-blue": 4.5, "signal-red": 4.5, "line-strong": 3.0}
BG = ["ground", "surface", "surface-raised"]
for theme, b in blocks.items():
    t = dict(re.findall(r"--([a-z0-9-]+):(#[0-9a-fA-F]{3,8})", b))
    print(f"== {theme}")
    for fg, need in FG.items():
        row = [f"{bg} {ratio(t[fg], t[bg]):.2f}{'' if ratio(t[fg], t[bg]) >= need else ' FAIL'}" for bg in BG]
        print(f"  {fg:13s} (needs {need}): " + "; ".join(row))
    print(f"  accent-ink on accent: {ratio(t['accent-ink'], t['accent']):.2f}")
