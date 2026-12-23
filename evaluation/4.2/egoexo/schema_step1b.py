"""Ego-Exo4D step 1b (D-037): print the SCHEMA of the metadata and annotation files, never rows.

Usage: python3 -I schema_step1b.py <data dir>      (data dir is read in place, never copied)

Printed: file names and sizes, top-level keys, field names with presence counts and types, and the
distinct values (with counts) of a few category fields only (scenario, proficiency, label, level,
university, split), and only when there are at most MAX_DISTINCT of them. Anything that looks like an
identifier (UUID, long hex, long string) is replaced by "<id-like>" and never printed, in keys and values.
"""
import json, os, re, sys
from collections import Counter

# A traceback can quote a dictionary key (an identifier); print only the error type instead.
sys.excepthook = lambda t, v, tb: print(f"error: {t.__name__}", file=sys.stderr)

MAX_DISTINCT = 20
MAX_RECORD_KEYS = 300
CATEGORY = re.compile(r"scenario|proficien|label|level|category|univers|split|task_name", re.I)
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def id_like(s):
    return isinstance(s, str) and (bool(UUID.match(s)) or len(s) > 30 or bool(re.fullmatch(r"[0-9a-f]{16,}", s)))


def id_key(k):
    # a dict key is treated as an identifier only if it is a UUID or long hex; long fixed field names are not
    return bool(UUID.match(k)) or bool(re.fullmatch(r"[0-9a-f]{16,}", k))


class Node:
    def __init__(self):
        self.n = 0
        self.types = Counter()
        self.fields = {}      # record: name -> Node
        self.elem = None      # list element or map value
        self.map_keys = None  # 'record', or description for a map
        self.values = Counter()
        self.nvalues = 0
        self.listlens = Counter()


def merge(node, x, name):
    node.n += 1
    node.types[type(x).__name__] = node.types.get(type(x).__name__, 0) + 1
    if isinstance(x, dict):
        keys = list(x)
        numeric_keys = len(keys) > 20 and all(k.isdigit() for k in keys)
        if len(keys) > MAX_RECORD_KEYS or numeric_keys or any(id_key(k) for k in keys):
            node.map_keys = "map"
            node.elem = node.elem or Node()
            for v in x.values():
                merge(node.elem, v, name + "[*]")
        else:
            for k, v in x.items():
                node.fields.setdefault(k, Node())
                merge(node.fields[k], v, k)
    elif isinstance(x, list):
        node.listlens[len(x)] += 1
        node.elem = node.elem or Node()
        for v in x:
            merge(node.elem, v, name)
    elif isinstance(x, (str, int, float, bool)) and CATEGORY.search(name):
        node.nvalues += 1
        node.values["<id-like>" if id_like(x) else x] += 1


def show(node, name, ind=0):
    pad = "  " * ind
    t = "/".join(f"{k}:{v}" for k, v in node.types.items())
    line = f"{pad}{name}  [{t}]"
    if node.map_keys:
        line += "  (map with id-like or many keys: keys not printed)"
    print(line)
    if node.listlens:
        ll = sorted(node.listlens)
        print(f"{pad}  list lengths: min {ll[0]}, max {ll[-1]}, distinct {len(ll)}")
    if node.nvalues:
        if len(node.values) <= MAX_DISTINCT:
            print(f"{pad}  distinct values ({len(node.values)}): " + ", ".join(f"{k!r}: {v}" for k, v in sorted(node.values.items(), key=lambda kv: str(kv[0]))))
        else:
            print(f"{pad}  distinct values: {len(node.values)} (more than {MAX_DISTINCT}, not printed)")
    for k, f in node.fields.items():
        miss = node.n - f.n
        show(f, f"{k}  (present {f.n}/{node.n})", ind + 1)
    if node.elem is not None:
        show(node.elem, "<elements>", ind + 1)


def main(d):
    files = []
    for root, _, fs in os.walk(d):
        if ".lab22" in root.split(os.sep):
            continue
        for f in fs:
            p = os.path.join(root, f)
            files.append((os.path.relpath(p, d), os.path.getsize(p)))
    print("files (name, bytes):")
    for n, s in sorted(files):
        print(f"  {n}  {s}")
    for n, _ in sorted(files):
        if not n.endswith(".json"):
            continue
        print("\n=== " + n)
        with open(os.path.join(d, n)) as fh:
            x = json.load(fh)
        root = Node()
        merge(root, x, "<root>")
        if isinstance(x, dict) and root.map_keys is None:
            print("top-level keys:", ", ".join(x))
        show(root, "<root>")


def categories(d):
    """Distinct task_name / parent_task_name values of takes whose names mention climbing (category names, no ids)."""
    with open(os.path.join(d, "takes.json")) as fh:
        takes = json.load(fh)
    print("\n=== takes.json: parent_task_name values (counts)")
    print(dict(Counter(t["parent_task_name"] for t in takes)))
    climb = [t for t in takes if "climb" in (t["parent_task_name"] + t["task_name"]).lower() or "boulder" in (t["parent_task_name"] + t["task_name"]).lower()]
    print(f"=== takes.json: task_name x parent_task_name for takes mentioning climbing or bouldering ({len(climb)} takes)")
    print(dict(Counter((t["parent_task_name"], t["task_name"]) for t in climb)))


main(sys.argv[1])
categories(sys.argv[1])
