# M1a — Bảng kiểu tối thiểu, place `root.field`, `overlaps()`

- **Ngày**: 2026-12-24
- **Trạng thái**: M1a xong; kế tiếp M1b (chưa làm)
- **Phạm vi**: chỉ sửa `research/heimdall_l1.py` và thêm `research/test_m1a.py`
  trong repo Loki. Không sửa `D:\project\Ivy\ivyc` hay `D:\project\vyn-iris`.

## 1. Đã thêm gì

### Parser giữ `const` và reference

- `parse_type` nhận `const` đứng trước hoặc sau kiểu và chuẩn hoá về dạng
  `const T` (ví dụ `int32 const&` → `const int32&`); reference/pointer vẫn giữ
  dạng `T&`, `T*`.
- `parse_params` không còn bỏ `const`; tham số `const Rect&` được lưu đúng, nên
  `is_mut_ref('const Rect&')` trả `False` (trước đây `const` bị bỏ trước khi lưu).
- Method và hàm lưu cờ `const` (qualifier sau danh sách tham số) trong AST:
  `{'const': True/False}`. Field `const` giữ trong chuỗi kiểu nên
  `TypeTable` biết field đó const.
- Local `const int32& x = ...` được parse là `vardecl` (không còn bị hiểu nhầm
  `const` là tên kiểu).

### `TypeTable`

Lớp `TypeTable` dựng từ AST chương trình:

- `structs`: tên struct/class → `{name, base, fields, methods}`.
- `fields`: field theo tên, gồm `type`, cờ `const`, `kind` (`field`/`funcptr`),
  vị trí khai báo. Function-pointer member (như `onClick`) được xem là field để
  resolve `this.onClick`.
- `methods`: theo tên → danh sách overload, mỗi mục có `type` (kiểu trả về),
  `params` (kiểu + tên), cờ `const`, vị trí.
- `base_chain(type)`, `fields_of(type)`, `field(type, name)`, `methods_of(type)`,
  `method(type, name, want_const=None)`, `resolve_fields(type, names)` đều đi qua
  chuỗi kế thừa (base trước, derived sau).
- Chu trình kế thừa được ghi vào `cycles` và `base_chain` dừng khi gặp tên lặp,
  nên không đệ quy vô hạn.

### Place và `overlaps()`

- Lớp `Place`: `root_kind` (`local`/`this`), `root_name`, `segs` dạng tuple
  `('field', name)`, `('index',)`, `('deref',)`, kèm `root_type`/`type` đã
  resolve. Danh tính place (`==`, hash, `overlaps`) **chỉ** gồm root + segs;
  kiểu đã resolve không làm đổi place.
- `place_of(e)`: đọc place cú pháp `root.field[index]`, `*p`, bỏ `&`.
- `Checker.resolve_place(e)`: lấy root type từ `env` (local/param) hoặc
  `this_type` (method), rồi đi từng field qua `TypeTable` để điền
  `root_type`/`type`. Field kế thừa (`this.id` từ `Shape`) resolve được; field
  lạ cho `type=None` thay vì lỗi.
- `overlaps(a, b)`: cùng root và một chuỗi seg là tiền tố của chuỗi kia. Khác
  root hoặc field anh em (`r.w` × `r.h`) là rời nhau. `overlap` cũ giữ làm alias
  gọi `overlaps`; `strict_inner`/`render` dùng chung `_place_key`.
- `this` được thống nhất root `('this', 'this')`, `root_type` là tên struct; loan
  `this` của method lấy mutability từ cờ `const` của method (const method → `mut:
  false`). Trước đây self-loan dùng root_name là tên struct nên không khớp
  `place_of(this)`.

### Checker

- `Checker` dựng `TypeTable` một lần; các chỗ lấy target loan, move, assign, đọc
  (`check_read`, `mark_moved`, `walk_expr`) dùng `resolve_place`.
- `add_loan` kiểm bằng `overlaps` (M1b sẽ làm phần reborrow receiver/two-phase;
  M1a chỉ thay nền place + type table, giữ nguyên kết quả 8 fixture).

## 2. Kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/test_m1a.py` | **16 tests OK** |
| `python research/run_fixtures.py` | **8/8 PASS** (`fixtures=8 passed=8 fails=0`), không đổi chẩn đoán/vị trí |

Các nhóm test M1a:

- Parser: `const`/reference ở param, local, field, method `const`, trailing
  `const`.
- `TypeTable`: struct/base/field kế thừa, field `const`, method `const` +
  overload lọc theo const, param type, `resolve_fields` nhiều tầng, chu trình kế
  thừa.
- Place/`overlaps`: tiền tố `r` × `r.w`, anh em `r.w` × `r.h`, khác root, index
  × field, `this.side`, `strict_inner`, `render`, equality bỏ qua kiểu resolve.
- Checker: `grow(Rect& r)` resolve loan `r.w`/`r.h` với root type `Rect` và rời
  nhau; method `const` có `this` loan shared; field kế thừa/const/không tồn tại
  khi resolve `this.*`.

## 3. Chưa làm (thuộc milestone sau)

- **M1b**: reborrow cho method receiver (`this`) và two-phase call; hiện call
  site vẫn chưa tạo loan/reborrow nên `method_reborrow`,
  `callback_this`, `receiver_two_phase` xanh vì lý do cũ, chưa phải vì luật mới.
- **M1c**: fixture `this` dương/âm mới + mutation test đổi tên biến/field.
- **M1d**: đo `S` trên 10 pattern OOP.
- Chưa model: `->` (member qua pointer), element type của `index`, cast, upcast
  (R4), alias hai root khác nhau qua reference (chỉ kiểm cùng root), overload
  resolution theo chữ ký đầy đủ (hiện danh sách base + derived).
- Move vẫn theo `root_name` (M2 chuyển sang place); NLL chưa có (M3); `unsafe`
  vẫn bỏ qua (box C).

## 4. Kết luận

M1a đạt yêu cầu: có bảng kiểu tối thiểu (struct/field/base/method/`const`/
reference), biểu diễn place `root.field`, và `overlaps(place, place)` dùng tiền
tố trên root + seg thay vì so tên. Hai fixture `field_disjoint`/`alias_field` vẫn
được tách đúng bởi place path; các fixture còn lại không hồi quy. Việc nối luật
method receiver/two-phase và mutation test để lại cho M1b–M1c.
