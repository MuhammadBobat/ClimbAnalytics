"""Flesch-Kincaid grade level of the app's user-facing text (overnight phase 8). Not a test: prints a table.

FK grade = 0.39 (words / sentences) + 11.8 (syllables / words) - 15.59 (Kincaid et al. 1975, app/REFERENCES_VERIFIED.md, reference 4;
scaled on Navy personnel and material, a rough guide, not a reading age). Syllables are counted
with a vowel-group rule (silent final e, -le), so the numbers are approximate. Only prose is counted: lines that end
in . ? or ! and have at least 4 words; labels, numbers and headings are left out. Each sentence counts once, on the
first screen it appears on.
Usage: python readability.py texts.json [catalogue.json]
"""
import json
import re
import sys


def syllables(w):
    w = w.lower().strip("'")
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def words(s):
    return re.findall(r"[A-Za-z][A-Za-z']*", s)


def sentences(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not re.search(r"[.?!]$", line) or line.isupper():
            continue
        for s in re.split(r"(?<=[.?!])\s+(?=[A-Z])", line):
            if len(words(s)) >= 4:
                out.append(s)
    return out


def fk(sents):
    ws = [w for s in sents for w in words(s)]
    if not sents or not ws:
        return None
    return 0.39 * len(ws) / len(sents) + 11.8 * sum(map(syllables, ws)) / len(ws) - 15.59


def main():
    texts = json.load(open(sys.argv[1]))
    if len(sys.argv) > 2:
        cat = json.load(open(sys.argv[2]))
        texts["catalogue (plain fields)"] = "\n".join(m[k] for m in cat["measures"] for k in ("what_it_is", "why_you_might_care", "cannot_say"))
    seen, rows, allsents = set(), [], []
    for screen, t in texts.items():
        ss = [s for s in dict.fromkeys(sentences(t)) if s not in seen]
        seen.update(ss)
        allsents += [(s, screen) for s in ss]
        g = fk(ss)
        rows.append((screen, len(ss), sum(len(words(s)) for s in ss), g))
    print("| Screen | Sentences (new) | Words | FK grade |\n|---|---|---|---|")
    for r in rows:
        print(f"| {r[0]} | {r[1]} | {r[2]} | {'-' if r[3] is None else f'{r[3]:.1f}'} |")
    print(f"| all, each sentence once | {len(allsents)} | {sum(len(words(s)) for s, _ in allsents)} | {fk([s for s, _ in allsents]):.1f} |")
    print("\nHardest 8 sentences (FK of the sentence alone):")
    for s, scr in sorted(allsents, key=lambda x: -fk([x[0]]))[:8]:
        print(f"  {fk([s]):5.1f}  [{scr}] {s}")


if __name__ == "__main__":
    main()
