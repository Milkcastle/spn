#!/usr/bin/env python3
"""손으로 쓴 SPN HTML 페이지 → SPN/1.0 YAML 원문 (일회성 이전 도구).

usage: html2spn.py PAGE.html -o SRC.yaml
정리 사다리 표(id·진술·의존·강도)는 ladder 블록으로, 나머지 표는 table 블록으로 옮긴다.
ladder 가 있으면 그 섹션 바로 뒤에 graph 섹션을 넣는다.
"""
from __future__ import annotations

import argparse
import html
import json
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

VOID = {"br", "img", "meta", "link", "input", "hr", "wbr"}


class Node:
    def __init__(self, tag: str, attrs: dict, raw: str):
        self.tag, self.attrs, self.raw = tag, attrs, raw
        self.kids: list = []          # Node | str

    @property
    def cls(self) -> str:
        return self.attrs.get("class") or ""

    def inner(self) -> str:
        return "".join(k if isinstance(k, str) else k.outer() for k in self.kids)

    def outer(self) -> str:
        if self.tag in VOID:
            return self.raw
        return f"{self.raw}{self.inner()}</{self.tag}>"

    def elems(self) -> list["Node"]:
        return [k for k in self.kids if isinstance(k, Node)]


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.root = Node("#root", {}, "")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        n = Node(tag, dict(attrs), self.get_starttag_text())
        self.stack[-1].kids.append(n)
        if tag not in VOID:
            self.stack.append(n)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, d):
        self.stack[-1].kids.append(d)

    def handle_entityref(self, name):
        self.stack[-1].kids.append(f"&{name};")

    def handle_charref(self, name):
        self.stack[-1].kids.append(f"&#{name};")


def find(n: Node, pred) -> Node | None:
    for k in n.elems():
        if pred(k):
            return k
        r = find(k, pred)
        if r:
            return r
    return None


_BADGE = re.compile(r'<span class="b [icxe]">(I|C|AC|Ext|✗)</span>')


def tidy(s: str) -> str:
    return _BADGE.sub(r"{{\1}}", s.strip())


def heading(n: Node) -> dict:
    lid = find(n, lambda k: k.cls == "lid")
    nm = find(n, lambda k: k.cls == "lname")
    kind = n.cls.replace("lh", "").strip()
    h = {"lid": tidy(lid.inner()), "name": tidy(nm.inner())}
    if kind:
        h["kind"] = kind
    if n.attrs.get("style"):
        h["style"] = n.attrs["style"]
    return {"heading": h}


_PROG = '<sup class="prog" title="진행점: 순환이 이 행을 지날 때마다 측도가 엄격히 줄어든다">↻</sup>'
_PV = re.compile(r'<sup class="pv(?: glut)?" title="[^"]*" data-pv="([^"]*)">[^<]*</sup>')
_SRC = re.compile(r'<sup class="src [khex]" title="[^"]*"(?: data-src="(\w+)")?>.</sup>')


def raw(tbody: Node) -> list:
    """tbody → [(key, [(class, 값)], [(summary, open, 하위 raw)])]. tr.sub 는 앞 행의 분기."""
    out = []
    for tr in tbody.elems():
        c = (tr.cls or "").split()
        if "sub" in c:
            det = find(tr, lambda k: k.tag == "details")
            summ = find(det, lambda k: k.tag == "summary")
            inner = find(det, lambda k: k.tag == "tbody")
            out[-1][2].append((tidy(summ.inner()), "open" in det.attrs, raw(inner)))
            continue
        out.append(("key" in c, [(td.cls, tidy(td.inner())) for td in tr.elems()], []))
    return out


def enc(rows: list, cols: list) -> list:
    res = []
    for key, cells, subs in rows:
        cs = [v if i < len(cols) and cl == cols[i] else {"c": cl, "v": v} for i, (cl, v) in enumerate(cells)]
        if not key and not subs:
            res.append(cs)
            continue
        r = {"key": True} if key else {}
        r["cells"] = cs
        if subs:
            r["sub"] = [{"summary": sm, "rows": enc(rr, cols), **({"open": True} if op else {})}
                        for sm, op, rr in subs]
        res.append(r)
    return res


def table(n: Node) -> dict:
    t = find(n, lambda k: k.tag == "table")
    thead = find(t, lambda k: k.tag == "thead")
    head = [tidy(th.inner()) for th in thead.elems()[0].elems()] if thead else None
    tbody = find(t, lambda k: k.tag == "tbody")
    raw_rows = raw(tbody)
    ncol = max((len(c) for _, c, _ in raw_rows), default=0)
    cols = []
    for i in range(ncol):
        cnt = Counter(c[i][0] for _, c, _ in raw_rows if i < len(c))
        cols.append(cnt.most_common(1)[0][0] if cnt else "")
    # 정리 사다리
    if head and [h.lower() for h in head[:4]] == ["id", "진술", "의존", "강도"]:
        rows = []
        for key, cells, subs in raw_rows:
            if len(cells) != len(head) or subs:
                break
            bds = re.findall(r"\{\{(I|C|AC|Ext|✗)\}\}", cells[3][1])
            if not bds or re.sub(r"\{\{.+?\}\}", "", cells[3][1]).strip():
                break
            ms = _SRC.search(cells[0][1])
            idc = cells[0][1]
            prog = _PROG in idc
            idc = idc.replace(_PROG, "")
            mp = _PV.search(idc)
            idc = _PV.sub("", idc)
            r = {"id": _SRC.sub("", idc), "stmt": cells[1][1], "deps": cells[2][1],
                 "badge": bds[0] if len(bds) == 1 else bds}
            if len(cells) > 4:
                r["extra"] = [v if cl == cols[4 + i] else {"c": cl, "v": v} for i, (cl, v) in enumerate(cells[4:])]
            if key:
                r["key"] = True
            if ms and ms.group(1):
                r["src"] = ms.group(1)
            if prog:
                r["progress"] = True
            if mp:
                r.update(json.loads(html.unescape(mp.group(1))))
            rows.append(r)
        else:
            lad = {"rows": rows}
            if len(head) > 4:
                lad = {"head": head, "extra_cols": cols[4:], **lad}
            return {"ladder": lad}
    out = {"rows": enc(raw_rows, cols)}
    if head is not None:
        out = {"head": head, **out}
    if any(cols):
        out["cols"] = cols
    return {"table": out}


