# SPN/1.0 원문 형식

모든 SPN 페이지는 YAML 원문 하나에서 코드로 만들어진다. 손으로 쓴 증명(`docs/src/*.yaml`)과
Lean2SPN 자동 출력(`render/spn_render.py --yaml`)이 같은 스키마·같은 렌더러(`render/spn_doc.py`)를 쓴다.

```
docs/src/X.yaml ──spn_doc.py──▶ docs/X.html          (손으로 쓴 증명)
Lean ─#spn─▶ X.spn.json ──spn_render.py──▶ SPN/1.0 ──spn_doc.py──▶ X.spn.html
```

## 최상위

| 키 | 뜻 |
|---|---|
| `spn` | `"1.0"` |
| `title` | 브라우저 제목 |
| `header` | `tag`, `h1`, `gloss`(문자열 또는 목록), `legend`(`[[배지, 설명], …]`, 생략 시 기본) |
| `sections` | 섹션 목록. 각 섹션은 `blocks` 와 선택적 `class`(`refs`) |
| `footer` | 꼬리말 |

## 블록

| 블록 | 필드 | 출력 |
|---|---|---|
| `heading` | `lid`, `name`, `kind`(`m` 메타·청, `w` 경계·적, 생략 금), `style` | 층 머리표 |
| `table` | `head`, `cols`(열마다 셀 클래스 `n`·`r`·`g`·`m`·`lib`), `rows` | 표. 행은 셀 목록 또는 `{key: true, cells: […]}`. 셀은 문자열 또는 `{c: 클래스, v: 값}` |
| `ladder` | `rows: [{id, stmt, deps, badge, key, extra}]`, (`head`, `extra_cols`) | 정리 사다리 표 (id·진술·의존·강도) — **의존 그래프의 원천** |
| `graph` | `title` | 문서의 모든 `ladder` 로 그린 의존 그래프(SVG) |
| `box` | `lines`, `cool` | 판정 상자 (보통 `$$…$$`) |
| `note` | 문자열 | 작은 기울임 주석 |
| `p` | 문자열 또는 `{html, style, class}` | 문단 (참고문헌) |
| `html` | 문자열 | 원문 그대로 (Lean 코드 블록 등) |

인라인: `{{I}}` `{{C}}` `{{AC}}` `{{Ext}}` `{{✗}}` 는 배지. `$…$`·`$$…$$` 는 MathJax. 그 밖의 인라인 HTML 허용.
MathJax 안에서는 `<` 대신 `\lt` 를 쓴다 (브라우저가 `<q` 를 태그로 읽는다).

## 의존 그래프 규칙 (코드로 결정, 사람 손 없음)

1. 노드: 모든 `ladder` 행의 `id`. `deps` 칸에 L2(공리)·L3(정의) 표 첫 칸의 id 가 보이면 그것도 노드.
2. 간선: `deps` 칸을 `, ; ( ) ⟹ ⇒ →` 와 공백으로 자른 토큰 중 문서에 정의된 id → 그 행.
3. 층: 최장 경로(원천 = 0층), 원천은 가장 이른 사용처 바로 위 층으로 내림.
4. 순서: 무게중심법 6회 왕복. 간선 끝점은 노드 폭에 고르게 분산.
5. 색: 테두리 = 배지(I 녹 · C 금 · AC/✗ 적 · Ext 청), 공리 = 청 점선, 정의 = 회색, `key` = 굵은 테두리.

## 양상 연산자 선언과 린트

```yaml
modal:
  - {sym: "\\square_T", reading: "$\\mathrm{Prov}_T$", logic: GL}
```

- 원문 어디서든 쓰인 `\square`, `\Box`, `\Diamond`, `□`, `◇` (첨자 `_X`·`_{…}` 포함)는 첨자별로 선언돼야 한다. `◇_X` 는 `□_X` 의 쌍대로 자동 허용.
- 미선언 연산자, 또는 선언만 되고 쓰이지 않은 연산자가 있으면 렌더가 `ValueError` 로 멈춘다 (테스트·CI 실패).
- 선언은 L0 절(없으면 L1 절)에 표로 자동 삽입된다 (`class="tw auto"`, 원문에는 없음).

## 출처 표시 (provenance)와 M5′ 검증률

| 값 | 표시 | 뜻 |
|---|---|---|
| `kernel` | ✓ | Lean 커널이 검증 |
| `hand` | ✎ | 손 증명, 기계 검증 없음 |
| `cite` | ↗ | 외부 결과 인용 (블랙박스) |
| `open` | ○ | 미증명 (sorry) |

- ladder 행의 `src:` 가 우선. 없으면 `Ext` 배지가 있는 행은 `cite`, 나머지는 최상위 `provenance:` (기본 `hand`).
- Lean2SPN 자동 출력은 `provenance: kernel`, `✗`(sorry) 행은 `open`.
- M 절 끝에 사다리 전체에 대한 검증률 막대가 자동으로 붙는다.

