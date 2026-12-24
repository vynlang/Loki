# Safe C++ (D3390) — cách triển khai an toàn

- **Ngày**: 2026-12-23
- **Phạm vi**: đọc bản draft công khai <https://safecpp.org/draft.html> — **D3390**
  (2024-09-11, Audience SG23, Sean Baxter / Christian Mazakas), đối chiếu với Vyn
  **0.7.0 (Olympia)**, [research/safe-c.md](safe-c.md) và
  [research/contracts.md](contracts.md).
- **Trạng thái**: ghi chú tham khảo. Không phải đề xuất quay lại đường "C++ siêu tập
  có tập con an toàn" hay vá C++.

> **Đính chính tên gọi — đây là hai thứ khác nhau.**
>
> | | `safe-c-project/safe-c` | **Safe C++ (D3390) — tài liệu này** |
> |---|---|---|
> | Là gì | Fork Clang, **tập con** C++20/C, annotation tại chỗ | **Đề xuất siêu tập C++26**, opt-in theo file bằng `#feature on safety` |
> | Thư viện | libc++ hardening | `std2` viết lại (vector, string, string_view, box, choice…) |
> | Kiểm tĩnh | analyzer + attribute (`_Owned`, `_View`, `_Unsafe`) | **borrow checker trên MIR** giống Rust/NLL |
> | Mô hình đối tượng | giữ C++ | **relocation object model** mới (affine type system) |
> | Chứng minh máy | có `safe-c-lean` (Lean model theo từng luật) | **không có** formal/Lean; chỉ cài đặt trong Circle |
> | Trạng thái | alpha | proposal SG23, cài đặt trong Circle, chưa phải ISO |
>
> Bản `research/safe-c.md` nói về **cột trái**. Tài liệu này nói về **cột phải**.

---

## 1. Tóm tắt một trang

D3390 đề xuất mở rộng C++ (không phải ngôn ngữ mới) với bốn tuyên bố:

1. **Siêu tập của C++ có một tập con an toàn** — UB bị cấm phát sinh từ tập con an toàn.
2. **Ranh giới safe/unsafe rõ ràng** — muốn làm thao tác unsafe phải viết `unsafe`.
3. **Tập con an toàn phải đủ dùng** — bỏ con trỏ/union thì phải cho borrow/`choice` thay thế.
4. **Không phá code cũ** — bật từng file bằng `#feature on safety`; không bật thì như C++ bình thường.

Bốn nhóm an toàn và công nghệ dùng cho từng nhóm:

| Nhóm | Vấn đề | Công nghệ D3390 |
|---|---|---|
| **Lifetime safety** | use-after-free, dangling | **borrow checker** (`T^`/`const T^`, law of exclusivity, lifetime parameters, loan/region) |
| **Type safety** | null state, union đọc sai field | **relocation object model** (object khởi đầu uninitialized; `rel`/`cpy`/`drp`; owned place; `choice` + `match`) |
| **Thread safety** | data race | `send`/`sync` + interior mutability (`unsafe_cell`, `cell`, `ref_cell`, `mutex`, `shared_mutex`) + borrow checker |
| **Runtime checks** | OOB, chia 0, lock thất bại | **panic/abort xác định** (không phải UB) |

Triết lý trách nhiệm: *"whoever typed out the `unsafe` token is to blame"* (mượn
Rust). Một hàm `safe` phải sound với **mọi** giá trị đầu vào; nếu có đầu vào không
được phép thì hàm phải kiểm tra và panic/trả lỗi **trước** khi làm thao tác unsafe.
Hàm `unsafe` thì trách nhiệm thuộc người gọi — đúng chỗ họ viết `unsafe`.

> **Không có "chứng minh toán học" ở đây.** D3390 là thiết kế ngôn ngữ + cài đặt
> compiler (Circle), không có model hình thức hay proof checker như `safe-c-lean` hay
> Rattle. Nó cũng **không có contracts** (`pre`/`post`). Nếu ghép với đề xuất contracts
> của Vyn (`research/contracts.md`), contracts là phần bổ sung độc lập, không đến từ
> Safe C++.

---

## 2. Bối cảnh và lựa chọn "opt-in theo file"

- `#feature on safety` bật keyword mới (`safe`, `unsafe`, `cpy`, `rel`, `match`, `mut`)
  và **đổi object model** cho các function definition bắt đầu trong file đó.
- Cài đặt: mỗi token mang một **feature mask**; tokenizer chỉ promote thành keyword
  khi mask có `[safety]`. Chế độ object model của hàm được chốt tại thời điểm bắt đầu
  định nghĩa hàm. File khác trong cùng translation unit không bị ảnh hưởng.
- Đây là câu trả lời cho ràng buộc "không phá code C++ cũ": mọi thứ mới đều tự nguyện.

**Nhận xét cho Vyn.** Vyn không có ràng buộc này và chọn **an toàn mặc định**. Việc
"bật từng file" là giá phải trả của việc giữ tương thích C++ — đúng con đường
`research/safe-c.md` ghi là Vyn đã bỏ. Đọc D3390 để học *cơ chế* bên trong, không
phải để mang cơ chế opt-in sang.

---

## 3. `safe` context và các biên

