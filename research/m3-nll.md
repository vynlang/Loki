# M3 - NLL-lite trên CFG, loan/region theo place, invalidating action, `L0140` tối thiểu

- **Ngày**: 2026-12-24
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Loki**: `c729d7f` + working tree M2/M3 (chưa commit)
- **Dụng cụ**: `research/heimdall_l1.py` SHA-256
  `6bbb4c0ab57deb2675abd42de7d381b1b1464014a4e12c9ece473c7d61c68c54`;
  `research/test_m3.py`, `research/measure_borrow.py`, `research/run_fixtures.py`
- **Phạm vi**: chỉ thêm/sửa file trong repo Loki; không sửa Vyn hay Iris.
- **Trạng thái**: M3 đạt cổng ra — 28 fixture NLL mới (tổng 51/51 fixture PASS),
  `D = 16/16 = 1.00` trên tập bug borrow/lifetime phân loại được, 8 ca NLL hợp lệ
  được chấp nhận (yêu cầu ≥ 3), `test_m3.py` 42 test OK, M1/M2 không hồi quy
  (70 test cũ + 51 fixture + `S = 0.70` + M2 `D = 1.00`).

## 1. Định nghĩa "xong" của M3 (PLAN §5)

> **NLL-lite trên CFG + loan/region**: liveness ngược trên CFG; loan theo place;
> invalidating action; reborrow; lifetime params/outlives/free-region mức tối
> thiểu; diagnostics B/A/U; variance ghi rõ `not modeled`.

Điều kiện ra: fixture nhánh `if`/`for` bắt use-after-move/borrow conflict đúng;
`D = 1.00` trên tập borrow phân loại được; 3 ca NLL hợp lệ được chấp nhận; không
hồi quy M1/M2. Kill fallback: nếu point-set vượt ngân sách hoặc `D < 1.00` thì
giữ bảo thủ lexical, ghi giới hạn vào spec delta, không tuyên bố "đã NLL".
**Kill fallback không kích hoạt**: cả `D = 1.00`, các ca NLL hợp lệ đều được
chấp nhận, và M1/M2 giữ nguyên.

## 2. Luật đã hiện thực

### 2.1. CFG và liveness ngược của reference local

- `CFG` (statement-level) có node `entry`, `exit`, node câu lệnh với `use`
  (tập `refkey` được đọc tại câu lệnh), `def` (tập `refkey` được khai báo),
  `succ`. Liveness được tính bằng fixed point ngược:
  `live_in = use ∪ (live_out \ def)`, `live_out = ⋃ live_in(succ)`.
- Mỗi reference local có một `refkey` duy nhất trong lần check; `vardecl` của
  reference là `def`, mỗi lần đọc biến reference trong biểu thức là `use`.
- `if`/`else` tạo nhánh rồi gộp tại join; `loop` (`while`/`for`) có back-edge
  về header nên reference dùng trong thân vòng lặp vẫn live ở đầu vòng kế tiếp;
  reference chỉ dùng sau vòng lặp cũng vẫn live tại `move` trong thân vòng lặp.
- **Loan hoạt động** tại một điểm = loan của `param`/`this` (luôn hoạt động
  suốt thân hàm) cộng loan của reference local có `refkey` nằm trong `live_in`
  của node hiện tại.
- **Fallback bảo thủ giữ tương thích M1/M2**: reference local không được dùng
  ở đâu được gắn một `use` tổng hợp tại điểm rời scope khai báo, nên loan của
  nó vẫn sống tới hết scope như hành vi lexical cũ. Nhờ vậy các fixture M1/M2
  như `alias_field`, `this_alias_mut_method`, `move_borrowed` giữ nguyên vị trí
  chẩn đoán; NLL chỉ giải phóng loan khi reference đã có điểm dùng cuối rõ ràng.
- **Giới hạn đã biết (lab)**: liveness là statement-level, chưa tách point bên
  trong biểu thức; `for` header (`init`/`cond`/`update`) hiện được bỏ qua bởi
  parser nên effect của nó không được mô hình; thân `for` vẫn mô hình back-edge
  và mang trạng thái move sang vòng kế tiếp.

### 2.2. Loan theo place, reborrow và invalidating action

Conflict xét trên các loan **đang hoạt động**, dùng `overlaps()` của place:

