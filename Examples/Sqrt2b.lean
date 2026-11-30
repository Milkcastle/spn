/-
√2 무리성, 두 번째 증명 (비교용). 교과서식:
  · "n 이 짝수이거나 아니거나" 를 배중률(Classical.em)로 나눈다
  · 무한강하 대신 정초 귀납 (Nat.lt 의 정초성, WellFounded.induction)
수학적 뼈대는 Examples/Sqrt2.lean 과 같고, 방법(논리·귀납 원리)만 다르다.
-/
import Lean2SPN

namespace SPN.Sqrt2b

/-- [L4] n² 짝 ⇒ n 짝. 배중률로 n 의 짝/홀을 나눈다. -/
theorem even_of_sq_c (n : Nat) (h : n * n % 2 = 0) : n % 2 = 0 := by
  rcases Classical.em (n % 2 = 0) with h0 | hne
  · exact h0
  · have h1 : n % 2 = 1 := by
      rcases Nat.mod_two_eq_zero_or_one n with h' | h'
      · exact absurd h' hne
      · exact h'
    have hm := Nat.mul_mod n n 2
    rw [h1] at hm
    rw [hm] at h
    exact absurd h (by decide)

/-- [L4] 강하 한 걸음 (Sqrt2.descent 와 같은 내용, even_of_sq_c 사용). -/
theorem descent_c (q p : Nat) (hq : 0 < q) (hpq : p * p = 2 * (q * q)) :
    0 < q / 2 ∧ q / 2 < q ∧ (p / 2) * (p / 2) = 2 * ((q / 2) * (q / 2)) := by
  have h3 : p * p % 2 = 0 := by
    rw [hpq]; exact Nat.mul_mod_right 2 _
  have h4 : p = 2 * (p / 2) := by
    have e := Nat.div_add_mod p 2
    rw [even_of_sq_c p h3, Nat.add_zero] at e
    exact e.symm
  have h5 : q * q = 2 * ((p / 2) * (p / 2)) := by
    have e : 2 * (p / 2) * (2 * (p / 2)) = 2 * (2 * ((p / 2) * (p / 2))) := by
      rw [Nat.mul_assoc, Nat.mul_left_comm (p / 2) 2 (p / 2)]
    have h : 2 * (2 * ((p / 2) * (p / 2))) = 2 * (q * q) := by
      rw [← e, ← h4]; exact hpq
    exact (Nat.eq_of_mul_eq_mul_left (by decide) h).symm
  have h6 : q * q % 2 = 0 := by
    rw [h5]; exact Nat.mul_mod_right 2 _
  have h7 : q = 2 * (q / 2) := by
    have e := Nat.div_add_mod q 2
    rw [even_of_sq_c q h6, Nat.add_zero] at e
    exact e.symm
  have h8 : 0 < q / 2 ∧ q / 2 < q := by
    refine ⟨Nat.pos_of_ne_zero fun h0 => ?_, Nat.div_lt_self hq (by decide)⟩
    rw [h0, Nat.mul_zero] at h7
    exact Nat.lt_irrefl 0 (h7 ▸ hq)
  have h9 : (p / 2) * (p / 2) = 2 * ((q / 2) * (q / 2)) := by
    have e : 2 * (q / 2) * (2 * (q / 2)) = 2 * (2 * ((q / 2) * (q / 2))) := by
      rw [Nat.mul_assoc, Nat.mul_left_comm (q / 2) 2 (q / 2)]
    have h : 2 * (2 * ((q / 2) * (q / 2))) = 2 * ((p / 2) * (p / 2)) := by
      rw [← e, ← h7]; exact h5
    exact (Nat.eq_of_mul_eq_mul_left (by decide) h).symm
  exact ⟨h8.1, h8.2, h9⟩

/-- [L4] 어떤 q 에도 해가 없다. Nat.lt 정초 귀납. -/
theorem no_sol_wf (q : Nat) : ∀ p : Nat, 0 < q → p * p ≠ 2 * (q * q) :=
  WellFounded.induction (C := fun q => ∀ p : Nat, 0 < q → p * p ≠ 2 * (q * q)) Nat.lt_wfRel.wf q
    fun q ih p hq hpq =>
      have d := descent_c q p hq hpq
      ih (q / 2) d.2.1 (p / 2) d.1 d.2.2

/-- [L1] ¬∃ q p, 0 < q ∧ p² = 2q². -/
theorem Th : ¬ ∃ q p : Nat, 0 < q ∧ p * p = 2 * (q * q) :=
  fun ⟨q, p, hq, hpq⟩ => no_sol_wf q p hq hpq

end SPN.Sqrt2b

#print axioms SPN.Sqrt2b.Th
#spn SPN.Sqrt2b.Th => "out/sqrt2b.spn.json"
