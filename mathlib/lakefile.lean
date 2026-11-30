import Lake
open Lake DSL

/-! Mathlib 정리를 Lean2SPN 으로 내보내는 별도 lake 프로젝트.
    루트 프로젝트(코어 전용, 빠른 CI)와 분리해 Mathlib 캐시를 여기서만 받는다. -/
package spnMathlib

require mathlib from git "https://github.com/leanprover-community/mathlib4" @ "v4.15.0"
require lean2spn from ".."

lean_lib MathlibExamples
