"""
16_final_audit_B.py — text, cross-document and repository checks (final pre-submission audit).
(1) placeholders / duplicated words / unmatched numbers in the manuscript, (2) cross-document consistency
(manuscript vs title page vs cover letter vs zip), (3) bibliography use, (4) hard-coded factual claims re-derived from data,
(5) secrets / private strings scan.  Writes results/audit_final/B_report.json.
"""
import csv
import glob
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "audit_final"
OUT.mkdir(parents=True, exist_ok=True)
R = {}
tex = (ROOT / "paper" / "main.tex").read_text(encoding="utf-8")
body = tex.split(r"\begin{document}")[1]

# --------------------------------------------------------------------------- 1a. placeholders and duplicated words
R["placeholders"] = [m for m in re.findall(r"TODO[^\n]{0,40}|\[To be[^\]]{0,40}\]|TBD|XXX|lorem|\?\?\?", body, flags=re.I)]
plain = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^}]*\})?", " ", body)
plain = re.sub(r"[$%&{}\\~]", " ", plain)
dups = []
for m in re.finditer(r"\b([A-Za-z]{3,})\s+\1\b", plain):
    dups.append(m.group(0))
R["duplicated_words"] = dups[:20]

# --------------------------------------------------------------------------- 1b. numbers in the text vs result files
vals = set()


def add(v):
    try:
        x = float(v)
    except Exception:
        return
    for f in (x, x * 100):
        for d in (0, 1, 2, 3, 4):
            s = f"{abs(f):.{d}f}"
            vals.add(s)
            vals.add(s.rstrip("0").rstrip(".") if "." in s else s)


for fn in glob.glob(str(ROOT / "results" / "**" / "*.csv"), recursive=True):
    if "audit" in fn:
        continue
    try:
        for row in csv.reader(open(fn, encoding="utf-8")):
            for c in row:
                add(c)
    except Exception:
        pass
for fn in glob.glob(str(ROOT / "results" / "**" / "*.json"), recursive=True):
    try:
        d = json.load(open(fn, encoding="utf-8"))
    except Exception:
        continue

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        else:
            add(o)
    walk(d)
text_only = re.sub(r"\\input\{[^}]*\}", " ", body)
text_only = re.sub(r"\\begin\{(tikzpicture|verbatim|longtable|tabular|tabularx)\}.*?\\end\{\1\}", " ", text_only, flags=re.S)
text_only = re.sub(r"\\(label|ref|cite[pt]?|input|includegraphics|newcommand)\{[^}]*\}", " ", text_only)
text_only = re.sub(r"\\V\{[^}]*\}|\\Rv\{[^}]*\}|\\(Qa|Ga|Qi|Gi)\{[^}]*\}\{[^}]*\}", " MACRO ", text_only)
tokens = re.findall(r"(?<![A-Za-z0-9_\\])[+\-$]*(\d+(?:\.\d+)?)(?![A-Za-z0-9_])", text_only)
unmatched = sorted({t for t in tokens if "." in t and t not in vals})
R["decimal_numbers_in_text_not_found_in_results"] = unmatched

# --------------------------------------------------------------------------- 2. cross-document consistency
tp = (ROOT / "submission" / "title_page.tex").read_text(encoding="utf-8")
cl = (ROOT / "submission" / "cover_letter.tex").read_text(encoding="utf-8")


