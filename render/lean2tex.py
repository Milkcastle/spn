#!/usr/bin/env python3
"""Lean 4 pretty-printed 식 → LaTeX (MathJax 호환).

    >>> lean2tex("∀ (q p : Nat), 0 < q → p * p = 2 * (q * q)")
    '\\forall q,p\\in\\mathbb{N},\\ 0 \\lt q \\to p^{2} = 2q^{2}'

지원: ∀ ∃ fun/λ 묶음, ¬ ∧ ∨ → ↔, = ≠ < ≤ > ≥ ∣, + - * / % ^ ++, 적용, 괄호, [] 목록.
Nat 의 / 는 ⌊a/b⌋, % 는 mod, x*x 는 x².  파싱 실패 시 \\texttt 로 후퇴한다.
"""
from __future__ import annotations

import re

# ── 토큰 ──────────────────────────────────────────────────────
_SYM = ["=>", ".", "++", "∀", "∃", "λ", "¬", "∧", "∨", "→", "↔", "≠", "≤", "≥", "∣", "×",
        "=", "<", ">", "+", "-", "*", "/", "%", "^", "(", ")", "[", "]", ",", ":", "∈"]
_TOK = re.compile(r"\s*(?:(\d+)|(?<=[)\w])(\.[A-Za-z_]\w*)|([A-Za-z_α-ωΑ-Ωℕℤℚℝ][\w.'₀-₉!?]*)|(" +
                  "|".join(re.escape(s) for s in sorted(_SYM, key=len, reverse=True)) + "))")


def tokenize(s: str) -> list[str]:
    out, i = [], 0
    s = s.strip()
    while i < len(s):
        m = _TOK.match(s, i)
        if not m or m.end() == i:
            raise SyntaxError(f"bad char {s[i]!r} at {i}")
        out.append(m.group(1) or m.group(2) or m.group(3) or m.group(4))
        i = m.end()
        while i < len(s) and s[i].isspace():
            i += 1
    return out


# ── 파서 (Pratt, Lean 우선순위) ───────────────────────────────
#           op: (prec, assoc)   assoc: L / R / N
BIN = {"↔": (20, "N"), "→": (25, "R"), "∨": (30, "R"), "∧": (35, "R"),
       "=": (50, "N"), "≠": (50, "N"), "<": (50, "N"), "≤": (50, "N"), ">": (50, "N"),
       "≥": (50, "N"), "∣": (50, "N"), "∈": (50, "N"),
       "++": (65, "L"), "+": (65, "L"), "-": (65, "L"),
       "*": (70, "L"), "/": (70, "L"), "%": (70, "L"), "×": (35, "R"), "^": (75, "R")}
BINDERS = {"∀", "∃", "fun", "λ"}
APP, ATOM = 1024, 2048


