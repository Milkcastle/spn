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
import spn_doc  # noqa: E402

HERE = Path(__file__).resolve().parent
BADGE_CLS = {"I": "i", "C": "c", "AC": "x", "✗": "x", "Ext": "e"}
LAYER_NAME = {"L1": "판정", "L2": "공리", "L3": "정의", "L4": "정리 사다리"}
RULE = {"var": "Var", "hyp": "Hyp", "let": "Def", "have": "⊢", "qed": "∎", "case": "분기"}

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


def short(n: str) -> str:
    return n.split(".")[-1]


def to_doc(spn: dict, meta: dict, use_tex: bool = True, logic: str | None = None) -> dict:
    """Lean2SPN JSON → SPN/1.0 원문(dict). 손으로 쓴 페이지와 같은 블록 구조를 쓴다."""
    r = R(use_tex)
    decls, m = spn["decls"], spn["meta"]
    target = next((d for d in decls if d["name"] == spn["target"]), decls[-1])
    sec = lambda lid, name, *blocks, kind="": {"blocks": [{"heading": {"lid": lid, "name": name, **({"kind": kind} if kind else {})}}, *blocks]}

    # ── M ──
    rows: list = [["M0", "커널", esc(m["kernel"])],
                  ["M0", "공리", esc(", ".join(m["axioms"]) or "∅")],
                  ["M0", "배지", badge(m["badge"])]]
    for k, lid, lab in (("class", "M1", "산술 위계"), ("min_theory", "M2", "최소 이론"), ("ordinal", "M2", "서수")):
        if k in meta:
            row = [lid, lab, meta_text(meta[k])]
            rows.append({"key": True, "cells": row} if k == "class" else row)
    if "scan" in meta:
        sc = meta["scan"]
        rows.append(["M2·scan", "전이 탐색",
                     f'정리 {sc.get("theorems")}개 · ℕ 귀납 {sc.get("nat_inductions")}건 · 최고 수준 {sc.get("max_level")} · '
                     f'공리 취급 {sc.get("exempted", 0)}개 · WF {sc.get("wf")} · ℕ 밖 귀납 {sc.get("other_rec")}'])
    for u in meta.get("inductions", []):
        loc = u.get("isLocal", True)
        rows.append(["M2·Ind", f'{esc(short(u["decl"]) if loc else u["decl"])} '
                               f'<span class="doc">({"로컬" if loc else "라이브러리"} · {esc(short(u["elim"]))})</span>',
                     f'{meta_text(u["cls"])} : {r.m(u["motive"])}'])
    for a, b, why in meta.get("chain", []):
        rows.append(["M3", f"{meta_text(a)} ⟹ {meta_text(b)}", {"c": "r", "v": meta_text(why)}])
    for w in meta.get("walls", []):
        rows.append(["M4", "벽", meta_text(w)])
    if "vector" in meta:
        rows.append({"key": True, "cells": ["M5", "품질 벡터", meta_text(meta["vector"])]})
    for c in meta.get("caveats", []):
        rows.append(["!", "주의", {"c": "g", "v": esc(c)}])
    sections = [sec("M", "메타층", {"table": {"head": ["#", "항목", "값"], "cols": ["n", "", ""], "rows": rows}}, kind="m")]

    # ── L1 ──
    if use_tex:
        box = (f'$$\\textbf{{L1}}\\quad \\mathrm{{{esc(short(target["name"]))}}}:\\ \\ \\square\\ '
               f'{esc(lean2tex(target["stmt"]))}\\qquad[\\,\\mathbf{{{esc(target["badge"])}}}\\,]$$')
    else:
        box = f'L1 {esc(short(target["name"]))} : {r.m(target["stmt"])} {badge(target["badge"])}'
    sections.append(sec("L1", "판정", {"box": {"lines": [box]}}))

    # ── L2 ──
    by: dict[str, list[dict]] = {}
    for d in decls:
        by.setdefault(d["layer"], []).append(d)
    rows = [[f"A{i}", esc(a)] for i, a in enumerate(m["axioms"], 1)]
    rows += [[esc(short(d["name"])), {"c": "m", "v": r.m(d["stmt"])}] for d in by.get("L2", [])]
    sections.append(sec("L2", "공리", {"table": {"head": ["id", "공리"], "cols": ["n", ""], "rows": rows or [["∅", ""]]}}))

    # ── L3 정의, L4 정리 사다리 (+ 대상) ──
    def lrow(d: dict, key: bool = False) -> dict:
        doc = f'<div class="doc">{esc(d["doc"].strip())}</div>' if d.get("doc") else ""
        return {"id": esc(short(d["name"])), "stmt": r.m(d["stmt"]) + doc,
                "deps": esc(", ".join(short(u) for u in d["uses"]) or "—"), "key": key,
                "badge": [d["base"], "✗"] if d["badge"] == "✗" and d.get("base") else d["badge"],
                **({"src": "open"} if d.get("hole", d["badge"] == "✗") else {}),
                **({"rules": rules} if (rules := [r for r, on in (("EFQ", d.get("efq")),
                    ("LEM", (d.get("base") or d["badge"]) in ("C", "AC"))) if on]) and logic else {})}
    if by.get("L3"):
        sections.append(sec("L3", LAYER_NAME["L3"], {"table": {"head": ["id", "정의"], "cols": ["n", "m"],
                        "rows": [[esc(short(d["name"])), r.m(d["stmt"])] for d in by["L3"]]}}))
    ladder = [lrow(d) for d in by.get("L4", [])] + [lrow(target, key=True)]
    sections.append(sec("L4", LAYER_NAME["L4"], {"ladder": {"rows": ladder}}))
    sections.append(sec("DAG", "의존 그래프", {"graph": {"title": "정리 사다리 의존 그래프"}}))

    # ── L5 ──
    for d in decls:
        if not d["steps"]:
            continue
        def judg(st: dict) -> str:
            if st["kind"] == "var":
                return (f'${esc(tex_name(st["name"]))}\\in {esc(lean2tex(st["stmt"]))}$' if use_tex
                        else esc(f'{st["name"]} : {st["stmt"]}'))
            if st["kind"] == "qed":
                return r.m(st["stmt"])
            return f'<span class="doc">{esc(st["name"])}</span> : {r.m(st["stmt"])}'

        def tree(steps: list, i: int, dep: int, path: str) -> tuple[list, int]:
            """평평한 스텝 열(depth 표시) → 중첩 행. case 는 앞 qed 행의 sub 가 된다."""
            out, n = [], 0
            while i < len(steps) and steps[i].get("depth", 0) == dep and steps[i]["kind"] != "case":
                st, i, n = steps[i], i + 1, n + 1
                idx = f"{path}{n}"
                row = {"cells": [f"[{idx}]", judg(st), f'{RULE[st["kind"]]} ; {esc(", ".join(st["deps"]) or "—")}',
                                 esc(", ".join(short(x) for x in st["rules"]) or "—")]}
                if st["kind"] == "qed":
                    row["key"] = True
                    subs, c = [], 0
                    while i < len(steps) and steps[i]["kind"] == "case" and steps[i].get("depth", 0) == dep + 1:
                        cs, c = steps[i], c + 1
                        kids, i = tree(steps, i + 1, dep + 1, f"{idx}.{c}.")
                        subs.append({"summary": f'<span class="doc">분기 {idx}.{c} · {esc(cs["name"])}</span>'
                                                f' : {r.m(cs["stmt"])}', "rows": kids})
                    if subs:
                        row["sub"] = subs
                out.append(row if len(row) > 1 else row["cells"])
            return out, i

        rows, _ = tree(d["steps"], 0, 0, "")
        sections.append(sec("L5", f"유도 · {short(d['name'])}",
                            {"table": {"head": ["#", "판단", "규칙 ; 의존", "라이브러리"],
                                       "cols": ["n", "m", "r", "lib"], "rows": rows}}))

    modal = [{"sym": "\\square", "reading": "Lean 커널이 증명항을 받아들임 ($\\mathrm{Prov}_{\\mathsf{Lean}}$)",
              "logic": "GL (Lean ⊇ PA, Σ₁-건전 가정)"}] if use_tex else []
    from revmath import derive
    return {"spn": "1.0", "title": f"SPN {short(spn['target'])}", "provenance": "kernel",
            "revmath": derive(spn["target"], meta),
            **({"modal": modal} if modal else {}),
            **({"logic": logic} if logic else {}),
            "header": {"tag": f'SPN · Lean2SPN 자동 출력 · {esc(spn.get("format", ""))}',
                       "h1": r.m(target["stmt"]),
                       "gloss": f'{esc(spn["target"])} — Lean 증명항에서 자동 추출. 식은 lean2tex 로 번역.',
                       "legend": [["I", "직관주의"], ["C", "LEM·DNE"], ["AC", "선택공리"], ["✗", "sorry"]]},
            "sections": sections,
            "footer": "Lean2SPN · render/spn_render.py → SPN/1.0 → render/spn_doc.py"}


