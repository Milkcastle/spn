#!/usr/bin/env python3
"""SPN JSON (Lean2SPN `#spn` 출력) → 조판된 HTML (MathJax).

usage: spn_render.py IN.json [--meta META.json] [-o OUT.html] [--plain]

Lean 식은 lean2tex 로 LaTeX 로 번역해 MathJax 로 조판한다. --plain 은 번역 없이 Lean 원문을 쓴다.
META.json (선택, 사람이 채우는 메타층) 의 키는 meta.auto 를 덮어쓴다:
  {"class": "Π⁰₁", "min_theory": "IΣ₁", "ordinal": "ω^ω",
   "chain": [["Con(IΣ₁)", "φ", "EA ⊢ Con(T) ↔ RFN_Π₁(T)"], ...], "walls": [...]}
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lean2tex import lean2tex, name as tex_name  # noqa: E402

HERE = Path(__file__).resolve().parent
BADGE_CLS = {"I": "i", "C": "c", "AC": "x", "✗": "x", "Ext": "e"}
LAYER_NAME = {"L1": "판정", "L2": "공리", "L3": "정의", "L4": "정리 사다리"}
RULE = {"var": "Var", "hyp": "Hyp", "let": "Def", "have": "⊢", "qed": "∎"}

HEAD = """<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&family=EB+Garamond:ital,wght@0,400;0,500;1,400&family=IBM+Plex+Mono:wght@400;500&family=Gowun+Batang:wght@400;700&display=swap" rel="stylesheet">
<script>window.MathJax={tex:{inlineMath:[['$','$']],displayMath:[['$$','$$']]},svg:{fontCache:'global'}};</script>
<script async src="https://cdnjs.cloudflare.com/ajax/libs/mathjax/3.2.2/es5/tex-svg.min.js"></script>"""

EXTRA_CSS = """
td.m { font-size: 16px; }
td.lib { font-family: var(--f-mono); color: var(--faint); font-size: 11.5px; }
.doc { color: var(--faint); font-size: 13.5px; font-style: italic; }
.raw { font-family: var(--f-mono); color: var(--faint); font-size: 11px; margin-top: 2px; }
"""


def esc(s: object) -> str:
    return html.escape(str(s))


class R:
    """Lean 식 하나를 HTML 조각으로. tex=False 면 원문 그대로."""

    def __init__(self, use_tex: bool):
        self.use_tex = use_tex

    def m(self, lean: str, display: bool = False) -> str:
        if not self.use_tex:
            return f'<code>{esc(lean)}</code>'
        d = "$$" if display else "$"
        return f"{d}{esc(lean2tex(lean))}{d}"


def badge(b: str) -> str:
    return f'<span class="b {BADGE_CLS.get(b, "c")}">{esc(b)}</span>'


_HIER = re.compile(r"([ΣΠΔ])(?:⁰)?([0-9₀-₉]+)")


def meta_text(s: object) -> str:
    """메타층 문자열의 Σ1/Π₂ 등을 아래첨자로."""
    t = esc(s)
    return _HIER.sub(lambda m: f"{m.group(1)}<sub>{m.group(2).translate(str.maketrans('₀₁₂₃₄₅₆₇₈₉', '0123456789'))}</sub>", t)


def table(head: list[str] | None, rows: list[str]) -> str:
    th = "<thead><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead>" if head else ""
    return f'<div class="tw"><table>{th}<tbody>{"".join(rows)}</tbody></table></div>'


def lh(lid: str, lname: str, kind: str = "") -> str:
    return f'<div class="lh {kind}"><span class="lid">{esc(lid)}</span><span class="lname">{esc(lname)}</span></div>'


def short(n: str) -> str:
    return n.split(".")[-1]


def render(spn: dict, meta: dict, use_tex: bool = True) -> str:
    r = R(use_tex)
    decls, m = spn["decls"], spn["meta"]
    target = next((d for d in decls if d["name"] == spn["target"]), decls[-1])
    out = [f'<header><div class="tag">SPN · Lean2SPN 자동 출력 · {esc(spn.get("format", ""))}</div>'
           f'<h1>{r.m(target["stmt"])}</h1>'
           f'<p class="gloss">{esc(spn["target"])} — Lean 증명항에서 자동 추출. 식은 lean2tex 로 번역.</p>'
           '<div class="legend"><span><span class="b i">I</span> 직관주의</span>'
           '<span><span class="b c">C</span> LEM·DNE</span><span><span class="b x">AC</span> 선택공리</span>'
           '<span><span class="b x">✗</span> sorry</span></div></header>']

    # ── M ──
    rows = [f'<tr><td class="n">M0</td><td>커널</td><td>{esc(m["kernel"])}</td></tr>',
            f'<tr><td class="n">M0</td><td>공리</td><td>{esc(", ".join(m["axioms"]) or "∅")}</td></tr>',
            f'<tr><td class="n">M0</td><td>배지</td><td>{badge(m["badge"])}</td></tr>']
    for k, lid, lab in (("class", "M1", "산술 위계"), ("min_theory", "M2", "최소 이론"), ("ordinal", "M2", "서수")):
        if k in meta:
            rows.append(f'<tr class="{"key" if k == "class" else ""}"><td class="n">{lid}</td><td>{lab}</td>'
                        f'<td>{meta_text(meta[k])}</td></tr>')
    if "scan" in meta:
        sc = meta["scan"]
        rows.append(f'<tr><td class="n">M2·scan</td><td>전이 탐색</td><td>정리 {sc.get("theorems")}개 · ℕ 귀납 {sc.get("nat_inductions")}건 · '
                    f'최고 수준 {sc.get("max_level")} · 공리 취급 {sc.get("exempted", 0)}개 · WF {sc.get("wf")} · ℕ 밖 귀납 {sc.get("other_rec")}</td></tr>')
    for u in meta.get("inductions", []):
        tag = "로컬" if u.get("isLocal", True) else "라이브러리"
        rows.append(f'<tr><td class="n">M2·Ind</td><td>{esc(short(u["decl"]) if u.get("isLocal", True) else u["decl"])} '
                    f'<span class="doc">({tag} · {esc(short(u["elim"]))})</span></td>'
                    f'<td>{meta_text(u["cls"])} : {r.m(u["motive"])}</td></tr>')
    for a, b, why in meta.get("chain", []):
        rows.append(f'<tr><td class="n">M3</td><td>{meta_text(a)} ⟹ {meta_text(b)}</td><td class="r">{meta_text(why)}</td></tr>')
    for w in meta.get("walls", []):
        rows.append(f'<tr><td class="n">M4</td><td>벽</td><td>{meta_text(w)}</td></tr>')
    if "vector" in meta:
        rows.append(f'<tr class="key"><td class="n">M5</td><td>품질 벡터</td><td>{meta_text(meta["vector"])}</td></tr>')
    for c in meta.get("caveats", []):
        rows.append(f'<tr><td class="n">!</td><td>주의</td><td class="g">{esc(c)}</td></tr>')
    out.append("<section>" + lh("M", "메타층", "m") + table(["#", "항목", "값"], rows) + "</section>")

    # ── L1 ──
    l1 = rf"\textbf{{L1}}\quad \mathrm{{{short(target['name'])}}}:\ \ \square\ " if use_tex else ""
    box = (f'$${esc(l1)}{esc(lean2tex(target["stmt"]))}\\qquad[\\,\\mathbf{{{esc(target["badge"])}}}\\,]$$'
           if use_tex else f'L1 {esc(short(target["name"]))} : {r.m(target["stmt"])} {badge(target["badge"])}')
    out.append("<section>" + lh("L1", "판정") + f'<div class="box">{box}</div></section>')

    # ── L2 ──
    by: dict[str, list[dict]] = {}
    for d in decls:
        by.setdefault(d["layer"], []).append(d)
    rows = [f'<tr><td class="n">A{i}</td><td>{esc(a)}</td></tr>' for i, a in enumerate(m["axioms"], 1)]
    rows += [f'<tr><td class="n">{esc(short(d["name"]))}</td><td class="m">{r.m(d["stmt"])}</td></tr>' for d in by.get("L2", [])]
    out.append("<section>" + lh("L2", "공리") + table(["id", "공리"], rows or ['<tr><td class="n">∅</td><td></td></tr>']) + "</section>")

    # ── L3, L4 ──
    for layer in ("L3", "L4"):
        ds = by.get(layer, [])
        if not ds:
            continue
        rows = []
        for d in ds:
            doc = f'<div class="doc">{esc(d["doc"].strip())}</div>' if d.get("doc") else ""
            rows.append(f'<tr><td class="n">{esc(short(d["name"]))}</td><td class="m">{r.m(d["stmt"])}{doc}</td>'
                        f'<td>{badge(d["badge"])}</td><td class="r">{esc(", ".join(short(u) for u in d["uses"]) or "—")}</td></tr>')
        out.append("<section>" + lh(layer, LAYER_NAME[layer]) + table(["id", "진술", "강도", "의존"], rows) + "</section>")

    # ── L5 ──
    for d in decls:
        if not d["steps"]:
            continue
        rows = []
        for i, s in enumerate(d["steps"], 1):
            if s["kind"] == "var":
                j = (f'${esc(tex_name(s["name"]))}\\in {esc(lean2tex(s["stmt"]))}$' if use_tex
                     else esc(f'{s["name"]} : {s["stmt"]}'))
            elif s["kind"] == "qed":
                j = r.m(s["stmt"])
            else:
                j = f'<span class="doc">{esc(s["name"])}</span> : {r.m(s["stmt"])}'
            rows.append(f'<tr class="{"key" if s["kind"] == "qed" else ""}"><td class="n">[{i}]</td><td class="m">{j}</td>'
                        f'<td class="r">{RULE[s["kind"]]} ; {esc(", ".join(s["deps"]) or "—")}</td>'
                        f'<td class="lib">{esc(", ".join(short(x) for x in s["rules"]) or "—")}</td></tr>')
        out.append("<section>" + lh("L5", f"유도 · {short(d['name'])}") +
                   table(["#", "판단", "규칙 ; 의존", "라이브러리"], rows) + "</section>")

    out.append('<footer>Lean2SPN · render/spn_render.py + render/lean2tex.py</footer>')
    css = (HERE / "theme.css").read_text(encoding="utf-8") + EXTRA_CSS
    return ('<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f"<title>SPN {esc(short(spn['target']))}</title>{HEAD}<style>{css}</style></head>"
            f'<body><div class="wrap">{"".join(out)}</div></body></html>')


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("--meta", type=Path)
    ap.add_argument("-o", "--output", type=Path)
    ap.add_argument("--plain", action="store_true", help="LaTeX 번역 없이 Lean 원문 출력")
    a = ap.parse_args()
    spn = json.loads(a.input.read_text(encoding="utf-8"))
    meta = dict(spn["meta"].get("auto", {}))
    if a.meta:  # 사람이 채운 값이 자동값을 덮어쓴다
        meta.update(json.loads(a.meta.read_text(encoding="utf-8")))
    doc = render(spn, meta, use_tex=not a.plain)
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(doc, encoding="utf-8")
    else:
        sys.stdout.write(doc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
