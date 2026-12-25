# M6 — Lean narrow spike: drop elaboration / drop flags

- **Ngày**: 2026-12-24
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Loki**: `c729d7f` + working tree M2–M6 (chưa commit)
- **Dụng cụ**: Lean 4.37.1 (`lean --version`, x86_64-w64-windows-gnu), core
  Lean (không mathlib, không Lake dependency)
- **Mã model**: `lean/M6DropElaboration.lean` — **491 dòng** (giới hạn ~2.000)
- **README scope + not modeled**: `lean/README.md`
- **Test**: `research/test_m6.py` — **7 test OK**
- **Phạm vi**: chỉ thêm file trong repo Loki; không sửa Vyn hoặc Iris.
- **Trạng thái**: **M6 đạt cổng ra** — một luật hẹp được model và chứng minh,
  có danh sách `not modeled` tường minh; **không** tuyên bố chứng minh toàn bộ
  mô hình an toàn của Loki/Vyn.

## 1. Luật hẹp được chọn (PLAN §5)

Chọn **drop elaboration / drop flags** (phương án ưu tiên trong PLAN §5), đúng
một luật của M2, không gồm các phần còn lại của pipeline:

- Một scope từ vựng, các owned place độc lập (`Var := Nat`).
- Ngôn ngữ câu lệnh hẹp: `skip`, `move v`, `drop v`, `seq s1 s2`,
  `ite s1 s2` (nhánh hai lối trừu tượng, không phải CFG đầy đủ).
- Trạng thái trừu tượng theo place: `knownInit`, `maybeInit`, `knownUninit`.
  `execStatic`:
  - move/drop chỉ chấp nhận khi place `knownInit` trên mọi đường;
  - nhánh trộn pointwise: `knownInit ∧ knownInit = knownInit`,
    `knownUninit ∧ knownUninit = knownUninit`, còn lại `maybeInit`.
- Runtime: `avail : Var → Bool`, `moved`/`dropped : Var → Nat`; quan hệ `Run`
  chỉ cho move/drop khi place đang `avail = true`, sau đó xoá `avail` và tăng
  bộ đếm tương ứng; `ite` chọn một nhánh.
- Drop plan lúc thoát scope: `knownInit → always`, `maybeInit → maybe` (drop
  có điều kiện theo drop flag / `avail` runtime), `knownUninit → none`.
- Epilogue: xoá toàn bộ `avail`, thực hiện drop theo plan, giữ nguyên bộ đếm.

Mô hình này khớp ngữ nghĩa drop elaboration của M2
(`research/m2-lifecycle.md`) và hai ca nhánh trong fixture
`fixtures/lifecycle/drop_branch_if.loki`,
`fixtures/lifecycle/drop_flag_after_move.loki`.

## 2. Định lý bảo toàn và các bổ trợ

File Lean chứng minh không `sorry`, không thêm `axiom`; `#print axioms` chỉ ra
các axiom chuẩn của Lean:

| Định lý | Nội dung |
|---|---|
| `mergeAbs_left`, `mergeAbs_right` | Trộn nhánh giữ được bảo đảm của một trong hai nhánh. |
| `mergeEnv_sound_left`, `mergeEnv_sound_right` | Môi trường trộn vẫn sound với trạng thái runtime khớp một nhánh. |
| `stepVar_sound` | Sau move/drop đã qua kiểm, trạng thái trừu tượng hậu vẫn sound. |
| `checked_run_sound` | Nếu `execStatic` chấp nhận, mọi đường chạy giữ bất biến abstract-sound. |
| `dropPlan_matches_avail` | Dưới soundness, drop flag của plan bằng `avail` runtime theo từng place. |
| `epilogue_drop_safe` | Drop có điều kiện không bao giờ bắn vào place đã không còn `avail`. |
| `epilogue_avail_false` | Sau epilogue không place nào của scope còn `avail`. |
| `run_balanced` | Mỗi bước chạy bảo toàn `avail + moved + dropped` theo từng place. |
| `epilogue_balanced` | Epilogue bảo toàn bất biến bảo toàn đó. |
| `epilogue_accounts_exactly_once` | Sau epilogue, `moved + dropped` bằng số giá trị sở hữu ban đầu. |
| **`dropElaboration_sound`** | **Định lý bảo toàn chính**: với statement được `execStatic` chấp nhận từ trạng thái khởi đầu (mọi place `avail`, bộ đếm 0), mọi đường chạy: (1) hậu trạng thái khớp abstract state; (2) epilogue xoá hết `avail`; (3) drop có điều kiện chỉ bắn khi còn `avail`; (4) mỗi place ban đầu được move hoặc drop **đúng một lần** (never both). |