### 3.1 `safe` là một phần của kiểu hàm

Giống `noexcept`: chữ ký có `safe` / không `safe` là **hai kiểu khác nhau**.

```cpp
using F1 = void(int);            // unsafe (mặc định, để tương thích)
using F2 = void(int) safe;       // safe
using F3 = void(int) noexcept;
using F4 = void(int) noexcept safe;
// F1 != F2, F3 != F4
// F2* -> F1* được (bỏ safe); F1* -> F2* không được (thêm safe là unsound)
```

- **`safe(expr)` operator**: hỏi trong unevaluated context xem lời gọi có safe
  không, dùng chung với `requires-clause`:

```cpp
template<typename F, typename... Args>
void spawn(F f, Args... args) safe requires(safe(f(args...)));
```

  Nhờ nó, overload `operator()(int) safe` được chọn còn `operator()(double)` (không
  `safe`) bị loại tại chỗ gọi. Cài đặt việc này "dễ": làm giống đường `noexcept`
  trong frontend (cờ trên expression).

### 3.2 Những gì bị cấm trong safe context

Liệt kê đầy đủ của D3390 — nhóm **không thể** kiểm bằng frontend, MIR hay runtime:

1. **Dereference con trỏ và reference cũ** (legacy ref — reference C++ truyền thống).
2. **Pointer offset** (cộng trừ con trỏ).
3. **Pointer difference**.
4. **So sánh thứ tự con trỏ** `<`, `<=`, `>`, `>=`.
5. **Truy cập field của `union`**.
6. **Gọi tên biến `static`/`thread_local` mutable** (nguy cơ data race; `thread_local`
   mutable cũng không giữ được law of exclusivity).
7. **Inline ASM**.
8. **Gọi hàm unsafe**.

Ngoài ra, **bất kể safe context hay không**, MIR analysis luôn bắt:

- dùng object chưa khởi tạo / khởi tạo từng phần / có thể chưa khởi tạo;
- hành động xung đột trên place chồng lấn với loan đang trong scope (use-after-free,
  iterator invalidation, law of exclusivity);
- **free region error** — tham số hàm không được sống lâu hơn ràng buộc trong chữ ký
  hàm.

Và **runtime checks luôn bật bất kể safe context**: OOB mảng/slice/`vector`, chia 0
(kể cả `INT_MIN / -1`), `ref_cell` khoá thất bại → panic/abort.

### 3.3 Ba dạng `unsafe` để thoát ranh giới

D3390 dùng **cùng một token `unsafe`** cho ba việc (Rust chỉ có unsafe-block):

**(a) `unsafe-block`** — `unsafe { ... }`:
- **không mở lexical scope mới** (khai báo bên trong vẫn nhìn thấy ở dưới);
- dùng như compound-statement được ở thân `if`/vòng lặp;
- có biến thể đặt trước **mem-initializer** (`: unsafe b(func())`), trước **condition**
  (`if (unsafe func())`), trước **match-body** (`_ => unsafe func();`).
- Vẫn là token kiểm tra được: grep `unsafe` là ra hết.

**(b) `unsafe` type qualifier** — ví dụ `std2::vector<unsafe String>`:
- Lý do: C++ có hàng tỷ dòng unsafe, unsafe-block không đủ để nối safe/unsafe, và
  template safe không "biết" tham số kiểu là unsafe.
- `unsafe` đi cùng **kiểu**, lan ("drill") qua template specialization như `const`/
  `volatile` — đó là lý do nó là qualifier của kiểu chứ không phải trạng thái
  expression như `noexcept`/`safe`.
- Trong safe context được phép: gọi member function unsafe trên object `unsafe`, gọi
  hàm unsafe mà tham số có `unsafe`, constructor unsafe khởi tạo kiểu `unsafe`.
- Khác biệt với cv-qualifier: `unsafe` **bị bỏ qua khi xét ref-relation** giữa hai
  kiểu, nhưng gắn vào prvalue sau lvalue-to-rvalue, pointer adjustment, truy cập
  subobject.
- Tác giả tự cảnh báo: lan quá rộng có thể phá dependency/khớp explicit instantiation
  → có thể phải hạn chế bằng token chọn (`typename T?`).

**(c) unsafe subscript** — `a[i; unsafe]`:
- Bỏ runtime bounds check ngay tại phép subscript, không mở unsafe context cho các
  phép khác (khác Rust `get_unchecked` phải bọc unsafe-block).
- Cho kiểu người dùng: `operator[]` thêm tham số cuối `std2::no_runtime_check`; hàm
  đó là unsafe function, nhưng điểm dùng `; unsafe` làm nó được dùng trong safe
  context.
- Toàn translation unit có thể tắt panic bằng `-no-panic` (tác giả gọi là biện pháp
  "drastic", chỉ để profiling).

**Nhận xét cho Vyn.** Vyn đã tách `unsafe` (quyền thô) khỏi `unverified` (B1+B2,
không quyền thô) — chi tiết hơn D3390. Chỗ D3390 đáng học là *grammar điểm dùng*:
`unsafe` như một token kiểm toán tại chỗ (`a[i; unsafe]`), thay vì cả khối. Với Vyn
nên cân nhắc một dạng "unsafe tại biểu thức" cho trường hợp hẹp (ví dụ bỏ bounds check
mà không mở toàn khối), nhưng **không** vay `unsafe` type qualifier trừ khi có nhu cầu
FFI rõ ràng.

