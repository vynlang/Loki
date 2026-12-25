/-!
M6 Lean narrow spike: drop elaboration / drop flags.

This file models *one* narrow rule from Loki M2: static move-state per owned
local place, branch merge (`always` / `maybe` / `none` drop plan), and the
runtime drop-flag epilogue at scope exit.  It proves the conservation theorem:

* an accepted statement never moves or drops a place that is not definitely
  initialized on all paths;
* under the abstract-state soundness invariant, a conditional epilogue drop is
  performed exactly when the place is still initialized at runtime;
* each initially initialized place is moved or dropped at most once, and after
  the epilogue is accounted for exactly once (`avail + moved + dropped`).

Deliberately NOT modeled (see `lean/README.md`):
loops/back-edges, reinitialization after move, field/index partial moves,
borrow conflicts, nested lexical scopes, `drop()` ABI/destructor effects,
lifetimes/contracts, and the rest of the Vyn language.
-/

namespace Loki.M6

abbrev Var := Nat

/-- Static move-state of one owned place on all paths. -/
inductive Abs where
  | knownInit
  | maybeInit
  | knownUninit
  deriving DecidableEq, Repr

/-- Static abstract environment: one state per variable. -/
abbrev AbsEnv := Var → Abs

/-- Runtime state of one narrow scope. -/
structure RState where
  avail : Var → Bool
  moved : Var → Nat
  dropped : Var → Nat

/-- The narrow statement language: skip, explicit move, explicit drop,
sequential composition, and an abstract two-way branch. -/
inductive Stmt where
  | skip
  | move (v : Var)
  | drop (v : Var)
  | seq (s1 s2 : Stmt)
  | ite (s1 s2 : Stmt)

def setAbs (env : AbsEnv) (v : Var) (a : Abs) : AbsEnv :=
  fun x => if x = v then a else env x

def stepVar (env : AbsEnv) (v : Var) : Option AbsEnv :=
  match env v with
  | Abs.knownInit => some (setAbs env v Abs.knownUninit)
  | Abs.maybeInit => none
  | Abs.knownUninit => none

def mergeAbs : Abs → Abs → Abs
  | Abs.knownInit, Abs.knownInit => Abs.knownInit
  | Abs.knownUninit, Abs.knownUninit => Abs.knownUninit
  | _, _ => Abs.maybeInit

def mergeEnv (a b : AbsEnv) : AbsEnv :=
  fun v => mergeAbs (a v) (b v)

/-- Static transfer for the narrow statement language.  `none` is a checker
diagnostic (use/move/drop of a place not definitely initialized). -/
def execStatic (s : Stmt) (env : AbsEnv) : Option AbsEnv :=
  match s with
  | Stmt.skip => some env
  | Stmt.move v => stepVar env v
  | Stmt.drop v => stepVar env v
  | Stmt.seq s1 s2 =>
      match execStatic s1 env with
      | none => none
      | some env1 => execStatic s2 env1
  | Stmt.ite s1 s2 =>
      match execStatic s1 env, execStatic s2 env with
      | some e1, some e2 => some (mergeEnv e1 e2)
      | _, _ => none

def initAll : AbsEnv := fun _ => Abs.knownInit

def checkStmt (s : Stmt) : Bool := (execStatic s initAll).isSome

/-- Whether the static state guarantees an initialized place on this path. -/
def AbsMatches (a : Abs) (available : Bool) : Prop :=
  match a with
  | Abs.knownInit => available = true
  | Abs.maybeInit => True
  | Abs.knownUninit => available = false

/-- Abstract-state soundness invariant. -/
def AbsSound (env : AbsEnv) (st : RState) : Prop :=
  ∀ v, AbsMatches (env v) (st.avail v)

theorem mergeAbs_left (a b : Abs) (x : Bool) :
    AbsMatches a x → AbsMatches (mergeAbs a b) x := by
  cases a with
  | knownInit =>
      intro h
      cases b with
      | knownInit => simpa [mergeAbs, AbsMatches] using h
      | maybeInit => trivial
      | knownUninit => trivial
  | maybeInit => intro _; trivial
  | knownUninit =>
      intro h
      cases b with
      | knownInit => trivial
      | maybeInit => trivial
      | knownUninit => simpa [mergeAbs, AbsMatches] using h

