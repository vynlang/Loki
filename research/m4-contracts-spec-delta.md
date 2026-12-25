# Bản nháp spec delta M4 - Contracts Tier 0, `invariant`, Liskov, trap runtime

- **Ngày**: 2026-12-24
- **Trạng thái**: **bản nháp M4** (PLAN §6: `SPEC-DELTA.md` hoàn chỉnh ở M7).
  Đây là chốt luật lab của M4 để M5/M6/M7 dựa vào, không phải văn bản gửi
  thượng nguồn cuối cùng.
- **Đối chiếu**: Vyn 0.7.0/Olympia `106d8d2`, `spec/ownership.md` cập nhật
  2026-12-20 (chỉ đọc); bản `spec/ownership.md` trong Loki là snapshot cũ 0.5,
  không dùng làm chuẩn.
- **Bằng chứng lab**: `research/m4-contracts.md`, `fixtures/contracts/*.loki`,
  `research/test_m4.py`, `research/measure_contract.py`,
  `research/contract_runtime.py`.
- **Cảnh báo cú pháp**: Vyn 0.7.0 **chưa có cú pháp contract/invariant gốc**
  trong parser; `requires`/`ensures`/`pre`/`post`/`invariant` dưới đây là cú
  pháp **lab** của `.loki`. Ở M7 toàn bộ delta và ví dụ phải được viết lại theo
  cú pháp Vyn được chấp nhận và kiểm bằng `research/vyn_front.py`; hiện tại
  `vyn_front.py` **không** nhận cú pháp lab (chỉ phục hồi lỗi parse), nên chưa
  thể kiểm cú pháp các fixture M4.

## 1. Lỗ hổng hiện tại của Vyn 0.7.0 liên quan M4

| # | Hiện trạng | Hệ quả |
|---|---|---|
| Ctr1 | Chưa có cú pháp/ngữ nghĩa contract (`requires`/`ensures`) và `invariant` cho struct/class trong Vyn 0.7.0 | OOP không thể khai báo tiền/hậu điều kiện hay bất biến đối tượng bằng ngôn ngữ |
| Ctr2 | Chưa có chính sách override contract / Liskov cho method kế thừa | Derived có thể siết pre hoặc nới post mà checker không có cơ sở báo |
| Ctr3 | Chưa có mô hình Tier 0 "chứng tĩnh nếu được, còn lại trap runtime xác định" | Contract sai có thể rơi vào UB hoặc bị bỏ qua không kiểm |
| Ctr4 | Chưa định nghĩa giao cắt contract với loan/borrow và `unsafe`/`unverified` | Nguy cơ contract trở thành escape hatch tắt borrow hoặc bị `unverified` suppress nhầm |
| - | Chưa có Tier 1 `verified` | M4 chỉ làm Tier 0; không tuyên bố chứng minh end-to-end |

Bản nháp này không đề nghị sửa `selfhost/`; chỉ định nghĩa luật đích và fixture
để thượng nguồn quyết định. Contract là **trục độc lập** với borrow/lifetime,
giao nhau ở biên hàm/method.

## 2. Delta D-M4-1 - Cú pháp contract và vị trí khai báo (lab)

```vyn
requires(expr)
ensures(result ...)
ensures(r: r ...)
int32 f(int32 n) { return n; }

struct Account {
    invariant(balance >= 0)
    int64 balance;

    requires(delta > 0)
    ensures(result >= 0)
    int64 add(int64 delta) { return this.count + delta; }
};
```

- Clause `requires`/`ensures` đứng trước chữ ký hàm/method, lặp được nhiều lần;
  thứ tự clause được giữ.
- `ensures` chấp nhận tên kết quả: `ensures(r: <expr>)`; `r` và `result` chỉ có
  nghĩa trong clause `ensures` đó. Tên mặc định là `result`.
- `invariant(expr)` là member của `struct`/`class` (đặt trước/sau field tùy vị
  trí member); có thể lặp nhiều lần.
- **Alias lab**: `pre(...)` = `requires(...)`, `post(...)` = `ensures(...)`.
  Alias chỉ để tương thích fixture/thử nghiệm; đề xuất ngôn ngữ giữ
  `requires`/`ensures` làm cú pháp chính.
- **Không có** `ignore`/`observe`, không có cú pháp tắt contract, không có
  `verified` trong M4. Không contract nào được phép bỏ qua im lặng.

> Ghi chú: đây là cú pháp lab, chưa được `vyn_front.py` xác nhận. Quyết định
> cú pháp Vyn cuối cùng (keyword, vị trí, tương tác annotation) để M7.

## 3. Delta D-M4-2 - Fragment pure/decidable và `L0180`

Predicate contract phải thuần, quyết định được, không side effect. Fragment lab:

**Được phép**