---

## 4. Borrow checking — trái tim của mô hình

### 4.1 Khái niệm

- Hai loại **checked reference**: `T^` (mutable borrow) và `const T^` (shared borrow).
- **Law of exclusivity**: một place chỉ có một mutable borrow đang sống, **hoặc**
  nhiều shared borrow, không cả hai. Đây là thứ cho phép phân tích **cục bộ** (trong
  từng hàm) mà không cần whole-program analysis.
- **Loan** = hành động tạo borrow tới một place (ví dụ `^x`, `^const y`).
- **Region** = tập program point mà loan/borrow sống; lưu bằng bit-vector.
- **Lifetime constraint**: `'R1 : 'R2 @ P` nghĩa là "từ điểm P, region 1 sống ít nhất
  bằng region 2". Phát sinh khi gán và khi gọi hàm.
- Giải constraint bằng cách **lặp mở rộng region** cho tới khi mọi constraint thoả
  → có **inter-procedural live analysis** mà không cần xem thân hàm khác.

### 4.2 Scope ≠ liveness

- **Scope** = các điểm object **đã khởi tạo**; với relocation model, scope là **tập con
  của lexical scope** (object có thể bị `rel`/`drp` giữa chừng). Tính bằng
  **initialization analysis** (forward dataflow, gen-kill trên CFG → bit-vector).
- **Liveness** của borrow = các điểm borrow còn được dùng (dereference/indirect use).
  Tính bằng **live analysis** (reverse dataflow). Khi gặp load thì variable/region
  thành live, gặp store thì dead.
- Borrow checker duyệt các điểm: nếu có hành động làm mất hiệu lực (**invalidating
  action**) trên place chồng lấn với loan đang sống → lỗi.

Invalidating action gồm: đọc/ghi/move/drop trên place có mutable borrow sống; ghi lên
place có shared borrow sống; tạo mutable borrow mới trên loan shared đang sống; tạo
shared borrow mới trên loan mutable đang sống; "drop" là một loại **shallow write**.

### 4.3 Chữ ký hàm là hợp đồng sống

Không có whole-program analysis, nên borrow qua biên hàm được giải bằng **lifetime
parameters** + **outlives-constraints**:

```cpp
auto get_x/(a, b)(const int^/a x, const int^/b y) -> const int^/a { return x; }
auto get_y/(a, b)(const int^/a x, const int^/b y) -> const int^/b { return y; }
```

- Thân `get_x` không được trả `y`; thân `get_y` không được trả `x` (không có
  `where a : b`).
- Tại lời gọi: gán region **riêng** cho từng lifetime param của hàm, nối chuỗi
  `arg region → lifetime param → result region`. Caller giữ ràng buộc ở điểm gọi,
  callee giữ ràng buộc trong thân → không cần nhìn vào nhau.
- Vì thế `*ref2` sau khi `y` hết scope là lỗi: `get_y` khai báo kết quả buộc với
  `/b` (của `y`), nên loan trên `y` sống theo `ref2`.

### 4.4 Báo lỗi ba điểm B/A/U

Circle cố in đủ ba mốc, thường theo thứ tự từ dưới lên:

- **(B) Borrow** — nơi tạo loan (lvalue-to-borrow, tương đương `&`).
- **(A) Action** — hành động làm mất hiệu lực (drop, ghi, borrow xung đột).
- **(U) Use** — nơi dùng kéo dài liveness qua điểm A.

```
safety: during safety checking of int main() safe
  borrow checking: view.cxx:14:11
    println(view);
  use of view depends on expired loan
  drop of s between its shared borrow and its use
  invalidating operation at view.cxx:11:5
    s = "A different string";
  loan created at view.cxx:8:28
    std2::string_view view = s;
```

Đáng chú ý: tác giả cố ý **không** in toàn bộ chuỗi constraint (dù có thể), vì sợ
làm người đọc choáng.

### 4.5 Lifetime parameters, canonicalization, template

- Cú pháp: `/(a, b where a : b)` đặt sau tên hàm/class (ví dụ `class string_view/(a)`,
  `void func/(a) (int^/a x)`). Không trộn vào danh sách type parameter như Rust.
- **Lifetime normalization**: sau chuẩn hoá, tham số và kiểu trả về có lifetime bound
  hoàn toàn, chỉ trỏ tới lifetime param của **chính hàm** (không trỏ ra ngoài class).
  **Elision**: nếu kiểu chưa bound là class bao ngoài → dùng lifetime của class; tham
  số hàm chưa bound → sinh elision lifetime param; kiểu trả về chưa bound + có
  `self` → lấy lifetime trên `self` (nếu chỉ một); nếu cả hàm chỉ một lifetime param
  → lấy param đó; còn lại là ill-formed.
- **Canonicalization**: coi lifetime param là đỉnh, outlives-constraint là cạnh có
  hướng → tìm **strongly connected components (SCC)**, gộp chu trình. Hai chữ ký khác
  cách viết nhưng cùng đồ thị SCC là **cùng kiểu** (ví dụ `/(a,b where a:b)` và
  `/(a,b where b:a)` với tham số đổi chỗ).
