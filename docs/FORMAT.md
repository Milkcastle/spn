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
