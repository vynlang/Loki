# M1c — Fixture `this` mới và mutation test đổi tên

- **Ngày**: 2026-12-24
- **Trạng thái**: M1c xong; kế tiếp M1d (đo `S`)
- **Phạm vi**: thêm 2 fixture trong `fixtures/borrow/`, thêm
  `research/test_m1c.py`; không sửa `D:\project\Ivy\ivyc` hay
  `D:\project\vyn-iris`.

## 1. Fixture mới

| Fixture | Hy vọng | Box | Chẩn đoán | Luật |
|---|---|---|---|---|
| `this_alias_mut_method.loki` | reject | A | `L0120 @ 12:14` | R1, R2, R3 |
| `this_const_disjoint.loki` | ok | A | none | R1, R2, R3, R5 |

- **Âm** (`this_alias_mut_method`): trong `Cell::bad`, giữ `int32& r =
  this.v` rồi gọi method mutable `this.bump()`; receiver reborrow `this`
  chồng loan `this.v` đang sống → L0120 tại vị trí `bump`.
- **Dương** (`this_const_disjoint`): `Pair::sum() const` giữ hai shared borrow
  rời nhau `p.left`, `p.right` rồi gọi `p.sum()` (const receiver shared) →
  chấp nhận; chứng minh reborrow receiver const chồng shared field borrow là
  hợp lệ và hai field rời qua `this` cùng sống được.

Cả hai fixture đều có đủ header `expect`, `expect-error` (fixture âm),
`expect-box`, `rules`; box A theo `classify_cpp.py`.

## 2. Chạy lại fixture method/receiver

`method_reborrow.loki`, `callback_this.loki`, `receiver_two_phase.loki` vẫn
PASS trong runner (không đổi chẩn đoán/kỳ vọng), cạnh 8 fixture cũ.

## 3. Mutation test đổi tên biến/field

`research/test_m1c.py` định nghĩa phép đổi tên whole-word với các tên **cùng độ
dài** (để giữ nguyên cột của chẩn đoán) và kiểm tra:

- `alias_field.loki`: `r`→`q`, `w`→`a`, `h`→`b`, `w2`→`x2`, `Rect`→`Quad`,
  `grow`→`make`; vẫn `L0120 @ 9:5`.
- `field_disjoint.loki`: đổi cùng kiểu; vẫn không có chẩn đoán, thấy `q.a` và
  `q.b`.
- `method_reborrow.loki`: đổi `Shape`/`Square`/`update`/`reset`/`side`/`tick`/
  `s` bằng tên cùng độ dài; vẫn xanh.
- `callback_this.loki`: đổi `Button`/`onClick`/`click`/`install`/`b`/`save`; vẫn
  xanh.
- `receiver_two_phase.loki`: đổi `sink`/`vector`/`Item`/`v`/`push`; vẫn xanh.
- `this_alias_mut_method.loki`: đổi `Cell`/`v`/`bump`/`bad`/`r`; vẫn
  `L0120 @ 12:14`, thấy `this.poke()`.
- `this_const_disjoint.loki`: đổi `Pair`/`left`/`right`/`sum`/`read`/`p`/`l`/`r`/
  `s`; vẫn xanh.

Kết quả: kết quả check chỉ phụ thuộc quan hệ place/type, không phụ thuộc tên cụ
thể của biến hay field.

## 4. Kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/test_m1c.py` | **8 tests OK** |
| `python research/run_fixtures.py` | **10/10 PASS** (`fixtures=10 passed=10 fails=0`) |
| `python research/test_m1a.py` | **16 tests OK** |
| `python research/test_m1b.py` | **15 tests OK** |

## 5. Giới hạn

- Mutation test dùng bảng đổi tên same-length cho 7 fixture trọng tâm, không
  phải fuzzer đổi tên tổng quát; đủ để chứng minh không so tên biến/field trong
  các luật M1.
- Kết quả vẫn là của Heimdall/classify box, không phải compiler Vyn.
- Các giới hạn M1b còn nguyên: method ngoài `TypeTable` coi là mutable, overload
  const/non-const chưa phân giải đầy đủ, call arguments chưa tạo loan, `->`/index
  element type chưa model, L0101 còn theo root (M2), NLL (M3), đo `S` (M1d).