- hằng số nguyên/float/boolean, `true`, `false`;
- tham số scalar của hàm/method;
- field scalar của `this`: `this.field` hoặc bare `field` trong method/invariant;
- `result` hoặc tên kết quả, **chỉ trong `ensures`**;
- toán tử số học `+ - * / %`, so sánh `== != < <= > >=`, logic `! && ||`,
  unary `-`, dấu ngoặc.

**Bị từ chối với `L0180`**

- mọi lời gọi (`f(...)`, const method call, `old(...)`, `alloc`, FFI);
- indexing `a[i]`, deref `*p`, lấy địa chỉ `&x`;
- chuỗi và literal không phải scalar;
- tham số/field/result kiểu non-scalar, reference hoặc handle;
- `this` trần; field của object khác (`b.v`);
- `result`/tên kết quả trong `requires` hoặc `invariant`;
- định danh không xác định — **không được bỏ qua**;
- quantifier/đệ quy/inductive (ngoài cú pháp fragment).

Kiểu scalar lab: `bool`, `char`, `int`, `int8/16/32/64`,
`uint`, `uint8/16/32/64`, `size_t`, `usize`, `isize`,
`float`, `double`, `float32`, `float64`.

Clause vi phạm fragment báo `L0180` tại dòng/cột clause, kèm lý do và biểu thức;
clause không vào `contract_plan`. Kiểm tra fragment chạy trước kiểm tra tĩnh.

## 4. Delta D-M4-3 - Chứng tĩnh và obligation runtime

Với clause hợp lệ fragment, M4 phân loại:

1. **`requires` hằng**: evaluate với môi trường rỗng. False hoặc trap tĩnh
   (chia/modulo cho 0) → `L0181` tại clause. True → plan status `static`.
2. **`invariant` hằng**: cùng quy tắc; false/trap → `L0181`, true → `static`.
3. **`ensures` hằng / single-return constant**: nếu thân hàm top-level là đúng
   một `return <biểu thức thuần hằng>`, giá trị hằng được gán cho `result`
   (và tên kết quả nếu có). True → `static`; false/trap → `L0181`, note ghi
   giá trị thân trả.
4. **Call-site `requires` với tham số hằng**: khi gọi hàm top-level hoặc
   method phân giải được kiểu receiver tĩnh, nếu mọi tham số là biểu thức hằng,
   evaluate `requires` runtime của callee với giá trị đó. Vi phạm/trap →
   `L0181` tại vị trí call. Tham số không hằng → obligation ở lại `runtime`.

Các clause còn lại có status `runtime` trong `contract_plan` và được kiểm bởi
runtime trap. M4 **không** có prover tổng quát: không interval/symbolic/SMT/
flow-sensitive, không chứng minh thân method hay bảo toàn invariant.

## 5. Delta D-M4-4 - Trap runtime xác định `L0183`

Runtime evaluator (`research/contract_runtime.py`) kiểm **plan runtime** tại
biên, không phải interpreter toàn chương trình và không tạo UB.

- Caller cung cấp giá trị biên: tham số; snapshot field `this` trước/sau method;
  `result` cho `ensures`.
- Entry status `static` được bỏ qua (đã chứng tĩnh hoặc đã báo `L0181`).
- Thứ tự biên:
  - **hàm**: `requires` → (nếu đạt và có `result`) `ensures`;
  - **method**: invariant trên field trước → `requires` (field trước) →
    `ensures` (field sau/result) → invariant trên field sau; dừng ở nhóm lỗi
    đầu tiên;
  - **invariant**: kiểm invariant của type và toàn bộ base chain.
- Mọi vi phạm hoặc không thể evaluate xác định đều trả **`L0183`**:
  predicate false (`violation`); thiếu tham số/field/result (`missing value for
  '...'`); chia/modulo cho 0; operand sai kiểu; không signature khớp.
- Runtime trap là deterministic và không thực hiện hành vi không xác định.

## 6. Delta D-M4-5 - `invariant` và Liskov override `L0182`

### 6.1. Invariant

- `invariant(expr)` gắn với struct/class; predicate phải thuần theo §3.
- Invariant hằng false/trap → `L0181`; còn lại là obligation runtime.
- Runtime kiểm base invariant kế thừa cùng invariant của derived.
- M4 **chưa** gắn invariant với constructor/destructor/dropck hay chứng minh
  invariant được bảo toàn bởi mọi đường đi trong thân method; đó là giới hạn
  Tier 0 lab.

### 6.2. Liskov override — ordered syntactic identity

- Với method trong derived trùng tên + arity với method trong base chain, M4
  yêu cầu danh sách `requires` (theo thứ tự) và `ensures` (theo thứ tự) có cấu
  trúc biểu thức giống hệt base (`expr_key`, bỏ vị trí nguồn).
- Bất kỳ khác biệt nào — pre mạnh hơn, post yếu hơn, bỏ/thêm clause, đổi thứ
  tự, đổi tên kết quả, hoặc base không có contract mà derived thêm — báo
  **`L0182`** tại dòng/cột khai báo method derived.
