"""Deterministic AI-prose detector.

Every signal is a fixed rule (regex or count). The score is a fixed weighted sum
of per-1000-word rates, with weights stored in weights.json (made by fit.py).
Same text in, same score out. Standard library only.

Usage:
  python engine.py FILE [FILE ...]        report per file
  python engine.py --json FILE            machine output
  cat x.txt | python engine.py -          read stdin
"""
import json, math, os, re, sys

# ---------------------------------------------------------------- rules
# (id, group, pattern, note). Patterns run on prose with code removed.
I = re.I
RULES = [
    # overstatement and absolutes
    ("never", "overstate", r"\bnever\b", "absolute"),
    ("nobody", "overstate", r"\b(nobody|no one)\b", "absolute"),
    ("nothing", "overstate", r"\bnothing\b", "absolute"),
    ("every", "overstate", r"\bevery\b", "absolute"),
    ("always", "overstate", r"\balways\b", "absolute"),
    ("the_only", "overstate", r"\bthe only\b", "absolute"),
    ("the_real", "overstate", r"\b(the|a) real\b|\breal (problem|issue|cause|fix|work|answer|reason|risk|cost|test)\b", "claims the true X"),
    ("actual", "overstate", r"\b(actual|actually)\b", "claims the true X"),
    ("exact", "overstate", r"\b(exact|exactly)\b", "precision claim"),
    ("certainty", "overstate", r"\b(confirmed|verified|guaranteed?|definitely|certainly|clearly|obviously|undeniably)\b", "certainty claim"),
    ("totality", "overstate", r"\b(fully|completely|entirely|totally|whole|end[- ]to[- ]end)\b", "totality claim"),
    ("clean", "overstate", r"\bclean(ly)?\b", "status claim"),
    ("stakes", "overstate", r"\b(critical|crucial|essential|vital|key|pivotal|paramount|fundamental(ly)?)\b", "importance inflation"),
    ("intensity", "overstate", r"\b(huge|massive|dramatic(ally)?|significant(ly)?|incredibly|truly|genuinely|deeply|profound(ly)?|remarkabl[ey])\b", "intensity inflation"),
    ("superlative", "overstate", r"\bthe (most|biggest|hardest|easiest|best|worst|fastest|simplest|safest|single most) \w+", "superlative"),
    ("one_thing", "overstate", r"\b(one thing|one rule|one goal|one problem|one question|one reason|one point|one job)\b", "reduces to one X"),
    # contrast frames
    ("comma_not", "contrast", r",\s+not\s+(a|an|the|\w+)\b", "X, not Y"),
    ("is_not_it_is", "contrast", r"\b(is|are|was) not (a|an|the|about)\b[^.!?]{0,60}[.!?;]\s+(it|they|this|that)('s| is| are)\b", "X is not Y. It is Z"),
    ("not_but", "contrast", r"\bnot (just |only |merely )?(a |an |the )?\w+( \w+)?,? but\b", "not X but Y"),
    ("instead", "contrast", r"\b(instead of|rather than)\b", "replacement frame"),
    ("not_about", "contrast", r"\b(isn['’]t|is not|wasn['’]t) (about|really)\b", "it's not about X"),
    # structure scaffolds
    ("here_is", "scaffold", r"\b(here is|here's|here are)\b", "presenter"),
    ("ordinals", "scaffold", r"(?m)(^|[.!?]\s+)(First|Second|Third|Fourth|Next|Finally|Then),", "First, Second, Third"),
    ("list_of_three", "scaffold", r"\b[\w-]+, [\w-]+(?: [\w-]+)?,? (and|or) [\w-]+\b", "a, b, and c"),
    ("count_opener", "scaffold", r"(?m)(^|[.!?]\s+)(Two|Three|Four|Five|Both|All three|One) (things|steps|rules|ways|reasons|problems|questions|fixes|changes|checks|of them)\b", "counting opener"),
    ("colon_lead", "scaffold", r"(?m)^[A-Z][^.:\n]{2,40}: ", "Label: text line"),
    ("thats_the", "scaffold", r"\b(that['’]s|that is|this is) (the|why|what|how|where)\b", "pointer sentence"),
    ("so_clause", "scaffold", r", so (the|it|i|you|we|this|that)\b", "X, so Y"),
    # narration of own work (chat register)
    ("let_me", "narrate", r"\blet me\b", "agent narration"),
    ("now_step", "narrate", r"(?m)(^|[.!?]\s+)Now (the|i|add|let|wire|update|we|for|that)\b", "step narration"),
    ("i_will", "narrate", r"\bI['’]ll\b|\bI will\b", "announces action"),
    ("offer", "narrate", r"\b(want me to|would you like me to|if you want|say the word|let me know if|happy to|feel free to)\b", "follow-up offer"),
    ("agree", "narrate", r"\b(you['’]re right|good catch|great question|got it|understood|absolutely|of course)\b", "agreement opener"),
    # classic chat-model vocabulary
    ("gpt_vocab", "vocab", r"\b(delve|delves|tapestry|testament|landscape|navigate|navigating|leverage|leveraging|robust|seamless(ly)?|foster|fostering|underscore[sd]?|showcase[sd]?|intricate|realm|multifaceted|holistic|elevate|unlock|empower|streamline|game[- ]changer|ever[- ]evolving|fast[- ]paced|cutting[- ]edge|nuanced|meticulous(ly)?|embark|vibrant|bustling|resonate[sd]?|harness|paradigm|synergy|comprehensive|furthermore|moreover|additionally|notably|ultimately|overall)\b", "chat-model vocabulary"),
    ("worth_noting", "vocab", r"\b(it['’]s worth noting|it is worth noting|it is important to (note|remember)|keep in mind|in today['’]s|in conclusion|in summary|at the end of the day|when it comes to)\b", "stock phrase"),
    ("filler_adj", "vocab", r"\b(clear|simple|plain|small|short|concrete|specific)\b", "plain-style filler adjective"),
    ("no_opener", "overstate", r"(?m)(^|[.!?]\s+)(No|None of|Nothing|Nobody|Every|All) [a-z]+\b", "blanket sentence opener"),
    ("against_cmp", "scaffold", r"\d[\d.,%]*\s*(\w+\s){0,4}against\s+[\w$₹]*\d", "X against Y comparison"),
    ("run_in_label", "scaffold", r"(?m)^[A-Z][\w’'\- ]{2,40}\.\s+[A-Z]", "Label. sentence"),
    ("aphorism", "overstate", r"\b(is|are) only as (strong|good|safe|useful|fast) as\b|\bis a (map|habit|tool|budget|contract|gift|trade), not\b", "maxim"),
    ("connective", "human", r"\b(although|though|whereas|while|because|since|which|whose|whom|thus|hence|therefore|however|nevertheless)\b", "subordinate and linking words"),
    # call to action and time hooks
    ("time_hook", "cta", r"\b(today|tonight|this week|right now|tomorrow)\b", "time-tied task"),
    # formatting
    ("em_dash", "format", r"—|(?<=\w) -- (?=\w)", "em dash"),
    ("bold", "format", r"\*\*[^*\n]+\*\*", "bold"),
    ("arrow", "format", r"→|->|=>", "arrow"),
    ("bullet", "format", r"(?m)^\s*([-*•]|\d+[.)])\s+", "list line"),
    ("heading", "format", r"(?m)^#{1,6} ", "heading"),
    ("emoji", "format", "[\U0001F300-\U0001FAFF✅❌✔✨]", "emoji"),
]
COMPILED = [(rid, grp, re.compile(p, I if rid not in ("ordinals", "count_opener", "now_step", "colon_lead") else 0), note)
            for rid, grp, p, note in RULES]

