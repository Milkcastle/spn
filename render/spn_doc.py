#!/usr/bin/env python3
"""SPN/1.0 원문(YAML·JSON) → HTML.  손으로 쓴 증명과 Lean2SPN 자동 출력이 함께 쓰는 단일 렌더러.

usage:
  spn_doc.py SRC.yaml [-o OUT.html]          # 원문 하나
  spn_doc.py --build docs/src docs            # 폴더의 모든 *.yaml → docs/*.html

원문 스키마 (요약; 전체는 docs/FORMAT.md)
  spn: "1.0"
  title: 페이지 제목              # <title>
  header: {tag, h1, gloss: str | [str], legend: [[배지, 설명], …] | default}
  sections:
    - class: refs                 # (선택) <section class=…>
      blocks:
        - heading: {lid: L4, name: 정리 사다리, kind: m|w|"", style: "…"}
        - table:  {head: [...], cols: [n, "", r, …], rows: [[…], {key: true, cells: […], sub: [{summary, rows, open}]}]}
        - ladder: {rows: [{id, stmt, deps, badge, key}]}      # 의존 그래프의 원천
        - graph:  {title: "…"}     # 문서 안의 모든 ladder 로 DAG 를 그린다
        - box:    {cool: false, lines: ["$$…$$", …]}
        - note:   "…"
        - p:      {style: "…", html: "…"}  |  "…"
        - html:   "…"               # 원문 그대로 (코드 블록 등)
  footer: "…"
  modal: [{sym: "\\square_T", reading: "Prov_T", logic: GL}, …]   # 쓰인 □·◇ 는 모두 선언 (린트)
  provenance: hand | kernel | cite        # ladder 행 기본 출처 (행마다 src: 로 덮어씀)
  revmath: {system: RCA0|WKL0|ACA0|ATR0|PI11CA0|null, why, ref, kind}   # M6 (render/revmath.py)
셀·문장 안에서 {{I}} {{C}} {{AC}} {{Ext}} {{✗}} 는 배지로 바뀐다. 그 밖의 인라인 HTML·$TeX$ 는 그대로 둔다.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

HEAD = """<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&family=EB+Garamond:ital,wght@0,400;0,500;1,400&family=IBM+Plex+Mono:wght@400;500&family=Gowun+Batang:wght@400;700&display=swap" rel="stylesheet">
<script>
window.MathJax = {
  tex: { inlineMath: [['$','$'],['\\\\(','\\\\)']], displayMath: [['$$','$$'],['\\\\[','\\\\]']], processEscapes: true },
  svg: { fontCache: 'global' }
};
</script>
<script async src="https://cdnjs.cloudflare.com/ajax/libs/mathjax/3.2.2/es5/tex-svg.min.js"></script>"""

EXTRA_CSS = """
td.m { font-size: 16px; }
td.lib { font-family: var(--f-mono); color: var(--faint); font-size: 11.5px; }
.doc { color: var(--faint); font-size: 13.5px; font-style: italic; }
.dag { margin: 12px 0; border: 1px solid var(--line-cool); border-radius: 4px; padding: 10px; overflow-x: auto;
       background: linear-gradient(180deg, rgba(127,169,196,.03), transparent); }
