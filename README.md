# SPN · Stratified Proof Notation

모든 증명을 메타층(M0–M5)과 대상층(L0–L6)으로 요약하는 표기 체계와, Lean 4 증명에서 그 층을 자동으로 뽑는 **Lean2SPN**.

- 설명서: 프로젝트 Claude Doc "SPN 층위 증명 체계 설명서"
- 원문 형식: [`docs/FORMAT.md`](docs/FORMAT.md) — 모든 페이지는 `docs/src/*.yaml` 에서 `render/spn_doc.py` 로 생성 (의존 그래프 포함)
- 예시 페이지: `docs/sqrt2.html` (√2 ∉ ℚ, Π₁ · IΣ₁ · I), `docs/godel.html` (괴델–스콧 / Anderson 존재론적 논증)

이 저장소는 `Milkcastle/Hydrogen-orbitals-visualizer` 의 `proof-notation/` 에서 커밋 이력을 보존해 분리했다.

## Lean2SPN

Lean 4 선언 → **SPN**(층위 증명 체계) JSON → 기호 위주 HTML.

```
lake build Lean2SPN
lake env lean Examples/Sqrt2.lean          # #spn … => "out/sqrt2.spn.json"
python3 render/spn_render.py out/sqrt2.spn.json --meta Examples/Sqrt2.meta.json -o out/sqrt2.spn.html
```

| 층 | Lean 에서 읽는 곳 |
|---|---|
| M0 | `collectAxioms`, Classical.* 도달 여부 → 배지 I / C / AC / ✗ |
| M1 | 진술 Expr 의 산술 위계 (σ/π) — `Lean2SPN/Meta.lean` `classify` |
| M2 | 대상에서 전이적으로 도달하는 모든 정리(라이브러리 포함)의 ℕ 귀납 동기 분류 → IΣₙ, 서수. 이 증명이 쓰는 귀납의 **상한**. 기본 연산의 정의 등식·정초 재귀 일반론은 공리 취급 |
| M3–M5 | 반사 원리 표 조회, 고정 벽, 품질 벡터. `*.meta.json` 이 덮어쓸 수 있음 |
| L1 | `#spn` 대상 정리 |
| L2 | 커널 공리 + 로컬 `axiom` |
| L3 | 로컬 `def` |
| L4 | 대상이 전이적으로 쓰는 로컬 `theorem` |
| L5 | 증명항 척추: `λ` → Hyp/Var, `have`(letFun) → 중간 판단, 끝 항 → ∎ |

렌더러는 `render/lean2tex.py` 로 Lean 식을 LaTeX 로 번역해 MathJax 로 조판한다 (`--plain` 이면 Lean 원문). Nat 의 `/` 는 ⌊a/b⌋, `%` 는 mod, `x * x` 는 x² 로 쓴다. 파싱하지 못한 식은 `\texttt` 로 남는다.

한계: L5 는 최상위 `have` 사슬만 펼친다. `obtain`/`match`/`induction` 내부는 한 스텝으로 접힌다.
배지는 형식 산출물의 강도다. Lean 에서 `em` 은 `choice` 에서 유도되므로 C 와 AC 는 Classical 상수 이름으로만 구분한다.
CI: `.github/workflows/lean2spn.yml` (Mathlib 불필요, 코어 Lean 4.15).

MIT License.
