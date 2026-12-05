# Ownership & Borrow trong Vyn

- **Trạng thái**: 0.5 draft
- **Ngày**: 2026-09-15
- **Cập nhật**: 2026-10-16 — A5 native `lifetime<$a>` syntax; B5/B6 hoàn thành
- **Cập nhật**: 2026-11-28 — §7 `unsafe` vs `unverified` (design 0.7.0); sửa lại §2.6 (HIR không bypass move-state)
- **Cập nhật**: 2026-11-30 — bảng §7.1 tách cột *hôm nay* / *0.7*; lịch §7.7 + §8 theo `I2`/`I3`/`I3b`/`I7`/`I8`; ghi đánh đổi zero-cost của provenance (§7.6); hàng use-after-move trong `Unsafe_vs_Unverified.md` §3 đổi sang **HIR** (C1 là nhãn audit của MIR guard)

---

## 1. Mục tiêu

Vyn áp dụng mô hình **Ownership + Borrow** (giống Rust nhưng mượn qua C++).
Vyn **không thay đổi ngữ nghĩa C++** — `T x = y;` vẫn là **copy** (ngữ nghĩa C++ gốc),
RAII là của C++ tuân theo quy tắc an toàn của Vyn. Vyn chỉ **thêm lớp kiểm tra**
ngữ nghĩa move/copy.

Mỗi giá trị có **một owner** tại một thời điểm. Khi gán (`T x = y;`), dữ liệu được
**copy** (ngữ nghĩa C++) — move chỉ xảy ra khi:
- Vế phải là **rvalue** (tạm thời): `x = Foo()`, `x = 10`
- Người dùng **chủ động**: `b = move(a)`

---

## 2. Ownership

### 2.1. Một owner

Mỗi vùng dữ liệu có **duy nhất một biến sở hữu**:

```vyn
int32 a = 5;           // a là owner của 5
int32 b = a;           // b là owner của bản sao (copy)
```

### 2.2. RAII

Khi biến sở hữu ra khỏi phạm vi, hàm `~T()` tự động được gọi:

```vyn
fn foo() {
    // int32* p = malloc(4)  // p là owner — unsafe only
    // ...
}   // ~free(p) — tự động gọi
```

**Trong safe zone**: chỉ dùng `free()` qua `unsafe {}`.

### 2.3. Copy semantics

Gán `T x = y;` → **copy** (ngữ nghĩa C++):

```vyn
int32 a = 5;
int32 b = a;           // b là bản sao
```

- Trong safe: `b = move(a)` là **OK** (chủ động move) — `a` trở thành moved-out.
- Đọc `a` sau `move(a)` → **lỗi compile-time**.
- Trong unsafe: `T&&` (rvalue reference) có thể dùng.

### 2.4. Move

`move()` là **hàm builtin** (không phải keyword) — có thể dùng như câu lệnh
hoặc trong biểu thức:

```vyn
// Dùng như hàm trong biểu thức:
int32 b = move(a);

// Dùng như câu lệnh (statement):
move(a);  // a → moved-out, giá trị bị discard
```

Move chỉ xảy ra trong **2 trường hợp**:

| # | Trường hợp | Ví dụ | Mô tả |
|---|-----------|-------|-------|
| 1 | **Rvalue** (tạm thời) | `x = Foo()`, `x = 10` | Không có owner cũ — tạo mới |
| 2 | **Chủ động** `move()` | `b = move(a)` | `a` → **moved-out** |

**Sau `move(a)`**:

- `a` → **Moved-out** (trạng thái `MoveState::MovedOut`)
- Đọc `a` → **lỗi** (compile-time)
- Gán lại `a = 5` → OK (tái sử dụng — `MoveState::Initialized`)

**Ví dụ**:

```vyn
int32 a = 5;
int32 b = move(a);   // a → moved-out
// int32 c = a;       // lỗi — a đã moved-out
int32 c = b;          // OK — b là owner (copy)

a = 99;               // OK — re-initialize, a trở lại Initialized
int32 d = a;          // OK — a đã được tái khởi tạo
```

### 2.5. Kiểm tra moved-out

Sau `b = move(a)`:

| Hành động | Kết quả |
|-----------|---------|
| `int32 c = a` | **lỗi** — a là moved-out |
| `a + 5` | **lỗi** — a là moved-out |
| `a = 5` | **OK** — tái sử dụng (owner mới) |
| `move(a)` | **lỗi** — đã moved-out, không move lại được |
| `move(b)` | **OK** — b là owner, chưa moved-out |

