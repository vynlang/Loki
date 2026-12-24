# M1b — L0120 theo place và reborrow cho method receiver

- **Ngày**: 2026-12-24
- **Trạng thái**: M1b xong; kế tiếp M1c (fixture `this` + mutation test)
- **Phạm vi**: chỉ `research/heimdall_l1.py` và thêm `research/test_m1b.py`;
  không sửa `D:\project\Ivy\ivyc` hay `D:\project\vyn-iris`.

## 1. Luật L0120 theo place

`add_loan` vẫn dùng `overlaps`, nhưng điều kiện xung đột được tách theo quan
hệ place (`_loan_conflict`) thay vì bỏ qua mọi cặp `strict_inner`:

| Quan hệ place | Cho phép / từ chối |
|---|---|
| target là **place con** của old (projection/reborrow) | Cho phép nếu `mut` không mạnh hơn old; từ chối khi old là shared mà target là mutable |
| old là **place con** của target (mở rộng ra cả object trong khi một phần đang bị borrow) | Từ chối khi một trong hai bên mutable |
| Cùng place (ordinary borrow) | Từ chối khi một trong hai bên mutable |

Hệ quả trên fixture:

- `field_disjoint`: `r.w` và `r.h` rời nhau → chấp nhận.
- `alias_field`: `r.w` × `r.w` cùng place, mutable → từ chối tại `9:5` như cũ.
- `const Rect& r` rồi `int32& w = r.w`: trước đây lọt vì `strict_inner` bỏ qua;
  giờ bị L0120 vì không thể lấy mutable từ borrow shared.
- `int32& w = r.w; Rect& all = r;`: trước đây lọt; giờ bị L0120 vì mở rộng
  loan chồng lên phần đang borrow.

## 2. Method receiver là reborrow tạm thời

- `method_call_receiver(callee)` nhận diện `base.method(args)` khi `base` là
  place. Function-pointer member (`onClick`) không phải method receiver nên
  callback `this.onClick(this)` không sinh receiver borrow trực tiếp.
- Mutability của receiver lấy từ cờ `const` của method trong `TypeTable`
  (`const` method → receiver shared; còn lại hoặc method ngoài bảng kiểu → mặc
  định mutable).
- `check_receiver_reborrow` kiểm receiver như reborrow trên cùng luật place:
  - tái sử dụng loan cùng place nếu mutability tương thích (ví dụ `s.update()`
    trên tham số `Shape& s`, `this.reset()` trong method non-const);
  - từ chối method mutable trên receiver đang có borrow shared (`const Cell&`);
  - từ chối method mutable khi đang giữ loan ở field con của receiver (ví dụ
    `int32& r = this.x; this.bump();` → L0120 tại vị trí method call).
- Receiver reborrow là **tạm thời**, không được thêm vào danh sách loan theo
  scope, nên gọi hai method liên tiếp trên cùng receiver vẫn hợp lệ.
- **Two-phase (R6)**: `walk_expr` đi arguments trước rồi mới kiểm receiver;
  `v.push(v[0])` không tạo xung đột oan. Call argument vẫn không tạo loan mới —
  đúng phạm vi L1 đã ghi từ M0.

## 3. Kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/test_m1b.py` | **15 tests OK** |
| `python research/test_m1a.py` | **16 tests OK** (không hồi quy) |
| `python research/run_fixtures.py` | **8/8 PASS**, giữ nguyên chẩn đoán/vị trí |

Test M1b khóa các ca: alias/field rời, shared → mutable subplace, shared →
shared subplace, mở rộng loan, field lồng nhiều tầng; `this.x` + mutable method
bị từ chối; mutable method trên `const` receiver bị từ chối; const method trên
receiver có shared field borrow được chấp nhận; mutable method với shared field
borrow bị từ chối; receiver reborrow tạm thời; local value receiver; và 3
fixture `method_reborrow`, `callback_this`, `receiver_two_phase` vẫn xanh.

## 4. Giới hạn còn lại (M1c/M2/M3)

- Chưa thêm fixture `.loki` mới cho `this` và chưa chạy mutation test đổi tên
  biến/field — thuộc **M1c**.
- Method ngoài `TypeTable` bị coi là mutable; overload có cả `const` và
  non-const hiện coi là mutable (có thể báo oan trên receiver `const`).
- Call arguments vẫn không tạo loan (phạm vi L1); chưa model `->`, template,
  element type của index, upcast R4.
- Move/L0101 vẫn theo root (chưa theo place) — M2; NLL trên CFG — M3; `S` — M1d.