- **Template**: lúc đầu thêm `typename T+` để đánh dấu tham số có lifetime binder;
  specialization sinh **template lifetime parameter** ẩn cho từng binder (ví dụ
  `T0.0.0`), thay lifetime arg bằng proxy để **dedup** instantiation, rồi hoist
  lifetime arg ra ngoài specialization (`Pair<string_view,string_view>/a/b`). Vấn đề
  `std::is_same` và specialization được xử lý bằng cách strip binder khi so khớp.
  **Post-submission (11/2024)**: đề nghị bỏ hẳn `typename T+`, **luôn** sinh template
  lifetime parameter, dùng proxy lifetime; named lifetime phải được dùng bởi non-static
  data member (nếu không ill-formed), còn template lifetime thì không bắt buộc.

### 4.6 Destructor và drop check

- Destructor do người dùng viết được coi là "dùng" mọi lifetime của data member → nếu
  container giữ pointer (không phải member trực tiếp) thì phải có **`__phantom_data`
  `T`** để "khai báo" rằng destructor có thể dùng lifetime của `T`.
- **`[[unsafe::drop_only(T)]]`** (giống `#[may_dangle]` của Rust): hứa rằng destructor
  chỉ *drop* `T`, không load/store qua nó → cho phép container giữ borrow đã dangling
  được drop. Hiện bị đánh dấu unsafe; tác giả muốn compiler tự kiểm để thành safe.
- **`drp x`**: gọi destructor sớm và đánh dấu uninitialized; là **first-class**, chỉ
  thực hiện *drop use* lên lifetime của operand (không phải normal use như `drop(v)`
  của Rust — nên Rust phải báo lỗi khi drop `Vec<&T>` chứa borrow dangling, còn
  `drp` của Safe C++ thì không, nhờ `drop_only` + phantom).

### 4.7 Quy trình MIR 7 bước (implementation guidance)

Tác giả nói thẳng: **phần "thông minh" của ownership/borrowing nằm ở middle-end,
trên MIR**. Thứ tự:

1. **Initialization analysis** — forward dataflow trên CFG, gen-kill memo hoá bit-vector
   theo basic block + fixed-point; phát lỗi dùng place uninit / partial / maybe-init.
2. **Live analysis** — cấp region variable cho từng lifetime binder của local; reverse
   dataflow tìm điểm region live/dead (cũng gen-kill nhưng ngược chiều).
3. **Variance analysis** — xác định variance của lifetime parameter (đi qua định nghĩa
   class có lifetime binder và đệ quy data member) để quyết định chiều constraint.
   Tác giả dẫn `cve-rs` như minh chứng: sai variance → lỗ hổng soundness.
4. **Type relation** — phát lifetime constraint khi gán giữa hai object có region
   variable; chiều do variance quyết định. Dùng SCC của canonical type thay vì lifetime
   param khai báo để giảm số region phải giải.
5. **Solve constraint equation** — lặp mở rộng region variable cho tới khi thoả mọi
   constraint → inter-procedural live analysis (biết loan sống kể cả xuyên lời gọi).
6. **Borrow checking** — duyệt CFG, kiểm invalidating action trên mọi loan in-scope;
   kiểm cả điểm kết thúc không hợp lệ của free region.
7. **Drop elaboration** — MIR **biến đổi**, không chỉ là representation phân tích: xoá
   drop của place uninit, thay drop partial bằng drop subobject đã init, bọc drop
   maybe-init bằng **drop flag**.

Công cụ: Circle có `-print-mir` và `-print-mir-drop` (trước/sau drop elaboration).
Pipeline `AST → MIR → LLVM` thay hẳn `AST → LLVM` cũ; tác giả cho là viết codegen mới
không phải đầu tư quá lớn, nhưng MIR khó hơn emit LLVM trực tiếp.

**Chỗ khó nhất** (theo tác giả): không phải dataflow, mà là **frontend**: lifetime
parameter trên hàm/class buộc "lifetime-qualified type" ở mọi nơi có kiểu; template
specialization phải dedup bằng proxy lifetime; **normalization + canonicalization**
không có tiền lệ trong C++, tác giả gọi là "most frustrating and error-prone work".
`unsafe` type qualifier cũng khó vì `const`/`volatile` không cho nhiều hướng dẫn.

---

## 5. Explicit mutation (`mut`)

- Mặc định overload resolution **ưu tiên const** (`const T^`), ngược C++ (ưu tiên
  non-const). Lý do: non-const reference mặc định tạo mutable aliasing, "buộc borrow
  checker vào nút thắt", và là một lý do **không thể borrow-check code C++ hiện có**.
- Thao tác unary đầy đủ: `^x` mutable borrow; `^const x` shared borrow; `&x` lvalue
  reference; `&const x` const lvalue ref; `&&x` rvalue ref; `addr x` pointer;
  `addr const x` const pointer.
- Trong object model mới, **expression có thể mang kiểu reference**; gọi tên reference
  cho ra lvalue kiểu reference chứ **không tự deref** (vì deref legacy ref là unsafe,
  nên reference trong Safe C++ giống con trỏ: truyền được trong safe context, không
  deref được).
