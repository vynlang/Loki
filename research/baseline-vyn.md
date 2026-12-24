# Baseline Vyn 0.7.0 cho Loki (M0)

- **Ngày**: 2026-12-24
- **Trạng thái**: M0 — baseline v2 đã chốt
- **Nguồn đọc**: `D:\project\Ivy\ivyc`, nhánh `main`, commit
  `106d8d24d9d1cfd9f0d8a2a8f0bc89a8ea959801` (2026-12-23 12:04:05 +0700;
  Release 0.7.0 / Olympia). Commit ngắn: `106d8d2`.
- **Chuẩn đối chiếu hành vi**: `D:\project\Ivy\ivyc\spec\ownership.md` (cập nhật
  2026-12-20, 468 dòng; bản O3).
- **Phương pháp**: chỉ đọc mã nguồn và spec; **không build, không chạy compiler Vyn**,
  không sửa bất kỳ file nào trong `D:\project\Ivy\ivyc` hay `D:\project\vyn-iris`.
  Mọi số dòng là 1-based, đọc trực tiếp tại commit trên.

> **Lưu ý về bản sao spec trong Loki**: `spec/ownership.md` ở repo Loki là snapshot
> 0.5 (cập nhật 2026-11-30, chưa có O3). Không dùng nó làm chuẩn v2 và không sửa
> nó trong M0; baseline này đối chiếu bản thượng nguồn `spec/ownership.md` của Vyn
> 0.7.0.

---

## 1. Vì sao có baseline này

Plan v2 bắt đầu lại từ mã Vyn 0.7.0 thay vì từ giả định của bản L0–L6. Baseline ghi
lại **có gì thật trong mã**, **còn thiếu gì so với tài liệu nghiên cứu**, và **tài liệu
Vyn lệch mã ở đâu** — để mọi milestone sau trích được đúng commit/dòng (nguyên tắc P6).

Ghi chú: `spec/vyn07.md` từng được nhắc trong bản nháp kế hoạch nhưng **không tồn tại**
trong `spec/` của Loki lẫn thượng nguồn; đã bỏ khỏi PLAN.md.

---

## 2. Vyn 0.7.0 đã có gì (đọc từ mã)

| Vùng | Bằng chứng trong mã | Ý nghĩa cho Loki |
|---|---|---|
| Borrow theo **tên** | `selfhost/mir/mir_builder.vyn:45` `BorrowState { name, shared_count, mutable_depth }`; `:55` `ActiveRef`; `check_borrow` `:1368`; `check_assign_borrow` `:1473`; `register_borrower` `:1537`; `release_borrows_in_scope` `:1572`; `add_borrow_state` `:1305` | Chưa có place path; `p.x` và `p.y` cùng một entry `p` |
| `unsafe` vs `unverified` (O3) | `unsafe_depth_` `:91`, `unverified_depth_` `:93`; `in_unverified()` `:1358`; `st_unsafe` `:3818`; `st_unverified` `:3831`; reset theo hàm `:829–830`, `:4530–4531` | `unsafe` = A + C2, **không** tắt B1/B2; `unverified` chỉ suppress thông điệp B1 (bảng §7.1 spec) |
| NLL-lite O5 | `lu_at_` `:237`; `release_early` `:1774`; `release_early_l` `:1794`; `reborrow_into_l` `:1826`; `release_active_ref` `:1592` | Last-use bảo thủ trong một statement-list (`scan_list`), không phải point-set trên CFG; member receiver/unary/cast không được đệ quy trong `scan_expr_uses` nên có thể sống lâu hơn |
| Lifetime A5/B2 | `check_return` `:2301` (gọi `:3718`); `check_ref_binding` `:2427` (gọi `:3643`) | Kiểm local: trả reference tới local bị từ chối; chưa có outlives `where`, free-region, SCC canonicalization |
| Move-state | HIR: `mark_moved_out` `selfhost/hir/hir_builder.vyn:3528`, gọi `:7102`; chẩn đoán moved-out `:962–976`; check use-after-move `:6317–6318`. MIR: `MoveState` `selfhost/mir/mir_builder.vyn:64`; `mark_moved_out` `:2244`; `is_moved_out` `:2261`; guard C1 `:2822`, `:3148`; operand move chỉ nhận bare identifier (chú thích `:3140–3148`) | Cờ `Initialized`/`MovedOut` theo tên; không có move place (`a.x`), không drop flag, không drop elaboration |
| Const receiver (O5) | `const` sau danh sách tham số được parser nhận; `this` là `const S&` trong method `const`, overload receiver được xếp hạng (spec §7.7 O5-D3) | Có nền cho method `const`/mutable, nhưng receiver chưa phải place |
| `this` / method / kế thừa | Có cú pháp class/struct/kế thừa/method như ngôn ngữ; nhưng borrow state không có root `this` hay field path | Luật R2–R6 của DESIGN chưa có bản trong mã |
| C2 bounds check | `selfhost/codegen/emitter.vyn:1276` `emit_bounds_check`, guard `cur_in_unsafe_` `:1278`; call site `:5017` (nhánh `array_size > 0` `:5015`) | `unsafe` tắt bounds check runtime của array tĩnh; `unverified` không tắt |
| `check_store` | `selfhost/mir/mir_builder.vyn:2476`, trả sớm khi `unsafe_depth_ > 0` `:2477` | Guard có chủ đích cho interpreter (`mir/interpreter.vyn`), không phải diagnostic B1 thứ năm (spec §7.1) |
| Front-end đọc Vyn của Loki | `research/vyn_front.py` — lexer/parser Vyn 0.7; `research/ast_diff.py` từng so 282 042/282 042 token trên 44 file `selfhost/`+`std/` | Cửa kiểm cú pháp spec delta; không phải checker ngữ nghĩa |

