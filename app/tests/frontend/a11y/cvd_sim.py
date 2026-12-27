"""Colour-vision-deficiency check of the overlay colours (overnight phase 7). Not a test: prints a table.

Simulation: Machado, Oliveira & Fernandes (2009), IEEE TVCG 15(6): 1291-1298, doi 10.1109/TVCG.2009.113
(app/REFERENCES_VERIFIED.md, reference 2), severity 1.0 matrices, applied in linear sRGB. Protan and deutan only: the
verified reference covers protanopia, deuteranopia and the anomalous types; tritan types are not claimed (second
overnight run, 2026-12-25, the tritanopia matrix was removed). Distance: CIE76 delta E in CIELAB (D65).
Usage: python cvd_sim.py <theme.css>      (overlay colours)
       python cvd_sim.py --pdf <pdf_charts.py>   (PDF chart colours, second overnight run, phase 2)
"""
import itertools
import re
import sys

MACHADO = {
    "protanopia": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deuteranopia": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
}


def hex_rgb(h):
    h = h.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h[:3])
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab(rgb_lin):
    r, g, b = rgb_lin
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116   # noqa: E731
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def sim(rgb, m):
    l = [lin(c) for c in rgb]
    return [min(1, max(0, sum(m[i][j] * l[j] for j in range(3)))) for i in range(3)]


def de(a, b):
    return sum((p - q) ** 2 for p, q in zip(a, b)) ** 0.5


def pdf_main(path):
    """PDF chart colours (app/backend/pdf_charts.py CHART_COLOURS): every pair of timeline lane colours, and the hip speed
    line against the pause fill, under normal vision and protan and deutan simulation (severity 1.0)."""
    src = open(path).read()
    block = src[src.index("CHART_COLOURS = {"):src.index("}", src.index("CHART_COLOURS = {"))]
    cols = dict(re.findall(r'"(\w+)":\s*"(#[0-9a-fA-F]{6})"', block))
    lanes = ["immobility", "postural_regulation", "hold_interaction", "traction", "unknown"]
    pairs = list(itertools.combinations(lanes, 2)) + [("line", "pause_fill"), ("line", "pause_hatch")]
    print("colours:", cols)
    print("pair".ljust(42) + "".join(k.rjust(14) for k in ["normal", *MACHADO]))
    worst = {k: (999, None) for k in ["normal", *MACHADO]}
    for a, b in pairs:
        row = []
        for kind in ["normal", *MACHADO]:
            ra, rb = hex_rgb(cols[a]), hex_rgb(cols[b])
            la = lab([lin(c) for c in ra]) if kind == "normal" else lab(sim(ra, MACHADO[kind]))
            lb = lab([lin(c) for c in rb]) if kind == "normal" else lab(sim(rb, MACHADO[kind]))
            d = round(de(la, lb), 1)
            row.append(d)
            if d < worst[kind][0]:
                worst[kind] = (d, f"{a}/{b}")
        print(f"{a}/{b}".ljust(42) + "".join(str(d).rjust(14) for d in row))
    print("smallest:", worst)


def main():
    if sys.argv[1] == "--pdf":
        return pdf_main(sys.argv[2])
    css = open(sys.argv[1]).read()
    # the overlay colours are drawn on the video (same in both themes): first value of each token in theme.css
    names = ["viz-left", "viz-right", "viz-trunk", "viz-hold", "viz-hold-route", "viz-contact"]
    cols = {}
    for n in names:
        m = re.search(rf"--{n}:(#[0-9a-fA-F]{{3,8}})", css)
        cols[n] = m.group(1)
    print("colours:", cols)
    for kind in ["normal", *MACHADO]:
        worst = []
        for a, b in itertools.combinations(names, 2):
            ra, rb = hex_rgb(cols[a]), hex_rgb(cols[b])
            la = lab([lin(c) for c in ra]) if kind == "normal" else lab(sim(ra, MACHADO[kind]))
            lb = lab([lin(c) for c in rb]) if kind == "normal" else lab(sim(rb, MACHADO[kind]))
            worst.append((round(de(la, lb), 1), a, b))
        worst.sort()
        print(f"{kind:13s} smallest pairwise dE76: " + "; ".join(f"{a}/{b} {d}" for d, a, b in worst[:4]))


if __name__ == "__main__":
    main()