- **`mut` mutable context**: đặt trước một *cast-expression*; chỉ lan xuống
  unary/postfix/primary bên trong, **không** vào binary expression hay index operand
  (precedence thấp hơn). Ví dụ `mut A[0] += B[0]`: `A` mut, `B` const;
  `mut A[B[0]] += 1`: `B[0]` vẫn const, muốn cả hai phải `mut A[mut B[0]] += 1`.
- Hệ quả: **mọi mutation đều explicit**. Không thấy `mut`/`^`/`&`/`&&` trước tham số
  thì yên tâm hàm không sửa nó.

**Nhận xét cho Vyn.** Vyn 0.7 đã có `T&` (exclusive) / `const T&` (shared) và const
overload (O5). Cơ chế `mut` context là một ý tưởng cú pháp gọn đáng nghiên cứu nếu
sau này muốn làm mutation rõ hơn mà không phải viết `&`/`^` khắp nơi — nhưng không
cấp bách.

---

## 6. Relocation object model — chỗ đáng học nhất cho Vyn

Đây là câu trả lời của D3390 cho "type safety" (không có null state) và là phần gắn
trực tiếp với **vòng đời giá trị (copy/move/drop)** của Vyn.

### 6.1 Nguyên tắc

- Object **bắt đầu uninitialized**; dùng trước khi khởi tạo là lỗi biên dịch.
- `rel x` — **relocate/destructive move**: chuyển giá trị sang object mới, `x` thành
  **uninitialized**.
- `cpy x` — copy construct, `x` vẫn initialized.
- Kiểu trivially copyable + trivially destructible: copy từ lvalue được **ngầm**.
  Kiểu khác: compiler **bắt buộc** viết `rel` hoặc `cpy` (hoặc gắn `[[safety::copy]]`),
  nếu không báo "implicit copy from lvalue … not allowed".
- Vì sao token lạ `rel`/`cpy`/`drp`: tránh trùng identifier phổ biến và tìm kiếm code.
- **Owned place**: chỉ local variable hoặc subobject của nó. `rel`/`drp` chỉ áp dụng lên
  owned place → không `rel` qua deref, qua subscript động, hay subobject biến global.
  Vì `std::tuple`/`std::array`/`std::variant` trả element qua accessor trả reference,
  chúng **không** relocate được. D3390 thêm kiểu first-class: tuple `(T0, T1)`, mảng
  `[T; N]`, **slice `[T; dyn]`** (fat pointer 16 byte = con trỏ + length), và `choice`.
- Mảng builtin, mảng mới, slice: subscript OOB → **panic**; dùng `a[i; unsafe]` để bỏ.
- **`operator rel(T)`** — relocation constructor (special member mới):
  - user-defined: tự sửa địa chỉ nội bộ (sentinel trong linked list/map);
  - `= trivial`: `box`, `unique_ptr`, `rc`, `arc`, `shared_ptr`…;
  - `= default`: kiểu có dtor safe → trivial; aggregate → member-wise; còn lại →
    move-construct rồi destroy operand cũ;
  - `= delete`: **pin** kiểu (không relocate được; `rel` là SFINAE failure) — thay
    cho `Pin` của Rust.
  - **Luôn `noexcept`**: vì assignment dùng **drop-and-replace** bằng relocation
    constructor; nếu nó throw sẽ để object ở trạng thái uninit bất hợp lệ → panic/terminate.
- Vòng đời ngắn gọn:

```cpp
std2::string s;                 // uninitialized
s = std2::string("Hello ");     // initialized
mut s.append("World");          // explicit mutation
std2::string s2 = rel s;        // s -> uninitialized
std2::string s3 = cpy s2;       // s2 vẫn initialized
```

- Khi `rel` nằm trong control flow, object có thể **maybe/uninit** → drop flag;
  **drop elaboration** xử lý như §4.7.

### 6.2 So với Vyn 0.7.0

Vyn 0.7 **chưa có** vòng đời giá trị copy/move/drop hạng nhất (vẫn là ô mở, chuỗi V
của Iris). D3390 là một thiết kế hoàn chỉnh, nhỏ, cho đúng ô đó — nhưng có **giá**:

- Thay đổi object model nền: object uninit mặc định, assignment = drop-and-replace,
  relocation constructor là special member, thay đổi calling convention (§8.2);
- Chỉ relocate được **owned place** → phải có tuple/array/choice first-class; không
  relocate được qua `std::tuple`/`std::array` cũ;
- Hàm `swap` qua reference là lỗi (không relocate ra khỏi `*a`).

Vyn có thể vay *ý tưởng* mà không vay nguyên xi:

1. **Owned place** là một định nghĩa sạch cho "tôi được phép move/drop cái gì".
2. **Drop elaboration + drop flag** là phần bắt buộc của bất kỳ move model nào có
   control flow — Vyn sẽ phải có khi chốt move/drop.
3. **Drop-only / may_dangle + phantom data** cho container là bài học về drop check:
   container giữ reference chết được thì phải khai báo/kiểm.
4. **Relocation constructor + pin (`= delete`)** là lời giải cho kiểu nhạy địa chỉ;
   Vyn nên ghi rõ đây là lựa chọn tham khảo, không phải copy.