# ---------------------------------------------------------------- text helpers
CODE = re.compile(r"```.*?```|`[^`\n]+`", re.S)
WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")
SENT_SPLIT = re.compile(r"(?<=[.!?])[\"')\]]?\s+(?=[A-Z0-9\"'(\[])|\n+")
PASSIVE = re.compile(r"\b(is|are|was|were|be|been|being)\s+(\w+ed|made|done|given|taken|seen|known|shown|written|built|sent|kept|found|held|set|put|run|told)\b", I)
CONTRACTION = re.compile(r"\b\w+n['’]t\b|\b(I|you|we|they|he|she|it|that|there|what)['’](s|re|ll|ve|d|m)\b", I)


REFLINE = re.compile(r"(?m)^.*(https?://|doi[:.]|\b10\.\d{4,}/).*$")


def prose(text):
    return REFLINE.sub(" ", CODE.sub(" ", text))


def sentences(text):
    out = []
    for s in SENT_SPLIT.split(text):
        s = s.strip()
        if not s or s.startswith(("#", "|")):
            continue
        s = re.sub(r"^\s*([-*•]|\d+[.)])\s+", "", s)
        if len(WORD.findall(s)) >= 2:
            out.append(s)
    return out


def paragraphs(text):
    return [p for p in re.split(r"\n\s*\n", text) if WORD.search(p)]