.dag svg { display: block; margin: 0 auto; height: auto; }
.dag .nd rect { fill: var(--card); stroke-width: 1.3; }
.dag .nd text { font-family: var(--f-mono); font-size: 12px; fill: var(--ink); text-anchor: middle; dominant-baseline: central; }
.dag .nd.key rect { stroke-width: 2.4; }
.dag .nd.ax rect { stroke-dasharray: 4 3; }
.dag .nd.ax text, .dag .nd.df text { fill: var(--dim); }
.dag .ed { fill: none; stroke: rgba(127,169,196,.38); stroke-width: 1.2; }
.dag .ah { fill: rgba(127,169,196,.55); }
.dag-legend { display: flex; flex-wrap: wrap; gap: 6px 16px; font-family: var(--f-mono); font-size: 11.5px; color: var(--dim); margin-top: 8px; }
tr.sub > td { padding: 4px 0 6px 14px; border-left: 2px solid var(--cool); background: rgba(127,169,196,.025); }
tr.sub details > summary { cursor: pointer; font-size: 14px; color: var(--dim); padding: 4px 8px; list-style-position: inside; }
tr.sub details[open] > summary { color: var(--cool); }
tr.sub .tw { margin: 2px 0 0; border: 0; }
sup.src { font-family: var(--f-mono); font-size: 10px; margin-left: 3px; cursor: help; }
sup.src.k { color: var(--green); } sup.src.h { color: var(--gold); } sup.src.e { color: var(--cool); } sup.src.x { color: var(--red); }
.srcbar { display: inline-flex; width: 140px; height: 8px; border-radius: 4px; overflow: hidden; vertical-align: 0; margin: 0 8px; background: rgba(127,169,196,.15); }
.srcbar i { display: block; height: 100%; } .srcbar .k { background: var(--green); } .srcbar .h { background: var(--gold); } .srcbar .e { background: var(--cool); } .srcbar .x { background: var(--red); }
.dag-legend i { display: inline-block; width: 12px; height: 10px; border: 1.5px solid; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }
"""

BADGE_CLS = {"I": "i", "C": "c", "AC": "x", "✗": "x", "Ext": "e"}
DEFAULT_LEGEND = [["I", "직관주의"], ["C", "LEM·DNE"], ["AC", "선택공리"], ["Ext", "블랙박스 인용"]]


# ── 인라인 ─────────────────────────────────────────────────────
def badge(b: str) -> str:
    return f'<span class="b {BADGE_CLS.get(b, "c")}">{html.escape(b)}</span>'


_BADGE = re.compile(r"\{\{(I|C|AC|Ext|✗)\}\}")


def inline(s: object) -> str:
    return _BADGE.sub(lambda m: badge(m.group(1)), "" if s is None else str(s))


def attr(name: str, v: str | None) -> str:
    return f' {name}="{html.escape(v, quote=True)}"' if v else ""


# ── 블록 ───────────────────────────────────────────────────────
def r_heading(b: dict) -> str:
    kind = b.get("kind") or ""
    cls = "lh" + (f" {kind}" if kind else "")
    return (f'<div class="{cls}"{attr("style", b.get("style"))}><span class="lid">{inline(b["lid"])}</span>'
            f'<span class="lname">{inline(b["name"])}</span></div>')


def r_cell(c, col_cls: str) -> str:
    if isinstance(c, dict):
        cls, v = c.get("c", col_cls), c.get("v", "")
    else:
        cls, v = col_cls, c
    return f"<td{attr('class', cls)}>{inline(v)}</td>"


def r_rows(rows: list, cols: list, ncol: int) -> str:
    out = []
    for row in rows:
        key = isinstance(row, dict) and row.get("key")
        cells = row["cells"] if isinstance(row, dict) else row
        tds = "".join(r_cell(c, cols[i] if i < len(cols) else "") for i, c in enumerate(cells))
        out.append(f'<tr{attr("class", "key" if key else None)}>{tds}</tr>')
        for sub in (row.get("sub") or []) if isinstance(row, dict) else []:
            # 분기: 접힌 하위 유도. 같은 열 구성을 그대로 쓴다.
            out.append(f'<tr class="sub"><td colspan="{ncol}"><details{" open" if sub.get("open") else ""}>'
                       f'<summary>{inline(sub["summary"])}</summary><div class="tw"><table><tbody>'
                       f'{r_rows(sub.get("rows", []), cols, ncol)}</tbody></table></div></details></td></tr>')
    return "".join(out)


def r_table(b: dict) -> str:
    head = b.get("head")
    cols = b.get("cols") or []
    rows = b.get("rows", [])
    ncol = len(head) if head else max((len(r["cells"] if isinstance(r, dict) else r) for r in rows), default=1)
    out = ['<div class="tw"><table>']
    if head:
        out.append("<thead><tr>" + "".join(f"<th>{inline(h)}</th>" for h in head) + "</tr></thead>")
    out.append("<tbody>" + r_rows(rows, cols, ncol) + "</tbody></table></div>")
    return "".join(out)


LADDER_HEAD = ["id", "진술", "의존", "강도"]


# ── 출처 (provenance) ──────────────────────────────────────────
SRC = {"kernel": ("✓", "k", "커널 검증 (Lean)"), "hand": ("✎", "h", "손 증명 · 미검증"),
       "cite": ("↗", "e", "외부 결과 인용"), "open": ("○", "x", "미증명 (sorry)")}


def badges_of(r: dict) -> list[str]:
    bd = r.get("badge")
    return [bd] if isinstance(bd, str) else list(bd or [])


def row_src(doc: dict, r: dict) -> str:
    if r.get("src"):
        return r["src"]
    return "cite" if "Ext" in badges_of(r) else doc.get("provenance", "hand")


def src_mark(doc: dict, r: dict) -> str:
    k = row_src(doc, r)
    if k not in SRC:
        raise ValueError(f"src {k!r}: kernel | hand | cite | open 중 하나")
    sym, cls, label = SRC[k]
    return f'<sup class="src {cls}" title="{label}"{attr("data-src", r.get("src"))}>{sym}</sup>'


def src_share(doc: dict) -> str | None:
    rows = [r for s in doc.get("sections", []) for b in s.get("blocks", []) if "ladder" in b
            for r in b["ladder"]["rows"]]
    if not rows:
        return None
    n = len(rows)
    cnt = {k: sum(row_src(doc, r) == k for r in rows) for k in SRC}
    bar = "".join(f'<i class="{SRC[k][1]}" style="width:{100 * cnt[k] / n:.1f}%"></i>' for k in SRC if cnt[k])
    parts = " · ".join(f"{SRC[k][0]} {SRC[k][2].split(' ')[0]} {cnt[k]}" for k in SRC)
    return (f'<p class="note auto"{attr("data-default", doc.get("provenance"))}><b>M5′ 검증률</b> '
            f'(L4 사다리 {n}행) <span class="srcbar">{bar}</span>'
            f'<b>{100 * cnt["kernel"] / n:.0f}%</b> 커널 검증 &nbsp;|&nbsp; {parts}</p>')


def r_revmath(doc: dict) -> str | None:
    rv = doc.get("revmath")
    if not rv:
        return None
    from revmath import system_tex
    sysm = f'${system_tex(rv["system"])}$' if rv.get("system") else "<b>미상</b>"
    ref = f' <span class="doc">— {inline(rv["ref"])}</span>' if rv.get("ref") else ""
    data = html.escape(json.dumps(rv, ensure_ascii=False), quote=True)
    return (f'<p class="note auto" data-revmath="{data}"><b>M6 역수학</b> &nbsp;{sysm} &nbsp;·&nbsp; '
            f'{inline(rv.get("why", ""))}{ref}</p>')


# ── 양상 연산자 선언 · 린트 ───────────────────────────────────
_MODAL = re.compile(r"\\(square|Box|Diamond)(?![A-Za-z])(_\{(?:[^{}]|\{[^{}]*\})*\}|_[A-Za-z0-9])?|([□◇])")


def modal_key(m: re.Match) -> tuple[str, str]:
    op = "◇" if m.group(1) == "Diamond" or m.group(3) == "◇" else "□"
    sub = (m.group(2) or "")[1:]
    return op, sub[1:-1] if sub.startswith("{") else sub


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def modal_lint(doc: dict) -> dict[str, set[str]]:
    """쓰인 □·◇ 가 모두 modal: 에 선언됐는지 검사. ◇_X 는 □_X 의 쌍대로 허용.  반환: 첨자 → 쓰인 연산자."""
    decl = {}
    for d in doc.get("modal", []):
        m = _MODAL.fullmatch(d["sym"])
        if not m:
            raise ValueError(f"modal.sym {d['sym']!r} 은 \\square 꼴이어야 한다")
        decl[modal_key(m)[1]] = d
    used: dict[str, set[str]] = {}
    body = {k: v for k, v in doc.items() if k != "modal"}
    for s in _strings(body):
        for m in _MODAL.finditer(s):
            op, sub = modal_key(m)
            used.setdefault(sub, set()).add(op)
    bad = sorted(("□" if not s else f"□_{s}") for s in used if s not in decl)
    if bad:
        raise ValueError(f"미선언 양상 연산자: {', '.join(bad)} — modal: 에 읽기·논리를 선언할 것")
    unused = sorted(d["sym"] for s, d in decl.items() if s not in used)
    if unused:
        raise ValueError(f"선언만 되고 쓰이지 않은 양상 연산자: {', '.join(unused)}")
    return used


def r_modal(doc: dict, used: dict[str, set[str]]) -> str:
    rows = []
    for d in doc["modal"]:
        m = _MODAL.fullmatch(d["sym"])
        sub = modal_key(m)[1]
        dual = (f"$\\Diamond{m.group(2) or ''}$ = $\\neg{d['sym']}\\neg$" if "◇" in used.get(sub, ())
                else "—")
        rows.append(f'<tr data-sym="{html.escape(d["sym"], quote=True)}"><td class="n">${d["sym"]}$</td>'
                    f'<td>{inline(d["reading"])}</td><td class="r">{inline(d.get("logic", ""))}</td>'
                    f'<td>{dual}</td></tr>')
    return ('<div class="tw auto" data-auto="modal"><table><thead><tr><th>양상</th><th>읽기</th><th>논리</th>'
            '<th>쌍대</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>")


def r_ladder(doc: dict, b: dict) -> str:
    rows = []
    for r in b["rows"]:
        bd = r.get("badge")
        rows.append({"key": r.get("key", False),
                     "cells": [r["id"] + src_mark(doc, r), r["stmt"], r.get("deps", "—"),
                               "".join(badge(x) for x in ([bd] if isinstance(bd, str) else bd or []))]
                              + r.get("extra", [])})
    return r_table({"head": b.get("head", LADDER_HEAD), "cols": ["n", "", "r", ""] + b.get("extra_cols", []),
                    "rows": rows})


def r_box(b) -> str:
    if isinstance(b, list):
        b = {"lines": b}
    cls = "box cool" if b.get("cool") else "box"
    return f'<div class="{cls}">' + "\n  ".join(inline(x) for x in b["lines"]) + "</div>"


def r_p(b) -> str:
    if isinstance(b, str):
        return f"<p>{inline(b)}</p>"
    return f'<p{attr("class", b.get("class"))}{attr("style", b.get("style"))}>{inline(b["html"])}</p>'


# ── 의존 그래프 ────────────────────────────────────────────────
_TAG = re.compile(r"<[^>]+>")


def plain(s: object) -> str:
    t = _TAG.sub("", inline(s))
    return html.unescape(t).replace("&nbsp;", " ").strip()


def collect_graph(doc: dict) -> tuple[dict, list[tuple[str, str]]]:
    """ladder 행 = 노드. 의존 칸에서 문서에 정의된 id 가 보이면 간선. L2/L3 표의 첫 칸 id 도 노드 후보."""
    nodes: dict[str, dict] = {}
    known: dict[str, str] = {}          # id → 종류(ax/df)
    for sec in doc.get("sections", []):
        lid = ""
        for b in sec.get("blocks", []):
            if "heading" in b:
                lid = plain(b["heading"]["lid"])
            elif "table" in b and lid.startswith(("L2", "L3")):
                for row in b["table"].get("rows", []):
                    cells = row["cells"] if isinstance(row, dict) else row
                    if cells:
                        c0 = cells[0]["v"] if isinstance(cells[0], dict) else cells[0]
                        known[plain(c0)] = "ax" if lid.startswith("L2") else "df"
            elif "ladder" in b:
                for r in b["ladder"]["rows"]:
                    bd = r.get("badge")
                    nodes[plain(r["id"])] = {"kind": "th", "badge": bd[-1] if isinstance(bd, list) else bd, "key": r.get("key", False),
                                             "tip": plain(r["stmt"]), "deps_raw": r.get("deps", "")}
    ids = set(nodes) | set(known)
    edges: list[tuple[str, str]] = []
    for nid, n in list(nodes.items()):
        deps = n.get("deps_list") or [t for t in re.split(r"[\s,;()⟹⇒→]+", plain(n["deps_raw"])) if t]
        for d in deps:
            if d in ids and d != nid and (d, nid) not in edges:
                edges.append((d, nid))
                if d not in nodes:
                    nodes[d] = {"kind": known[d], "badge": None, "key": False, "tip": "", "deps_raw": ""}
    return nodes, edges


def layout(nodes: dict, edges: list[tuple[str, str]]) -> tuple[dict, dict]:
    """Sugiyama 배치: 최장 경로 층 → 긴 간선에 가상 노드 → 무게중심 정렬.
    가상 노드가 자리를 차지하므로 여러 층을 건너는 간선이 다른 노드를 관통하지 않는다."""
    preds: dict[str, list[str]] = {n: [] for n in nodes}
    succs: dict[str, list[str]] = {n: [] for n in nodes}
    for a, b in edges:
        preds[b].append(a)
        succs[a].append(b)
    layer: dict[str, int] = {}

    def depth(n: str, stack: frozenset = frozenset()) -> int:
        if n in layer:
            return layer[n]
        if n in stack:            # 순환 방어
            return 0
        layer[n] = 0 if not preds[n] else 1 + max(depth(p, stack | {n}) for p in preds[n])
        return layer[n]

    for n in nodes:
        depth(n)
    # 원천(공리·기초 정리)은 가장 이른 사용처 바로 위 층으로 내린다 → 긴 간선 감소
    for n in nodes:
        if not preds[n] and succs[n]:
            layer[n] = max(0, min(layer[c] for c in succs[n]) - 1)
    # 긴 간선 → 가상 노드 사슬
    P = {n: list(v) for n, v in preds.items()}
    S = {n: list(v) for n, v in succs.items()}
    chains: dict[tuple[str, str], list[str]] = {}
    for a, c in edges:
        span = layer[c] - layer[a]
        if span <= 1:
            continue
        vs = [f"\x00{a}>{c}#{i}" for i in range(1, span)]
        chains[(a, c)] = vs
        seq = [a, *vs, c]
        S[a].remove(c)
        P[c].remove(a)
        for i, v in enumerate(vs, 1):
            layer[v] = layer[a] + i
            P[v], S[v] = [seq[i - 1]], [seq[i + 1]]
        S[a].append(vs[0])
        P[c].append(vs[-1])
    nl = max(layer.values(), default=0) + 1
    rows: list[list[str]] = [[] for _ in range(nl)]
    for n in layer:                    # 문서 순서(가상 노드는 뒤) 가 초기 순서
        rows[layer[n]].append(n)
    pos = {n: float(i) for row in rows for i, n in enumerate(row)}
    for _ in range(8):                 # 위→아래, 아래→위 무게중심 반복
        for rng, nb in ((range(1, nl), P), (range(nl - 2, -1, -1), S)):
            for li in rng:
                row = rows[li]
                bc = {n: (sum(pos[p] for p in nb[n]) / len(nb[n]) if nb[n] else pos[n]) for n in row}
                row.sort(key=lambda n: (bc[n], pos[n]))
                for i, n in enumerate(row):
                    pos[n] = float(i)
    return layer, {"rows": rows, "chains": chains}


def is_virtual(n: str) -> bool:
    return n.startswith("\x00")


def node_w(label: str) -> float:
    if is_virtual(label):
        return 10.0
    return max(46.0, 7.4 * len(label) + 20)


BADGE_STROKE = {"I": "var(--green)", "C": "var(--gold)", "AC": "var(--red)", "✗": "var(--red)",
                "Ext": "var(--cool)", None: "var(--faint)"}


def r_graph(doc: dict, b: dict) -> str:
    nodes, edges = collect_graph(doc)
    if not nodes:
        return ""
    _, lay = layout(nodes, edges)
    rows = lay["rows"]
    H, VG, HG, PAD = 28.0, 58.0, 16.0, 12.0
    widths = [sum(node_w(n) for n in row) + HG * (len(row) - 1) for row in rows]
    W = max(widths) + 2 * PAD
    xy: dict[str, tuple[float, float]] = {}
    for li, row in enumerate(rows):
        x = PAD + (W - 2 * PAD - widths[li]) / 2
        y = PAD + li * (H + VG) + H / 2
        for n in row:
            w = node_w(n)
            xy[n] = (x + w / 2, y)
            x += w + HG
    Ht = PAD * 2 + len(rows) * H + (len(rows) - 1) * VG
    out = [f'<svg viewBox="0 0 {W:.0f} {Ht:.0f}" width="{W:.0f}" style="width:100%;max-width:{W:.0f}px;min-width:{min(W, 560):.0f}px" role="img" '
           f'aria-label="{html.escape(b.get("title", "의존 그래프"))}">',
           '<defs><marker id="ah" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
           '<path class="ah" d="M0,0 L8,4 L0,8 z"/></marker></defs>']
    chains = lay["chains"]
    hops = {e: [e[0], *chains.get(e, []), e[1]] for e in edges}
    # 간선 끝점을 노드 폭에 고르게 분산 (첫·마지막 경유점의 x 순서대로)
    port: dict[tuple[str, str, tuple], float] = {}
    for n in nodes:
        w = node_w(n) * 0.7
        ins = sorted((e for e in edges if e[1] == n), key=lambda e: xy[hops[e][-2]][0])
        outs = sorted((e for e in edges if e[0] == n), key=lambda e: xy[hops[e][1]][0])
        for side, lst in (("in", ins), ("out", outs)):
            for i, e in enumerate(lst):
                port[(side, n, e)] = xy[n][0] - w / 2 + w * (i + 1) / (len(lst) + 1)
    for e in edges:
        a, c = e
        pts = [(port[("out", a, e)], xy[a][1] + H / 2)]
        for v in chains.get(e, []):
            vx, vy = xy[v]
            pts += [(vx, vy - H / 2), (vx, vy + H / 2)]
        pts.append((port[("in", c, e)], xy[c][1] - H / 2 - 1))
        d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
        for i in range(1, len(pts)):
            (x0, y0), (x1, y1) = pts[i - 1], pts[i]
            if i % 2 == 0:             # 가상 노드 안: 수직 직선
                d += f" L{x1:.1f},{y1:.1f}"
            else:                      # 층 사이: 수직 접선 3차 곡선
                my = (y0 + y1) / 2
                d += f" C{x0:.1f},{my:.1f} {x1:.1f},{my:.1f} {x1:.1f},{y1:.1f}"
        out.append(f'<path class="ed" d="{d}" marker-end="url(#ah)"/>')
    for n, (x, y) in xy.items():
        if is_virtual(n):
            continue
        d = nodes[n]
        w = node_w(n)
        cls = "nd" + (" key" if d["key"] else "") + (f' {d["kind"]}' if d["kind"] != "th" else "")
        stroke = BADGE_STROKE.get(d["badge"], "var(--gold)") if d["kind"] == "th" else \
            ("var(--cool)" if d["kind"] == "ax" else "var(--faint)")
        tip = html.escape(f'{n}: {d["tip"]}' if d["tip"] else n)
        out.append(f'<g class="{cls}"><title>{tip}</title>'
                   f'<rect x="{x - w / 2:.1f}" y="{y - H / 2:.1f}" width="{w:.1f}" height="{H:.0f}" rx="6" '
                   f'style="stroke:{stroke}"/><text x="{x:.1f}" y="{y:.1f}">{html.escape(n)}</text></g>')
    out.append("</svg>")
    legend = ('<div class="dag-legend">'
              '<span><i style="border-color:var(--green)"></i>I</span>'
              '<span><i style="border-color:var(--gold)"></i>C</span>'
              '<span><i style="border-color:var(--red)"></i>AC · ✗</span>'
              '<span><i style="border-color:var(--cool)"></i>Ext</span>'
              '<span><i style="border-color:var(--cool);border-style:dashed"></i>공리</span>'
              '<span><i style="border-color:var(--faint)"></i>정의</span>'
              '<span>굵은 테두리 = 핵심 정리 · 화살표 = 의존 → 사용</span></div>')
    return f'<div class="dag">{"".join(out)}</div>{legend}'


# ── 문서 ───────────────────────────────────────────────────────
def r_block(doc: dict, b: dict) -> str:
    (k, v), = b.items()
    if k == "heading":
        return r_heading(v)
    if k == "table":
        return r_table(v)
    if k == "ladder":
        return r_ladder(doc, v)
    if k == "graph":
        return r_graph(doc, v or {})
    if k == "box":
        return r_box(v)
    if k == "note":
        return f'<p class="note">{inline(v)}</p>'
    if k == "p":
        return r_p(v)
    if k == "html":
        return str(v)
    raise ValueError(f"unknown block {k!r}")


def r_header(h: dict) -> str:
    out = ["<header>"]
    if h.get("tag"):
        out.append(f'  <div class="tag">{inline(h["tag"])}</div>')
    out.append(f'  <h1>{inline(h["h1"])}</h1>')
    gl = h.get("gloss") or []
    for g in [gl] if isinstance(gl, str) else gl:
        out.append(f'  <p class="gloss">{inline(g)}</p>')
    leg = h.get("legend", "default")
    if leg:
        items = DEFAULT_LEGEND if leg == "default" else leg
        out.append('  <div class="legend">\n    ' +
                   "".join(f"<span>{badge(a)} {inline(t)}</span>" for a, t in items) + "\n  </div>")
    out.append("</header>")
    return "\n".join(out)


def _lid(sec: dict) -> str:
    b = (sec.get("blocks") or [{}])[0]
    return str(b.get("heading", {}).get("lid", "")) if isinstance(b, dict) else ""


def render(doc: dict) -> str:
    used = modal_lint(doc)
    secs = doc.get("sections", [])
    l0 = next((i for i, s in enumerate(secs) if "L0" in _lid(s)),
              next((i for i, s in enumerate(secs) if "L1" in _lid(s)), 0))
    m_sec = next((i for i, s in enumerate(secs) if _lid(s) == "M"), None)
    share = src_share(doc)
    body = ['<div class="wrap">', "", r_header(doc["header"])]
    for i, sec in enumerate(secs):
        cls = attr("class", sec.get("class"))
        parts = [r_block(doc, b) for b in sec.get("blocks", [])]
        if i == m_sec and share:
            parts.append(share)
        if i == m_sec and doc.get("revmath"):
            parts.append(r_revmath(doc))
        if doc.get("modal") and i == l0:
            parts.append(r_modal(doc, used))
        inner = "\n  ".join(parts)
        body.append(f"\n<section{cls}>\n  {inner}\n</section>")
    if doc.get("footer"):
        body.append(f"\n<footer>{inline(doc['footer'])}</footer>")
    body.append("</div>")
    css = (HERE / "theme.css").read_text(encoding="utf-8") + EXTRA_CSS
    return ('<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f"<title>{html.escape(doc['title'])}</title>\n{HEAD}\n<style>\n{css}</style>\n</head>\n"
            f"<body>\n{''.join(body)}\n</body>\n</html>\n")


def load(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix in (".yaml", ".yml"):
        import yaml
        return yaml.safe_load(text)
    return json.loads(text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("out", type=Path, nargs="?")
    ap.add_argument("-o", "--output", type=Path)
    ap.add_argument("--build", action="store_true", help="src 폴더의 *.yaml 을 out 폴더로")
    a = ap.parse_args()
    if a.build:
        for p in sorted(a.src.glob("*.yaml")):
            dst = a.out / (p.stem + ".html")
            dst.write_text(render(load(p)), encoding="utf-8")
            print(f"{p} → {dst}")
        return 0
    doc = render(load(a.src))
    if a.output:
        a.output.write_text(doc, encoding="utf-8")
    else:
        sys.stdout.write(doc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
