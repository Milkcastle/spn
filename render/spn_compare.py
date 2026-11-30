#!/usr/bin/env python3
"""두 SPN/1.0 원문 → 비교 페이지 (SPN/1.0 원문 + HTML).  같은 정리의 서로 다른 증명을 메타층 단위로 맞댄다.

usage:
  spn_compare.py A.yaml B.yaml [-o OUT.html] [--yaml OUT.yaml] [--names A이름 B이름]

비교 항목 (전부 원문에서 코드로 계산)
  · M 표: 첫 두 칸(#·항목)이 같은 행끼리 값 비교. 같은 키가 여러 행이면 모아서 비교
  · 사다리: 행 수, 배지 분포, 출처(✓/✎/↗/○) 분포, 의존 그래프 노드·간선·깊이
  · 양상 선언
다른 칸은 class="diff" 로 강조된다.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import spn_doc as D


def _lid(sec: dict) -> str:
    b = (sec.get("blocks") or [{}])[0]
    return str(b.get("heading", {}).get("lid", "")) if isinstance(b, dict) else ""


def m_rows(doc: dict) -> dict[str, str]:
    """M 절 첫 표 → {"#·항목": 값}. 순서 유지."""
    out: dict[str, list[str]] = {}
    for sec in doc.get("sections", []):
        if _lid(sec) != "M":
            continue
        for b in sec["blocks"]:
            if "table" not in b:
                continue
            for row in b["table"].get("rows", []):
                cells = row["cells"] if isinstance(row, dict) else row
                v = [c.get("v", "") if isinstance(c, dict) else c for c in cells]
                if len(v) < 3:
                    continue
                out.setdefault(f"{D.plain(v[0])} · {D.plain(v[1])}", []).append(str(v[2]))
            break
        break
    return {k: "<br>".join(vs) for k, vs in out.items()}


def ladder_rows(doc: dict) -> list[dict]:
    return [r for s in doc.get("sections", []) for b in s.get("blocks", []) if "ladder" in b
            for r in b["ladder"]["rows"]]


def stats(doc: dict) -> dict[str, str]:
    rows = ladder_rows(doc)
    bc = Counter(x for r in rows for x in D.badges_of(r))
    sc = Counter(D.row_src(doc, r) for r in rows)
    nodes, edges = D.collect_graph(doc)
    depth = (max(D.layout(nodes, edges)[0].values()) + 1) if nodes else 0
    kern = 100 * sc["kernel"] / len(rows) if rows else 0
    return {
        "사다리 · 행 수": str(len(rows)),
        "사다리 · 배지": " ".join(f"{{{{{b}}}}}×{bc[b]}" for b in D.BADGE_CLS if bc[b]) or "—",
        "사다리 · 출처": " · ".join(f"{D.SRC[k][0]} {sc[k]}" for k in D.SRC if sc[k]) + f" ({kern:.0f}% 커널)",
        "그래프 · 노드/간선": f"{len(nodes)} / {len(edges)}",
        "그래프 · 깊이": str(depth),
        "양상 · 선언": ", ".join(f"${m['sym']}$" for m in doc.get("modal", [])) or "—",
    }


def compare(a: dict, b: dict, na: str, nb: str) -> dict:
    ma, mb = m_rows(a), m_rows(b)
    keys = list(ma) + [k for k in mb if k not in ma]
    sa, sb = stats(a), stats(b)

    def rows(ka: dict, kb: dict, keys: list[str]) -> tuple[list, int]:
        out, nd = [], 0
        for k in keys:
            va, vb = ka.get(k, "—"), kb.get(k, "—")
            same = D.plain(va) == D.plain(vb)
            nd += not same
            c = "" if same else "diff"
            out.append([k, {"c": c, "v": va}, {"c": c, "v": vb}])
        return out, nd

    mr, md = rows(ma, mb, keys)
    sr, sd = rows(sa, sb, list(sa))
    head = ["항목", na, nb]
    graphs = (f'<div class="cmp2"><div><div class="cmph">{na}</div>{D.r_graph(a, {"title": na})}</div>'
              f'<div><div class="cmph">{nb}</div>{D.r_graph(b, {"title": nb})}</div></div>')
    doc = {
        "spn": "1.0",
        "title": f"SPN 비교 · {D.plain(na)} / {D.plain(nb)}",
        "header": {"tag": "SPN · 증명 비교 · spn_compare.py 자동 생성",
                   "h1": f"{a['header']['h1']} <em>· 두 증명</em>",
                   "gloss": [f"A = {na} &nbsp;·&nbsp; B = {nb}",
                             f"다른 칸 {md + sd}개 (메타 {md} · 구조 {sd}). 노란 칸이 다른 곳이다."]},
        "sections": [
            {"blocks": [{"heading": {"lid": "M", "name": "메타층 비교", "kind": "m"}},
                        {"table": {"head": head, "cols": ["n", "", ""], "rows": mr}}]},
            {"blocks": [{"heading": {"lid": "L4", "name": "사다리 · 그래프 비교"}},
                        {"table": {"head": head, "cols": ["n", "", ""], "rows": sr}}]},
            {"blocks": [{"heading": {"lid": "DAG", "name": "의존 그래프 나란히"}}, {"html": graphs}]},
        ],
        "footer": "SPN · render/spn_compare.py — 두 원문에서 계산, 손편집 없음",
    }
    # 양상 선언: 두 원문의 합. 같은 기호를 다르게 읽으면 A 를 쓰고 충돌을 적는다
    decl: dict[str, dict] = {}
    clash = []
    for m in a.get("modal", []) + b.get("modal", []):
        k = D.modal_key(D._MODAL.fullmatch(m["sym"]))[1]
        if k in decl and D.plain(decl[k]["reading"]) != D.plain(m["reading"]):
            clash.append(f'${m["sym"]}$ : A = {decl[k]["reading"]} &nbsp;/&nbsp; B = {m["reading"]}')
        decl.setdefault(k, m)
    used = {D.modal_key(x)[1] for t in D._strings(doc) for x in D._MODAL.finditer(t)}
    if any(k in used for k in decl):
        doc["modal"] = [m for k, m in decl.items() if k in used]
    if clash:
        doc["sections"][0]["blocks"].append({"note": "양상 기호 충돌 (표는 A 의 읽기): " + " · ".join(clash)})
    return doc


CSS = """td.diff { background: rgba(212,175,55,.13); }
.cmp2 { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.cmp2 > div { min-width: 0; overflow-x: auto; }
.cmph { font-family: var(--f-mono); font-size: 12px; color: var(--cool); margin: 4px 0; }
@media (max-width: 760px) { .cmp2 { grid-template-columns: 1fr; } }
"""


def render(doc: dict) -> str:
    return D.render(doc).replace("</style>", CSS + "</style>", 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a", type=Path)
    ap.add_argument("b", type=Path)
    ap.add_argument("--names", nargs=2, default=None)
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("--yaml", type=Path)
    x = ap.parse_args()
    a, b = D.load(x.a), D.load(x.b)
    na, nb = x.names or (a["title"], b["title"])
    doc = compare(a, b, na, nb)
    if x.yaml:
        from html2spn import dump_yaml
        x.yaml.write_text(dump_yaml(doc), encoding="utf-8")
    x.output.write_text(render(doc), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
