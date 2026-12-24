"""Writes the private tick sheet (CSV, list numbers only) for the viewing set, with the jump-to times. Usage: python3 -I make_tick_sheet.py <private run folder>
Reads view_nums2.txt and view_moments2.csv from that folder; writes view_tick_sheet.csv (mode 600). The columns to fill in are coded; see VIEW_PROTOCOL.md."""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import private  # noqa: E402

d = private.private_dir(sys.argv[1])
rows = list(csv.DictReader(open(d / "view_moments2.csv", newline="")))
out = ["take,length_s,jump_to_s,i_complete_climb_in_view(Y/N),ii_box_stays_on_climber(Y/P/N/U),iii_other_person_wrongly_followed(Y/N),first_frame_it_goes_wrong(integer or blank)"]
for r in rows:
    out.append(f"{r['list_no']},{r['length_s']},{r['jump_times_s']},,,,")
private.write_private(d / "view_tick_sheet.csv", "\n".join(out) + "\n")
print(f"tick sheet with {len(rows)} takes written to the private folder")