class P:
    def __init__(self, toks: list[str]):
        self.t, self.i = toks, 0

    def peek(self) -> str | None:
        return self.t[self.i] if self.i < len(self.t) else None

    def eat(self, x: str | None = None) -> str:
        tok = self.peek()
        if tok is None or (x is not None and tok != x):
            raise SyntaxError(f"expected {x!r}, got {tok!r}")
        self.i += 1
        return tok

    def starts_atom(self) -> bool:
        tok = self.peek()
        return tok is not None and (tok in ("(", "[") or tok[0].isdigit()
                                    or (tok not in BIN and tok not in BINDERS
                                        and tok not in (")", "]", ",", ":", "=>", "¬")
                                        and (tok[0].isalpha() or tok[0] == "_")))

    def expr(self, minp: int = 0):
        tok = self.peek()
        if tok in BINDERS:
            return self.binder()
        if tok == "¬":
            self.eat()
            lhs = ("not", self.expr(40))
        else:
            lhs = self.app()
        while (op := self.peek()) in BIN:
            p, a = BIN[op]
            if p < minp:
                break
            self.eat()
            rhs = self.expr(p if a == "R" else p + 1)
            lhs = ("bin", op, lhs, rhs)
            if a == "N" and self.peek() in BIN and BIN[self.peek()][0] == p:
                break
        return lhs

    def binder(self):
        q = self.eat()
        groups: list[tuple[list[str], object]] = []
        stop = "=>" if q in ("fun", "λ") else ","
        while self.peek() != stop:
            if self.peek() == "(":
                self.eat("(")
                names = []
                while self.peek() != ":":
                    names.append(self.eat())
                self.eat(":")
                groups.append((names, self.expr()))
                self.eat(")")
            else:
                names = []
                while self.peek() not in (stop, ":", "(", "∈"):
                    names.append(self.eat())
                ty = None
                if self.peek() == ":":
                    self.eat(":")
                    ty = self.expr()
                elif self.peek() == "∈":
                    self.eat("∈")
                    ty = ("mem", self.expr(51))
                groups.append((names, ty))
        self.eat(stop)
        return ("bind", q, groups, self.expr())

    def app(self):
        f = self.postfix(self.atom())
        args = []
        while self.starts_atom():
            args.append(self.postfix(self.atom()))
        return ("app", f, args) if args else f

    def postfix(self, e):
        """`(a + b).succ`, `x.succ` 같은 점 표기 투영."""
        while (tok := self.peek()) is not None and tok.startswith(".") and len(tok) > 1:
            self.eat()
            e = ("proj", e, tok[1:])
        return e

    def atom(self):
        tok = self.eat()
        if "." in tok and tok[0].islower() and not tok.startswith("."):   # x_1.succ
            base, *fields = tok.split(".")
            e = ("var", base)
            for f in fields:
                e = ("proj", e, f)
            return e
        if tok == "(":
            if self.peek() == ")":
                self.eat(")")
                return ("var", "()")
            e = self.expr()
            self.eat(")")
            return ("paren", e)
        if tok == "[":
            items = []
            while self.peek() != "]":
                items.append(self.expr())
                if self.peek() == ",":
                    self.eat(",")
            self.eat("]")
            return ("list", items)
        if tok[0].isdigit():
            return ("num", tok)
        return ("var", tok)


def parse(s: str):
    p = P(tokenize(s))
    e = p.expr()
    if p.peek() is not None:
        raise SyntaxError(f"trailing {p.peek()!r}")
    return e


# ── 조판 ──────────────────────────────────────────────────────
TYPES = {"Nat": r"\mathbb{N}", "ℕ": r"\mathbb{N}", "Int": r"\mathbb{Z}", "ℤ": r"\mathbb{Z}",
         "Rat": r"\mathbb{Q}", "ℚ": r"\mathbb{Q}", "Real": r"\mathbb{R}", "ℝ": r"\mathbb{R}",
         "Prop": r"\mathrm{Prop}", "Bool": r"\mathbb{B}", "True": r"\top", "False": r"\bot"}
OPS = {"↔": r"\leftrightarrow", "→": r"\to", "∨": r"\lor", "∧": r"\land", "=": "=",
       "≠": r"\neq", "<": r"\lt", "≤": r"\le", ">": r"\gt", "≥": r"\ge", "∣": r"\mid",
       "∈": r"\in", "++": r"\mathbin{+\!\!+}", "+": "+", "-": r"\mathbin{\dot-}",
       "×": r"\times"}
GREEK = {c: "\\" + n for c, n in zip("αβγδεζηθικλμνξπρστυφχψω",
         "alpha beta gamma delta varepsilon zeta eta theta iota kappa lambda mu nu xi pi rho "
         "sigma tau upsilon varphi chi psi omega".split())}
TYPE_CTORS = {"List", "Array", "Option", "Set", "Finset", "Fin", "Multiset"}
SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


def name(n: str) -> str:
    if n in TYPES:
        return TYPES[n]
    n = n.split(".")[-1] if "." in n and not n.startswith(".") else n
    m = re.fullmatch(r"(.+?)([₀-₉]+|_\d+)?('*)", n)
    base, sub, pr = m.group(1), m.group(2), m.group(3)
    base = GREEK.get(base, base)
    if not base.startswith("\\") and len(base) > 1:
        base = r"\mathrm{" + base.replace("_", r"\_") + "}"
    out = base + pr
    if sub:
        out += "_{" + sub.lstrip("_").translate(SUB) + "}"
    return out


def prec(e) -> int:
    k = e[0]
    if k == "bind":
        return 0
    if k == "bin":
        op, a, b = e[1], strip(e[2]), strip(e[3])
        if op == "/" or (op == "*" and a == b):  # ⌊a/b⌋, x² 는 원자처럼 묶인다
            return 75
        return BIN[op][0]
    if k == "not":
        return 40
    if k == "app":
        return APP
    if k == "proj":
        return 65 if e[2] in ("succ", "pred") else APP
    return ATOM


