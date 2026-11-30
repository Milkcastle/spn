/-
Lean2SPN.Meta: SPN 메타층(M1–M5) 자동 판정.

  M1  산술 위계   : 진술 Expr 를 σ/π 두 수로 분류 (Δ₀ / Σₙ / Πₙ / 비산술)
  M2  최소 이론   : 대상에서 전이적으로 도달하는 모든 정리(라이브러리 포함)의
                   ℕ 귀납 동기(motive)를 M1 로 분류 → IΣₙ
  M3  신뢰 사슬   : M1·M2 로 표 조회 (Π₁ ⇒ Con(T) 충분 …)
  M4  벽          : 고정 (Gödel II, Löb)
  M5  품질 벡터   : ⟨위계, T, |T|, 배지, 공리⟩

판정의 한계 (출력 JSON 의 "caveats" 에도 기록)
  · 정의(def)의 본문으로는 내려가지 않는다: 정의 등식은 공리로 취급.
  · ℤ·ℚ·List·곱 은 ℕ 으로 부호화해 같은 층으로 본다. ℕ 밖 귀납자(List.rec, Nat.le.rec …)와
    부호화 가능 타입 위 WellFounded.fix 는 동기를 분류해 같은 층(ℕ 밖은 최소 Σ₁)으로 센다.
  · † 매개 구조(모노이드 등) 위 등식, ‡ 매개 술어(도식)는 조건부 수준으로 표시한다.
  · 유계 양화는 `∀ x, x < t → …` / `∃ x, x < t ∧ …` (≤ 포함) 와
    암묵적 유계 `∃ k, a + k = t` 만 인식한다. 그 밖의 의미상 유계는 놓친다(수준 과대평가 방향).
  · 동기 속 함수 매개변수(f : ℕ → ℕ)는 원자로 본다 (상대화된 판정).
-/
import Lean

namespace Lean2SPN
open Lean Meta

/-- σ = 속하는 가장 낮은 Σ 층, π = 가장 낮은 Π 층. -/
structure Lv where
  σ : Nat
  π : Nat
  deriving Inhabited, BEq

namespace Lv
def atom : Lv := ⟨0, 0⟩
def neg (a : Lv) : Lv := ⟨a.π, a.σ⟩
def join (a b : Lv) : Lv := ⟨max a.σ b.σ, max a.π b.π⟩
def imp (a b : Lv) : Lv := join a.neg b
def ex (a : Lv) : Lv := let s := max 1 (min a.σ (a.π + 1)); ⟨s, s + 1⟩
def all (a : Lv) : Lv := let p := max 1 (min a.π (a.σ + 1)); ⟨p + 1, p⟩
def isD0 (a : Lv) : Bool := a.σ == 0 && a.π == 0
/-- 귀납 강도: Σₙ 또는 Πₙ 인 가장 작은 n. -/
def level (a : Lv) : Nat := min a.σ a.π
def label (a : Lv) : String :=
  if a.isD0 then "Δ₀"
  else if a.σ < a.π then s!"Σ{a.σ}"
  else if a.π < a.σ then s!"Π{a.π}"
  else s!"Δ{a.σ}"
end Lv

def isNat (e : Expr) : Bool := e.consumeMData.isConstOf ``Nat

/-- 구문상 명제 꼴 (비교·등식·부정). 부분형의 증명 성분 판별용. -/
def isPropLike (e : Expr) : Bool :=
  let e := e.consumeMData
  e.isAppOf ``Eq || e.isAppOf ``Ne || e.isAppOf ``LT.lt || e.isAppOf ``LE.le || e.isAppOf ``Not ||
  e.isAppOf ``Dvd.dvd

