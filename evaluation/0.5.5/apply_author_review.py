"""
Step 0.5.5 (PROTOCOL.md addendum C): turn the author's sheet review (author_sheet_review.md, verbatim) and the
assistant's earlier marks (central_review.csv) into the final per-photo list used by the colour statistics.
Written and committed BEFORE any statistic is re-run; no colour statistic is read or computed here.

Author's rules (2026-12-21): (1) the review text is the exclusion list; (2) photos the author marked wrong
("Excluded") are excluded, photos marked perfect are kept, a photo the author did not mention keeps the assistant's
earlier mark (usable stays usable, excluded stays excluded; not mentioned is not a reason to exclude);
(3) "usable, but only about half the hold" counts as usable and FLAGGED (kept in "all usable", dropped from
"flagged removed").

Assistant's interpretation where the rules are silent (assistant's choices, no literature source; the author can
overrule; all listed in PROTOCOL.md addendum C):
  C1. A remark that the sample covers only "approximately half" or "a small section" of the hold is a partial
      capture: usable, flag = 1. Remarks such as "misses a tiny/small section" or "misses some" are not.
  C2. For a usable photo the final flag = the assistant's earlier flag OR the partial-capture flag. The author's
      remarks about outline quality ("perfect", "near perfect", "good") do not clear an earlier flag, because the
      flag concerns what is inside the sample (a hole showing wall, a neighbouring hold), not how the outline looks.
  C3. If the author describes as usable a photo the assistant had excluded (no usable sample, or the mask is not on
      the hold), it stays excluded and the conflict is listed. A sample cannot be measured where there is none.
  C4. "All usable images: Perfect." (green) keeps every usable green photo, unflagged by the author; the earlier
      flag stays (none in green). "All remaining images: Excluded." (yellow) is consistent with the assistant's
      marks (checked: every unmentioned yellow photo was already excluded); if one were not, the script stops.

usage: python3.14 evaluation/0.5.5/apply_author_review.py
writes final_review_list.csv, central_review_final.csv
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
HALF_PHRASES = ("approximately half", "captures a small section of the hold")
BLACK_PROVENANCE = "different camera, originals not available (re-exported JPG)"


def parse_review(text: str):
    """-> ({(colour, number): remark}, {colour: blanket remark})"""
    body = text.split("\n---\n", 1)[1] if "\n---\n" in text else text
    sec, items, blanket = None, {}, {}
    for line in body.splitlines():
        s = line.strip()
        m = re.match(r"^Central (\w+)", s)
        if m:
            sec = m.group(1).lower()
            continue
        if s.startswith(("Near Cutoff", "Sheet Black", "Sheet Colour", "General Notes")):
            sec = None
            continue
        m = re.match(r"^Image (\d+): (.*)", s)
        if m and sec:
            items[(sec, int(m.group(1)))] = m.group(2).strip()
        elif sec and (s.startswith("- All usable images") or s.startswith("All remaining images")):
            blanket[sec] = s.lstrip("- ").strip()
    return items, blanket


def is_partial(remark: str) -> bool:
    return any(p in remark.lower() for p in HALF_PHRASES)


def decide(my_status: str, my_flag: int, my_reason: str, remark: str | None, blanket: str | None):
    """-> (final_status, final_flag, reason, whose_mark)"""
    wrong = remark is not None and remark.lower().startswith("excluded")
    if my_status != "usable":
        if remark is None:
            return "excluded", 0, my_reason, "assistant (not mentioned by the author)"
        if wrong:
            return "excluded", 0, f"author: Excluded; assistant: {my_reason}", "author and assistant agree"
        return ("excluded", 0, f"CONFLICT, kept excluded (C3): author describes a sample ({remark[:60]}), assistant: {my_reason}",
                "assistant (conflicts with the author's remark)")
    if wrong:
        return "excluded", 0, "author: Excluded", "author"
    if remark is None and blanket is not None and blanket.lower().startswith("all remaining images: excluded"):
        raise SystemExit("a usable photo falls under the author's 'All remaining images: Excluded'; ask the author")
    if remark is None and blanket is None:
        return "usable", my_flag, "not mentioned by the author: assistant's earlier mark kept", "assistant (not mentioned by the author)"
    r = remark if remark is not None else blanket
    if remark is not None and is_partial(remark):
        return "usable", 1, f"author: partial capture ({remark[:70]}); usable and flagged (rule 3)", "author"
    return "usable", my_flag, f"author: kept ({r[:70]}); flag = assistant's earlier flag (C2)", "author (status), assistant (flag)"


def main() -> None:
    items, blanket = parse_review((HERE / "author_sheet_review.md").read_text())
    review = {r["photo_id"]: r for r in csv.DictReader(open(HERE / "central_review.csv"))}
    inv = {r["photo_id"]: r["file"] for r in csv.DictReader(open(HERE / "inventory.csv"))}
    keys = list(csv.DictReader(open(HERE / "sheet_numbers.csv")))
    out_rows, final = [], {}
    used = set()
    for k in keys:
        colour = k["sheet"].split("_")[1].split(".")[0]
        n = int(k["number"])
        rv = review[k["photo_id"]]
        remark = items.get((colour, n))
        if remark is not None:
            used.add((colour, n))
        st, fl, reason, whose = decide(rv["status"], int(rv["flag_mixed"] or 0), rv["exclusion_reason"], remark,
                                       blanket.get(colour))
        out_rows.append(dict(colour=colour, number=n, photo_id=k["photo_id"], file=inv[k["photo_id"]],
                             assistant_status=rv["status"], assistant_flag=rv["flag_mixed"] or 0,
                             author_remark=remark if remark is not None else (blanket.get(colour, "") if rv["status"] == "usable" and colour in blanket and colour == "green" else ""),
                             final_status=st, final_flag=fl, reason=reason, whose_mark=whose))
        final[k["photo_id"]] = (st, fl, reason, remark, whose)
    missing = sorted(set(items) - used)
    if missing:
        raise SystemExit(f"author remarks without a tile: {missing}")
    with open(HERE / "final_review_list.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0]))
        w.writeheader()
        w.writerows(out_rows)
    with open(HERE / "central_review.csv") as f:
        fields = csv.DictReader(f).fieldnames
    with open(HERE / "central_review_final.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields + ["author_remark", "whose_mark"])
        w.writeheader()
        for pid, rv in review.items():
            row = dict(rv)
            if pid in final:
                st, fl, reason, remark, whose = final[pid]
                row.update(status=st, flag_mixed=fl, author_remark=remark or "", whose_mark=whose)
                if st != "usable":
                    row["exclusion_reason"] = reason
                if st == "usable" and fl and not int(rv["flag_mixed"] or 0):
                    row["flag_reason"] = reason
            else:  # not on a tile: cannot happen for the 120 rule-setting colour photos
                row.update(author_remark="", whose_mark="not in the review")
            if row["folder"] == "black":
                row["provenance"] = BLACK_PROVENANCE
            w.writerow(row)
    print(f"{len(out_rows)} photos; usable {sum(r['final_status'] == 'usable' for r in out_rows)}; "
          f"flagged {sum(r['final_flag'] == 1 for r in out_rows if r['final_status'] == 'usable')}")


if __name__ == "__main__":
    main()