# ---------------------------------------------------------------- features
def features(text):
    """Return (feature dict, hits list, word count). Rates are per 1000 words."""
    t = prose(text)
    words = WORD.findall(t)
    n = max(len(words), 1)
    k = 1000.0 / n
    f, hits = {}, []
    for rid, grp, rx, note in COMPILED:
        ms = list(rx.finditer(t))
        f["r_" + rid] = len(ms) * k
        for m in ms:
            hits.append((m.start(), m.end(), rid, grp, note))
    S = sentences(t)
    L = [len(WORD.findall(s)) for s in S] or [0]
    mean = sum(L) / len(L)
    sd = math.sqrt(sum((x - mean) ** 2 for x in L) / max(len(L) - 1, 1))
    f["s_mean_len"] = mean
    f["s_cv_len"] = sd / mean if mean else 0.0          # low = uniform rhythm
    f["s_short_share"] = sum(x <= 10 for x in L) / len(L)
    f["s_long_share"] = sum(x > 25 for x in L) / len(L)
    first2 = [tuple(w.lower() for w in WORD.findall(s)[:2]) for s in S]
    f["s_anaphora"] = sum(a == b for a, b in zip(first2, first2[1:])) / max(len(first2) - 1, 1)
    f["s_start_a"] = sum(1 for s in S if re.match(r"(A|An)\b", s)) / max(len(S), 1)
    f["s_imperative"] = sum(1 for s in S if re.match(r"(Do not|Don't|Keep|Use|Write|Check|Ask|Pick|Start|Set|Make|Read|Put|Name|Test|Look|Review|Confirm|Send|Add|Cut|Try|Avoid|Give|Run|Mark|Treat|Measure)\b", s)) / max(len(S), 1)
    P = paragraphs(t)
    PL = [len(WORD.findall(p)) for p in P] or [0]
    pm = sum(PL) / len(PL)
    f["p_mean_len"] = pm
    f["p_cv_len"] = (math.sqrt(sum((x - pm) ** 2 for x in PL) / max(len(PL) - 1, 1)) / pm) if pm else 0.0
    starts = [" ".join(WORD.findall(p)[:3]).lower() for p in P]
    sc = {}
    for x in starts: sc[x] = sc.get(x, 0) + 1
    f["p_template"] = sum(c for c in sc.values() if c >= 3) / max(len(P), 1)   # repeated paragraph openers
    f["r_passive"] = len(PASSIVE.findall(t)) * k            # low = AI
    f["r_contraction"] = len(CONTRACTION.findall(t)) * k
    f["r_paren"] = t.count("(") * k                          # low = AI in published prose
    f["r_semicolon"] = t.count(";") * k
    f["r_question"] = t.count("?") * k
    f["r_digit"] = len(re.findall(r"\b\d", t)) * k
    f["ttr_200"] = _mattr([w.lower() for w in words])
    # ending: last paragraph is a short command or a time hook
    last = P[-1] if P else ""
    f["end_cta"] = 1.0 if re.search(r"\b(today|tonight|this week|now)\b", last, I) or re.match(r"\s*(Start|Try|Pick|Write|Open|Send|Put|Make|Choose|Read|Run|Set|Ask)\b", last) else 0.0
    # opening: first sentence very short
    f["start_short"] = 1.0 if S and len(WORD.findall(S[0])) <= 8 else 0.0
    return f, hits, len(words)