**Triển khai MIR (B3)**: `moveStates_` stack tracking — mỗi biến có trạng thái
`Initialized` hoặc `MovedOut`. Khi gặp `move(x)`:
1. Nếu `x` đã `MovedOut` → lỗi: `'<var>' is already moved-out`
2. Đánh dấu `x` = `MovedOut`

Khi đọc `x` (IdentRef, không phải lhs gán):
1. Nếu `x` = `MovedOut` → lỗi: `use of moved-out variable '<var>'`

Khi gán `x = ...` (Assign lhs):
1. `x` được re-initialize → `MoveState::Initialized`

### 2.6. Move-state check và `unsafe`

`unsafe {}` **không** bỏ qua use-after-move ở HIR. Kiểm tra vẫn chạy
(`hir_builder.vyn:5369`, chỉ track bare identifier; `mark_moved_out` ở `:5984`), và ba fixture
`corpus/hir/move/45_unsafe_no_bypass.vyn`, `46_unsafe_no_bypass_then_read.vyn`,
`47_unsafe_assign_reinitializes.vyn` pin đúng hành vi đó.

```vyn
int32 p = 5;
unsafe {
    int32 q = move(p);   // p → moved-out
    // int32 r = p;      // vẫn lỗi: use of moved-out variable 'p'
    p = q + 1;           // OK — gán lại là re-initialize (đúng cả trong safe)
}
```

MIR có guard tương ứng (`mir_builder.vyn:2149`, `:2411`) — không phải parity: nó bắt được use
ở increment của `for`, thứ HIR bỏ qua, và nó bị tắt **trong** `unsafe`; xem §7.4.

---

## 3. Borrow

### 3.1. Immutable borrow (`const T&`)

Nhiều `const T&` có thể tồn tại cùng lúc (read-only):

```vyn
int32 a = 5;
const int32& r1 = a;   // borrow — không thể thay đổi a qua r1
const int32& r2 = a;   // OK — nhiều immutable borrow
```

### 3.2. Mutable borrow (`T&`)

Chỉ **một** `T&` tại một thời điểm:

```vyn
int32 a = 5;
int32& r = a;           // mutable borrow — có thể thay đổi a
// const int32& r2 = a; // lỗi — đã có mutable borrow
```

### 3.3. Aliasing XOR Mutability

- Không thể có cả `T&` và `const T&` cùng lúc (nếu `T&` tồn tại).
- Trong C++ gốc: được phép — nhưng Vyn không cho phép.

```vyn
int32 a = 5;
int32& r = a;
// int32& r2 = a;        // lỗi — chỉ một mutable borrow
const int32& cr = a;    // lỗi — đã có mutable borrow (r tồn tại)
```

**Borrow Checker**: phân tích trong MIR để đảm bảo không có `T&` nào tồn tại
lâu hơn dữ liệu.

### 3.4. Lifetime annotation (A5 native syntax)

`lifetime<$a>` — giúp theo dõi thời gian sống của borrow:

```vyn
lifetime<$a>
fn get_ref(const int32& $a x) -> const int32& $a {
    return x;              // borrow → lifetime $a
}
```

Legacy attribute form (`[[vyn::lt_def]]` / `[[vyn::lt]]` / `[[vyn::lt_ret]]`)
đã xóa cùng đợt với E2 — chỉ giữ native syntax.

### 3.5. Dangling reference (B2)

B2 Lifetime verification phát hiện dangling reference — trả về reference/pointer
tới local variable:

```vyn
fn bad() -> int32& {
    int32 x = 42;
    return x;              // lỗi — returning a reference to a local variable
}
```

---

## 4. Null

### 4.1. Trong safe zone

**Không có `nullptr`** — `optional<T>` thay thế (B6):

```vyn
// Sai trong safe:
// int32* p = nullptr;      // lỗi — null pointer

// Đúng trong safe:
int32 x = 5;
vyn::optional<int32> maybe_x = x;  // B6 — thay nullable pointer
```

**Kiểu `nullptr_t`**: chỉ dùng trong `unsafe {}`.

### 4.2. Trong unsafe zone

`nullptr` được phép (C++ style):

```vyn
unsafe {
    // int32* p = nullptr; // OK
}
```