def render(spn: dict, meta: dict, use_tex: bool = True) -> str:
    return spn_doc.render(to_doc(spn, meta, use_tex))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("--meta", type=Path)
    ap.add_argument("-o", "--output", type=Path)
    ap.add_argument("--plain", action="store_true", help="LaTeX 번역 없이 Lean 원문 출력")
    ap.add_argument("--yaml", type=Path, help="SPN/1.0 원문(YAML)도 함께 저장")
    ap.add_argument("--logic", help="초일관 검사: LP | FDE | K3 | LFI (행마다 EFQ·LEM 사용을 표시하고 린트)")
    a = ap.parse_args()
    spn = json.loads(a.input.read_text(encoding="utf-8"))
    meta = dict(spn["meta"].get("auto", {}))
    if a.meta:  # 사람이 채운 값이 자동값을 덮어쓴다
        meta.update(json.loads(a.meta.read_text(encoding="utf-8")))
    src = to_doc(spn, meta, use_tex=not a.plain, logic=a.logic)
    if a.yaml:
        from html2spn import dump_yaml
        a.yaml.parent.mkdir(parents=True, exist_ok=True)
        a.yaml.write_text(dump_yaml(src), encoding="utf-8")
    try:
        doc = spn_doc.render(src)
    except ValueError as e:
        print(f"SPN 린트: {e}", file=sys.stderr)
        return 1
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(doc, encoding="utf-8")
    else:
        sys.stdout.write(doc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