- Đây là **bước đầu syntactic identity**, không phải so sánh ngữ nghĩa
  pre/post. Matching hiện theo tên + arity; chưa xử lý đầy đủ overload theo
  kiểu, `virtual`/`final` và virtual dispatch contract propagation.

## 7. Delta D-M4-6 - Giao cắt contract × borrow/lifetime

Contract **không** tạo/tiêu loan, không cấp quyền alias/mutation, không kéo dài
hay rút ngắn lifetime. Giao cắt ở biên:

| Tình huống | Luật | Kết quả |
|---|---|---|
| Predicate thuần đọc tham số/field scalar | Không tạo loan; clause không phải hành động borrow | Được phép khi loan hiện có hợp lệ |
| Gọi method `const` có `requires` khi đang có shared borrow | Method call là reborrow receiver (R3), không tạo loan xung đột mới | Chấp nhận nếu contract đạt |
| Gọi method mutable khi field đang shared-borrow | Contract không miễn trừ exclusivity | `L0120`; contract không "thắng" borrow |
| Ghi field trực tiếp khi shared borrow còn sống | `requires`/`ensures` của method không mở quyền ghi | `L0120` |
| `unsafe { }` | Vẫn kiểm contract và borrow/lifecycle (O3) | Contract sai vẫn báo `L0181`/`L0180` |
| `unverified { }` | Chỉ suppress B1 `L0120`; contract không bị suppress | Contract sai vẫn báo `L0181`/`L0180` |
| Contract vi phạm | Không suppress chẩn đoán borrow/lifetime | Hai trục độc lập; không có escape hatch |

Hệ quả: contract không thay thế borrow checker và không được dùng để hợp thức
hóa aliasing mutable.

## 8. Mã chẩn đoán M4

| Mã | Nghĩa | Tầng |
|---|---|---|
| `L0180` | Predicate ngoài fragment pure/decidable hoặc không hợp lệ (call, index, `old`, string, deref, non-scalar, unknown, `result` sai ngữ cảnh) | Checker tĩnh |
| `L0181` | Clause statically false/trap tĩnh, hoặc call-site `requires` với tham số hằng bị vi phạm/trap | Checker tĩnh |
| `L0182` | Override không lặp `requires`/`ensures` giống hệt base (Liskov syntactic identity) | Checker tĩnh |
| `L0183` | Contract/invariant violation hoặc evaluation không xác định tại runtime (thiếu giá trị, chia 0, operand sai kiểu, không signature khớp) | Runtime trap module |

Các mã M1–M3 (`L0101`, `L0120`, `L0140`, `L0150`) giữ nguyên; M4 không đổi
nghĩa hay vị trí của chúng. `L0183` chỉ do `contract_runtime.py` sinh, không
phải chẩn đoán của `heimdall_l1.check_source`.

## 9. Không model trong M4 / câu hỏi mở

- Không model: const-method call trong predicate; `length`/index array/slice;
  `old`-state; lượng từ/đệ quy/inductive predicate; contract propagation qua
  call lồng tùy ý hoặc virtual dispatch; overload resolution theo kiểu; constructor/
  destructor/dropck invariant; chứng minh thân method; Tier 1 `verified`.
- Không có full interpreter: caller phải cung cấp args/snapshot/result trung thực;
  module chỉ evaluate predicate tại biên.
- **Câu hỏi mở cho Vyn**: (1) cú pháp contract/invariant cuối cùng và vị trí
  clause; (2) policy Liskov ngữ nghĩa hay syntactic identity lâu dài; (3) có
  cho phép const method thuần trong fragment không; (4) mô hình `old`/trạng thái
  trước-sau; (5) invariant gắn constructor/destructor/dropck tới đâu; (6) có
  bao giờ thêm Tier 1 `verified` hay không.
- Các ca trên phải nằm ngoài phép đo `D_contract` (xem
  `research/measure_contract.py`, danh sách `UNCLASSIFIED`), không được báo bừa
  hay tính là đã kiểm.

## 10. Bằng chứng M4

- 22 fixture trong `fixtures/contracts/` (8 accept, 14 reject): accept sạch,
  reject đúng mã/vị trí, gồm biên borrow, O3 `unsafe`/`unverified`, fragment,
  Liskov, runtime invariant/method.
- `research/test_m4.py`: 38 test OK.
- `research/measure_contract.py`: `D_contract = 19/19 = 1.00`
  (static/borrow=15, runtime=4), 6 ca ngoài mô hình liệt kê riêng.
- Không hồi quy M1–M3: 73/73 fixture PASS, 150 test M1–M4 OK,
  `measure_borrow.py` 16/16, `measure_d.py` 14/14, `measure_s.py` 0.70.
- Chi tiết, hash dụng cụ và bảng giao cắt đầy đủ: `research/m4-contracts.md`.