| Sự kiện tại điểm hiện tại | Điều kiện báo lỗi | Mã |
|---|---|---|
| Đọc place (`int32 y = n.v`) | có loan mutable đang hoạt động chồng lấn | `L0120` |
| Ghi/khởi tạo lại place (`n = make()`) | có bất kỳ loan đang hoạt động nào chồng lấn (shared hoặc mutable) | `L0120` |
| `move(p)` / `drop(p)` | có loan đang hoạt động chồng lấn | `L0120` |
| Tạo borrow mới / reborrow receiver | xung đột exclusivity với loan đang hoạt động | `L0120` |

- **Self-access**: nếu loan là của `param`/`this` và root của place trùng root
  của loan, đọc được phép; ghi chỉ được phép khi loan mutable (nên ghi qua
  `const T&`/`const` method vẫn thành conflict).
- **Khai báo reference** (`T& r = init`): bản thân initializer không bị kiểm
  read-conflict như một hành động xâm phạm; conflict của loan mới được báo tại
  câu lệnh khai báo bởi `add_loan` để giữ đúng vị trí M1 (ví dụ `alias_field`
  báo `9:5`).
- **Reborrow**: field-disjoint vẫn được phép; reborrow receiver qua method vẫn
  dùng luật `_loan_conflict` của M1 nhưng chỉ xét loan đang hoạt động. Không
  thêm hệ reborrow cha/con đầy đủ (xem §6).

### 2.3. Vòng lặp và trạng thái move mang theo vòng (loop-carried)

- Trạng thái lifecycle của M2 (`any`/`all`) được gộp giữa đầu và cuối thân
  vòng lặp như trước.
- M3 bổ sung lượt kiểm tra carry-state: sau khi walk thân vòng lặp một lượt,
  thân được walk lại từ trạng thái gộp `merge([trước, sau thân])` (mô phỏng
  back-edge) và chỉ giữ các chẩn đoán **“use of moved/partially moved”** mới.
  Nhờ vậy `for (...) { int32 x = n.v; move(n); }` báo `L0101` tại lần đọc
  `n.v` (vòng thứ hai), còn báo cáo double-move trong cùng thân không bị nhân
  đôi và `while (c) { move(n); } use(n);` vẫn chỉ cho một chẩn đoán như M2.

### 2.4. Lifetime params, outlives, free-region mức tối thiểu; `L0140`

Cú pháp được parser nhận (theo kiểu Vyn native):

```vyn
lifetime<$a, $b where $a: $b>
const int32& $b get(const int32& $a x, const int32& $b y) { return x; }
```

- Lifecycle clause trước function/method: danh sách tham số lifetime, tùy chọn
  `where $a: $b, ...`; `$a` là hậu tố trên kiểu reference (`const int32& $a`).
  Hàm cũng nhận tiền tố `fn` tùy chọn.
- **`L0140` tối thiểu** cho `return` của hàm trả reference:
  - nguồn là local giá trị, hoặc alias một cấp tới local giá trị → **dangling**
    (báo tại dòng/cột câu lệnh `return`);
  - nguồn là `this`: được phép **receiver elision** khi kiểu trả không ghi
    lifetime tường minh; nếu ghi lifetime tường minh → báo không khớp;
  - nguồn là `param`: cần có return lifetime và param lifetime. Nếu không có
    return lifetime → **ambiguous**; param không có lifetime → **unknown**;
    nếu `src_lt == ret` hoặc có đường đi `src_lt → … → ret` trong đồ thị
    `where` (outlives bắc cầu) → chấp nhận; còn lại → **mismatch**;
  - nguồn là call/unknown (ví dụ `return f(...)`) → bỏ qua (chưa tóm tắt hàm).
- **Free-region** mức tối thiểu: các lifetime còn lại là biến lifetime do người
  viết khai báo; lab chưa suy diễn region tự do hay constraint solver. Các ca
  ngoài các luật trên được xếp vào "not modeled", không báo sai.

### 2.5. Chẩn đoán ba điểm B/A/U

Ghi chú của chẩn đoán borrow (`L0120`) nay chỉ rõ:

- **(B) Borrow** — nơi tạo loan (`B borrow at line:col`, hoặc
  `B previous borrow of 'place' at line:col`);
- **(A) Action** — hành động gây xung đột tại dòng/cột của chẩn đoán;
- **(U) Use** — điểm dùng cuối của reference giữ loan sống (`U last use at
  line:col`), hoặc `U last use at scope end` nếu reference không được dùng,
  hoặc `U last use at function end` cho loan `param`/`this`.

Ví dụ (rút từ test M3):

