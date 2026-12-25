# M2 — Vòng đời giá trị: owned place, move-state, drop flag, O3

- **Ngày**: 2026-12-24
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Loki**: `c729d7f` + working tree M2 (chưa commit)
- **Dụng cụ**: `research/heimdall_l1.py` SHA-256
  `1d714cba4f9a…`, `research/measure_d.py`, `research/test_m2.py`,
  `research/run_fixtures.py`
- **Phạm vi**: chỉ thêm/sửa file trong repo Loki; không sửa Vyn hay Iris.
- **Trạng thái**: M2 đạt cổng ra — 13 fixture lifecycle đúng kỳ vọng,
  `D = 14/14 = 1.00` trên tập bug lifecycle phân loại được, 10 fixture borrow
  và 10 pattern M1d giữ nguyên (`S = 0.70`).

## 1. Định nghĩa "xong" của M2 (PLAN §5)

> Vòng đời giá trị hạng nhất: owned place; move-state theo place (`a.x` khác
> `a.y`); drop flag + drop elaboration trên CFG; `move()` tường minh;
> `unsafe`/`unverified` theo bảng O3; báo lỗi move/drop; giữ
> `move_then_use`/`reborrow_after_move`.

Điều kiện ra: fixture lifecycle (double-move, move field rồi dùng field khác,
move rồi dùng, drop sau move, drop nhánh `if`) đúng kỳ vọng; `D = 1.00` trên
tập bug lifecycle phân loại được; spec delta lifecycle viết nháp.

## 2. Luật đã hiện thực

### 2.1. Owned place

Một place là **owned** khi:

- root là local (không phải `this`, không phải reference/pointer, không phải
  foreign handle `v8::Local<…>` / `foreign<…>` / `MaybeLocal<…>`);
- chuỗi field chỉ gồm field có kiểu không phải reference/handle (dừng ở
  `*` deref hoặc index vì M2 chưa theo kiểu phần tử).

Chỉ owned place mới được `move()`/`std::move()` và `drop()`/`std::drop()`.
Move/drop `this`, tham số reference, hay field reference bị từ chối `L0101`
("non-owned place"). Đây là ranh giới box A: box B/C (view, handle) không có
ngữ nghĩa sở hữu để move/drop.

### 2.2. Move-state theo place

`LifecycleState` giữ hai tập:

- `any`: place chưa khởi tạo trên **ít nhất một** đường đi;
- `all`: place chưa khởi tạo trên **mọi** đường đi.

Quy tắc:

| Sự kiện | Hệ quả |
|---|---|
| `move(p)` / `std::move(p)` | `p` bắt đầu chưa khởi tạo; subplace của `p` bị gộp (whole move subsumes) |
| `drop(p)` / `std::drop(p)` | như move, đồng thời ghi một entry `drop_plan` flag `explicit` |
| đọc/move/drop `p` khi `any` chứa `p` hoặc tổ tiên | `L0101` (use/move/drop moved-out hoặc partially moved) |
| đọc field `p.a` khi chỉ `p.b` đã move | hợp lệ — place rời nhau |
| đọc toàn `p` khi chỉ `p.a` đã move | `L0101` (partially moved) |
| gán `p = v` (owned place) | `p` khởi tạo lại, **không đọc** lhs; xoá `p` và subplace khỏi `any`/`all` |
| `T x = y;` | **copy**, không phải move; `y` vẫn dùng được (giữ ngữ nghĩa Vyn) |
| `move(p)`/`drop(p)` khi `p` đang được borrow | `L0120` (B1-class, bị `unverified` suppress) |
| move/drop non-owned place | `L0101` |

`any` được dùng cho đọc/move/drop (phải khởi tạo trên **mọi** đường đi);
`all` được dùng cho drop elaboration (không drop khi place đã move trên mọi
đường đi; cần drop flag khi chỉ move trên một số đường đi).

### 2.3. CFG: `if`, `else`, `loop`, block lồng

- `if` có `else`: merge `[then, else]`; `any` = hợp, `all` = giao theo cùng
  canonical place.
- `if` không `else`: merge `[then, before]` — biến move trong nhánh là
  `any` nhưng không `all`.
- `loop` (`while`/`for`): bảo thủ merge `[before, thân]`; biến cục bộ khai báo
  trong thân không lọt ra sau vòng lặp.
- Biến cục bộ khai báo trong nhánh/block không lọt ra ngoài; block lồng tự
  elaborate drop khi kết thúc block.