Hai `example` kiểm tra trực tiếp ca M2: `ite (move 0) skip` cho place `0` là
`maybeInit` (drop `maybe`); chuỗi mà cả hai nhánh move place `0` rồi move place
`1` cho cả hai là `knownUninit` (drop `none`), place khác vẫn `knownInit`
(drop `always`).

`#print axioms` thực tế:

```text
'Loki.M6.dropElaboration_sound' depends on axioms: [propext, Classical.choice, Quot.sound]
'Loki.M6.epilogue_drop_safe' depends on axioms: [propext]
'Loki.M6.epilogue_accounts_exactly_once' depends on axioms: [propext, Classical.choice, Quot.sound]
```

Không có `sorryAx`. Các axiom trên là axiom nền của Lean 4 core, không phải
giả định thêm của model.

## 3. Danh sách `not modeled` (bắt buộc, đầy đủ trong `lean/README.md`)

Không được suy ra từ M6 bất kỳ điều nào sau đây:

- loops/back-edge/CFG fixpoint; nhánh chỉ là một `ite` hai lối trừu tượng;
- tái khởi tạo sau move / gán lại sau drop;
- partial move (field, index, slice, place path lồng nhau), field-disjoint
  (`a.x`/`a.y`), drop giá trị đã move một phần;
- borrow/loan/exclusivity/NLL/liveness/lifetime/outlives (M3) và xung đột
  borrow với drop elaboration;
- scope lồng nhau, return sớm, `break`/`continue`, exit bất thường, thứ tự drop
  giữa nhiều biến (model cho các place độc lập);
- ngữ nghĩa destructor, ABI `drop()`, side effect, panic/trap, tương tác trap
  runtime M5;
- `unsafe`/`unverified`, pin/relocation, `T&&`/move declaration, contract vòng
  đời;
- contracts (`requires`/`ensures`/`invariant`), static proof, Liskov (M4);
- generic, OOP dispatch, method/`this`, lời gọi hàm, điều khiển ngoài câu lệnh
  đã model;
- cú pháp/type-check Vyn, HIR/CFG, lowering Python→C++17 M5 và harness;
- bất kỳ tuyên bố nào về toàn bộ mô hình an toàn Loki, Vyn 0.7.0, hay
  codegen/LLVM sản xuất.

## 4. Kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `lean lean/M6DropElaboration.lean` | exit 0; 491 dòng; in `#print axioms` không có `sorryAx` |
| `python research/test_m6.py` | **7/7 test OK** (line budget, theorem names, not-modeled list, no `sorry`/`axiom`, Lean compile + axioms) |

`research/test_m6.py` kiểm tra: file + README tồn tại; ≤ 2.000 dòng Lean;
không có `sorry`/`admit`/khai báo `axiom` mới; đủ định lý chính và `#print
axioms`; README có mục "Explicitly not modeled" với các từ khoá chính; hai ca
nhánh M2 có trong ví dụ; khi `lean` có trên `PATH` thì biên dịch exit 0, không
`error`, không `sorryAx`.

## 5. Hạn chế và bước tiếp

- Model cố ý nhỏ: place là biến độc lập, không có place path, không có loop,
  không có thứ tự drop. Vì vậy định lý chỉ nói về luật drop elaboration hẹp đã
  chọn, không phải về toàn bộ vòng đời M2 hay toàn bộ Loki.
- Không có `sorry`/time-box vượt; 491 dòng << ~2.000 dòng.
- Bước tiếp theo: **M7** — `SPEC-DELTA.md` cuối, fixture đề xuất, kiểm cú
  pháp Vyn bằng `research/vyn_front.py`; giữ nguyên M2–M5 và không sửa Vyn/Iris.
