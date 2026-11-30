/-
미완성 모드 예제: sorry 가 섞인 초안.
  · sq_succ    : 구멍 (전선 — 의존이 모두 닫혀 있어 지금 착수 가능)
  · sq_mod_two : 구멍 (sq_succ 에 기대므로 전선 아님)
  · oddSum_eq, Th : 조건부 (구멍에 전이적으로 의존)
  · em_split   : 완성 (배중률 사용 → 강도 하한 C)
-/
import Lean2SPN

namespace SPN.Draft

/-- [L3] 처음 n 개 홀수의 합. -/
def oddSum : Nat → Nat
  | 0 => 0
  | n + 1 => oddSum n + (2 * n + 1)

/-- [L4] (n+1)² 전개. 아직 안 씀. -/
theorem sq_succ (n : Nat) : (n + 1) * (n + 1) = n * n + (2 * n + 1) := by
  sorry

/-- [L4] n² ≡ n (mod 2). sq_succ 로 귀납할 계획. -/
theorem sq_mod_two (n : Nat) : n * n % 2 = n % 2 := by
  have _h := sq_succ n
  sorry

/-- [L4] 홀수 합 = n². -/
theorem oddSum_eq (n : Nat) : oddSum n = n * n := by
  induction n with
  | zero => rfl
  | succ k ih => simp only [oddSum]; rw [ih, sq_succ]

/-- [L4] 나머지는 0 또는 1 (배중률로). -/
theorem em_split (n : Nat) : n % 2 = 0 ∨ n % 2 = 1 := by
  rcases Classical.em (n % 2 = 0) with h | h
  · exact Or.inl h
  · exact Or.inr (by omega)

/-- [L1] 홀수 합의 짝홀. -/
theorem Th (n : Nat) : oddSum n % 2 = 0 ∨ oddSum n % 2 = 1 := by
  rw [oddSum_eq, sq_mod_two]; exact em_split n

end SPN.Draft

#spn SPN.Draft.Th => "out/draft.spn.json"
