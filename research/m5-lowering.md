# M5 - Python -> C++17 reference lowering, runtime traps, mutation tests

- **Ngày**: 2026-12-24
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Loki**: `c729d7f` + working tree M2/M3/M4/M5 (chưa commit)
- **Dụng cụ**:
  - `research/lowering.py` SHA-256
    `d34af77976502840d20eeb1e8581162ab3b94940a8d3ec0599d56bf0baa747c4`
  - `research/heimdall_l1.py` SHA-256
    `06508d02974b05037aad9d3612abea4984ae25f77546f0ffae8f4a1252cd6a80`
  - `research/test_m5.py` SHA-256
    `75e2a4723ca2347a42afb493bd1d0295ebbac42c688fabd0ffeaf0d451b38e66`
  - `research/measure_lowering.py` SHA-256
    `f81d8a54c4cc8ebc06fc7351d64292d078a81947ec2f50b07a144b0d344f8029`
  - `research/run_fixtures.py` SHA-256 (không đổi từ M4)
    `0bcc9791f8574eb9982d5b06c70a092fe0c5be85f8cd2c81c6ee5bf50d533aa6`
- **Toolchain đo được**: `clang++` qua PATH (`D:\Cpp\Clang\bin\clang++.exe`),
  biên dịch `-std=c++17 -O0 -w`. `g++` không có trên máy đo.
- **Phạm vi**: chỉ thêm/sửa file trong repo Loki; không sửa Vyn hay Iris.
- **Trạng thái**: **M5 đạt cổng ra** trên 29 fixture dương và 44 fixture âm:
  29/29 fixture dương biên dịch và chạy sạch với harness; 44/44 fixture âm bị
  checker từ chối trước khi lowering; `D_m5 = 14/14 = 1.00`, `F_m5 = 0/29`;
  `test_m5.py` 23 test OK; M1–M4 không hồi quy (73/73 fixture, 150 test
  M1–M4 OK). Lowering là **reference lowering** cho subset lab, không phải
  backend sản xuất hay LLVM codegen.

## 1. Định nghĩa "xong" của M5 (PLAN §5)

> **Lowering C++17**: hạ fixture xuống C++ để chạy thật, kiểm runtime trap,
> mutation test.

Điều kiện ra: mỗi fixture dương chạy đúng; mỗi bug tiêm bị checker bắt hoặc
trap runtime; `D`/`F` đo lại trên cùng tập; ghi rõ phần không chạy được nếu
thiếu toolchain. Fallback của PLAN: nếu lowering không biểu diễn được một luật
mà không thêm `unsafe` ngầm thì luật đó chưa chín — quay lại M2/M3.

**Fallback không kích hoạt**: không luật nào cần thêm `unsafe` ngầm để emit.
Mọi fixture dương biểu diễn được bằng C++17 an toàn (cộng prelude trap tường
minh); các trường hợp fixture-only không có định nghĩa trong repo (`Item`,
`save`) được emit tường minh dưới dạng placeholder struct / extern prototype
và harness stub, không bị bỏ qua im lặng.

## 2. Kiến trúc reference lowering

`research/lowering.py` là đường sản phẩm M5 (PLAN §6). Luồng:

```text
.loki source
  -> heimdall_l1.check_source  (gate: reject nếu còn diagnostic)
  -> Parser AST                 (M1–M4 parser)
  -> type/decl metadata         (struct, base, field, method, invariant)
  -> C++17 prelude + trap checks
  -> AST -> C++17 text          (Lowerer)
  -> optional generated harness (main + extern stubs)
  -> clang++ -std=c++17 -O0     -> run
```

Lowering **không** tự nới luật: `lower(src, check=True)` (mặc định) chạy
checker trước; nếu còn diagnostic thì raise `LowerError` mang mã/vị trí đầu
tiên. Cú pháp ngoài subset M5 raise `UnsupportedFeature` (con của
`LowerError`), không bị drop im lặng. `lower(..., check=False)` chỉ dùng cho
kiểm thử giới hạn lowering, không phải đường sản phẩm.

### 2.1. Bảng ánh xạ `.loki` -> C++17