```text
L0120 @ 5:5: cannot move 'n': place is borrowed
  note: B borrow at 4:5; A action at 5:5; U last use at 6:15
```

`msg` và vị trí chính `line:col` không đổi so với M1/M2; chỉ phần `note` được
làm giàu.

### 2.6. O3 và mã chẩn đoán

| Vùng | Hành vi Heimdall M3 |
|---|---|
| thường | kiểm đầy đủ NLL-lite, invalidating action, `L0140` |
| `unsafe { }` | vẫn chạy đầy đủ các check trên |
| `unverified { }` | chỉ suppress B1 `L0120`; `L0101`, `L0140`, `L0150` vẫn báo |

## 3. Fixture NLL (28 file trong `fixtures/nll/`)

Tất cả có header máy kiểm (`expect`, `expect-error`, `expect-box`, `rules`).

### 3.1. Nhánh `if`/`for` và hành động làm mất hiệu lực (reject)

| Fixture | Box | Chẩn đoán |
|---|---|---|
| `if_move_ref_live_after.loki` | A | `L0120 @ 10:14` |
| `if_join_use_after_move.loki` | A | `L0101 @ 12:9` |
| `for_move_ref_live.loki` | A | `L0120 @ 12:9` |
| `for_use_after_move.loki` | A | `L0101 @ 10:21` |
| `for_ref_after_loop.loki` | A | `L0120 @ 11:9` |
| `invalidate_read_mut_borrow.loki` | A | `L0120 @ 10:17` |
| `invalidate_write_shared_borrow.loki` | A | `L0120 @ 10:5` |
| `invalidate_drop_ref_live.loki` | A | `L0120 @ 10:5` |
| `invalidate_move_ref_live.loki` | A | `L0120 @ 10:5` |
| `invalidate_reborrow_mut_live.loki` | A | `L0120 @ 10:5` |

### 3.2. Ca NLL hợp lệ (accept — 8 ca, yêu cầu ≥ 3)

| Fixture | Box | Ý nghĩa |
|---|---|---|
| `nll_move_after_last_use.loki` | A | `move(n)` sau lần dùng cuối của `r` |
| `nll_write_after_last_use.loki` | A | `n = make()` sau lần dùng cuối của `r` |
| `nll_drop_after_last_use.loki` | A | `drop(n)` sau lần dùng cuối của `r` |
| `nll_reborrow_after_last_use.loki` | A | borrow mới sau lần dùng cuối |
| `nll_if_conflict_no_use_after.loki` | A | dùng `r` trước `if` rồi move trong nhánh |
| `nll_if_else_use_inside.loki` | A | `r` dùng trong cả hai nhánh, move sau join |
| `nll_for_move_ref_before_loop.loki` | A | dùng `r` trước vòng lặp rồi move trong thân |
| `nll_inner_scope_release.loki` | A | reference trong block lồng, move sau khi block kết thúc |

### 3.3. Lifetime / `L0140` (reject và accept)

| Fixture | Kỳ vọng | Box | Chẩn đoán / ý nghĩa |
|---|---|---|---|
| `l0140_local_dangling.loki` | reject | B | `L0140 @ 7:5` — trả reference tới local |
| `l0140_alias_local_dangling.loki` | reject | B | `L0140 @ 8:5` — alias một cấp của local |
| `l0140_param_mismatch.loki` | reject | A | `L0140 @ 6:42` — `$a` ≠ `$b`, thiếu `where` |
| `l0140_param_unknown.loki` | reject | A | `L0140 @ 6:39` — param không có lifetime |
| `l0140_param_ambiguous.loki` | reject | B | `L0140 @ 5:24` — thiếu clause/return lifetime |
| `l0140_outlives_missing.loki` | reject | A | `L0140 @ 6:61` — thiếu cạnh `$a: $b` |
| `l0140_param_match.loki` | ok | A | `lifetime<$a>`, return/param cùng `$a` |
| `l0140_outlives_accept.loki` | ok | A | `where $a: $b` cho phép trả `x` như `$b` |
| `l0140_outlives_transitive_accept.loki` | ok | A | `where $a: $b, $b: $c` bắc cầu |
| `l0140_this_accept.loki` | ok | B | receiver elision cho `return this.v` |