Đây là CFG mức tối thiểu của M2, chưa phải point-set liveness (M3).

### 2.4. Drop elaboration

Mỗi local owned trong một scope sinh một entry trong `drop_plan` khi rời
scope, theo **thứ tự khai báo ngược** (khớp thứ tự hủy C++/Vyn):

| `flag` | Điều kiện | Ý nghĩa runtime |
|---|---|---|
| `always` | chưa move trên mọi đường đi | drop không điều kiện |
| `maybe` | chưa khởi tạo trên một số đường đi (move/drop trong nhánh) | cần drop flag, kiểm khi hủy |
| `none` | đã move/drop trên mọi đường đi | bỏ qua drop |
| `explicit` | entry do `drop(p)` tường minh | hủy tại điểm gọi |

- `drop(p)` tường minh ghi entry `explicit` tại dòng gọi, đánh dấu `p` chưa
  khởi tạo; drop cuối scope sau đó là `none` nếu mọi đường đi đều drop, hoặc
  `maybe` nếu chỉ một nhánh drop.
- `analyze_source(src)` trả `{'diagnostics', 'drop_plan'}`; `drop_plan` là của
  hàm được check cuối cùng (giới hạn lab, xem §8).
- `drop()`/`std::drop()` là **cú pháp lab** để ép drop tường minh và kiểm
  double-drop/drop-after-move; Vyn 0.7 chưa có builtin này (xem spec delta
  nháp).

### 2.5. `move()` tường minh

`move(p)`/`std::move(p)` nhận owned place, đánh dấu chưa khởi tạo và trả về
giá trị (lab không mô hình kiểu trả về của move biểu thức). Không có
relocation constructor, pin hay `T&&`; copy vẫn là mặc định.

### 2.6. O3: `unsafe` và `unverified`

| Vùng | Hành vi Heimdall M2 | Bảng O3 |
|---|---|---|
| thường | mọi check borrow + lifecycle | A + B1/B2 |
| `unsafe { … }` | **vẫn chạy đầy đủ** check borrow/lifecycle/move/drop | `unsafe` = A + C2, không tắt B1/B2 |
| `unverified { … }` | chỉ suppress chẩn đoán B1-class (`diag_borrow`: `L0120`); `L0101`, `L0150` vẫn báo; loan xung đột không được đăng ký, trạng thái borrow ngoài block được khôi phục | `unverified` chỉ suppress thông điệp B1 |

Lưu ý trung thực: Vyn 0.7.0 hiện có lỗ hổng C1 — trong `unsafe` move guard
bị tắt (`mir_builder.vyn:2822`, `:3148`; baseline §3.3, issue draft
`issues/`). M2 **không** tái tạo lỗ hổng đó; fixture
`o3_unsafe_still_checks.loki` khẳng định `unsafe` vẫn báo `L0101`, khớp đích
O3. Lỗ hổng thượng nguồn vẫn được ghi riêng trong baseline/issue, không tự vá.

Hệ quả của việc suppress B1 trong `unverified`: move/drop một place đang được
borrow bên trong `unverified` không báo `L0120` và cũng không đánh dấu place
đó là moved (nhánh `mark_moved` trả sớm). Đây là hệ quả trực tiếp của "tin
lời khai `unverified`" và được ghi trong spec delta nháp như một giới hạn cần
quyết định ở M3/M7.

### 2.7. Mã chẩn đoán

| Mã | Dùng trong M2 |
|---|---|
| `L0101` | use/move/drop moved-out, partially moved, non-owned place; double-drop; drop sau move |
| `L0120` | move/drop khi place đang được borrow (B1-class, bị `unverified` suppress); borrow chồng place từ M1 |
| `L0150` | foreign handle thoát scope token (M1, không bị `unverified` suppress) |

## 3. Fixture lifecycle (13 file)

Tất cả nằm trong `fixtures/lifecycle/`, có header máy kiểm
(`expect`, `expect-error`, `expect-box`, `rules`):