def _mattr(ws, w=200):
    if len(ws) < w:
        return len(set(ws)) / max(len(ws), 1)
    vals = [len(set(ws[i:i + w])) / w for i in range(0, len(ws) - w + 1, 50)]
    return sum(vals) / len(vals)


# ---------------------------------------------------------------- scoring
HERE = os.path.dirname(os.path.abspath(__file__))
_W = None


def weights():
    global _W
    if _W is None:
        with open(os.path.join(HERE, "weights.json")) as fh:
            _W = json.load(fh)
    return _W


def transform(name, x):
    # rates are heavy-tailed: log1p them; shares and lengths stay as they are
    return math.log1p(x) if name.startswith("r_") else x


def score(text, min_words=80):
    f, hits, n = features(text)
    W = weights()
    if n < min_words:
        return dict(words=n, score=None, verdict="too short", features=f, contributions=[], hits=hits)
    z = W["bias"]
    contrib = []
    for name, w in W["coef"].items():
        mu, sd = W["mean"][name], W["std"][name]
        v = (transform(name, f.get(name, 0.0)) - mu) / sd if sd else 0.0
        c = w * v
        z += c
        contrib.append((c, name, f.get(name, 0.0)))
    p = 1 / (1 + math.exp(-z))
    contrib.sort(reverse=True)
    thr = W.get("threshold", 0.5)
    verdict = "AI-like" if p >= thr else "human-like"
    return dict(words=n, score=round(100 * p, 1), verdict=verdict, features=f, contributions=contrib, hits=hits)


# ---------------------------------------------------------------- report
def report(text, name="text", top=8, show_hits=12):
    r = score(text)
    out = [f"== {name}: {r['words']} words"]
    if r["score"] is None:
        out.append("   too short to score")
        return "\n".join(out)
    out.append(f"   AI-likeness {r['score']}/100  ({r['verdict']})")
    out.append("   pushes toward AI:")
    for c, nm, raw in r["contributions"][:top]:
        if c > 0:
            out.append(f"     +{c:5.2f}  {nm:16s} {raw:7.2f}")
    out.append("   pushes toward human:")
    for c, nm, raw in sorted(r["contributions"])[:top // 2]:
        if c < 0:
            out.append(f"     {c:6.2f}  {nm:16s} {raw:7.2f}")
    t = prose(text)
    seen = {}
    for s, e, rid, grp, note in sorted(r["hits"]):
        seen.setdefault(rid, []).append(t[max(0, s - 30):e + 30].replace("\n", " "))
    out.append("   rule hits:")
    for rid, ex in sorted(seen.items(), key=lambda x: -len(x[1]))[:show_hits]:
        out.append(f"     {rid:14s} x{len(ex):<3d} …{ex[0].strip()}…")
    return "\n".join(out)


if __name__ == "__main__":
    args = sys.argv[1:]
    as_json = "--json" in args
    args = [a for a in args if a != "--json"]
    for a in args or ["-"]:
        text = sys.stdin.read() if a == "-" else open(a, encoding="utf-8", errors="replace").read()
        if as_json:
            r = score(text)
            r["contributions"] = [dict(feature=n, value=v, push=round(c, 3)) for c, n, v in r["contributions"]]
            r["hits"] = [dict(start=s, end=e, rule=rid, group=g) for s, e, rid, g, _ in r["hits"]]
            print(json.dumps(dict(file=a, **r)))
        else:
            print(report(text, a))