---

## 5. Xử lý lỗi

### 5.1. `expected<T, E>` (B5)

Thay thế `std::expected` (C++23):

```vyn
// B5 — vyn::expected<T, E>: struct { T value; E error; bool hasValue; }
// Pattern: if (result.hasValue) { ... } else { ... }
```

### 5.2. Exception

**Không dùng** `try/throw/catch` trong safe zone — chỉ `expected<T, E>`.

---

## 6. Triển khai

### 6.1. Pipeline

| Giai đoạn | Move semantics | Borrow | Lifetime |
|-----------|----------------|--------|----------|
| **Parser** | `move(expr)` → `Expr::Call{callee="move"}` | `T&` / `const T&` type modifier | `lifetime<$a>` annotation |
| **HIR** | Mark `MoveState::MovedOut` trong `moveStates_` | Borrow scope tracking | `lifetime<>` propagation |
| **MIR** | `moveStates_` stack — `Initialized` / `MovedOut` | `borrowScopes_` — aliasing XOR mutability | Lifetime verification (B2) |
| **Codegen** | `move()` pass-through (load value from operand) | `T&` → `ptr` | N/A |
| **Interpreter** | `move()` pass-through | `T&` → reference value | N/A |

### 6.2. B3: Move-state tracking trong MIR

```cpp
enum class MoveState { Initialized, MovedOut };
std::vector<std::unordered_map<std::string_view, MoveState>> moveStates_;
```

- **`moveStates_`**: stack of maps, push/pop cùng `scopes_` và `borrowScopes_`.
- **`markMovedOut(name)`**: đánh dấu biến = `MovedOut` trong scope gần nhất.
- **`isMovedOut(name)`**: kiểm tra biến có `MovedOut` không (search all scopes).
- **`reinitialize(name)`**: set biến về `Initialized` (sau re-assignment).
- **`inAssignLhs_`**: flag bypass use-after-move check cho lhs của assignment.
- **`unsafeDepth_`**: tắt 4 diagnostic borrow/lifetime (`B1`) — xem §7.1. Nó **không** tắt
  move-state check ở HIR (§2.6). Guard move-state trong MIR (`:2149`, `:2411`) là check
  **thật**, không phải parity: nó bắt được use ở increment của `for`, thứ HIR bỏ qua (§7.4).

### 6.3. Thứ tự ưu tiên

1. `const T&` → immutable borrow
2. `T&` → mutable borrow
3. `Aliasing XOR Mutability` — kiểm tra trong MIR (B1)
4. `lifetime<>` annotation (A5) + verification (B2)
5. `move()` builtin + use-after-move check (A4 + B3)
6. `expected<T, E>` (B5)
7. `nullptr` → chỉ trong unsafe

---

## 7. `unsafe` và `unverified` (0.7.0)

### 7.1. Năm năng lực, không phải một

`unsafe` hôm nay đang tắt **năm** thứ độc lập. Chúng không liên quan đến nhau về mặt ngữ nghĩa,
và chỉ nhóm A là lý do từ khóa này tồn tại.

| Nhóm | Năng lực | Enforce | `safe` | `unsafe` (hôm nay) | `unsafe` (0.7) | `unverified` (0.7) |
|---|---|---|---|---|---|---|
| A | Quyền thao tác thô (con trỏ, `nullptr`, deref, `reinterpret_cast`) | `hir_builder.vyn:1185` `require_unsafe` (guard `:1186`), 15 call site | ✗ | ✓ | ✓ | ✗ |
| B1 | 4 diagnostic borrow/lifetime | `check_borrow:1272` (guard `:1273`), `check_assign_borrow:1368` (`:1369`), `check_return:1631` (`:1643`), `check_ref_binding:1754` (`:1755`) | ✓ | tắt (early return) | **chạy** | **suppress thông điệp** |
| B2 | State borrow (`bsc_`, `ar_`) | `check_borrow:1300-1357`, `register_borrower:1429` (guard `:1431`), `release_borrows_in_scope:1467` | ✓ | tắt | **chạy** | **chạy** |
| C1 | Guard move-state ở MIR | `mir_builder.vyn:2149`, `:2411`, `mark_moved_out` `:2436` (HIR có check riêng ở `hir_builder.vyn:5369`) | ✓ | tắt | tắt (`I3b` ghi nhận) | **chạy** |
| C2 | Bỏ bounds check runtime của array tĩnh | `emitter.vyn:974`, gọi từ `:2515` (nhánh `array_size > 0` ở `:2513`) | ✓ | tắt | tắt (nợ có tên, `I10`) | không tắt |