def norm(t):
    t = re.sub(r"\\(paragraph|textbf)\{[^}]*\}", " ", t)
    t = re.sub(r"\\href\{[^}]*\}\{[^}]*\}\{?[^}]*\}?|\\repourl|\\url\{[^}]*\}|\\nolinkurl\{[^}]*\}|\\allowbreak", " URL ", t)
    t = re.sub(r"Section~\\ref\{sec:aiuse\}|Section~3\.6", "SECTION", t)
    t = re.sub(r"[\\{}~]", " ", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def decl(txt, head):
    m = re.search(head + r"[.}]*\s*(.*?)(?=\\paragraph|\\textbf\{|\\bibliographystyle|\\end\{document\}|$)", txt, flags=re.S)
    return norm(m.group(1)) if m else None


pairs = {}
for name, hm, ht in (("Funding", r"\\paragraph\{Funding\.\}", r"\\textbf\{Funding\.\}"),
                     ("Competing", r"\\paragraph\{Competing interests\.\}", r"\\textbf\{Competing interests\.\}"),
                     ("Ethics", r"\\paragraph\{Ethics approval\.\}", r"\\textbf\{Ethics approval\.\}"),
                     ("Consent", r"\\paragraph\{Consent to participate and consent for publication\.\}", r"\\textbf\{Consent to participate and consent for publication\.\}"),
                     ("CRediT", r"\\paragraph\{Author contributions \(CRediT\)\.\}", r"\\textbf\{Author contributions \(CRediT\)\.\}")):
    a, b = decl(body, hm), decl(tp, ht)
    pairs[name] = (a == b) if (a and b) else f"missing({bool(a)},{bool(b)})"
    if a != b and a and b:
        pairs[name + "_diff"] = [a[:200], b[:200]]
R["declarations_manuscript_vs_title_page_equal"] = pairs
title = re.search(r"\\title\{\\textbf\{(.*?)\}\}", tex, flags=re.S).group(1)
R["title_in_title_page"] = ("Edit or Is It Noise" in tp)
R["author_in_all"] = all("Ziad Emad Allam" in x for x in (tex, tp, cl))
R["email_orcid_in_all"] = all(("z.e.ziad@xed.aucegypt.edu" in x and "0009-0008-4323-791X" in x) for x in (tex, tp, cl))
zf = zipfile.ZipFile(ROOT / "submission" / "manuscript_source.zip")
zt = zf.read("main.tex").decode("utf-8")
flat = re.sub(r"tables/", "", re.sub(r"figures/", "", tex))
R["zip_main_equals_paper_main"] = (zt.strip() == flat.strip())
R["zip_files"] = len(zf.namelist())
R["cover_letter_numbers"] = {"15,460 mentioned": "15\\,460" in cl, "7--8 points": "7--8 points" in cl, "registered protocol": "registered protocol" in cl}
R["abstract_words"] = None
a = tex.split(r"\begin{abstract}")[1].split(r"\end{abstract}")[0]
a = re.sub(r"\\V\{[^}]*\}", "0", a)
a = re.sub(r"\\(Qa|Ga)\{[^}]*\}\{[^}]*\}", "0", a)
a = re.sub(r"\\[a-zA-Z]+", "", a)
a = re.sub(r"[$\\{}~]", "", a)
R["abstract_words"] = len(a.split())

# --------------------------------------------------------------------------- 3. bibliography
bib = (ROOT / "paper" / "refs.bib").read_text(encoding="utf-8")
keys = set(re.findall(r"@\w+\{([^,]+),", bib))
cited = set()
for m in re.finditer(r"\\cite[pt]?\{([^}]*)\}", tex):
    cited |= {k.strip() for k in m.group(1).split(",")}
R["bib"] = {"entries": len(keys), "cited": len(cited), "cited_not_in_bib": sorted(cited - keys), "in_bib_not_cited": sorted(keys - cited),
            "others_in_author_lists": len(re.findall(r"and others", bib))}

# --------------------------------------------------------------------------- 4. factual claims re-derived
sel = [json.loads(l) for l in open(ROOT / "data/manifest/selected_prs.jsonl", encoding="utf-8")]
claims = {}
claims["n_selected"] = len(sel)
claims["n_repos"] = len({s["repo"] for s in sel})
claims["sympy_share"] = round(sum(s["repo"] == "sympy/sympy" for s in sel) / len(sel), 3)
rep = (ROOT / "data/manifest/SELECTION_REPORT.md").read_text(encoding="utf-8")
claims["eligible_pool"] = re.search(r"Eligible Clean PRs Pool:\*\* (\d+)", rep).group(1)
claims["pilot_n"] = sum(1 for _ in open(ROOT / "data/manifest/pilot_prs.jsonl", encoding="utf-8"))
claims["posctrl_n"] = sum(1 for _ in open(ROOT / "data/manifest/positive_control_prs.jsonl", encoding="utf-8"))
ids = {s["instance_id"] for s in sel}
pil = {json.loads(l)["instance_id"] for l in open(ROOT / "data/manifest/pilot_prs.jsonl", encoding="utf-8")}
pos = {json.loads(l)["instance_id"] for l in open(ROOT / "data/manifest/positive_control_prs.jsonl", encoding="utf-8")}
claims["overlap_main_pilot_pos"] = len(ids & pil) + len(ids & pos) + len(pil & pos)
nl = sorted(s["n_lines"] for s in sel)
claims["lines_min_max_median"] = [nl[0], nl[-1], nl[len(nl) // 2]]
# old T1 defect: original name still visible in context / hunk headers
old_vis = old_n = 0
for s in sel:
    meta = json.loads((ROOT / "data/variants" / s["instance_id"] / "meta.json").read_text(encoding="utf-8"))
    v = meta["variants"]["T1"]
    if v["no_op"]:
        continue
    old_n += 1
    tgt = v.get("original_target")
    lines = (ROOT / "data/variants" / s["instance_id"] / "T1.diff").read_text(encoding="utf-8").split("\n")
    if any(re.search(rf"\b{re.escape(tgt)}\b", l) for l in lines if not l.startswith("+") or l.startswith("+++")):
        old_vis += 1
claims["old_T1_changed"] = old_n
claims["old_T1_original_name_still_in_context_or_header"] = old_vis
R["claims"] = claims

# --------------------------------------------------------------------------- 5. secrets / private strings in the project and the export clone
pat = re.compile(r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|password\s*[:=]\s*\S+|api[_-]?key\s*[:=]\s*['\"][^'\"]{8,})", re.I)
hits = []
for base in (ROOT,):
    if not base.exists():
        continue
    for fn in base.rglob("*"):
        if fn.is_dir() or ".git" in fn.parts or "runs" in fn.parts or "src_cache" in fn.parts or "SWRench" in fn.parts or fn.suffix in (".zip", ".pdf", ".png", ".pyc"):
            continue
        try:
            t = fn.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for m in pat.finditer(t):
            hits.append((str(fn.relative_to(base)), m.group(0)[:30]))
R["secret_pattern_hits"] = hits[:10]
priv = Counter = None
json.dump(R, open(OUT / "B_report.json", "w", encoding="utf-8"), indent=1, default=str)
print(json.dumps(R, indent=1, default=str)[:6000])