## 3. Còn thiếu gì so với tài liệu nghiên cứu (G1–G9)

| # | Thiếu | Đối chiếu | Hệ quả cho Loki |
|---|---|---|---|
| **G1** | Place path (`r.w` khác `r.h`; `this` là root) | `DESIGN.md` §1, §4; `research/safe-cpp-draft.md` §4.2–4.3 | `check_borrow(name)` gộp mọi field vào một biến; không phân biệt được `field_disjoint` với `alias_field` bằng luật thật |
| **G2** | `this`/receiver là place; method call là reborrow | `DESIGN.md` R2–R6; `safe-cpp-draft.md` §5 | Chưa có luật trong Vyn cho `method_reborrow`, `receiver_two_phase`, `callback_this`; O5 mới reborrow cho tham số reference |
| **G3** | Point-set liveness trên CFG; loan/region/constraint | `DESIGN.md` §4; `safe-cpp-draft.md` §4.4–4.7 | NLL-lite theo statement-list bỏ sót nhánh `if`/`for`; chưa có bộ chẩn đoán B/A/U |
| **G4** | Lifetime params + outlives + free-region + variance | `spec/ownership.md` A5/B2; `safe-cpp-draft.md` §4.5, §4.7 | Chưa đủ để đi qua biên hàm; variance phải ghi `not modeled` |
| **G5** | Vòng đời giá trị copy/move/drop hạng nhất | `research/safe-cpp-draft.md` §6; `spec/ownership.md` còn để mở | Không drop flag, không relocation constructor/pin, move không phải place — trục lớn thứ hai sau place |
| **G6** | Contracts Tier 0 + invariant/Liskov | `research/contracts.md` §3–§5 | Chưa có trong Vyn; trục độc lập, giao borrow ở biên hàm |
| **G7** | Heimdall thiếu bảng kiểu | `REPORT.md` D20 (v1): phần lớn lỗi `D`/`F` do thiếu kiểu hoặc thiếu place | M1 làm bảng kiểu trước, không thêm regex |
| **G8** | Hai front-end rời nhau | `research/heimdall_l1.py` đọc `.loki` C++-shaped; `research/vyn_front.py` đọc Vyn 0.7 | Chấp nhận (D29): `.loki` phản chứng ngữ nghĩa, `vyn_front.py` kiểm cú pháp spec delta; không hợp nhất trong v2 |
| **G9** | **Tài liệu Vyn lệch dòng so với mã** | `D:\project\Ivy\ivyc\spec\ownership.md` §7.1–§7.5 vs code `106d8d2` | Code là nguồn chuẩn; doc drift được ghi ở §4 dưới đây và gửi thượng nguồn bằng bản nháp issue `issues/0001-...`, **không tự sửa** |

## 4. Doc drift G9 — spec §7.1–§7.5 vs code tại `106d8d2`

Spec cập nhật 2026-12-20; mã tại `106d8d2` (2026-12-23) đã dời dòng so với các
tham chiếu trong spec. Bảng dưới là các mục tiêu biểu, **không đủ hết mọi tham chiếu**
trong spec; kiểm tra lại bằng `rg -n` trên commit đã ghi.

| Spec ghi | Mã tại `106d8d2` | Ghi chú |
|---|---|---|
| `hir_builder.vyn:1142` `require_unsafe` (guard `:1143`) | `hir_builder.vyn:1363` (guard `:1364`) | |
| `check_borrow:1295` (reject `:1324`, `:1340`, `:1368`) | `mir_builder.vyn:1368` | Cần đọc lại các nhánh reject trong thân hàm |
| `check_assign_borrow:1400` (`:1428`, `:1444`) | `mir_builder.vyn:1473` | |
| `check_return:1684` (`:1736`, `:1765`, `:1785`) | `mir_builder.vyn:2301` | |
| `check_ref_binding:1810` (`:1838`) | `mir_builder.vyn:2427` | |
| `register_borrower:1464` | `mir_builder.vyn:1537` | Hook state, không phát `diag` |
| `release_borrows_in_scope:1499` | `mir_builder.vyn:1572` | |
| `in_unverified` (`mir_builder.vyn:1285`) | `mir_builder.vyn:1358` | |
| `check_store` (`mir_builder.vyn:1859`, guard `:1860`) | `mir_builder.vyn:2476` (guard `:2477`) | Bypass trong `unsafe` là chủ đích (interpreter) |
| guard move C1 `mir_builder.vyn:2205`, `:2466` | `mir_builder.vyn:2822`, `:3148` | Nhánh audit trong `unsafe`: `:2827`, `:3153` |
| `mark_moved_out` `mir_builder.vyn:2491` | `mir_builder.vyn:2244` | |
| `st_unsafe` `mir_builder.vyn:3077`; `st_unverified` `:3090` | `mir_builder.vyn:3818`; `:3831` | |
| reset depth `mir_builder.vyn:756`, `:3738` | `mir_builder.vyn:829–830`, `:4530–4531` | Reset trong `MirBuilder` |
| `add_borrow_state` (`:1314`) | `mir_builder.vyn:1305` | |
| HIR check moved-out `hir_builder.vyn:5687`; mark `:6325` | `hir_builder.vyn:6317–6318`; mark `:3528` (gọi `:7102`) | |
| `emitter.vyn:958` bounds check (guard `:960`, call `:2579`, nhánh `:2567`) | `emitter.vyn:1276` (guard `:1278`, call `:5017`, nhánh `:5015`) | |