5. **Không nên** vay mô hình affine/uninit mặc định nếu Vyn muốn giữ giá trị mặc định
   được khởi tạo — chi phí dạy người mới và ABI khá lớn (xem `research/safe-c.md` về
   việc Vyn ưu tiên dễ hiểu).

---

## 7. `choice` + pattern matching

- `choice` là discriminated union an toàn, tương đương `enum` của Rust; **không** thay
  `enum` C++ (enum C++ có thể giữ giá trị ngoài enumerator → không exhaustive được).
- Chỉ giữ giá trị thuộc alternative đã khai báo; không có chuyển đổi an toàn sang
  underlying type → phải dùng `match` để đọc.
- `match` exhaustive, có wildcard `_`; pattern gồm structured `[p1, p2]`, designated
  `[x: p1]`, choice `.alt(p)`, variant `{type}`, test (literal, range `..`/`..=`),
  disjunction `|`, rest `..`, binding với 6 mode (`cpy`, `rel`, `^`, `^const`, `&`,
  mặc định) và match-guard `if (...)`.
- `std2::optional`/`std2::expected` viết bằng `choice` + `match` (không có `operator*`
  UB như `std::optional`/`std::expected`); gọi `.unwrap()`/`.expect()` thì panic nếu
  không có giá trị.

**Nhận xét cho Vyn.** Vyn 0.7 có `expected<T, E>`/`discard` (O4) nhưng tài liệu này
không thấy `choice`/`match` như một sum type đầy đủ. Nếu Vyn muốn an toàn kiểu đầy đủ
cho lỗi/option, `choice` + exhaustiveness là hướng đã chứng minh (Rust `enum`); cần
đối chiếu với cú pháp `switch`/`nextcase` của Vyn.

---

## 8. Interior mutability và thread safety

### 8.1 Interior mutability

- **`std2::unsafe_cell<T>`** = `UnsafeCell`: hàm `get` **safe** nhưng trả `T*` (bỏ
  const qua `const_cast`), deref pointer vẫn unsafe. Đây là "lỗ hổng hợp pháp" duy
  nhất quanh law of exclusivity.
- Bốn kiểu chuẩn: `cell<T>` (get/set, single-thread), `ref_cell<T>` (nhiều đọc/một
  ghi single-thread, panic nếu tranh chấp), `mutex<T>` (đa luồng, exclusive),
  `shared_mutex<T>` (đa luồng read-write).
- Ví dụ `mutex`: `lock()` trả `lock_guard/(a)`; guard giữ lifetime tới mutex; `borrow`
  của guard trả `T^` buộc với lifetime guard → borrow checker cấm dùng `T^` sau khi
  guard hết scope (unlock). Đây là cách giữ "mượn dữ liệu trong lock" an toàn.
- Tác giả thảo luận `shared T^` (Ante): tách "shared mutable" khỏi `const`, tránh
  cast-away-const; C++ khó hơn vì type system hiện có.

### 8.2 `send`/`sync`

- `std2::send`, `std2::sync` là **interface** (trait); gắn bằng
  `[[unsafe::send(...)]]`/`[[unsafe::sync(...)]]`, truy vấn bằng `T~is_send`/`T~is_sync`.
- `rc<T>`: `send(false)` (non-atomic refcount). `arc<T>`: send/sync nếu `T` send&sync.
  `cell<T>`: `sync(false)`. `mutex<T>`: send/sync nếu `T` send.
- `thread` constructor có `requires`: mọi arg `send`, gọi `safe(mut f(rel args...))`,
  và outlives `/static` — nên truyền borrow của biến stack bị borrow checker từ chối
  (vì stack không sống `/static`); biến global mutable vốn đã cấm trong safe context;
  global const share được nếu `sync`.
- Đây là ví dụ mẫu của triết lý "hàm safe phải sound với mọi input": thư viện an toàn
  gánh trách nhiệm thay người dùng.

**Nhận xét cho Vyn.** Mô hình Vyn 0.7 không có `send`/`sync`/interior mutability;
nếu Vyn thêm thread an toàn, đây là thiết kế tham khảo đầy đủ. Lưu ý `unsafe_cell` là
unsafe bên trong thư viện chuẩn — tức cần biên khai báo tin cậy; khớp với `unsafe`/
`unverified` của Vyn.

---

## 9. Vấn đề chưa giải quyết (tác giả tự nêu)

1. **Expression-outlives-constraint** cho variadic: `make_unique<T>(args...)`,
   `emplace_back` không truyền được ràng buộc lifetime từ return về parameter →
   khó dùng. Cần cú pháp kiểu `where(T : T(rel args...))`; phải lowering biểu thức
   xuống MIR, tạo region, giải constraint để suy ra.
2. **Function parameter ownership vs ABI**: Itanium ABI **caller** destroy argument
   sau khi callee trả về → chồng với relocation (callee relocate tham số ra local
   thì object bị destroy hai lần). D3390 quy định **callee** destroy tham số của mình.
   Ba calling convention: `__relocate` (callee destroy), `__legacy` (mặc định),
   `__unified` (function pointer chứa được cả hai; dùng bit cao discriminator; chuyển
   unified → legacy/relocate trả nullptr nếu lệch). Function pointer type phải mang
   ABI info.