theorem mergeAbs_right (a b : Abs) (x : Bool) :
    AbsMatches b x → AbsMatches (mergeAbs a b) x := by
  cases a with
  | knownInit =>
      intro h
      cases b with
      | knownInit => simpa [mergeAbs, AbsMatches] using h
      | maybeInit => trivial
      | knownUninit => trivial
  | maybeInit => intro _; trivial
  | knownUninit =>
      intro h
      cases b with
      | knownInit => trivial
      | maybeInit => trivial
      | knownUninit => simpa [mergeAbs, AbsMatches] using h

theorem mergeEnv_sound_left (a b : AbsEnv) (st : RState)
    (hs : AbsSound a st) : AbsSound (mergeEnv a b) st := by
  intro v
  exact mergeAbs_left (a v) (b v) (st.avail v) (hs v)

theorem mergeEnv_sound_right (a b : AbsEnv) (st : RState)
    (hs : AbsSound b st) : AbsSound (mergeEnv a b) st := by
  intro v
  exact mergeAbs_right (a v) (b v) (st.avail v) (hs v)

theorem stepVar_knownInit (env : AbsEnv) (v : Var) (env' : AbsEnv)
    (h : stepVar env v = some env') : env v = Abs.knownInit := by
  unfold stepVar at h
  cases hv : env v with
  | knownInit => rfl
  | maybeInit => simp [hv] at h
  | knownUninit => simp [hv] at h

theorem stepVar_eq (env : AbsEnv) (v : Var) (env' : AbsEnv)
    (h : stepVar env v = some env') :
    env' = setAbs env v Abs.knownUninit := by
  unfold stepVar at h
  cases hv : env v with
  | knownInit => simp [hv] at h; exact h.symm
  | maybeInit => simp [hv] at h
  | knownUninit => simp [hv] at h

def setAvail (st : RState) (v : Var) (b : Bool) : RState :=
  { st with avail := fun x => if x = v then b else st.avail x }

def incMoved (st : RState) (v : Var) : RState :=
  { st with moved := fun x => if x = v then st.moved x + 1 else st.moved x }

def incDropped (st : RState) (v : Var) : RState :=
  { st with dropped := fun x => if x = v then st.dropped x + 1 else st.dropped x }

def doMove (st : RState) (v : Var) : RState :=
  setAvail (incMoved st v) v false

def doDrop (st : RState) (v : Var) : RState :=
  setAvail (incDropped st v) v false

theorem avail_doMove (st : RState) (v : Var) :
    (doMove st v).avail = fun x => if x = v then false else st.avail x := by
  rfl

theorem avail_doDrop (st : RState) (v : Var) :
    (doDrop st v).avail = fun x => if x = v then false else st.avail x := by
  rfl

theorem stepVar_sound (env : AbsEnv) (v : Var) (env' : AbsEnv)
    (hstep : stepVar env v = some env') (st : RState)
    (hs : AbsSound env st) :
    AbsSound env' (setAvail st v false) := by
  have heq := stepVar_eq env v env' hstep
  subst env'
  intro x
  by_cases hx : x = v
  · subst hx
    simp [setAbs, setAvail, AbsMatches]
  · simpa [setAbs, setAvail, hx] using hs x

/-- Runtime execution relation; an `ite` chooses either branch. -/
inductive Run : Stmt → RState → RState → Prop where
  | skip (st : RState) : Run Stmt.skip st st
  | move (v : Var) (st : RState) (h : st.avail v = true) :
      Run (Stmt.move v) st (doMove st v)
  | drop (v : Var) (st : RState) (h : st.avail v = true) :
      Run (Stmt.drop v) st (doDrop st v)
  | seq {s1 s2 : Stmt} {st st1 st2 : RState} :
      Run s1 st st1 → Run s2 st1 st2 → Run (Stmt.seq s1 s2) st st2
  | iteLeft {s1 s2 : Stmt} {st st' : RState} :
      Run s1 st st' → Run (Stmt.ite s1 s2) st st'
  | iteRight {s1 s2 : Stmt} {st st' : RState} :
      Run s2 st st' → Run (Stmt.ite s1 s2) st st'

theorem doMove_avail_eq_set (st : RState) (v : Var) :
    (doMove st v).avail = (setAvail st v false).avail := by
  rfl

theorem doDrop_avail_eq_set (st : RState) (v : Var) :
    (doDrop st v).avail = (setAvail st v false).avail := by
  rfl

theorem execStatic_seq {s1 s2 : Stmt} {env env' : AbsEnv}
    (h : execStatic (Stmt.seq s1 s2) env = some env') :
    ∃ env1, execStatic s1 env = some env1 ∧ execStatic s2 env1 = some env' := by
  simp [execStatic] at h
  cases h1 : execStatic s1 env with
  | none => simp [h1] at h
  | some env1 =>
      simp [h1] at h
      exact ⟨env1, rfl, h⟩

theorem execStatic_ite {s1 s2 : Stmt} {env env' : AbsEnv}
    (h : execStatic (Stmt.ite s1 s2) env = some env') :
    ∃ e1 e2, execStatic s1 env = some e1 ∧ execStatic s2 env = some e2 ∧
      env' = mergeEnv e1 e2 := by
  simp [execStatic] at h
  cases h1 : execStatic s1 env with
  | none => simp [h1] at h
  | some e1 =>
      cases h2 : execStatic s2 env with
      | none => simp [h1, h2] at h
      | some e2 =>
          simp [h1, h2] at h
          exact ⟨e1, e2, rfl, rfl, h.symm⟩

/-- Static soundness: if the abstract checker accepts a statement, executing
it never moves/drops an unavailable place and the result still matches the
abstract post-state. -/
theorem checked_run_sound (s : Stmt) (env env' : AbsEnv) (st st' : RState)
    (hstatic : execStatic s env = some env')
    (hrun : Run s st st')
    (hs : AbsSound env st) :
    AbsSound env' st' := by
  induction hrun generalizing env env' with
  | skip st =>
      simp [execStatic] at hstatic
      subst env'
      exact hs
  | move v st h =>
      simp [execStatic] at hstatic
      intro x
      rw [doMove_avail_eq_set]
      exact stepVar_sound env v env' hstatic st hs x
  | drop v st h =>
      simp [execStatic] at hstatic
      intro x
      rw [doDrop_avail_eq_set]
      exact stepVar_sound env v env' hstatic st hs x
  | seq h1 h2 ih1 ih2 =>
      obtain ⟨env1, h1s, h2s⟩ := execStatic_seq hstatic
      exact ih2 env1 env' h2s (ih1 env env1 h1s hs)
  | iteLeft h ih =>
      obtain ⟨e1, e2, h1s, h2s, hEq⟩ := execStatic_ite hstatic
      have hs1 := ih env e1 h1s hs
      rw [hEq]
      exact mergeEnv_sound_left e1 e2 _ hs1
  | iteRight h ih =>
      obtain ⟨e1, e2, h1s, h2s, hEq⟩ := execStatic_ite hstatic
      have hs2 := ih env e2 h2s hs
      rw [hEq]
      exact mergeEnv_sound_right e1 e2 _ hs2

/-- Drop plan for a scope exit, mirroring M2's `always`/`maybe`/`none`. -/
inductive DropMode where
  | always
  | maybe
  | none
  deriving DecidableEq, Repr

def dropPlan (env : AbsEnv) : Var → DropMode :=
  fun v =>
    match env v with
    | Abs.knownInit => DropMode.always
    | Abs.maybeInit => DropMode.maybe
    | Abs.knownUninit => DropMode.none

def shouldDrop (mode : DropMode) (avail : Bool) : Bool :=
  match mode with
  | DropMode.always => true
  | DropMode.maybe => avail
  | DropMode.none => false

/-- Under abstract-state soundness, the elaborated drop flag agrees with the
runtime availability bit: no unconditional drop of a possibly-moved place, no
missed drop of a still-initialized place. -/
theorem dropPlan_matches_avail (env : AbsEnv) (st : RState)
    (hs : AbsSound env st) (v : Var) :
    shouldDrop (dropPlan env v) (st.avail v) = st.avail v := by
  unfold dropPlan shouldDrop
  cases hv : env v with
  | knownInit =>
      have ha : st.avail v = true := by
        simpa [hv, AbsMatches] using hs v
      simp [ha]
  | maybeInit => rfl
  | knownUninit =>
      have ha : st.avail v = false := by
        simpa [hv, AbsMatches] using hs v
      simp [ha]

/-- Runtime epilogue: scope-exit drops according to the static drop plan. -/
def epilogue (env : AbsEnv) (st : RState) : RState :=
  { avail := fun _ => false
    moved := st.moved
    dropped := fun v =>
      st.dropped v + (if shouldDrop (dropPlan env v) (st.avail v) then 1 else 0) }

/-- Epilogue safety: every conditionally emitted drop fires only for a place
that is still available at runtime. -/
theorem epilogue_drop_safe (env : AbsEnv) (st : RState)
    (hs : AbsSound env st) (v : Var) :
    shouldDrop (dropPlan env v) (st.avail v) = true → st.avail v = true := by
  intro h
  have hmatch := dropPlan_matches_avail env st hs v
  rw [hmatch] at h
  exact h

/-- After the epilogue no place owned by this scope remains available. -/
theorem epilogue_avail_false (env : AbsEnv) (st : RState) (v : Var) :
    (epilogue env st).avail v = false := rfl

/-- Conservation invariant across any accepted run: availability plus event
counters is constant for each variable. -/
def Balanced (s0 s1 : RState) : Prop :=
  ∀ v,
    (if s1.avail v then (1 : Nat) else 0) + s1.moved v + s1.dropped v =
    (if s0.avail v then (1 : Nat) else 0) + s0.moved v + s0.dropped v

theorem balanced_refl (st : RState) : Balanced st st := by
  intro v
  rfl

theorem balanced_of_move {st : RState} {v0 : Var} (h : st.avail v0 = true) :
    Balanced st (doMove st v0) := by
  intro v
  unfold doMove incMoved setAvail
  by_cases hv : v = v0
  · subst hv
    simp [h]
    omega
  · simp [hv]

theorem balanced_of_drop {st : RState} {v0 : Var} (h : st.avail v0 = true) :
    Balanced st (doDrop st v0) := by
  intro v
  unfold doDrop incDropped setAvail
  by_cases hv : v = v0
  · subst hv
    simp [h]
    omega
  · simp [hv]

theorem balanced_seq {s0 s1 s2 : RState}
    (h1 : Balanced s0 s1) (h2 : Balanced s1 s2) : Balanced s0 s2 := by
  intro v
  exact (h2 v).trans (h1 v)

theorem run_balanced (s : Stmt) (st st' : RState) (hrun : Run s st st') :
    Balanced st st' := by
  induction hrun with
  | skip st => exact balanced_refl st
  | move v st h => exact balanced_of_move h
  | drop v st h => exact balanced_of_drop h
  | seq h1 h2 ih1 ih2 => exact balanced_seq ih1 ih2
  | iteLeft h ih => exact ih
  | iteRight h ih => exact ih

theorem epilogue_moved (env : AbsEnv) (st : RState) (v : Var) :
    (epilogue env st).moved v = st.moved v := rfl

theorem epilogue_dropped (env : AbsEnv) (st : RState) (v : Var) :
    (epilogue env st).dropped v =
      st.dropped v + (if shouldDrop (dropPlan env v) (st.avail v) then (1 : Nat) else 0) :=
  rfl

/-- Epilogue preserves the balance invariant. -/
theorem epilogue_balanced (env : AbsEnv) (st : RState)
    (hs : AbsSound env st) :
    Balanced st (epilogue env st) := by
  intro v
  have hmatch := dropPlan_matches_avail env st hs v
  have havail := epilogue_avail_false env st v
  have hmoved := epilogue_moved env st v
  have hdrop := epilogue_dropped env st v
  rw [havail, hmoved, hdrop, hmatch]
  cases ha : st.avail v with
  | false => simp
  | true =>
      simp
      omega

/-- After the epilogue, moved + dropped equals the starting owned-value count
(availability plus prior counters); no value is left dangling in the scope. -/
theorem epilogue_accounts_exactly_once (env : AbsEnv) (s0 st : RState)
    (hs : AbsSound env st) (hb : Balanced s0 st) (v : Var) :
    (epilogue env st).moved v + (epilogue env st).dropped v =
      (if s0.avail v then (1 : Nat) else 0) + s0.moved v + s0.dropped v := by
  have hv := (epilogue_balanced env st hs) v
  have hfalse := epilogue_avail_false env st v
  simp [hfalse] at hv
  exact hv.trans (hb v)

/-- The main M6 theorem: for any statement accepted by the narrow static
checker and any path execution from an initially initialized state, after
elaboration:
1. no scope-owned place remains available;
2. no conditional drop fires on an unavailable place;
3. every initially-owned value is accounted for exactly once (moved once or
   dropped once; never both). -/
theorem dropElaboration_sound (s : Stmt) (env' : AbsEnv)
    (st0 st1 : RState)
    (hstatic : execStatic s initAll = some env')
    (hrun : Run s st0 st1)
    (hinit : ∀ v, st0.avail v = true)
    (hzeroM : ∀ v, st0.moved v = 0)
    (hzeroD : ∀ v, st0.dropped v = 0) :
    AbsSound env' st1 ∧
    (∀ v, (epilogue env' st1).avail v = false) ∧
    (∀ v, shouldDrop (dropPlan env' v) (st1.avail v) = true →
      st1.avail v = true) ∧
    (∀ v, (epilogue env' st1).moved v + (epilogue env' st1).dropped v =
      (if st0.avail v then (1 : Nat) else 0)) := by
  have hinitSound : AbsSound initAll st0 := by
    intro v
    simp [initAll, AbsMatches, hinit v]
  have hsound : AbsSound env' st1 :=
    checked_run_sound s initAll env' st0 st1 hstatic hrun hinitSound
  have hbal0 : Balanced st0 st1 := run_balanced s st0 st1 hrun
  have hbalE : Balanced st1 (epilogue env' st1) := epilogue_balanced env' st1 hsound
  refine ⟨hsound, ?_, ?_, ?_⟩
  · intro v
    exact epilogue_avail_false env' st1 v
  · intro v
    exact epilogue_drop_safe env' st1 hsound v
  · intro v
    have hE := hbalE v
    have hfalse := epilogue_avail_false env' st1 v
    simp [hfalse] at hE
    have hb := hbal0 v
    simp [hzeroM v, hzeroD v] at hb
    exact hE.trans hb

/-- A small elaborated example matching M2 `drop_branch_if`: a variable moved
in one branch is `maybeInit`, hence gets a conditional (`maybe`) drop flag;
a variable moved in both branches is `knownUninit`, hence `none`; an untouched
variable is `knownInit`, hence `always`. -/
example : execStatic (Stmt.ite (Stmt.move 0) Stmt.skip) initAll =
    some (fun v => if v = 0 then Abs.maybeInit else Abs.knownInit) := by
  simp [execStatic, stepVar, initAll]
  congr 1
  funext v
  by_cases hv : v = 0
  · simp [hv, mergeEnv, mergeAbs, setAbs, initAll]
  · simp [hv, mergeEnv, mergeAbs, setAbs, initAll]

example : execStatic (Stmt.seq (Stmt.ite (Stmt.move 0) (Stmt.move 0))
      (Stmt.move 1)) initAll = some
    (fun v =>
      if v = 0 then Abs.knownUninit
      else if v = 1 then Abs.knownUninit
      else Abs.knownInit) := by
  have hne : (1 : Nat) ≠ 0 := by decide
  simp only [execStatic, stepVar, mergeEnv, mergeAbs, setAbs, initAll]
  simp only [ite_eq_right hne]
  congr 1
  funext v
  by_cases h0 : v = 0
  · simp [h0, mergeEnv, mergeAbs, setAbs]
  · by_cases h1 : v = 1
    · simp [h1, setAbs]
    · simp [h0, h1, mergeEnv, mergeAbs, setAbs, initAll]

#print axioms dropElaboration_sound
#print axioms epilogue_drop_safe
#print axioms epilogue_accounts_exactly_once

end Loki.M6