Hệ quả: người đọc spec §7 đi theo số dòng cũ sẽ mở sai hàm. Đề xuất với thượng nguồn
là cập nhật số dòng hoặc dùng tên hàm + commit/tag thay vì số dòng trần; xem
`issues/0001-ownership-spec-line-refs.md`.

## 5. Lỗ hổng có tên: C1 move guard trong `unsafe`

- Spec §7.1 và §7.4 **tự ghi nhận**: `unsafe` (O3) = A + C2, vẫn tắt C1; "move guard
  vẫn là lỗ trong `unsafe`".
- Trong mã, guard C1 chỉ chạy khi `unsafe_depth_ == 0` (hoặc `audit_ != 0`):
  `mir_builder.vyn:2822` và `:3148`; `mark_moved_out` trong nhánh call nằm trong cùng
  điều kiện (`:3173`). HIR kiểm move vô điều kiện (`hir_builder.vyn:6317–6318`),
  nhưng spec §7.4 mô tả trường hợp `for` increment được dựng trước thân vòng lặp nên
  HIR không bắt được, và MIR là nơi duy nhất bắt — rồi MIR lại tắt trong `unsafe`.
- Loki **không tự vá**. Việc cần làm: giữ đúng bảng O3 trong tài liệu, ghi vào
  `SPEC-DELTA.md` ở M7, và gửi bản nháp issue `issues/0002-unsafe-c1-move-guard.md`
  để thượng nguồn quyết định (đóng lỗ hay tuyên bố rõ là ngoài bảo đảm).

## 6. Kết quả runner M0 (fixture Heimdall, không phải checker Vyn)

Lệnh:

```text
python research/run_fixtures.py
```

Kết quả tại baseline này: **8/8 PASS** (`fixtures=8 passed=8 fails=0`), trên
`fixtures/borrow/`:

| Fixture | Hy vọng | Box | Chẩn đoán | Kết quả |
|---|---|---|---|---|
| `alias_field.loki` | reject | A | `L0120 @ 9:5` | PASS |
| `callback_this.loki` | ok | B | none | PASS |
| `field_disjoint.loki` | ok | A | none | PASS |
| `foreign_escape.loki` | reject | B | `L0150 @ 7:5` | PASS |
| `method_reborrow.loki` | ok | A | none | PASS |
| `move_then_use.loki` | reject | A | `L0101 @ 12:10` | PASS |
| `reborrow_after_move.loki` | ok | A | none | PASS |
| `receiver_two_phase.loki` | ok | A | none | PASS |

Runner kiểm cả header (`expect`, `expect-error`, `expect-box`, `rules`), box của
`classify_cpp.py`, và yêu cầu fixture reject phải ra **đúng một** chẩn đoán khớp
`Lxxxx @ line:col`; fixture ok phải không có chẩn đoán. Đây là cổng chống hồi quy
cho công cụ Loki, **không** chứng minh Vyn compiler chấp nhận/từ chối cùng chương trình.

## 7. Đã kiểm và chưa kiểm

**Đã kiểm (đọc trực tiếp source/spec tại `106d8d2`)**:
- Các khai báo struct và hàm được dẫn ở §2–§4 (đối chiếu bằng `rg -n` + đọc thân hàm).
- `spec/ownership.md` thượng nguồn (bảng §7.1, §7.2, §7.4, §7.5, §7.7) và bản sao
  `spec/ownership.md` trong Loki (snapshot 0.5 cũ).
- Runner chạy 8 fixture pass; runner trả mã khác 0 khi cố tình sửa header/chẩn đoán
  kỳ vọng trong thư mục tạm.
- Cây Vyn và Iris vẫn sạch sau khi làm M0 (không ghi file vào đó).

**Chưa kiểm**:
- Không build/chạy Vyn 0.7.0, không chạy bộ fixture của Vyn, không xác nhận hành vi
  runtime của `unsafe`/`unverified`/`for` ngoài những gì spec và mã mô tả.
- Không rà hết mọi số dòng trong `spec/ownership.md`; bảng §4 là các mục tiêu biểu.
- Chưa có phép đo `S`/`D`/`F`/`U` v2 — các phép đo đó bắt đầu từ M1.
