# Bản nháp spec delta M5 - Reference lowering C++17 và trap runtime

- **Ngày**: 2026-12-24
- **Trạng thái**: **bản nháp M5** (PLAN §6: `SPEC-DELTA.md` hoàn chỉnh ở M7).
  Đây là chốt kỹ thuật của reference lowering M5 để M6/M7 dựa vào, không phải
  văn bản gửi thượng nguồn cuối cùng và không phải đặc tả backend Vyn.
- **Đối chiếu**: Vyn 0.7.0/Olympia `106d8d2`, `spec/ownership.md` cập nhật
  2026-12-20 (chỉ đọc); bản `spec/ownership.md` trong Loki là snapshot cũ 0.5.
- **Bằng chứng lab**: `research/m5-lowering.md`, `research/lowering.py`,
  `research/test_m5.py`, `research/measure_lowering.py`, 29 fixture dương +
  44 fixture âm trong `fixtures/`.
- **Cảnh báo**: lowering chỉ nhận chương trình đã qua checker M1–M4. Nó không
  thay thế checker, không chạy trên code chưa kiểm, và không phải LLVM/MIR
  codegen.

## 1. Lỗ hổng hiện tại của Vyn 0.7.0 liên quan M5

| # | Hiện trạng | Hệ quả |
|---|---|---|
| Lwr1 | Chưa có đường lowering chuẩn từ subset đã kiểm sang mã đích có kiểm tra runtime cho bounds/chia 0/contract | Checker đúng vẫn chưa có bằng chứng chạy thật; emit dễ bỏ rơi điều kiện runtime hoặc dựa vào UB của C++ |
| Lwr2 | Chưa quy định ngữ nghĩa emit cho `move`/`drop`/`make`, field con trỏ hàm, method abstract/override | Lowering dễ sinh mã không tương đương hoặc phải thêm escape hatch |
| Lwr3 | Chưa có mã trap thống nhất cho lỗi runtime của code emit (bounds, chia/modulo 0) tách khỏi chẩn đoán checker | Không đo được mutation runtime một cách xác định |
| Lwr4 | Chưa quy định emit cho ranh giới `unsafe`/`unverified` và việc xoá lifetime annotation | Nguy cơ emit `unsafe` ngầm hoặc kiểm tra bị mất sau khi hạ |
| Lwr5 | Chưa quy định cách xử lý tên kiểu/hàm fixture-only chưa định nghĩa khi lowering | Có thể bỏ qua im lặng hoặc làm thay đổi ngữ nghĩa |

Bản nháp này không đề nghị sửa `selfhost/`; chỉ ghi luật đích cho reference
lowering và các điểm M7 phải chốt lại.

## 2. Delta D-M5-1 - Cổng checker trước lowering

- Lowering đường sản phẩm **bắt buộc** chạy checker M1–M4 trước. Còn bất kỳ
  diagnostic nào thì **không lower** và trả lỗi mang mã/vị trí đầu tiên
  (`LowerError`).
- Cấu trúc ngoài subset lowering là lỗi tường minh (`UnsupportedFeature`),
  **không** được bỏ qua, cắt bỏ hay thay bằng `unsafe` im lặng.
- Lowering không được nới/suppress `L0101`, `L0120`, `L0140`, `L0150`,
  `L0180`–`L0182`.
- Chế độ bỏ qua checker (`check=False`) chỉ là công cụ kiểm thử giới hạn
  lowering, không phải đường sản phẩm.

## 3. Delta D-M5-2 - Ánh xạ kiểu và biểu thức sang C++17

```text
lifetime<...>                  -> xoá sau khi checker chấp nhận
int32 / int64 / uint32 / ...   -> std::int32_t / std::int64_t / std::uint32_t / ...
vector<T>                      -> std::vector<T>
const T&, T&, T*               -> giữ nguyên const / & / * sau khi xoá lifetime
move(x)                        -> std::move(x)
drop(x)                        -> loki::drop(x)          (hook lab)
T x = make()                   -> T x = T{};             (value-init kiểu đích)
v[i]                           -> loki::at(v, i, line, col)
a / b, a % b                   -> loki::div(a, b, line, col), loki::mod(a, b, line, col)
trong contract predicate       -> thêm "L0183" (chia/modulo 0 là vi phạm contract)
v.push(x)                      -> loki::push(v, x)
requires/ensures/invariant     -> loki::check(...)         (chỉ clause runtime)
struct D : B                   -> struct D : B { ... }
method không có thân (abstract)-> virtual ret name(params) const = 0;
method override                -> virtual ... const override
field con trỏ hàm              -> ret (*name)(params){};
unsafe { body } / unverified { body } -> chỉ emit body an toàn, không emit từ unsafe
```

- Lifetime annotation bị xoá vì đã được M3 kiểm; xoá không tạo quyền truy cập
  mới và không thay đổi thứ tự drop/loan trong chương trình được chấp nhận.
- `move(x)` chỉ xuất hiện trên object chưa moved theo checker; emitter không
  được chèn đọc/ghi object đã move. Checker là nơi quyết định move-state.
- Thứ tự qualifier C++ phải hợp lệ: `virtual` đứng trước kiểu trả về,
  `override` sau `const`; không emit `const virtual`.

## 4. Delta D-M5-3 - Trap runtime xác định

Trap emit theo dạng:

```text
LOKI-TRAP <code> @ <line>:<col>: <message>
```