| `.loki` | C++17 emit | Ghi chú |
|---|---|---|
| `int32` / `int64` / `uint32` / ... | `std::int32_t` / `std::int64_t` / `std::uint32_t` / ... | `map_type` |
| `vector<T>` | `std::vector<T>` | map đệ quy tham số template |
| `const T&`, `T&`, `T*` | giữ `const`/`&`/`*` | stripping lifetime `$a` sau khi checker đã xong |
| `lifetime<...>` | bị xoá khi emit | ranh giới chỉ ở checker M3 |
| `move(x)` | `std::move(x)` | checker đã bảo đảm không dùng lại object đã move |
| `drop(x)` | `loki::drop(x)` | hook lab, no-op cho kiểu trivial trong M5 |
| `make()` trong khai báo `T x = make()` | `T x = T{};` | value-init kiểu đích đã biết |
| `v[i]` | `loki::at(v, i, line, col)` | bounds trap `L0190` |
| `a / b`, `a % b` | `loki::div(a, b, ...)`, `loki::mod(a, b, ...)` | zero trap `L0190` trong thân; `"L0183"` trong contract predicate |
| `v.push(x)` | `loki::push(v, x)` | |
| `requires(...)` / `ensures(...)` | `loki::check(..., "L0183", ...)` | chỉ clause runtime; clause tĩnh đã bị/chứng bởi M4 |
| `invariant(...)` | check ở pre/post method (`"L0183"`) | kế thừa invariant theo base chain |
| `unsafe { ... }`, `unverified { ... }` | chỉ emit thân safe bên trong | **không** emit từ `unsafe` nào; contract vẫn còn |
| field con trỏ hàm | `ret (*name)(params){};` | params lấy từ AST parser M5 |
| method abstract (`;`) | `virtual ret name(params) const = 0;` | base/derived virtual/override đặt đúng thứ tự C++ |
| method bị override / có `override` | `virtual` trước hồi tiếp; `override` sau `const` | sửa lỗi thứ tự `const virtual` |
| struct base | `struct D : B { ... }` | thứ tự topo theo base chain |
| tham số/tên extern chưa định nghĩa (`save`) | prototype `ret save(params);` + stub trong harness | lấy signature từ funcptr field đích |
| kiểu fixture-only (`Item`) | `struct Item {};  // placeholder` | chỉ cho type không có định nghĩa trong fixture |

### 2.2. Thay đổi parser nhỏ phục vụ lowering

Ba thay đổi trong `research/heimdall_l1.py`, không đổi chẩn đoán của 73 fixture
và không đổi kết quả 150 test M1–M4:

1. `parse_member` lưu `params` trong node `funcptr` (cần để emit đúng chữ ký
   con trỏ hàm và extern prototype).
2. `parse_stmt` giữ token header của `for (...)` trong node `loop['header']`
   thay vì bỏ đi (cần để emit `for` C++17 đúng).
3. `parse_decl` không còn `skip('const')` trước tên hàm top-level: `const` có
   thể là qualifier kiểu trả về (`const int32& get(...)`). Trước đây
   `l0140_outlives_accept.loki` bị parse mất `const` ở kiểu trả về; nay giữ
   đúng và fixture vẫn được chấp nhận như cũ.

## 3. Phủ fixture dương

Tập dương M5 là toàn bộ fixture được `heimdall_l1.check_source` chấp nhận:
**29 fixture** = 6 borrow + 3 lifecycle + 12 nll + 8 contracts.

- Borrow (6): `callback_this`, `field_disjoint`, `method_reborrow`,
  `reborrow_after_move`, `receiver_two_phase`, `this_const_disjoint`.
- Lifecycle (3): `drop_branch_if`, `drop_flag_after_move`,
  `move_field_disjoint`.
- NLL (12): `l0140_outlives_accept`, `l0140_outlives_transitive_accept`,
  `l0140_param_match`, `l0140_this_accept`, `nll_drop_after_last_use`,
  `nll_for_move_ref_before_loop`, `nll_if_conflict_no_use_after`,
  `nll_if_else_use_inside`, `nll_inner_scope_release`,
  `nll_move_after_last_use`, `nll_reborrow_after_last_use`,
  `nll_write_after_last_use`.
- Contracts (8): `contract_borrow_boundary_ok`, `ensures_alias_result_ok`,
  `ensures_runtime_post`, `ensures_static_proven`, `invariant_valid`,
  `liskov_override_ok`, `requires_runtime_ok`, `runtime_invariant_method`.

Kết quả chạy thật: **29/29 biên dịch OK và chạy exit 0, không `LOKI-TRAP`**
(`test_m5.py::test_all_positive_fixtures_compile_and_run`,
`measure_lowering.py`). 44 fixture âm đều bị từ chối trước lowering với đúng
mã checker (`test_m5.py::test_all_rejected_fixtures_refused_before_lowering`).

### 3.1. Harness