`unsafe` 0.7 vẫn tắt `C1`: "`unsafe` = A + C2" đúng theo nghĩa năng lực được cấp, nhưng
move guard vẫn là lỗ trong `unsafe` (xem §7.4); `unverified` mới chạy nó.

`check_store` (`mir_builder.vyn:1804`, guard `:1805`) không tính vào B1: nó bị bypass **trong** `unsafe` có chủ
đích, và hình dạng chạm tới nó là store `&<local>` của interpreter (`mir/interpreter.vyn`), một
món nợ `I3b` chứ không phải diagnostic borrow thứ năm. B1 là **4** diagnostic sống;
`register_borrower:1429` là hook state, không phát `diag`.

`st_unsafe` (`mir_builder.vyn:3017`) là nơi `unsafe_depth_` được tăng/giảm; nó chỉ có tác dụng
ở MIR — HIR đã chặn move-state độc lập với nó (§2.6).

### 7.2. Ngữ nghĩa của `unverified { }`

`unverified` chỉ nhận đúng **B1** (suppress thông điệp). Nó không nhận A, B2, C1, C2: không cấp
quyền thao tác thô, không bỏ bounds check, không đổi codegen, không tắt HIR move check.

Cơ chế: **suppress tại `diag()`, không early-return.** Trên nhánh bị từ chối:

- không gọi `diag(line, col, ...)`;
- `check_borrow` trả `false` (quyết định từ chối được giữ nguyên);
- **không** tăng `shared_count`, **không** set `has_mutable = 1`, **không** ghi `ar_`;
- `add_borrow_state` (`:1294`) chạy trước các check nên vẫn tạo một entry `BorrowState` rỗng (0/0)
  — vô hại cho các con số, nhưng phải kể để không ai đọc "không đổi state" thành "không tạo entry";
- caller tại `mir_builder.vyn:2874` chỉ gọi `register_borrower` khi `allowed` → không đăng ký gì;
- không có diagnostic ⇒ `mb.diag_count()` không tăng ⇒ MIR không fail, chương trình vẫn biên dịch.

Trên nhánh chấp nhận, `unverified` chạy đầy đủ state + registration như safe code, nên
`release_borrows_in_scope:1467` vẫn cân bằng khi block thoát.

### 7.3. Vì sao không dùng early-return

`check_borrow` vừa chẩn đoán vừa mutate state, nên không thể "chỉ tắt thông điệp" bằng cách
flip guard:

| Cách làm | Kết quả |
|---|---|
| Giữ `return true` sớm (`:1273`), bỏ guard `:1431` | `ar_` có entry nhưng `bsc_` không tăng → `release_borrows_in_scope` trừ ngược → **accounting âm** |
| Bỏ `return true` sớm, giữ `:1431` | `bsc_` tăng nhưng không có `ar_` → release không trừ → **state rò lên scope ngoài** |
| Bỏ cả hai | State + registration đều chạy → cân, nhưng đó là "chạy toàn bộ check", không phải suppress |

Thêm một bẫy: `has_mutable` là **boolean**, không phải counter. Nếu cho `check_borrow` chạy đủ
rồi pass trong `unverified`, nó set `has_mutable = 1` đè lên borrow mutable đang sống ở scope
ngoài; khi block thoát, release set `has_mutable = 0` → borrow ngoài biến mất khỏi tầm kiểm tra
và một assignment sau block không còn bị bắt.

### 7.4. C1: guard MIR là bảo vệ thật, `unverified` giữ nó

Ba entry point đều dừng trước MIR khi HIR có diagnostic (trừ `main` khi bật
`--audit-mir-after-hir-error`, xem dưới):

| Cổng | Entry point | Bằng chứng |
|---|---|---|
| `app/main.vyn:627` | CLI hợp nhất (`vyn.exe`) | `if (cg.hir_stage() != 0) { ... return 1; }` trước `mir_stage()` ở `:642` |
| `app/pipeline.vyn:1147` | `cgdrive` (driver cho IR) | `compile()` trả `1` tại `:1147` khi `hir_stage()` lỗi; `codegen/cgdrive.vyn:72` gọi nó |
| `mir/mirdrive.vyn:133` | driver MIR dump | `if (hd == 0) { ... MirBuilder ... }` |