def strip(e):
    while e[0] == "paren":
        e = e[1]
    return e


def wrap(e, need: int) -> str:
    s = tex(e)
    return rf"\left({s}\right)" if prec(e) < need else s


def is_simple(e) -> bool:
    return e[0] in ("var", "num")


def tex(e) -> str:
    k = e[0]
    if k == "paren":
        return tex(e[1])
    if k == "num":
        return e[1]
    if k == "var":
        return name(e[1])
    if k == "proj":
        a = strip(e[1])
        if e[2] == "succ":
            return wrap(a, 66) + " + 1" if prec(a) >= 65 else r"\left(" + tex(a) + r"\right) + 1"
        if e[2] == "pred":
            return wrap(a, 66) + r" \mathbin{\dot-} 1"
        return name(e[2]) + r"\left(" + tex(a) + r"\right)"
    if k == "list":
        return r"[\," + ",".join(tex(x) for x in e[1]) + r"\,]" if e[1] else r"[\,]"
    if k == "not":
        inner = strip(e[1])
        if inner[0] == "bin" and inner[1] == "=":                  # ¬(a = b) ⇒ a ≠ b
            return tex(("bin", "≠", inner[2], inner[3]))
        return r"\neg " + (tex(inner) if inner[0] == "bind" else wrap(inner, APP))
    if k == "app":
        f = strip(e[1])
        args = [strip(a) for a in e[2]]
        if f[0] == "var" and (f[1] in TYPES or f[1] in TYPE_CTORS):   # List Nat
            return name(f[1]) + r"\," + r"\,".join(wrap(a, ATOM) for a in args)
        return tex(f) + r"\left(" + ", ".join(tex(a) for a in args) + r"\right)"
    if k == "bind":
        _, q, groups, body = e
        qs = {"∀": r"\forall", "∃": r"\exists", "fun": r"\lambda", "λ": r"\lambda"}[q]
        parts = []
        for names, ty in groups:
            vs = ",".join(name(n) for n in names)
            if ty is None:
                parts.append(vs)
            elif isinstance(ty, tuple) and ty[0] == "mem":
                parts.append(vs + r"\in " + tex(ty[1]))
            else:
                parts.append(vs + r"\in " + tex(ty))
        sep = r".\ " if q in ("fun", "λ") else r",\ "
        return qs + " " + r";\ ".join(parts) + sep + tex(body)
    # bin
    _, op, a, b = e
    a, b = strip(a), strip(b)
    p, assoc = BIN[op]
    la = p if assoc == "L" else p + 1
    rb = p if assoc == "R" else p + 1
    if op == "*":
        if a == b:
            return tex_sq(a)
        sa, sb = wrap(a, la), wrap(b, rb)
        if a[0] == "num" and b[0] != "num":      # 2q, 2⌊q/2⌋², 2(…)
            return sa + sb
        return sa + r" \cdot " + sb
    if op == "/":
        return r"\left\lfloor " + wrap(a, la) + "/" + wrap(b, rb) + r"\right\rfloor"
    if op == "%":
        return wrap(a, la) + r" \bmod " + wrap(b, rb)
    if op == "^":
        return wrap(a, ATOM) + "^{" + tex(b) + "}"
    return wrap(a, la) + f" {OPS[op]} " + wrap(b, rb)


def tex_sq(a) -> str:
    s = tex(a)
    if is_simple(a) or (a[0] == "bin" and a[1] == "/") or a[0] == "app":
        return s + "^{2}"                    # q², ⌊q/2⌋², f(x)²
    return r"\left(" + s + r"\right)^{2}"


def lean2tex(s: str) -> str:
    """Lean 식 문자열 → LaTeX. 실패하면 \\texttt{…} 로 후퇴."""
    try:
        return tex(parse(s))
    except (SyntaxError, KeyError, IndexError, AttributeError):
        esc = re.sub(r"([#$%&_{}\\])", r"\\\1", s)
        return r"\texttt{" + esc + "}"


if __name__ == "__main__":
    import sys
    for line in (sys.argv[1:] or sys.stdin.read().splitlines()):
        print(lean2tex(line))