3. **Non-static member function với lifetime**: chưa hỗ trợ lifetime param trên
   member function khi class bao ngoài có lifetime param; phải viết rõ `self^`/
   `Foo^/a self`. Đề xuất tương lai: ref-qualifier `^`, `const^`, `rel`.
4. **Relocation out of references**: `swap(T^ a, T^ b)` kiểu Rust không dịch được vì
   `*a` không phải owned place. Matsakis: có thể sound nếu relocate lại trước khi
   hàm trả về, nhưng nhiều unwind path (panic/dtor) làm khó. Liên quan P3166
   `throw()`/noexcept đầy đủ và cho container panic khi OOM; tác giả gọi đây là
   "ripe low-hanging fruit".

---

## 10. Chi phí triển khai (số tác giả nêu)

- **~18 tháng** để thiết kế + cài đặt toàn bộ trong Circle (chủ yếu một người).
- Chia sẻ với công nghiệp: cần thêm **~18 tháng** nữa mới có ngôn ngữ + stdlib đủ cho
  đánh giá đại trà.
- Kết luận phần trình bày SG23 St Louis 2024: poll "promise more committee time on
  borrow checking" — SF 20 / WF 7 / N 1 / WA 0 / SA 0. D3390 **chưa** được ISO chấp
  nhận; là proposal.
- Những thứ phải làm: frontend lifetime-qualified type, canonicalization/normalization,
  template lifetime dedup; middle-end 7 pass; stdlib `std2` (borrows, choice, tuple/
  array/slice, interface/interface template cho iterator, send/sync, fmt…).
- Thông điệp tác giả: "không phải impossible"; nếu C++ không đi tiếp thì vì thiếu
  quyết định, không vì thiếu kỹ thuật.

**So với `safe-c-lean`.** Safe C (bản fork Clang) có model Lean theo từng luật + cột
"not modeled". D3390 **không** có — Circle là implementation + test chương trình mẫu,
chưa có model hình thức. Vì thế không được nói "D3390 đã chứng minh an toàn".

---

## 11. Đối chiếu Vyn 0.7.0

| Trục | Vyn 0.7.0 (Olympia) | Safe C++ D3390 | Ghi chú |
|---|---|---|---|
| Mặc định an toàn | safe by default; biên `unsafe`/`unverified`/`extern` | opt-in theo file (`#feature on safety`), `safe` là specifier kiểu hàm | Vyn có lợi thế ngôn ngữ mới; không vay opt-in |
| Borrow | `T&` exclusive / `const T&` shared; `lifetime<$a,$b>` trước hàm; placement `const int32& $a x` | `T^` / `const T^`; `/(a,b where a:b)`; binding theo vị trí | Hình thức khác, ý nghĩa gần nhau; D3390 chi tiết hơn về variance/SCC/proxy |
| Borrow checker | NLL-lite (O5), last-use + reborrow; spike Lean state machine | full NLL trên MIR, 7 pass, region bit-vector, variance | Vyn nên vay **mô hình 7 bước** khi mở rộng; hiện chưa có MIR/constraint solver |
| Biên `unsafe` | `unsafe` (A+C2) vs `unverified` (B1+B2) | một token `unsafe` cho block/type qualifier/subscript | Vyn tách chi tiết hơn; điểm dùng hẹp `a[i; unsafe]` đáng nghiên cứu |
| Vòng đời giá trị | copy/move/drop **chưa có** (mở) | relocation object model đầy đủ (`rel`/`cpy`/`drp`, owned place, drop flag, `operator rel`) | Đây là bài học lớn nhất cho Vyn; xem §6 |
| Sum type | `expected<T,E>` + `discard` (O4) | `choice` + `match` exhaustive; `std2::optional`/`expected` | Vyn có thể cần sum type/exhaustiveness đầy đủ |
| Type safety | không null/pointer thô trong safe; `T*` chỉ unsafe/FFI | uninit-by-default, `box` không null, `rel` bắt buộc | Mức bảo đảm gần nhau cho null; relocation khác đường |
| Con trỏ/FFI | `T*` chỉ unsafe/FFI; `import c`/`import cpp` | cấm deref/offset/diff/so sánh trong safe; `unsafe` qualifier để nối legacy | Khác cách làm biên; `unsafe` qualifier chỉ nên vay khi có nhu cầu FFI |
| Thread | không có model send/sync trong baseline | `send`/`sync`, interior mutability | Tham khảo nếu Vyn thêm thread |
| Runtime checks | bounds check/tràn → nguyên tắc trap | panic/abort OOB, div0, lock | Cùng triết lý "deterministic trap, không UB" |
| Contracts | đề xuất Tier 0/1/2 (`research/contracts.md`) | **không có** | Contracts là phần Vyn tự thêm |
| Chứng minh máy | đề xuất Lean spike hẹp | không có (không Lean); đối thủ là `safe-c-lean` ở bản fork Clang | Vyn có thể khác biệt = an toàn mặc định + Lean per-rule |

---

## 12. Bài học cụ thể nên mang đi (không phải siêu tập C++)