Lưu ý về box: `classify_cpp.py` là heuristic cú pháp. Nó xếp B khi thấy
`ref_return` trên chữ ký trả reference thông thường, nhưng không nhận ra dạng
trả có hậu tố lifetime `const int32& $a` nên các fixture đó rơi vào A; gate vẫn
khớp classifier (header `expect-box` phản ánh đúng kết quả classifier). Đây là
giới hạn của classifier dùng cho `expect-box`, không phải thay đổi luật.

## 4. Unit test M3

`research/test_m3.py` — **42 tests OK**, nhóm:

- `CFGLivenessTests` (3): def giết use và liveness dừng sau last-use; back-edge
  giữ reference live qua vòng lặp; nhánh join gộp liveness.
- `NLLValidTests` (9): hiện diện fixture; ≥ 3 ca NLL hợp lệ; move/write/drop/
  reborrow sau last-use; inner scope; nhánh `if` dùng trước move; `if/else`
  dùng trong nhánh; vòng lặp có last-use trước loop.
- `BranchConflictTests` (5): `if` move khi `r` còn dùng; join use-after-move;
  back-edge borrow conflict; loop-carried use-after-move; `for` move trước
  `r` dùng sau loop.
- `InvalidatingActionTests` (6): read-while-mutable-borrow, write-while-shared,
  drop-while-borrowed, move-while-borrowed, conflicting reborrow, mut reborrow
  từ shared; field-disjoint vẫn OK.
- `BAUDiagnosticTests` (3): ghi chú B/A/U cho move conflict; previous borrow
  origin cho borrow-borrow; reference không dùng → `scope end`.
- `LifetimeTests` (12): dangling local/alias, param match/mismatch/unknown/
  ambiguous, `where` outlives đơn/bắc cầu/thiếu, `this` elided/explicit.
- `O3InteractionTests` (3): `unverified` suppress `L0120`, `unsafe` vẫn check
  `L0120`, `unverified` không suppress `L0140`.

## 5. Đo `D` trên bug borrow/lifetime phân loại được

`research/measure_borrow.py`: mỗi ca gồm chương trình **safe** (phải sạch) và
**mutant** có dòng `// BUG`; mutant được tính bắt khi có chẩn đoán đúng mã trên
đúng dòng `// BUG`.

| Ca | Lớp | Mã | Safe sạch | Bắt |
|---|---|---|---|---|
| `move_while_borrowed` | borrow-conflict | `L0120` | ✓ | ✓ |
| `invalidating_read_mut_borrow` | borrow-conflict | `L0120` | ✓ | ✓ |
| `invalidating_write_shared_borrow` | borrow-conflict | `L0120` | ✓ | ✓ |
| `invalidating_drop_ref_live` | borrow-conflict | `L0120` | ✓ | ✓ |
| `double_mut_borrow_live` | borrow-conflict | `L0120` | ✓ | ✓ |
| `mut_reborrow_from_shared` | borrow-conflict | `L0120` | ✓ | ✓ |
| `if_move_ref_live_after` | borrow-conflict | `L0120` | ✓ | ✓ |
| `for_move_ref_live` | borrow-conflict | `L0120` | ✓ | ✓ |
| `if_join_use_after_move` | use-after-move | `L0101` | ✓ | ✓ |
| `for_use_after_move` | use-after-move | `L0101` | ✓ | ✓ |
| `return_local_ref` | dangling-return | `L0140` | ✓ | ✓ |
| `return_alias_local_ref` | dangling-return | `L0140` | ✓ | ✓ |
| `return_param_mismatch` | lifetime-mismatch | `L0140` | ✓ | ✓ |
| `return_param_unknown` | lifetime-mismatch | `L0140` | ✓ | ✓ |
| `return_param_ambiguous` | lifetime-mismatch | `L0140` | ✓ | ✓ |
| `return_this_explicit_lifetime` | lifetime-mismatch | `L0140` | ✓ | ✓ |

Phân bố: borrow-conflict 8, use-after-move 2, dangling-return 2,
lifetime-mismatch 4 → **16 ca phân loại, bắt 16**.

```text
D = 16/16 = 1.00 (classified borrow/lifetime bugs; target 1.00)
unclassified: 5 (documented separately)
```

### Không phân loại (không giấu vào `D`)

| Ca | Lý do |
|---|---|
| `raw_pointer_use_after_free` | box C, raw pointer ngoài mô hình an toàn |
| `copy_ctor_alias` | `L0170` copy-constructor alias chưa hiện thực |
| `interior_mutability` | R7 mutable field thiết kế cần `unverified` |
| `ownership_cycle` | R9 chu trình sở hữu thiết kế cần `unverified` |
| `variance_nested_ref` | variance / nested-reference region solver chưa model (M3 limit) |