HIR kiểm tra move **vô điều kiện**, kể cả trong `unsafe`:
`int32 x = 1; unsafe { move(x); int32 y = x; }` bị HIR từ chối ở `5:19`. Nhưng HIR dựng phần
increment của `for` **trước** thân (`hir_builder.vyn:5260` vs `:5267`), nên nó thấy `i` còn
sống và không xét lại sau khi thân move: `hir/move/39_for_var_out_of_scope.vyn` sau khi thay dòng
cuối bằng `int32 y = 0;` vẫn in đủ cây HIR (`--hir` chạy tới `dump_hir`), rồi mới chết ở
`3:34: use of moved-out variable 'i'` — guard MIR (`:2149`, `:2411`) là nơi duy nhất bắt được.

Trong `unsafe`, MIR vừa không track vừa không báo: guard chỉ chạy khi `unsafe_depth_ == 0`, và
`mark_moved_out` (`:2436`) nằm trong cùng nhánh, nên

```vyn
void f() {
    int32 i = 0;
    for (i = 0; i < 3; i = i + 1) { unsafe { move(i); } }
}
```

biên dịch được hôm nay; dưới `--audit-unsafe` nó bị từ chối ở `3:28`. Vậy `unverified` (giữ C1)
**siết** góc này chứ không nới: chương trình move trong block rồi đọc ở increment sẽ bị từ chối
sau migrate. `I3b` giữ nguyên hai guard, không coi chúng là parity, và phải kể thay đổi này
trong ghi chú migrate.

Phép đo 29 lần của `--audit-mir-after-hir-error` (chạy MIR trên unit HIR **đã từ chối**) không
kết luận được gì về unit HIR chấp nhận: 29 dòng `C1` trên **26** fixture (ba fixture 2 lần:
`hir/move/09_move_twice.vyn`, `18_assign_rhs_is_checked.vyn`,
`52_move_for_var_in_body.vyn`), và cả 26 đều đã có diagnostic HIR. Số C1 quan sát được
**trong** `unsafe` trên corpus là 0; đó là "chưa có site", không phải "guard chết".

### 7.5. C2: nợ kỹ thuật có tên

`unsafe` đang tắt bounds check runtime của **array tĩnh** (`emitter.vyn:974` khai báo, `:976` trả sớm khi
`cur_in_unsafe_ != 0`; call site duy nhất `:2515`, trong nhánh `base.type.array_size > 0`).
Đây là hành vi hiện tại của codegen, **không** phải một phần định nghĩa của `unsafe`, và 0.7.0
không sửa nó (`I10` mới sửa). Cần một fixture pin hành vi này để lần sửa sau không âm thầm đổi ngữ nghĩa, và
cần ghi rõ trong tài liệu người dùng rằng không được dựa vào nó.

### 7.6. Provenance note

Note chỉ là **context** của một diagnostic đã có, không phải diagnostic mới, và chỉ được phát
khi chứng minh được đường đi của giá trị. Whitelist của bản đầu (`I8`): gán ident→ident trong cùng hàm,
khởi tạo từ biểu thức chứa `unverified`, thoát trực tiếp khỏi block. Field/element access, call
chưa có summary, cast, con trỏ: **bỏ note**, không đoán. Nhiều block: liệt kê đủ theo thứ tự
dataflow, không chọn block gần nhất.

**Không thêm field vào `HExpr`/`HStmt`/`BorrowState`.** Các pool dùng stride viết cứng
(`hir_builder.vyn:380` `HExpr*152`, `:383` `HStmt*136`, `parser.vyn:383` `AExpr*176`,
`parser.vyn:384` `AStmt*136`, `mir_builder.vyn:722` `BorrowState*24`, `:727` `ActiveRef*32`),
và `sizeof` không tin được trong bootstrap này (`mir/selfedgeprobe.vyn:49-54`). Golden gate
(`selfhost/check_golden.ps1`, `golden/manifest.txt`: 1114 fixture, byte-exact) **không** bắt
được stride lệch: field mới không in ra dump thì golden vẫn xanh trong khi pool ghi lẫn record
(lớp lỗi ở `MIR_NOTES.md:1635`). Vì vậy provenance dùng side-table theo `(inst, var)` + arena
riêng.

