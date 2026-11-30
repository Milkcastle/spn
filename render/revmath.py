"""M6 역수학 층: 정리를 Big Five 위에 놓는다.  전부 규칙 + DB 조회, 사람 판단 없음.

판정 순서
  1. DB(revmath.yaml) 에 이름이 있으면 그 체계 (Simpson 2009). "이름 일치" 로 표시
  2. 산술 진술(M1 이 Σ⁰ₙ/Π⁰ₙ/Δ₀)이고 M2 상한이 확정이면 보존성 정리로 체계를 계산
       IΣ₁ 이하 → RCA₀  (RCA₀ 는 IΣ₁ 위 Π¹₁-보존적)
       IΣₙ (n≥2) 또는 PA → ACA₀  (ACA₀ 는 PA 위 산술 보존적; RCA₀ 로는 부족할 수 있음)
  3. 2계 진술이면 해석적 위계(Σ¹ₙ/Π¹ₙ)만 적고 체계는 "미상"
  4. 그 밖은 "미상"
원리적 한계: 어떤 체계가 "필요한지"(역방향)는 증명 하나에서 계산할 수 없다. 2번은 상한(충분조건)만 준다.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = ("Simpson, S. G. (2009). <i>Subsystems of second order arithmetic</i> (2nd ed.). Cambridge University Press. "
       '<a href="https://doi.org/10.1017/CBO9780511581007" style="color:var(--cool)">doi</a>')
REF_RCA = "RCA₀ 는 IΣ₁ 위에서 Π¹₁-보존적 (Simpson, 2009, IX장)"
REF_ACA = "ACA₀ 는 PA 위에서 산술 문장에 대해 보존적 (Simpson, 2009, IX장)"


@lru_cache(maxsize=1)
def db() -> dict:
    import yaml
    return yaml.safe_load((HERE / "revmath.yaml").read_text(encoding="utf-8"))


def lookup(name: str) -> dict | None:
    short = name.split(".")[-1]
    for r in db()["results"]:
        if name in r.get("lean", []) or short in r.get("lean", []) or name == r["name"]:
            return r
    return None


def system_tex(key: str) -> str:
    return db()["systems"][key]["tex"]


def derive(target: str, meta: dict) -> dict:
    """Lean2SPN meta.auto (+사람 덮어쓰기) → revmath 블록."""
    hit = lookup(target)
    if hit:
        s = db()["systems"][hit["system"]]
        return {"system": hit["system"], "why": f'DB 이름 일치: {hit["name"]} ⟺ {s["note"]} (RCA₀ 위 동치)',
                "ref": REF, "kind": "db"}
    cls = str(meta.get("class", ""))
    T = str(meta.get("min_theory", ""))
    arith = cls.startswith(("Σ", "Π", "Δ"))
    cond = [m for m in "†‡" if any(m in str(c) for c in meta.get("caveats", []))]
    tail = f" · 조건부 {''.join(cond)} (M 주의 참조)" if cond else ""
    if arith and "미상" not in T:
        if T.startswith(("IΔ", "EA", "IΣ1", "IΣ₁")):
            return {"system": "RCA0", "why": f"{cls} 진술 · 상한 {T} ⊆ RCA₀ ⟹ RCA₀ 에서 증명 가능 (상한){tail}",
                    "ref": REF_RCA, "kind": "derived"}
        return {"system": "ACA0", "why": f"{cls} 진술 · 상한 {T} ⊆ PA ⟹ ACA₀ 에서 증명 가능 (상한){tail}",
                "ref": REF_ACA, "kind": "derived"}
    an = meta.get("analytic")
    if an:
        return {"system": None, "why": f"2계 진술 {an} · DB 에 없음 → 체계 미상", "kind": "unknown"}
    if arith:
        return {"system": None, "why": f"{cls} 진술이나 M2 상한에 미상 항목 → 체계 미상", "kind": "unknown"}
    return {"system": None, "why": "2계 산술 언어로 자동 번역 불가 → 미상", "kind": "unknown"}