| Fixture | Kỳ vọng | Box | Chẩn đoán |
|---|---|---|---|
| `double_move.loki` | reject | A | `L0101 @ 10:14` |
| `move_field_disjoint.loki` | ok | A | none |
| `move_field_then_use_moved.loki` | reject | A | `L0101 @ 10:17` |
| `use_after_move.loki` | reject | A | `L0101 @ 10:17` |
| `use_whole_after_partial_move.loki` | reject | A | `L0101 @ 10:14` |
| `drop_after_move.loki` | reject | A | `L0101 @ 10:5` |
| `drop_flag_after_move.loki` | ok | A | none |
| `drop_branch_if.loki` | ok | A | none |
| `move_branch_then_use.loki` | reject | A | `L0101 @ 12:9` |
| `double_drop.loki` | reject | A | `L0101 @ 10:5` |
| `move_borrowed.loki` | reject | A | `L0120 @ 10:5` |
| `o3_unsafe_still_checks.loki` | reject | C | `L0101 @ 11:13` |
| `o3_unverified_move_still_checked.loki` | reject | A | `L0101 @ 11:13` |

Các fixture bắt buộc theo PLAN đều có: double-move, move field rồi dùng field
khác (`move_field_disjoint`), move rồi dùng (`use_after_move`), drop sau move
(`drop_after_move`), drop nhánh `if` (`drop_branch_if`). Hai fixture cũ
`move_then_use.loki` và `reborrow_after_move.loki` vẫn xanh trong
`fixtures/borrow/`.

## 4. Unit test M2

`research/test_m2.py` — **31 tests OK**, nhóm:

- `LifecycleFixtureTests` (7): sự hiện diện của fixture bắt buộc, double-move,
  field rời, field đã move, drop-after-move, drop nhánh `if`, hai fixture O3.
- `MovePlaceTests` (11): double-move cùng place, move whole rồi đọc field,
  copy không phải move, gán khởi tạo lại, move trong nhánh rồi dùng, move cả
  hai nhánh rồi khởi tạo lại, loop bảo thủ, move non-owned, move khi borrowed,
  move field rời khi field khác borrowed, borrow sau move.
- `DropTests` (8): drop tường minh rồi dùng, drop rồi khởi tạo lại,
  double-drop, drop khi borrowed, drop flag `always`/`explicit`/`maybe`/`none`,
  thứ tự ngược khai báo, cả hai nhánh move → `none`, nested scope drop.
- `O3Tests` (5): `unsafe` vẫn check borrow, `unverified` chỉ suppress borrow,
  `unverified` vẫn check move, `unverified` vẫn check `L0150`, trạng thái
  borrow ngoài block được khôi phục.

## 5. Đo `D` trên bug lifecycle phân loại được

`research/measure_d.py`: mỗi ca gồm chương trình **safe** (phải sạch) và
**mutant** có dòng `// BUG`; mutant được tính bắt khi có chẩn đoán đúng mã
trên đúng dòng `// BUG`.

| Ca | Lớp | Mã kỳ vọng | Safe sạch | Bắt | Dòng BUG |
|---|---|---|---|---|---|
| `double_move` | double-move | `L0101` | ✅ | ✅ | 5 |
| `use_after_move` | use-after-move | `L0101` | ✅ | ✅ | 5 |
| `move_field_then_use_moved_field` | wrong-field-after-move | `L0101` | ✅ | ✅ | 5 |
| `use_whole_after_partial_move` | wrong-field-after-move | `L0101` | ✅ | ✅ | 5 |
| `drop_after_move` | drop-error | `L0101` | ✅ | ✅ | 5 |
| `double_drop` | drop-error | `L0101` | ✅ | ✅ | 5 |
| `use_after_drop` | drop-error | `L0101` | ✅ | ✅ | 5 |
| `branch_maybe_move_then_use` | use-after-move | `L0101` | ✅ | ✅ | 6 |
| `loop_move_then_use` | use-after-move | `L0101` | ✅ | ✅ | 6 |
| `move_while_borrowed` | dangling | `L0120` | ✅ | ✅ | 6 |
| `borrow_after_move` | dangling | `L0101` | ✅ | ✅ | 6 |
| `drop_while_borrowed` | dangling | `L0120` | ✅ | ✅ | 6 |
| `drop_branch_then_use` | drop-error | `L0101` | ✅ | ✅ | 6 |
| `double_move_field` | double-move | `L0101` | ✅ | ✅ | 6 |

Phân bố lớp: double-move 2, use-after-move 3, wrong-field-after-move 2,
drop-error 4, dangling 3 → **14 ca phân loại, bắt 14**.

```text
D = 14/14 = 1.00 (classified lifecycle bugs; target 1.00)
unclassified: 5 (documented separately)
```

### Không phân loại (không giấu vào `D`)