`build_harness` sinh `main` xác định cho fixture: gọi mọi hàm top-level và
method của struct không abstract với tham số mặc định hợp lệ (scalar = 1, bool =
true rồi thử false nếu hàm có đúng một tham số bool, struct/vector default hoặc
size 1, tham chiếu có storage lvalue riêng). Hàm extern được stub rỗng
(`void save(Button&) {}`). Mỗi funcptr field của struct không abstract được
khởi tạo bằng một stub no-op cùng chữ ký (`__loki_fp_Button_onClick`), nên
method gọi field đó (`Button.click`) thực sự được gọi và chạy trong harness.
Chỉ funcptr field có kiểu trả về tham chiếu (không thể sinh giá trị trả về an
toàn) mới khiến method dùng nó bị bỏ khỏi lời gọi runtime nhưng vẫn được biên
dịch/type-check. Mỗi lời gọi nằm trong block riêng để tên `__argN` không trùng.

### 3.2. Runtime trap

Prelude C++17 định nghĩa:

```cpp
[[noreturn]] void trap(const char* code, const char* msg, int line, int col);
inline void check(bool ok, const char* code, const char* msg, int line, int col);
template <class C, class I> decltype(auto) at(C& c, I i, int line, int col);
template <class A, class B> auto div(A a, B b, int line, int col, const char* code = "L0190");
template <class A, class B> auto mod(A a, B b, int line, int col, const char* code = "L0190");
```

Trap in `LOKI-TRAP <code> @ <line>:<col>: <message>` rồi `std::abort()`. Ca
kiểm chứng trong `test_m5.py` và `measure_lowering.py`:

| Ca | Mã | Message | Nguồn |
|---|---|---|---|
| index ngoài bounds | `L0190` | `index out of bounds` | `loki::at` |
| chia 0 trong thân hàm | `L0190` | `division by zero` | `loki::div` |
| modulo 0 trong thân hàm | `L0190` | `modulo by zero` | `loki::mod` |
| chia/modulo 0 trong contract predicate | `L0183` | `division by zero` / `modulo by zero` | `loki::div`/`mod` với `"L0183"` |
| vi phạm `requires` | `L0183` | `requires violation: ...` | `loki::check` |
| vi phạm `ensures` | `L0183` | `ensures violation: ...` | `loki::check` |
| vi phạm `invariant` | `L0183` | `invariant (pre/post) violation: ...` | `loki::check` |

`L0183` tái dùng mã contract runtime của M4, kể cả khi predicate contract chia
hoặc modulo 0 (khớp `contract_runtime.py`); `L0190` là mã lab M5 cho bounds và
chia/modulo 0 trong thân hàm. Cả hai đều là trap xác định (line/col lấy từ AST
gốc), không phụ thuộc UB của C++.

## 4. Mutation testing và `D_m5` / `F_m5`

`research/measure_lowering.py` định nghĩa 14 cặp safe/mutant. Mutant đánh dấu
`// BUG`; ca **checker** phải báo đúng mã trên đúng dòng BUG; ca **runtime**
phải được checker chấp nhận, lower, biên dịch và trap đúng mã trên đúng dòng.
Nửa safe của mọi cặp phải checker-clean và compile/run không trap.

| # | Ca | Lớp | Bắt bởi | Mã | Bằng chứng |
|---|---|---|---|---|---|
| 1 | `dangling_return_local` | dangling | checker | `L0140` | `L0140 @ 1:27` |
| 2 | `double_move` | double-move | checker | `L0101` | `L0101 @ 2:38` |
| 3 | `use_after_move` | use-after-move | checker | `L0101` | `L0101 @ 2:50` |
| 4 | `wrong_field_borrow_alias` | wrong-field | checker | `L0120` | `L0120 @ 2:38` |
| 5 | `wrong_field_after_move` | wrong-field | checker | `L0101` | `L0101 @ 2:62` |
| 6 | `requires_static_false` | contract-static | checker | `L0181` | `L0181 @ 1:1` |
| 7 | `drop_after_move` | drop-error | checker | `L0101` | `L0101 @ 2:38` |
| 8 | `bounds_index` | runtime-bounds | runtime trap | `L0190` | `L0190 @ 1:38` |
| 9 | `division_by_zero` | runtime-divzero | runtime trap | `L0190` | `L0190 @ 1:39` |
| 10 | `modulo_by_zero` | runtime-divzero | runtime trap | `L0190` | `L0190 @ 1:38` |
| 11 | `predicate_division_by_zero` | runtime-contract | runtime trap | `L0183` | `L0183 @ 1:10` |
| 12 | `requires_runtime` | runtime-contract | runtime trap | `L0183` | `L0183 @ 1:1` |
| 13 | `ensures_runtime` | runtime-contract | runtime trap | `L0183` | `L0183 @ 1:1` |
| 14 | `invariant_runtime` | runtime-contract | runtime trap | `L0183` | `L0183 @ 2:5` |