Provenance được **thu thập luôn** (chi phí một entry mỗi giá trị thoát vùng) và chỉ **hiển thị**
theo flag. Bật/tắt flag không được đổi semantics hay kết quả borrow checking, và không được làm
hai lần build cùng input cho diagnostic khác nhau.

**Đánh đổi đã chấp nhận**: bản trước dự kiến zero-cost khi flag tắt (chỉ cấp phát khi bật). Thu
thập luôn nghĩa là build nào cũng trả chi phí bộ nhớ. Lý do đổi: hai build cùng input phải cho
cùng chẩn đoán, và không được để sự tồn tại của note phụ thuộc một flag runtime. Nếu sau này cần
zero-cost thật, đó là một gói 7.x riêng, không phải sửa lén ở I8.

### 7.7. Lộ trình

| Bản | Gói | Nội dung | Không làm gì |
|---|---|---|---|
| 0.7.0 | I2 | `--audit-unsafe` (phân loại A/B1/B2/C1/C2 theo entry point) + `--audit-mir-after-hir-error` | không đổi ngôn ngữ |
| 0.7.0 | I3 + I3b | `unverified { }` + fixture âm/dương + tài liệu; **breaking**: `unsafe` mất B1/B2 | không đổi codegen, không đụng C2 |
| 0.7.1 | I7 | `unverified fn` **nếu** có nhu cầu API public/FFI thật | chưa cam kết |
| 0.7.2 | I8 | provenance side-table theo whitelist §7.6 + lint opt-in `--warn-unverified-escape` | chưa có summary callee |
| sau 0.7.2 | — | provenance xuyên call qua summary callee | chưa có lịch |

`unverified fn` cần một slot effect trên `AFn` từ I3 để không phải đổi layout lần hai.

---

## 8. TODO

- [x] `const T&` vào parser (type modifier)
- [x] `T&` vào parser (type modifier)
- [x] HIR — borrow scope tracking
- [x] MIR — `borrowScopes_` aliasing XOR mutability (B1)
- [x] Codegen — `T&` → `ptr`
- [x] `lifetime<>` annotation (A5) + verification (B2)
- [x] `move()` builtin + use-after-move check (A4 + B3)
- [x] Null safety (B4)
- [x] `optional<T>` (B6)
- [x] `expected<T, E>` (B5)

### 0.7.0 — I2: đo trước khi sửa

- [x] `--audit-unsafe`: phân loại từng site theo **các lớp áp dụng** (một site có thể mang nhiều lớp: A, B1, B2, C1, C2) theo **entry point**, không theo caller; đo ở `I_NOTES.md`.
- [x] `--audit-mir-after-hir-error`: chạy MIR trên unit HIR đã từ chối (qua `main.vyn`, `mirdrive` không nằm trong build): 29 hit trên 26 fixture, **tất cả** trên unit đã bị từ chối — đúng theo cấu trúc, nên chỉ là control; kết luận C1 dựa trên probe `for` increment (§7.4).
- [x] Fixture pin C2: array tĩnh trong `unsafe` không phát bounds check (`emitter.vyn:974`), đo ở `I2`.

### 0.7.0 — I3 / I3b: `unverified { }`

- [ ] Parser + HIR: `unverified { }` là block, không phải effect; không cấp quyền A.
- [ ] MIR: suppress tại `diag()` trên nhánh reject, không mutate state (§7.2).
- [ ] Fixture: escape hợp lệ trong arena; escape bị reject nhưng suppress; accounting không âm sau block.
- [ ] `I3b`: bỏ early-return B1/B2 khỏi `unsafe`; cập nhật `docs/Ownership/Unsafe_vs_Unverified.md` sang *shipped*.
- [ ] Slot effect trên `AFn` cho `unverified fn` (chưa dùng, chỉ để khỏi đổi layout lần hai).

### 0.7.1 — I7: chỉ khi có nhu cầu thật

- [ ] `unverified fn`: chỉ mở khi có use case API public/FFI cụ thể.

### 0.7.2 — I8: provenance + lint

- [ ] Provenance note (side-table) theo whitelist §7.6; flag chỉ điều khiển hiển thị.
- [ ] Lint opt-in `--warn-unverified-escape`, default-off.
- [ ] Sau I8: provenance xuyên call qua summary callee.