1. **Mô hình 7 pass MIR** là bản đồ triển khai: init analysis → live analysis →
   variance → type relation → solve constraints → borrow check → drop elaboration.
   Bất kỳ Vyn checker đầy đủ nào cũng cần đủ bảy loại thông tin này, dù biểu diễn khác.
2. **Variance là bắt buộc để sound** (cve-rs). Trong Lean spike / Python reference,
   nếu chưa model variance thì phải ghi rõ "not modeled" như `safe-c-lean`, đừng ngầm
   coi là đã có.
3. **Báo lỗi B/A/U** là mẫu tốt cho diagnostic Vyn: luôn chỉ (B) loan tạo ra, (A)
   hành động làm mất hiệu lực, (U) chỗ dùng kéo dài. Rất hợp với fixture âm của Vyn.
4. **Chữ ký hàm là hợp đồng sống** (inter-procedural live analysis không cần
   whole-program): gần như chính cái `lifetime<$a,$b>` của Vyn đang hướng tới. D3390
   cho thấy còn thiếu gì: outlives `where`, SCC canonicalization, free-region check.
5. **Owned place + drop elaboration + drop flag** là bản thiết kế mẫu cho vòng đời
   giá trị còn thiếu của Vyn; vay ý tưởng, không vay `rel`/`cpy` bắt buộc hay mô hình
   uninit mặc định nếu trái mục tiêu dễ hiểu.
6. **Drop-only (`may_dangle`) + phantom data** là bài học khi thiết kế drop check cho
   container có borrow.
7. **`mut` context / ưu tiên const overload** đáng tham khảo để "mọi mutation explicit"
   mà không quá dài dòng.
8. **Runtime trap xác định thay vì UB** — Vyn đã chọn đúng hướng; D3390 củng cố.
9. **Điểm dùng hẹp**: `a[i; unsafe]`/`__phantom_data` cho thấy token `unsafe` đặt tại
   đúng một biểu thức hữu ích hơn cả khối; Vyn có thể cân nhắc khi thiết kế `unsafe`
   của riêng mình.
10. **Chi phí ABI**: đổi calling convention (callee destroy tham số, fat slice,
    function pointer mang ABI) là ràng buộc thật khi tính năng chạm object model. Nếu
    Vyn chọn ABI riêng/ổn định, phải quyết sớm.
11. **Không** làm siêu tập/opt-in theo file: đó là lý do D3390 tồn tại (giữ tương thích
    C++), đúng con đường `research/safe-c.md` ghi Vyn đã bỏ.

---

## 13. Không được kết luận quá

- D3390 là **proposal SG23**, chưa được ISO chấp nhận; cài đặt duy nhất được nêu là
  **Circle** (mã nguồn mở một phần/tải riêng). Không phải "C++26 đã có Safe C++".
- Số ~18 + 18 tháng là tự báo của tác giả, không phải benchmark bên thứ ba.
- D3390 **không** có formal model/Lean; test chương trình mẫu không phải chứng minh.
- Các vấn đề §9 còn mở; đặc biệt relocation out of references và expression-outlives
  chưa có thiết kế cuối.
- `std2` mới là bản đầu, chưa phủ hết Standard Library (tác giả tự nói).
- Bản thân D3390 vẫn là "an toàn phải thoả chương trình cũ" → nếu áp vào C++ thực tế,
  mọi thứ phụ thuộc opt-in từng file; không so sánh trực tiếp 1:1 với ngôn ngữ mới
  thiết kế từ đầu như Vyn.

---

## 14. Nguồn

- Draft chính: <https://safecpp.org/draft.html> — D3390, 2024-09-11, Sean Baxter &
  Christian Mazakas, Audience SG23 (đọc toàn văn mục 1.1–1.5, 2.1–2.8, 3, 4, 5).
- Repo đề xuất: <https://github.com/cppalliance/safe-cpp> (ví dụ `safe.cxx`,
  `unsafe2.cxx`, `view.cxx`, `get.cxx`, `move.cxx`, `rel1.cxx`, `drop.cxx`, `drop2.cxx`,
  `choice.cxx`, `match*.cxx`, `thread_safety.cxx`, `mut*.cxx`).
- Circle compiler: <https://www.circle-lang.org/>; công cụ `-print-mir`,
  `-print-mir-drop`.
- Nền lý thuyết được dẫn trong draft: NLL RFC 2094
  (<https://rust-lang.github.io/rfcs/2094-nll.html>), gen-kill dataflow,
  variance RFC 738, *Taming the Wildcards* (Yanniss et al., PLDI 2011),
  `cve-rs`, P1144R11 (trivial relocation), P3166R0 (static exception spec),
  P2688R1 (pattern matching), Ante shared interior mutability,
  Rust Nomicon send/sync, Rust `may_dangle` RFC 1327, `Pin`.
- Liên quan trong repo: [research/safe-c.md](safe-c.md) (Safe C/C++ fork Clang,
  `safe-c-lean`, lý do Vyn không làm subset C++);
  [research/contracts.md](contracts.md) (contracts + Rattle, ba tầng);
  Vyn 0.7.0 (Olympia) release notes, `spec/ownership.md`, `OLYMPIA_PLAN.md`.