Kết quả đo:

- **`D_m5 = 14/14 = 1.00`** (checker = 7, runtime = 7).
- **`F_m5 = 0/29 = 0.00`**: 29/29 fixture dương lower + compile + run OK,
  không trap.
- Nếu thiếu compiler: các ca runtime được đánh dấu `SKIP` (không tính là bắt
  được) và `F_m5` báo skipped; `test_m5.py` skip nhóm test runtime bằng
  `skipUnless`. Điều kiện này được kiểm bởi
  `test_measure_documents_skipped_runtime_without_compiler`.

## 5. Giới hạn và phần không mô hình

- **Không có runtime trap cho moved-state**: move-state do checker M2/M3 quyết
  định trước khi lower. Fixture dương `nll_for_move_ref_before_loop.loki` cố ý
  `move(n)` nhiều lần trong vòng lặp và được checker chấp nhận (NLL last-use);
  thêm trap moved-state runtime sẽ phá fixture này. Emit `std::move` chỉ xuất
  hiện trên chương trình đã qua checker; không có object đã move nào bị đọc
  trong code được chấp nhận.
- **Không có runtime borrow/alias check**: conflict borrow/`L0120`/`L0140` là
  trách nhiệm checker trước lowering.
- **Không chạm dynamic dispatch propagation, overload resolution, template,
  operator overloading**: lowering chỉ xử lý subset lab; method phủ định nghĩa
  được emit `virtual`/`override` tĩnh theo base chain hiện có.
- **Contract/invariant** vẫn giới hạn fragment M4 (không call/index/`old`/lượng
  từ); lowering chỉ emit check cho clause runtime, không bổ sung chứng minh.
- **Không ABI-compatible layout, không MIR/LLVM codegen, không port
  `selfhost/`**: đây là reference lowering để chạy thật fixture và đo trap.
- **Placeholder/extern**: `Item`/`save` theo fixture là tên chưa định nghĩa;
  lowering ghi rõ placeholder/stub thay vì bịa ngữ nghĩa. Chương trình thật
  phải định nghĩa các kiểu/hàm này.
- **Harness** là driver test tự động, không phải phần ngôn ngữ; funcptr field
  được khởi tạo stub no-op để method như `Button.click` chạy thật; chỉ funcptr
  trả về tham chiếu (không sinh được giá trị trả về an toàn) mới bị bỏ lời gọi
  runtime (vẫn compile/type-check).

## 6. Kiểm chứng đầy đủ

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **73/73 PASS** (10 borrow + 13 lifecycle + 28 nll + 22 contracts) |
| `python research/test_m5.py` | **23 tests OK** (gồm 29 fixture compile/run, trap, 14 mutation) |
| `python research/measure_lowering.py` | `D_m5 = 14/14 = 1.00`, `F_m5 = 0/29 = 0.00`, toolchain `clang++` |
| `python research/test_m4.py` | 38 tests OK |
| `python research/test_m3.py` | 42 tests OK |
| `python research/test_m2.py` | 31 tests OK |
| `python research/test_m1a.py` / `test_m1b.py` / `test_m1c.py` | 16 / 15 / 8 tests OK |
| `python research/measure_contract.py` | `D_contract = 19/19 = 1.00` |
| `python research/measure_borrow.py` | `D = 16/16 = 1.00` |
| `python research/measure_d.py` | `D = 14/14 = 1.00` |
| `python research/measure_s.py` | `clean=7/10 S=0.70` |

Tổng test M1–M5: **173 test OK**. Không sửa Vyn/Iris; `git status` của
`D:\project\Ivy\ivyc` (`106d8d2`) và `D:\project\vyn-iris` sạch.

## 7. Kết luận và bước tiếp

M5 đạt cổng ra: reference lowering hạ toàn bộ fixture dương sang C++17 an toàn,
chèn trap xác định cho bounds/chia-modulo/contract/invariant, 29/29 fixture
dương chạy đúng, 44/44 fixture âm bị chặn trước lowering, 14/14 mutation bị bắt,
`F = 0/29`. Không có luật nào cần `unsafe` ngầm, nên fallback quay lại M2/M3
không kích hoạt.

Bước tiếp theo: **M6** (Lean narrow spike), **M7** (spec delta cuối, fixture đề
xuất, kiểm cú pháp bằng `vyn_front.py`). Khi M7 chốt cú pháp Vyn, lowering
reference này cần được viết lại theo cú pháp/bố cục ABI đã chốt; các mã lab
`L0190` và cú pháp contract lab phải được thay bằng mã/cú pháp chính thức.