## 중첩 유도 (L5 분기)

표 행은 `sub: [{summary, rows, open}]` 를 가질 수 있다. 렌더러는 그 행 아래에 접힌 `<details>` 로 하위 표를 그린다 (같은 열 구성, 임의 깊이).
Lean2SPN 은 증명항 꼬리가 `f a₁ … aₙ` 이고 aᵢ 가 증명인 λ 일 때(귀납·cases·match·∃/∨ 소거) 각 aᵢ 를 분기로 내려가 편다 (최대 깊이 4).

## M6 역수학

`revmath: {system, why, ref, kind}` — M 절 끝에 한 줄로 붙는다. Lean 자동 출력은 `render/revmath.py` 가 계산한다:
1. `render/revmath.yaml` (Simpson 2009 의 Big Five 결과) 에 이름이 있으면 그 체계
2. 산술 진술 + M2 상한 확정이면 보존성으로 상한 체계 (IΣ₁ → RCA₀, 그 이상 → ACA₀)
3. 2계 진술이면 Lean 의 `classifyA` 가 준 Σ¹ₙ/Π¹ₙ 만 적고 체계는 미상
4. 나머지는 미상. "필요" 방향(역방향)은 증명 하나로 계산할 수 없다.

## 미완성 모드 (M7)

ladder 행의 `src: open` (Lean 에서는 본문이 `sorry` 를 직접 쓰는 선언) = **구멍**. 렌더러가 자동으로 나눈다.
- 전선: 의존이 모두 닫힌 구멍 (지금 착수 가능, 그래프에서 빛남)
- 조건부: 구멍에 전이적으로 의존하는 정리 (흐리게). M3 의 "증명됨"은 "구멍 ⊢ 결론" 으로 읽는다
- 강도 하한: 지금까지 쓴 원리의 최대 배지. Lean 행은 `[base, ✗]` 배지를 받는다

## 순환 증명 (M8)

ladder 에 의존 순환이 있으면 순환 증명으로 본다. 되돌이 간선 = 같은 강연결성분 안에서 문서 순서를 거스르는 간선(봉오리 → 동반자), 점선 호로 그린다.
행에 `progress: true` (↻ 진행점)를 단다. 린트: 각 강연결성분에서 진행점을 지운 그래프가 비순환이어야 하며, 아니면 "순환 논증" 오류. 이것은 전역 추적 조건의 단일 추적 근사(충분조건)다.
번역: CA ≡ PA (Simpson, 2017), CΣₙ ≡_{Πₙ₊₁} IΣₙ₊₁ (Das, 2020). 예: docs/src/cyclic.yaml.

## 초일관 모드 (M9)

문서 키 `logic: LP | FDE | K3 | LFI | classical` (기본 classical), `nontrivial:` (비자명성 근거 한 줄).
ladder 행 키: `value: t|b|n|f` (b = 모순 glut, n = gap), `rules: [EFQ, DS, MP, LEM]` (쓴 고전 추론), `consistent: [A]` (LFI 의 ∘A).
린트: 값이 논리의 값 밖이거나 비지정값이면 오류, 논리에서 무효한 규칙을 쓰면 오류 (LFI 는 consistent 를 단 행의 EFQ·DS 허용).
자동: b 행에서 전이적으로 번지는 "모순 접촉" 정리를 그래프에 칠하고, 모순에서 격리된 핵심 정리를 M9 에 적는다.
Lean: `spn_render.py --logic LP` — 선언 본문이 False.elim·absurd 등을 직접 쓰면 EFQ, 강도 C 이상이면 LEM (라이브러리 전이 포함 근사).

## 증명 비교

`python3 render/spn_compare.py A.yaml B.yaml --names A B -o out.html` — M 표(같은 #·항목끼리), 사다리 통계, 출처, 그래프 깊이, 양상 선언을 맞대고 다른 칸을 노랗게 칠한다. CI 는 `Examples/Sqrt2.lean` 과 `Examples/Sqrt2b.lean`(배중률 + 정초 귀납)을 비교한다.

## 명령

```
python3 render/spn_doc.py --build docs/src docs                 # 원문 → 페이지 전부
python3 render/spn_doc.py docs/src/godel.yaml -o /tmp/g.html    # 하나
python3 render/html2spn.py OLD.html -o docs/src/new.yaml        # 옛 HTML 페이지 이전
python3 render/spn_render.py out/x.spn.json --yaml out/x.yaml -o out/x.html
```

CI 는 `docs/*.html` 이 `docs/src/*.yaml` 의 렌더 결과와 같은지 검사한다. 페이지를 고칠 때는 YAML 을 고치고 다시 빌드한다.
