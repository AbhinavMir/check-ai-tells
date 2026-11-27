"""Checklist of AI-writing tells. No score, no weights.

For each rule: the rate in the text (per 1000 words) next to the human rate.
A rule is FLAGGED when the text rate is above the human 90th percentile and at
least 2x the human mean (or, for human signals, below the human 10th percentile).

Usage: python3 check.py FILE_OR_DIR [...] [--all]
Files: .txt .md .tex (pandoc) .pdf (pdftotext) .html .json(body_html/text)
"""
import glob, html, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rules  # noqa: E402

BASE = json.load(open(os.path.join(HERE, "baseline.json")))

# rules where LOW values point to AI
HUMAN_SIGNALS = {"r_passive": "passive voice", "r_connective": "linking words (although, which, because…)",
                 "s_long_share": "share of sentences over 25 words", "s_mean_len": "mean sentence length"}
# measures that are not tells on their own
SKIP = {"r_digit", "r_semicolon", "r_question", "r_contraction", "r_paren", "p_mean_len", "ttr_200", "p_cv_len",
        "s_cv_len", "r_agree", "r_stakes", "r_superlative", "r_ordinals", "r_not_about", "r_not_but", "r_always",
        "s_start_a", "r_totality", "end_cta", "start_short", "s_anaphora", "s_imperative", "p_template"}
SHARE = {"s_short_share": "share of sentences of 10 words or fewer"}
NOTES = {rid: note for rid, grp, p, note in rules.RULES}
GROUPS = {rid: grp for rid, grp, p, note in rules.RULES}


def read(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        t = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout
    elif ext == ".tex":
        r = subprocess.run(["pandoc", path, "-t", "plain", "--wrap=none"], capture_output=True, text=True,
                           cwd=os.path.dirname(os.path.abspath(path)))
        t = r.stdout or open(path, errors="replace").read()
    elif ext == ".json":
        j = json.load(open(path))
        t = j.get("body_html") or j.get("text") or json.dumps(j)
        t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    elif ext in (".html", ".htm"):
        t = open(path, errors="replace").read()
        t = re.sub(r"(?s)<(script|style).*?</\1>", " ", t)
        t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    else:
        t = open(path, errors="replace").read()
    t = re.sub(r"\[[^\]\n]*\d[^\]\n]*\]", "", t)                      # [12], [S102079] citations
    t = re.sub(r"(?m)^(Platform|Date|Author|Tags):.*$", "", t)         # front-matter lines
    return t


def check(text, show_all=False):
    f, hits, n = rules.features(text)
    if n < 80:
        return n, None
    body = rules.prose(text)
    ex = {}
    for s, e, rid, grp, note in sorted(hits):
        ex.setdefault("r_" + rid, []).append(body[max(0, s - 40):e + 40].replace("\n", " ").strip())
    # run-in labels: keep only labels that open 2+ paragraphs ("The story.", "Weakest link.")
    labs = re.findall(r"(?m)^([A-Z][\w’'\- ]{2,40})\.\s+[A-Z]", body)
    rep = {l for l in labs if labs.count(l) >= 2}
    ex["r_run_in_label"] = [e for e in ex.get("r_run_in_label", []) if any(l + "." in e for l in rep)]
    f["r_run_in_label"] = sum(labs.count(l) for l in rep) * 1000.0 / n
    rows = []
    for name, v in f.items():
        if name in SKIP or name not in BASE:
            continue
        b = BASE[name]
        hm, p10, p90 = b["human_mean"], b["human_p10"], b["human_p90"]
        if name in HUMAN_SIGNALS:
            flag = v < p10
            label = HUMAN_SIGNALS[name] + " (low = AI)"
        else:
            flag = v > p90 and v >= 2 * max(hm, 0.05) and len(ex.get(name, [1, 1])) >= 2
            label = SHARE.get(name) or NOTES.get(name[2:], name)
        strength = (b["ai_mean"] / hm) if hm > 0 else 99
        rows.append(dict(name=name[2:] if name.startswith("r_") else name, label=label, value=v, human=hm,
                         flag=flag, strength=strength, group=GROUPS.get(name[2:], "rhythm"),
                         n=len(ex.get(name, [])), examples=ex.get(name, [])[:3]))
    rows.sort(key=lambda r: (not r["flag"], -(r["value"] / max(r["human"], 0.05))))
    return n, rows if show_all else [r for r in rows if r["flag"]]


def fmt(path, n, rows, total_rules):
    out = [f"== {path}  ({n} words)"]
    if rows is None:
        return out[0] + "\n   too short (under 80 words)"
    out.append(f"   {len(rows)} of {total_rules} checks flagged")
    for r in rows:
        mark = "FLAG" if r["flag"] else "    "
        unit = "" if r["name"].startswith(("s_",)) else "/1k"
        out.append(f"   {mark} {r['name']:14s} {r['value']:6.2f}{unit} vs human {r['human']:5.2f}   [{r['group']}] {r['label']}")
        for e in r["examples"]:
            out.append(f"          …{e[:150]}…")
    return "\n".join(out)


def main():
    args = sys.argv[1:]
    show_all = "--all" in args
    args = [a for a in args if a != "--all"]
    files = []
    for a in args:
        a = a.replace("file://", "")
        if os.path.isdir(a):
            for ext in ("txt", "md", "tex", "pdf", "html", "json"):
                files += sorted(glob.glob(os.path.join(a, "**", "*." + ext), recursive=True))
        else:
            files.append(a)
    total = sum(1 for k in BASE if k not in SKIP)
    for p in files:
        n, rows = check(read(p), show_all)
        print(fmt(p, n, rows, total))
        print()


if __name__ == "__main__":
    main()