rồi `std::abort()`. `<line>:<col>` lấy từ AST nguồn `.loki` để tái lập được.

| Điều kiện runtime | Mã lab | Message |
|---|---|---|
| index ngoài bounds (`v[i]`) | `L0190` | `index out of bounds` |
| chia 0 (`/`) trong thân hàm | `L0190` | `division by zero` |
| modulo 0 (`%`) trong thân hàm | `L0190` | `modulo by zero` |
| chia/modulo 0 trong contract predicate | `L0183` | `division by zero` / `modulo by zero` |
| vi phạm `requires` | `L0183` | `requires violation: ...` |
| vi phạm `ensures` | `L0183` | `ensures violation: ...` |
| vi phạm `invariant` (pre/post method) | `L0183` | `invariant (pre/post) violation: ...` |

- `L0183` tái dùng mã trap contract runtime M4, kể cả arithmetic chia/modulo 0
  khi đánh giá predicate hợp đồng (khớp `contract_runtime.py`); chỉ clause được
  M4 phân loại **runtime** mới sinh `loki::check` tương ứng (clause tĩnh vẫn do
  checker chứng/báo).
- `L0190` là mã **lab đề xuất mới** cho lỗi runtime của code emit
  (bounds/chia-modulo 0); M7 phải quyết định mã chính thức hoặc gộp vào bảng mã
  Vyn.
- Trap phải xác định, không dựa vào UB của C++ (ví dụ không để `vector::operator[]`
  hay chia nguyên C++ tự sinh hành vi không kiểm soát).

## 5. Delta D-M5-4 - Ranh giới an toàn khi emit

- Không tồn tại đường emit `unsafe` ngầm. `unsafe { ... }` và
  `unverified { ... }` là phạm vi phía checker; emitter chỉ hạ thân bên trong
  như mã an toàn thường và **vẫn emit** contract/invariant checks.
- Không thêm escape hatch thứ ba hay cú pháp tắt kiểm tra khi emit.
- Contract là trục độc lập với borrow: lowering không dùng contract để bỏ qua
  move/borrow check, và không dùng move/borrow để bỏ qua contract check.

## 6. Delta D-M5-5 - Tên fixture-only và harness kiểm thử

- Hàm chưa định nghĩa chỉ được nhận khi signature đến từ đích funcptr đã biết;
  emitter sinh prototype tường minh (`ret name(params);`) và harness test cung
  cấp stub rỗng. Không bịa thân hàm hoặc bỏ lời gọi.
- Kiểu fixture-only chưa định nghĩa (ví dụ `Item`) được emit thành placeholder
  struct rỗng có chú thích rõ `fixture-only placeholder type`; chương trình
  thật phải định nghĩa kiểu này.
- Harness `main` là driver test sinh tự động, không phải phần ngôn ngữ:
  - gọi mọi hàm top-level và method của struct không abstract với đối số mặc
    định hợp lệ;
  - dùng storage lvalue riêng cho tham số tham chiếu;
  - thử `true`/`false` khi hàm có đúng một tham số bool;
  - khởi tạo mọi funcptr field có thể stub bằng hàm no-op cùng chữ ký để method
    như `Button.click` chạy thật; chỉ funcptr trả về tham chiếu (không sinh
    được giá trị trả về an toàn) mới khiến method dùng nó bị bỏ lời gọi runtime
    nhưng vẫn biên dịch/type-check.

## 7. Delta D-M5-6 - Giới hạn có chủ đích (không mô hình hoá)

| Giới hạn | Lý do / trạng thái |
|---|---|
| Không có runtime moved-state trap | Move-state do checker M2/M3 quyết định trước lowering; fixture dương `nll_for_move_ref_before_loop` move trong vòng lặp và được chấp nhận, nên trap runtime sẽ báo giả |
| Không có runtime borrow/alias check | `L0120`/`L0140` là trách nhiệm checker trước lowering |
| Không dynamic dispatch propagation / overload / template / operator overload | Ngoài subset lab M5; virtual/override tĩnh theo base chain hiện có |
| Contract ngoài fragment M4 (call/index/`old`/lượng từ) | Không được emit hay tuyên bố đã kiểm |
| Không ABI-compatible layout, MIR, LLVM | Reference lowering chỉ để chạy thật fixture và đo trap; backend thuộc M7/hậu M7 |
| Không port `selfhost/` | Loki không sửa Vyn; cú pháp lab phải được M7 chốt và kiểm bằng `vyn_front.py` |

## 8. Câu hỏi mở cho M7

1. Mã chính thức cho bounds/chia-modulo 0 là mã mới (`L0190`?) hay gộp vào họ
   lỗi runtime hiện có?
2. Cú pháp contract/invariant lab sẽ là cú pháp Vyn chính thức nào, và trap
   runtime được đặt ở đâu trong đường biên dịch thật?
3. Relocation/uninitialized state (§9.3 DESIGN) sẽ được kiểm ở MIR/native hay
   có trap runtime bổ sung? Nếu có, xử lý ca loop-move đã chấp nhận thế nào?
4. ABI layout cho struct kế thừa/virtual, funcptr field và placeholder kiểu
   fixture-only khi có backend thật?
5. Có cần mã hoá thứ tự qualifier (`virtual`/`const`/`override`) và kiểu trả về
   `const T&` trong spec ngôn ngữ nguồn không, hay chỉ là chi tiết emit C++17?