`measure_d.py` của M2 vẫn giữ kết quả lịch sử `D = 14/14 = 1.00` (5 ca ngoài
mô hình như M15); `measure_borrow.py` là phép đo riêng của M3, không trộn số.

## 6. Hạn chế đã biết (ghi rõ, không giấu)

- **Variance/SCC/constraint solver chưa model** (đúng kill criterion 5): không
  suy luận variance của tham số kiểu, không giải hệ ràng buộc region, không có
  loan cha/con đầy đủ cho reborrow lồng hay nested reference; ca đó nằm trong
  unclassified của `measure_borrow.py`.
- **Free-region inference chưa có**: chỉ lifetime param tường minh, `where`
  outlives bắc cầu và receiver elision. Trả reference từ call/unknown bị bỏ qua,
  không báo và không chứng minh.
- **Liveness statement-level**: chưa phân biệt thứ tự use/action trong cùng một
  câu lệnh phức tạp; chưa tách point trong biểu thức.
- **`for` header chưa phân tích**: `init`/`cond`/`update` bị parser bỏ qua; thân
  vẫn có back-edge và carry-state.
- **Path-sensitive NLL**: nếu reference chỉ dùng trong một nhánh và không dùng
  sau join, liveness tại nhánh còn lại/join có thể không còn; đây là hệ quả của
  liveness theo CFG ở mức câu lệnh, không phải điểm-set đầy đủ.
- **Fallback lexical cho reference không dùng**: loan vẫn sống tới cuối scope
  khai báo để giữ tương thích M1/M2; không tuyên bố mọi ca lexical đã thành NLL.
- **Chưa làm**: dropck-lite cho field reference, `L0141` temporary, `L0130` dùng
  loan sau move/destroy ở dạng đầy đủ, `L0160` mutable, `L0170` copy-ctor,
  pin/relocation/`T&&`, contracts (M4), C++ lowering (M5), Lean (M6).
- **`L0140` là mã lab gộp** các ca trả reference tới local / lifetime mismatch /
  unknown / ambiguous / `this` explicit; Vyn 0.7.0 có các thông điệp riêng, xem
  spec-delta nháp M3.
- **`analyze_source` vẫn chỉ trả `drop_plan` của hàm cuối cùng** (giới hạn lab
  từ M2); CFG/refkey là trạng thái nội bộ của Checker, tính lại mỗi lần check.

## 7. Kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **51/51 PASS** (10 borrow + 13 lifecycle + 28 nll) |
| `python research/run_fixtures.py --fixtures fixtures/nll` | 28/28 PASS |
| `python research/test_m3.py` | **42 tests OK** |
| `python research/test_m2.py` | 31 tests OK |
| `python research/test_m1a.py` | 16 tests OK |
| `python research/test_m1b.py` | 15 tests OK |
| `python research/test_m1c.py` | 8 tests OK |
| `python research/measure_borrow.py` | `D = 16/16 = 1.00` |
| `python research/measure_d.py` | `D = 14/14 = 1.00` (lịch sử M2, không đổi) |
| `python research/measure_s.py` | `clean=7/10 S=0.70` (không hồi quy M1d) |

Không có file nào ngoài repo Loki bị thay đổi; `D:\project\Ivy\ivyc` (`106d8d2`)
và `D:\project\vyn-iris` giữ `git status` sạch.

## 8. Kết luận M3 và bước tiếp

- M3 **đạt cổng ra**: 28 fixture NLL mới dùng kỳ vọng; `D = 16/16 = 1.00` trên
  16 ca borrow/lifetime phân loại được; 8 ca NLL hợp lệ được chấp nhận (yêu cầu
  ≥ 3); M1/M2 xanh (`51/51` fixture, `31+16+15+8` test cũ, `S = 0.70`,
  `measure_d.py` 1.00). Không kích hoạt kill criteria.
- Kill criterion 5 được xử lý bằng cách **không giả vờ** đã có variance/SCC/
  constraint solver: ghi rõ trong spec-delta nháp và danh sách unclassified.
- **Bước tiếp theo: M4** (contracts Tier 0: `requires`/`ensures`, `invariant`,
  Liskov override syntactic identity, fragment pure/decidable, giao borrow ở
  biên hàm) theo PLAN; M5 (C++17 lowering) có thể chạy song song sau M2/M3.