`measure_d.py` liệt kê riêng 5 ca nằm ngoài mô hình M2:

| Ca | Lý do |
|---|---|
| `dangling_return_ref` | `L0140` trả reference tới local chưa hiện thực (M3/M7 borrow/lifetime) |
| `raw_pointer_use_after_free` | box C, raw pointer ngoài mô hình an toàn |
| `copy_ctor_alias` | `L0170` copy-constructor alias chưa hiện thực |
| `interior_mutability` | R7 mutable field thiết kế cần `unverified` |
| `ownership_cycle` | R9 chu trình sở hữu thiết kế cần `unverified` |

`D = 1.00` đúng cho tập lifecycle phân loại được của M2; không dùng nó để
tuyên bố bắt được mọi bug bộ nhớ.

## 6. Kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **23/23 PASS** (10 borrow + 13 lifecycle) |
| `python research/run_fixtures.py --fixtures fixtures/borrow` | 10/10 PASS |
| `python research/run_fixtures.py --fixtures fixtures/lifecycle` | 13/13 PASS |
| `python research/test_m2.py` | **31 tests OK** |
| `python research/test_m1a.py` | 16 tests OK |
| `python research/test_m1b.py` | 15 tests OK |
| `python research/test_m1c.py` | 8 tests OK |
| `python research/measure_d.py` | `D = 14/14 = 1.00` |
| `python research/measure_s.py` | `clean=7/10 S=0.70` (không hồi quy M1d) |

Lưu ý hồi quy đã sửa trong M2: `reborrow_after_move.loki` trước đó báo oan
`L0101` ở phép gán `n = make()` vì nhánh `assign` đọc lhs; đã sửa thành
"gán khởi tạo lại owned place, không đọc lhs" theo luật §2.2.

## 7. Hạn chế đã biết (ghi rõ, không giấu)

- **Chưa có NLL/point-set** (M3): region vẫn lexical; borrow sống theo scope,
  không theo last-use. M2 chỉ thêm may/must move-state trên `if`/`loop`.
- **Chưa có lifetime diagnostics** `L0140` (trả reference tới local) và
  `L0170` (copy-ctor alias); chưa có dropck-lite hay lifetime params.
- **Reinit field sau whole move bảo thủ**: sau `move(p)` rồi `p.a = make()`,
  ancestor `p` vẫn bị coi là chưa khởi tạo (chưa split trạng thái ancestor).
- **Kiểu field/index chưa đầy đủ**: field access ngoài TypeTable hoặc phần tử
  index không suy ra kiểu → không coi là owned; không theo element type.
- **Gán trong khi borrowed chưa kiểm conflict** (`p = v` chỉ reinit state);
  move/drop mới kiểm `L0120`.
- **`this`/reference/pointer places non-owned**: không move/drop được.
- **`unverified` + move borrowed**: như §2.6, move/drop bị suppress `L0120`
  không đổi move-state.
- **`analyze_source` chỉ trả `drop_plan` của hàm cuối cùng**; `test_m2.py`
  dùng nguồn một hàm cho các test drop plan.
- **`drop()` là cú pháp lab**, chưa phải cú pháp Vyn 0.7; chưa hạ xuống ABI
  hay kiểm runtime (M5).
- **Chưa model pin/relocation/`T&&`**, `mutable`/`L0170`/chu trình vẫn như M1.
- **Chưa kiểm ABI/Iris**: M2 không đổi gì ngoài repo Loki nên Iris không bị
  chạm; xác nhận bằng `git status` sạch của Vyn/Iris.

## 8. Kết luận M2 và bước tiếp

- M2 **đạt cổng ra**: 13 fixture lifecycle đúng; `D = 1.00` trên 14 ca phân
  loại; `test_m2.py` 31 OK; 10 fixture borrow + 10 pattern M1d không hồi quy
  (`S = 0.70`). Không kích hoạt kill criteria (4: không đổi ngữ nghĩa copy
  hay chạm Iris).
- Không có thay đổi nào ngoài repo Loki; Vyn `106d8d2` và Iris giữ nguyên.
- **Bước tiếp theo: M3** — NLL-lite trên CFG + loan/region theo place; bắt
  nhánh `if`/`for` cho borrow; `L0140` tối thiểu; `D = 1.00` trên tập borrow
  phân loại được; giữ M1/M2 xanh. Trước M3, M5 có thể chạy song song theo
  PLAN.