def block(n: Node) -> dict | None:
    c = n.cls.split()
    if "auto" in c:                     # 렌더러가 계산한 요소 (양상 표·M5′ 검증률) → 원문에 없음
        return None
    if "dag" in c:                      # 렌더러가 그린 그래프 → graph 블록으로 되돌림
        svg = find(n, lambda k: k.tag == "svg")
        return {"graph": {"title": svg.attrs.get("aria-label", "의존 그래프")}}
    if "dag-legend" in c:
        return None
    if "lh" in c:
        return heading(n)
    if "tw" in c:
        return table(n)
    if "box" in c:
        lines = [l.strip() for l in n.inner().strip().split("\n") if l.strip()]
        b = {"lines": [tidy(l) for l in lines]}
        if "cool" in c:
            b["cool"] = True
        return {"box": b}
    if n.tag == "p" and c == ["note"]:
        return {"note": tidy(n.inner())}
    if n.tag == "p":
        p = {"html": tidy(n.inner())}
        if n.attrs.get("style"):
            p["style"] = n.attrs["style"]
        if n.cls:
            p["class"] = n.cls
        return {"p": p if len(p) > 1 else p["html"]}
    return {"html": n.outer()}


def convert(text: str) -> dict:
    p = P()
    p.feed(text)
    title = find(p.root, lambda k: k.tag == "title").inner().strip()
    wrap = find(p.root, lambda k: k.cls == "wrap")
    hd = find(wrap, lambda k: k.tag == "header")
    header: dict = {}
    for k in hd.elems():
        if k.cls == "tag":
            header["tag"] = tidy(k.inner())
        elif k.tag == "h1":
            header["h1"] = tidy(k.inner())
        elif k.cls == "gloss":
            header.setdefault("gloss", []).append(tidy(k.inner()))
        elif k.cls == "legend":
            header["legend"] = [[re.search(r"\{\{(.+?)\}\}", tidy(s.inner())).group(1),
                                 re.sub(r"\{\{.+?\}\}\s*", "", tidy(s.inner()))] for s in k.elems()]
    if len(header.get("gloss", [])) == 1:
        header["gloss"] = header["gloss"][0]
    sections = []
    footer = None
    has_graph = find(wrap, lambda k: "dag" in k.cls.split()) is not None
    for s in wrap.elems():
        if s.tag == "section":
            sec = {"blocks": [x for x in (block(b) for b in s.elems()) if x is not None]}
            if s.cls:
                sec = {"class": s.cls, **sec}
            sections.append(sec)
            if any("ladder" in b for b in sec["blocks"]) and not has_graph and \
                    not any("graph" in b for x in sections for b in x["blocks"]):
                sections.append({"blocks": [{"heading": {"lid": "DAG", "name": "의존 그래프"}},
                                            {"graph": {"title": "정리 사다리 의존 그래프"}}]})
        elif s.tag == "footer":
            footer = tidy(s.inner())
    doc = {"spn": "1.0", "title": title, "header": header}
    share = find(wrap, lambda k: k.attrs.get("data-default") is not None)
    if share is not None:
        doc["provenance"] = share.attrs["data-default"]
    lg = find(wrap, lambda k: k.attrs.get("data-logic") is not None)
    if lg is not None:
        doc.update(json.loads(lg.attrs["data-logic"]))
    rv = find(wrap, lambda k: k.attrs.get("data-revmath") is not None)
    if rv is not None:
        doc["revmath"] = json.loads(rv.attrs["data-revmath"])
    mt = find(wrap, lambda k: k.attrs.get("data-auto") == "modal")
    if mt is not None:
        doc["modal"] = []
        for tr in find(mt, lambda k: k.tag == "tbody").elems():
            td = tr.elems()
            m = {"sym": html.unescape(tr.attrs["data-sym"]), "reading": tidy(td[1].inner())}
            if td[2].inner():
                m["logic"] = tidy(td[2].inner())
            doc["modal"].append(m)
    doc["sections"] = sections
    if footer:
        doc["footer"] = footer
    return doc


def dump_yaml(doc: dict) -> str:
    import yaml

    class D(yaml.SafeDumper):
        pass

    def s_rep(d, v):
        style = "|" if "\n" in v else None
        return d.represent_scalar("tag:yaml.org,2002:str", v, style=style)

    D.add_representer(str, s_rep)
    return yaml.dump(doc, Dumper=D, allow_unicode=True, sort_keys=False, width=1000)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("page", type=Path)
    ap.add_argument("-o", "--output", type=Path, required=True)
    a = ap.parse_args()
    a.output.write_text(dump_yaml(convert(a.page.read_text(encoding="utf-8"))), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