/-- ℕ 으로 Δ₀ 부호화되는 타입: ℕ, ℤ, ℚ, Bool, 그리고 이들의 List·곱·Σ. 이 위의 양화는 ℕ 양화와 같은 층. -/
partial def isCodable (e : Expr) (param : Bool := false) : Bool :=
  let e := e.consumeMData
  (param && e.isFVar) || isNat e || e.isConstOf ``Int || e.isConstOf ``Bool || e.isConstOf `Rat ||
  (e.isAppOfArity ``Option 1 && isCodable e.appArg! param) ||
  e.isAppOfArity ``Fin 1 || e.isAppOfArity `ZMod 1 ||
  (e.isAppOfArity ``List 1 && isCodable e.appArg! param) ||
  (e.isAppOfArity ``Prod 2 && isCodable e.appFn!.appArg! param && isCodable e.appArg! param) ||
  ((e.isAppOfArity ``PSigma 2 || e.isAppOfArity ``Sigma 2) && isCodable e.appFn!.appArg! param &&
    (match e.appArg!.consumeMData with
     | .lam _ _ b _ =>
       -- 둘째 성분이 명제(부분형 {x // P x})이면 첫 성분만 부호화
       (!b.hasLooseBVars && isCodable b param) || isPropLike b
     | _ => false))

/-- 원자 술어의 운반 타입: 부호화 가능하거나, 매개 타입 변수(†: 모노이드·환 등 일반 구조). -/
def isCarrier (t : Expr) : Bool := isCodable t (param := true)

/-- 1 이상인 숫자 리터럴. -/
def isPosNumeral (e : Expr) : Bool :=
  match e.consumeMData.nat? with
  | some n => n ≥ 1
  | none => false

/-- s 가 x 의 "단조 다항식"(+ 와 양의 숫자배만)이면 x ≤ s. -/
partial def polyIn (x s : Expr) : Bool :=
  let s := s.consumeMData
  s == x ||
  (s.isAppOfArity ``HAdd.hAdd 6 && (polyIn x s.getAppArgs[4]! || polyIn x s.getAppArgs[5]!)) ||
  (s.isAppOfArity ``HMul.hMul 6 &&
    ((polyIn x s.getAppArgs[4]! && isPosNumeral s.getAppArgs[5]!) ||
     (polyIn x s.getAppArgs[5]! && isPosNumeral s.getAppArgs[4]!)))

/-- 유계 전건인가: `x < t`·`x ≤ t`·`x ∈ l`·`t = p(x)` (t 에 x 없음). -/
def isBoundOn (x : Expr) (e : Expr) : Bool :=
  let e := e.consumeMData
  -- x ∈ l  (유한 모음의 원소) : 부호 l 로 유계
  if e.isAppOfArity ``Membership.mem 5 then
    let a := e.getAppArgs[3]!
    let b := e.getAppArgs[4]!
    (a == x && !b.containsFVar x.fvarId!) || (b == x && !a.containsFVar x.fvarId!)
  -- t = p(x)  (p 단조 다항식, t 에 x 없음) : x ≤ t
  else if e.isAppOfArity ``Eq 3 && isNat e.getAppArgs[0]! then
    let l := e.getAppArgs[1]!
    let r := e.getAppArgs[2]!
    (polyIn x r && !l.containsFVar x.fvarId!) || (polyIn x l && !r.containsFVar x.fvarId!)
  else
  if (e.isAppOfArity ``LT.lt 4 || e.isAppOfArity ``LE.le 4) && isNat e.getAppArgs[0]! then
    let a := e.getAppArgs[2]!
    let t := e.getAppArgs[3]!
    a == x && !t.containsFVar x.fvarId!
  else false

/-- 함의 사슬 a₁ → a₂ → … 의 어느 전건이 x 를 유계하는가. -/
partial def boundLater (x e : Expr) : Bool :=
  match e.consumeMData with
  | .forallE _ dom rest _ => !rest.hasLooseBVars && (isBoundOn x dom || boundLater x rest)
  | _ => false

/-- `a + x` 또는 `x + a` (a 에 x 없음). -/
def isAddOf (x e : Expr) : Bool :=
  let e := e.consumeMData
  e.isAppOfArity ``HAdd.hAdd 6 && isNat e.getAppArgs[0]! &&
  (let a := e.getAppArgs[4]!; let b := e.getAppArgs[5]!
   (b == x && !a.containsFVar x.fvarId!) || (a == x && !b.containsFVar x.fvarId!))

/-- 암묵적 유계: `a + x = t` (t 에 x 없음) 이면 x ≤ t. `∃ k, n + k = m` 꼴(≤ 의 정의). -/
def isImplicitBound (x body : Expr) : Bool :=
  let e := body.consumeMData
  e.isAppOfArity ``Eq 3 && isNat e.getAppArgs[0]! &&
  (let l := e.getAppArgs[1]!; let r := e.getAppArgs[2]!
   (isAddOf x l && !r.containsFVar x.fvarId!) || (isAddOf x r && !l.containsFVar x.fvarId!))

def isNatAtom (e : Expr) : Bool :=
  let e := e.consumeMData
  e.isConstOf ``True || e.isConstOf ``False ||
  ((e.isAppOfArity ``Eq 3 || e.isAppOfArity ``Ne 3) && isCarrier e.getAppArgs[0]!) ||
  ((e.isAppOfArity ``LT.lt 4 || e.isAppOfArity ``LE.le 4 || e.isAppOfArity ``Dvd.dvd 4 ||
    e.isAppOfArity ``GT.gt 4 || e.isAppOfArity ``GE.ge 4) && isCarrier e.getAppArgs[0]!) ||
  -- 원소 관계 `a ∈ l` (l : List/Finset/Multiset … 은 유한 대상 → Δ₀ 부호)
  (e.isAppOfArity ``Membership.mem 5) ||
  -- ‡ 도식: 바깥 매개 술어 P 의 적용 `P a b` (수준은 대입되는 P 에 따름)
  e.getAppFn.isFVar

/-- 유한 대상 위 관계: 부분열·순열·쌍별·사슬 … 모두 부호 위 유계 양화로 정의된다. -/
def finiteRels : List Name :=
  -- 이름 리터럴(단일 `): 일부는 Batteries/Mathlib 에만 있어 코어 빌드에서 해석하지 않는다
  [`List.Sublist, `List.Perm, `List.Subperm, `List.Pairwise, `List.Chain, `List.Chain',
   `List.Nodup, `List.Mem, `Nat.le, `List.Forall₂, `List.IsPrefix, `List.IsSuffix, `List.IsInfix,
   `List.lt]

/-- 산술 위계 판정. `none` = 비산술(ℕ 밖의 대상, 고차 양화 등). -/
partial def classify (e : Expr) (fuel : Nat := 8) : MetaM (Option Lv) := do
  let e := e.consumeMData
  if isNatAtom e then return some Lv.atom
  -- 귀납 술어 (List.Sublist, List.Perm, Nat.le …): 유도 존재 = Σ₁ (보수적 상한)
  if let .const c _ := e.getAppFn then
    if finiteRels.contains c then return some Lv.atom
    if let some (.inductInfo _) := (← getEnv).find? c then
      if (← isProp e) && c != ``And && c != ``Or && c != ``Exists && c != ``Iff && c != ``Eq then
        -- 유한 리스트 관계·순서는 부호 위 유계 검색으로 결정 (Δ₀)
        if finiteRels.contains c then return some Lv.atom
        return some ⟨1, 2⟩
  if e.isAppOfArity ``Not 1 then
    return (← classify e.appArg!).map Lv.neg
  if e.isAppOfArity ``And 2 || e.isAppOfArity ``Or 2 then
    let some a ← classify e.appFn!.appArg! | return none
    let some b ← classify e.appArg! | return none
    return some (a.join b)
  if e.isAppOfArity ``Iff 2 then
    let some a ← classify e.appFn!.appArg! | return none
    let some b ← classify e.appArg! | return none
    return some ((a.imp b).join (b.imp a))
  if e.isAppOfArity ``Exists 2 then
    let args := e.getAppArgs
    unless isCodable args[0]! (param := true) do return none
    match args[1]!.consumeMData with
    | .lam n ty b bi =>
      return ← withLocalDecl n bi ty fun x => do
        let body := b.instantiate1 x
        let some a ← classify body | return none
        -- 유계: ∃ x, x < t ∧ ψ  (ψ 가 Δ₀)
        let bnd := (body.consumeMData.isAppOfArity ``And 2 &&
                    isBoundOn x body.consumeMData.appFn!.appArg!) ||
                   isImplicitBound x body
        return some (if bnd then a else a.ex)   -- 유계 양화는 층을 올리지 않음 (IΣₙ ⊢ BΣₙ)
    | _ => return none
  match e with
  | .forallE n ty b bi =>
    if b.hasLooseBVars && (← isProp ty) then
      -- 증명에 대한 양화 ∀ h : P, Q h  ≡  P → Q  (증명 무관성)
      let some a ← classify ty | return none
      return ← withLocalDecl n bi ty fun x => do
        let some c ← classify (b.instantiate1 x) | return none
        return some (a.imp c)
    if b.hasLooseBVars && ty.consumeMData.isProp then
      -- 명제 변수 ∀ p : Prop (도식, ‡) → 양화 없이 본문의 층
      return ← withLocalDecl n bi ty fun x => classify (b.instantiate1 x)
    if b.hasLooseBVars then
      unless isCodable ty (param := true) do return none
      withLocalDecl n bi ty fun x => do
        let body := b.instantiate1 x
        let some a ← classify body | return none
        -- 유계: ∀ x, x < t → ψ  (ψ 가 Δ₀)
        let bnd := match body.consumeMData with
          | .forallE _ dom rest _ => !rest.hasLooseBVars && (isBoundOn x dom || boundLater x rest)
          | _ => false
        return some (if bnd then a else a.all)
    else
      let some a ← classify ty | return none
      let some c ← classify b | return none
      return some (a.imp c)
  | _ =>
    -- 정의로 감싼 진술 (예: Mathlib `FermatLastTheoremFor 4`) → 머리 정의를 한 겹 펼쳐 다시 판정
    if fuel > 0 && e.getAppFn.isConst then
      if let some e' ← unfoldDefinition? e then
        return ← classify (← whnfCore e') (fuel - 1)
    return none

/-- 2계 대상: `Set ℕ`, `ℕ → ℕ`, `ℕ → Prop`, `ℕ → Bool`, `ℝ`(코시 열 = 집합으로 부호화). -/
def isSecondOrder (ty : Expr) : Bool :=
  let ty := ty.consumeMData
  (ty.isAppOfArity `Set 1 && isNat ty.appArg!) || ty.isConstOf `Real ||
  (match ty with
   | .forallE _ d b _ => isNat d && !b.hasLooseBVars && (isNat b || b.isProp || b.isConstOf ``Bool)
   | _ => false)

/-- 해석적 위계. (0, _) = 산술, (n, true) = Σ¹ₙ, (n, false) = Π¹ₙ. 수 양화사는 흡수 (형식 기준).
    `none` = 2계 산술 언어로 못 옮김. -/
partial def classifyA (e : Expr) (fuel : Nat := 8) : MetaM (Option (Nat × Bool)) := do
  let e := e.consumeMData
  if (← classify e).isSome then return some (0, false)
  let join (a b : Nat × Bool) : Nat × Bool :=
    if a.1 > b.1 then a else if b.1 > a.1 then b
    else if a.2 == b.2 then a else (a.1 + 1, false)
  let neg (a : Nat × Bool) : Nat × Bool := (a.1, !a.2)
  let quant (sigma : Bool) (a : Nat × Bool) : Nat × Bool :=
    if a.1 == 0 then (1, sigma) else if a.2 == sigma then a else (a.1 + 1, sigma)
  if e.isAppOfArity ``Not 1 then
    return (← classifyA e.appArg!).map neg
  if e.isAppOfArity ``And 2 || e.isAppOfArity ``Or 2 then
    let some a ← classifyA e.appFn!.appArg! | return none
    let some b ← classifyA e.appArg! | return none
    return some (join a b)
  if e.isAppOfArity ``Exists 2 then
    let args := e.getAppArgs
    let ty := args[0]!
    unless isNat ty || isSecondOrder ty do return none
    match args[1]!.consumeMData with
    | .lam n t b bi =>
      return ← withLocalDecl n bi t fun x => do
        let some a ← classifyA (b.instantiate1 x) | return none
        return some (if isNat ty then a else quant true a)
    | _ => return none
  match e with
  | .forallE n ty b bi =>
    if b.hasLooseBVars then
      unless isNat ty || isSecondOrder ty do return none
      withLocalDecl n bi ty fun x => do
        let some a ← classifyA (b.instantiate1 x) | return none
        return some (if isNat ty then a else quant false a)
    else
      let some a ← classifyA ty | return none
      let some c ← classifyA b | return none
      return some (join (neg a) c)
  | _ =>
    if fuel > 0 && e.getAppFn.isConst then
      if let some e' ← unfoldDefinition? e then
        return ← classifyA (← whnfCore e') (fuel - 1)
    return none

/-- ℕ 귀납 소거자. `induction` 전술은 `Nat.rec` 이 아니라 `@[induction_eliminator]`
    (예: `Nat.rec` 의 `n + 1` 판본)을 쓸 수 있으므로 이름 목록으로 잡는다. -/
def natElims : List String :=
  ["rec", "recAux", "recOn", "recAuxOn", "brecOn", "strongRec", "strongRecOn",
   "strongRecOn'", "le_induction", "strong_induction_on", "case_strong_induction_on"]

/-- 이름 목록에 있거나, ℕ 위 동기(`fun n : ℕ => …`)를 첫 인자로 받는 Nat.* 재귀자/정의. -/
def lastStr : Name → String
  | .str _ s => s
  | _ => ""

def firstArgIsNatMotive (e : Expr) : Bool :=
  match e.getAppArgs[0]? with
  | some a =>
    match a.consumeMData with
    | .lam _ ty _ _ => isNat ty
    | _ => false
  | none => false

def isNatElim (env : Environment) (e : Expr) : Bool :=
  match e.getAppFn with
  | .const n _ =>
    let kindOk := match env.find? n with
      | some (.recInfo _) => true
      | some (.defnInfo _) => true
      | _ => false
    n.getPrefix == `Nat &&
    (natElims.contains (lastStr n) || (firstArgIsNatMotive e && kindOk))
  | _ => false

structure IndUse where
  decl    : String
  elim    : String
  motive  : String
  cls     : String     -- "Π1", "Δ₀", "non-arithmetic" …
  level   : Option Nat
  isLocal : Bool
  deriving ToJson

/-- 논리 연결사 아래의 원자들 (명제 자리). -/
partial def propAtoms (e : Expr) (acc : Array Expr := #[]) : Array Expr :=
  let e := e.consumeMData
  if e.isAppOfArity ``Not 1 then propAtoms e.appArg! acc
  else if e.isAppOfArity ``And 2 || e.isAppOfArity ``Or 2 || e.isAppOfArity ``Iff 2 then
    propAtoms e.appArg! (propAtoms e.appFn!.appArg! acc)
  else if e.isAppOfArity ``Exists 2 then
    match e.appArg!.consumeMData with
    | .lam _ _ b _ => propAtoms b acc
    | _ => acc.push e
  else match e with
    | .forallE _ t b _ => propAtoms b (if b.hasLooseBVars then acc else propAtoms t acc)
    | _ => acc.push e

/-- 동기 `fun n … => body` 를 분류. body 가 Prop 이 아니면(데이터 재귀) `none`.
    표시: † = 매개 구조 위 등식, ‡ = 매개 술어(도식). `bump` = ℕ 밖 귀납자 → 최소 1. -/
def classifyMotive (m : Expr) (bump : Bool := false) : MetaM (Option (String × Option Nat × String)) := do
  let m := m.consumeMData
  -- 동기 자체가 매개변수(일반 귀납 원리의 motive) → ‡ 도식
  if m.isFVar then return some ("Δ₀‡", some (if bump then 1 else 0), toString (← ppExpr m))
  unless m.isLambda do return some ("unknown", none, toString (← ppExpr m))
  lambdaTelescope m fun _ body => do
    unless ← isProp body do return none
    let s := toString (← ppExpr m)
    let ats := propAtoms body
    let param := ats.any fun a => a.getAppNumArgs ≥ 3 && a.getAppArgs[0]!.consumeMData.isFVar &&
      (a.isAppOf ``Eq || a.isAppOf ``Ne || a.isAppOf ``LE.le || a.isAppOf ``LT.lt || a.isAppOf ``Dvd.dvd)
    let schema := ats.any (·.getAppFn.isFVar)
    let mark := (if param then "†" else "") ++ (if schema then "‡" else "")
    match ← classify body with
    | some lv =>
      let l := if bump then max 1 lv.level else lv.level
      return some (lv.label ++ mark, some l, s)
    | none => return some ("non-arithmetic", none, s)

structure Scan where
  uses     : Array IndUse := #[]
  seen     : NameSet := {}
  thms     : Nat := 0
  wf       : NameSet := {}     -- WellFounded.fix 를 쓰는 정리
  otherRec : NameSet := {}     -- ℕ 이외의 재귀 귀납자 (List.rec, Int.rec …)
  usesPow  : Bool := false
  exempted : Nat := 0          -- 공리 취급으로 건너뛴 정리

abbrev ScanM := StateRefT Scan MetaM

def recordInd (decl : Name) (loc : Bool) (app : Expr) (mi : Nat := 0) (bump : Bool := false) :
    ScanM Bool := do
  let some m := app.getAppArgs[mi]? | return false
  let some (cl, lvl, s) ← classifyMotive m bump | return false
  if lvl.isNone && bump then return false
  let st ← get
  let u : IndUse := { decl := decl.toString, elim := app.getAppFn.constName!.toString,
                      motive := s, cls := cl, level := lvl, isLocal := loc }
  unless st.uses.any (fun v => v.decl == u.decl && v.motive == s) do
    set { st with uses := st.uses.push u }
  return true

/-- 재귀적 귀납 타입의 `T.rec` 인가 (And/Eq/Exists 같은 비재귀 타입 제외). -/
def isOtherRec (env : Environment) (n : Name) : Bool :=
  lastStr n == "rec" && n.getPrefix != `Nat &&
  (match env.find? n.getPrefix with
   | some (.inductInfo i) => i.isRec
   | _ => false)

/-- `fun … => T.below …` : 구조적 재귀가 만드는 보조 동기. 귀납이 아니다. -/
partial def isBelowMotive (m : Expr) : Bool :=
  match m.consumeMData with
  | .lam _ _ b _ => isBelowMotive b
  | b => match b.getAppFn with
    | .const c _ => (lastStr c).endsWith "below"
    | _ => false

/-- 증명항을 바인더 아래까지 내려가며 ℕ 귀납 사용을 기록. -/
partial def scanExpr (decl : Name) (loc : Bool) (e : Expr) : ScanM Unit := do
  match e with
  | .app .. =>
    let env ← getEnv
    let fn := e.getAppFn
    if e.getAppNumArgs ≥ 1 && isNatElim env e then discard <| recordInd decl loc e
    if let .const n _ := fn then
      if n == ``WellFounded.fix || n == ``WellFounded.fixF then
        -- ℕ(부호화 가능 타입) 위 정초 재귀 = 강한 귀납 ≡ 같은 층의 보통 귀납 (IΣₙ ⊢ 강한 Σₙ-귀납)
        -- 데이터 동기(정의 펼침, eq_1 등)는 귀납이 아니므로 건너뜀
        let dataMotive ← match e.getAppArgs[1]? with
          | some m => do
            -- 동기의 타입 `α → Sort u` 의 결과가 Prop 이 아니면 데이터
            let t ← whnf (← inferType m)
            forallTelescope t fun _ r => return !r.isProp
          | none => pure false
        unless dataMotive do
          let ok ← if e.getAppNumArgs ≥ 2 && isCodable e.getAppArgs[0]! then
              recordInd decl loc e 1 else pure false
          unless ok do
            let t ← match e.getAppArgs[0]? with
              | some a => do pure (toString (← ppExpr a))
              | none => pure "?"
            modify fun st => { st with wf := st.wf.insert (Name.mkSimple s!"{decl} ⟨α = {t.take 50}⟩") }
      else if isOtherRec env n || (lastStr n == "brecOn" && isOtherRec env (n.getPrefix ++ `rec)) then
        -- ℕ 밖 귀납자: 부호화 가능한 유한 대상의 귀납 → 같은 층 (최소 Σ₁)
        -- 구조적 재귀의 내부 장치(`x.below` 를 만드는 rec)는 귀납이 아님
        if let some (.recInfo r) := env.find? (n.getPrefix ++ `rec) then
         if !(e.getAppArgs[r.numParams]?.map isBelowMotive).getD false then
          let ok ← recordInd decl loc e r.numParams (bump := true)
          unless ok do
            -- 진단: 왜 분류 못 했는지 이름에 붙여 남긴다
            let why ← match e.getAppArgs[r.numParams]? with
              | none => pure "인자 부족"
              | some m => do
                let t := toString (← ppExpr m)
                pure (if t.length > 60 then (t.take 60) ++ "…" else t)
            modify fun st => { st with otherRec := st.otherRec.insert (Name.mkSimple s!"{n} ⟨{why}⟩") }
    unless fn.isConst do scanExpr decl loc fn
    for a in e.getAppArgs do scanExpr decl loc a
  | .lam n t b bi =>
    withLocalDecl n bi t fun x => scanExpr decl loc (b.instantiate1 x)
  | .letE n t v b _ =>
    scanExpr decl loc v
    withLetDecl n t v fun x => scanExpr decl loc (b.instantiate1 x)
  | .mdata _ b => scanExpr decl loc b
  | .proj _ _ b => scanExpr decl loc b
  | .const n _ => if n == ``Nat.pow then modify fun st => { st with usesPow := true }
  | _ => pure ()

/-- 산술 기본 연산. 이들의 정의 등식(`eq_1` …)은 Q/EA 의 공리로 취급한다. -/
def primOps : List Name :=
  [``Nat.add, ``Nat.mul, ``Nat.sub, ``Nat.pow, ``Nat.div, ``Nat.mod, ``Nat.modCore, ``Nat.pred]

/-- 산술과 무관한 일반 정리(정초 재귀의 일반론)와 기본 연산의 정의 등식은 훑지 않는다. -/
def exempt (c : Name) : Bool :=
  c.getPrefix == `WellFounded || c.getPrefix == `Acc ||
  -- omega 결정 절차 내부 (Presburger 증명서 검사기의 보조 정리)
  (`Lean.Omega).isPrefixOf c ||
  (primOps.contains c.getPrefix && (lastStr c).startsWith "eq_")

/-- 대상에서 도달하는 정리들을 훑는다. 정의 본문으로는 내려가지 않는다. -/
def scanClosure (roots : Array Name) (isLoc : Name → Bool) (cap : Nat := 20000) : ScanM Unit := do
  let env ← getEnv
  let mut queue := roots
  while queue.size > 0 do
    let c := queue.back!
    queue := queue.pop
    let st ← get
    if st.seen.contains c || st.thms ≥ cap then continue
    set { st with seen := st.seen.insert c }
    let some (.thmInfo t) := env.find? c | continue
    if exempt c then
      modify fun st => { st with exempted := st.exempted + 1 }
      continue
    modify fun st => { st with thms := st.thms + 1 }
    scanExpr c (isLoc c) t.value
    let seen := (← get).seen
    for d in t.value.getUsedConstants do
      unless seen.contains d do
        if let some (.thmInfo _) := env.find? d then queue := queue.push d

def ordinalOf : Nat → String
  | 0 => "—  (IΔ₀: 서수 규약 의존, 기재 생략)"
  | 1 => "ω^ω"
  | n => s!"ω_{n + 1}  (ω 의 {n + 1}단 지수탑)"

def theoryOf : Nat → String
  | 0 => "IΔ₀"
  | n => s!"IΣ{n}"

def reflectionNeed (c : Option Lv) (T : String) : String × String :=
  match c with
  | none => (s!"Con(Lean) + 기호 해석의 정확성", "비산술 진술: 반사 원리 표 밖")
  | some lv =>
    if lv.isD0 then ("없음", "Δ₀: 계산으로 직접 확인")
    else if lv.σ ≥ 1 && lv.π == 1 then (s!"Con({T})", "EA ⊢ Con(T) ↔ RFN_Π₁(T)")
    else if lv.σ == 1 then (s!"Σ₁-건전성({T})", "Σ₁ 은 Con 으로 부족; 증인으로 직접 확인 가능")
    else if lv.π == 2 then (s!"1-Con({T})", "RFN_Π₂(T) ↔ 1-Con(T)")
    else (s!"건전성({T})", s!"{lv.label}: 고차 반사")

/-- M 층 JSON. `badge`, `axioms` 는 Basic 이 넘긴다.
    M2 는 "이 증명이 실제로 쓰는 귀납" 의 강도이므로 정리 자체의 최소 이론에 대한 **상한**이다. -/
def buildMeta (target : Name) (locals : Array Name) (badge : String) (axs : Array Name) :
    MetaM Json := do
  let ci ← getConstInfo target
  let anJ : Json := match ← classifyA ci.type with
    | some (n, sig) => if n == 0 then Json.null else Json.str s!"{if sig then "Σ" else "Π"}¹{n}"
    | none => Json.null
  let cls ← classify ci.type
  let cap := 20000
  let ((), st) ← (scanClosure (locals.push target) (locals.contains ·) cap).run {}
  let uses := st.uses
  let known := uses.filterMap (·.level)
  let unk := uses.filter (·.level.isNone)
  let n := known.foldl max 0
  let exp := n == 0 && st.usesPow
  let T := if known.isEmpty && !st.usesPow then "IΔ₀"
           else if exp then "EA (IΔ₀ + exp)" else theoryOf n
  let ord := if exp then "ω^3" else if known.isEmpty then "—" else ordinalOf n
  let sound := unk.isEmpty && st.wf.isEmpty && st.otherRec.isEmpty
  let (need, why) := reflectionNeed cls T
  let clsLabel := (cls.map Lv.label).getD "비산술"
  -- 강도를 결정한 귀납: 최고 수준 + 수준 미상, 로컬 우선
  let top := uses.filter (fun u => u.level == some n || u.level.isNone)
  let shown := (top.filter (·.isLocal) ++ top.filter (!·.isLocal) ++
                uses.filter (fun u => u.isLocal && u.level != some n && u.level.isSome)).toList.take 24
  let chain : List (List String) :=
    [ [s!"{need} ∧ □_T φ", "φ", why] ] ++
    (if n ≥ 1 then [[s!"PRA + TI({ord})", s!"Con({theoryOf n})", "서수 분석"]] else []) ++
    [ ["PRA + TI(ε₀)", "Con(PA)", "Gentzen 1936"],
      ["ZFC + ω 개의 도달불가능 기수", "Con(Lean)", "Carneiro 2019"] ]
  let names (s : NameSet) (k : Nat := 6) : String :=
    ", ".intercalate ((s.toList.take k).map toString) ++ (if s.size > k then " …" else "")
  let caveats : List String :=
    [s!"M2 는 이 증명이 쓰는 귀납의 상한 (정리 자체의 최소 이론 ≤ {T})",
     s!"훑은 정리 {st.thms}개 (라이브러리 포함), ℕ 귀납 {uses.size}건, 공리 취급 {st.exempted}개"] ++
    (if st.thms ≥ cap then [s!"탐색 상한 {cap} 도달 → 결과 불완전"] else []) ++
    (if unk.isEmpty then [] else
      [s!"비산술 동기 {unk.size}건 (예: {(unk.toList.take 2).map (·.decl)}) → 수준 미상"]) ++
    (if st.wf.isEmpty then [] else [s!"WellFounded 재귀 {st.wf.size}건: {names st.wf}"]) ++
    (if st.otherRec.isEmpty then [] else [s!"ℕ 밖 귀납자: {names st.otherRec}"]) ++
    (let k := (uses.filter (·.cls.contains '†')).size
     if k == 0 then [] else [s!"† 매개 구조 위 등식 {k}건: 모노이드·환 등 일반 구조의 정리. 이 증명에서 쓰이는 ℕ/ℤ 에 대입했을 때의 수준"]) ++
    (let k := (uses.filter (·.cls.contains '‡')).size
     if k == 0 then [] else [s!"‡ 도식 {k}건: 매개 술어 P 는 원자로 셈 → 실제 수준 = 대입되는 P 의 수준 (조건부)"]) ++
    ["ℤ·ℚ·List·곱 위 양화와 ℕ 밖 귀납은 ℕ 부호화로 같은 층에 둠 (ℕ 밖 귀납은 최소 Σ₁); omega 내부 정리는 공리 취급"] ++
    (if cls.isNone then ["진술이 산술 위계 밖 → M3 는 커널 무모순으로 후퇴"] else [])
  let Tshow := if sound then T else T ++ " (미상 항목 있음)"
  return Json.mkObj [
    ("class", Json.str clsLabel),
    ("analytic", anJ),
    ("min_theory", Json.str Tshow),
    ("ordinal", Json.str ord),
    ("inductions", toJson shown),
    ("scan", Json.mkObj [("theorems", toJson st.thms), ("nat_inductions", toJson uses.size),
                         ("max_level", toJson n), ("unknown_level", toJson unk.size), ("exempted", toJson st.exempted),
                         ("wf", toJson st.wf.size), ("other_rec", toJson st.otherRec.size),
                         ("uses_pow", toJson st.usesPow)]),
    ("chain", toJson chain),
    ("walls", toJson ["T ⊬ Con(T)   ⇐ GL ⊢ ◇⊤ → ¬□◇⊤", "T ⊢ □φ → φ ⟺ T ⊢ φ   (Löb)"]),
    ("vector", Json.str ("⟨" ++ clsLabel ++ ", " ++ Tshow ++ ", " ++ ord ++ ", " ++ badge ++ ", {" ++
                         ", ".intercalate (axs.toList.map toString) ++ "}⟩")),
    ("caveats", toJson caveats)]

end Lean2SPN
