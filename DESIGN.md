# Thiết kế — Heimdall

> Lab checker cho **Vyn Loki Research**. Đây là thiết kế *đề xuất*.
> Mọi luật dưới đây phải được chứng minh bằng fixture trước khi port về Vyn.
>
> **Ghi chú v2 (2026-12-24, M0)**: §1 đã được đối chiếu lại với mã Vyn 0.7.0
> (`D:\project\Ivy\ivyc` commit `106d8d2`); §4 là **đích thiết kế** của M1/M3,
> không phải mô tả hành vi hiện tại của Vyn. Bằng chứng: [research/baseline-vyn.md](research/baseline-vyn.md).

---

## 0. Tóm tắt

Vyn đã có borrow/lifetime, nhưng model hiện tại là **lexical, theo tên biến**. Nó
không sống nổi với OOP C++ thật. Lab này thay model đó bằng **place-based + NLL-lite**
trên một subset C++-shaped, rồi đo xem OOP còn dùng được bao nhiêu phần trăm mà không
cần `unverified`.

Ba câu trả lời ngắn:

| Câu hỏi | Trả lời |
|---|---|
| 2.1 OOP | Borrow trên **place** (đường dẫn field/index), không trên biến. `this`, upcast và gọi method đều là **reborrow**. |
| 2.2 L/Rvalue | Temporary có lifetime = full-expression, mở rộng theo TLE của C++; `T&&` mang **move effect** trên chữ ký, vì move xảy ra *trong callee*. |
| 2.3 GC ngoài | Handle **không phải** `&T`. Lifetime động của `HandleScope` mô hình bằng **scope token** (`$h`), owner thật (`Global<T>`) thì RAII như thường. |

---

## 1. Điểm xuất phát: Vyn hôm nay

> **Cập nhật v2 (M0, 2026-12-24)** — số dòng theo Vyn 0.7.0 (Olympia, commit
> `106d8d2`). Bản v1 mô tả 0.6 (`BorrowState { sharedCount, hasMutable }`,
> borrow sống tới cuối block); chi tiết cũ còn trong lịch sử git. Bằng chứng
> đầy đủ ở [research/baseline-vyn.md](research/baseline-vyn.md).

`selfhost/mir/mir_builder.vyn` giữ:

```text
BorrowState   : { name, shared_count, mutable_depth }        (:45)
ActiveRef     : { ref_var, source_var, is_mutable, released } (:55)
MoveState     : { name, state }                              (:64)
```

Bốn diagnostic B1 (`check_borrow` `:1368`, `check_assign_borrow` `:1473`,
`check_return` `:2301`, `check_ref_binding` `:2427`) chạy theo **tên biến**;
`register_borrower` (`:1537`) ghi active ref; `release_borrows_in_scope` (`:1572`)
trả state khi pop scope. Move state là một stack map riêng, cũng theo tên
(`MoveState`; HIR `mark_moved_out` ở `selfhost/hir/hir_builder.vyn:3528`, gọi
`:7102`; MIR `mark_moved_out` `:2244`, `is_moved_out` `:2261`).

Hai thay đổi 0.7.0 phải nhớ:

- **O3**: `unsafe` = A + C2, **không** tắt B1/B2; `unverified` chỉ suppress
  thông điệp B1 (spec `ownership.md` §7.1). Riêng **C1 move guard vẫn bị tắt
  trong `unsafe`** (guard `:2822`, `:3148`) — lỗ hổng có tên, xem baseline §5.
- **O5 NLL-lite**: `release_early` (`:1774`) nhả ref theo last-use trong một
  statement-list (`lu_at_` `:237`), không phải point-set trên CFG; member
  receiver/unary/cast không được đệ quy trong `scan_expr_uses` nên borrow có
  thể sống lâu hơn. Chưa có place path, `this` như place, hay move theo field
  (`a.x`) / drop flag.

Ba hệ quả trực tiếp (vẫn đúng):

1. **Không có place.** `p.x` và `p.y` dùng chung một entry `p`.
2. **Không có `this`.** Method chỉ thấy tham số, không thấy receiver như một place.
3. **Liveness chưa phải point-set.** NLL-lite chỉ nhả theo statement-list; nhánh
   `if`/`for` và một số dạng biểu thức chưa được xử lý đầy đủ.

Ví dụ dưới đây là code C++ hợp lệ; theo mã 0.7.0, `r.w` và `r.h` vẫn đi vào cùng
entry `r` (`BorrowState.name`, `check_borrow(name)`), nên luật tên biến chưa tách
được hai field. Heimdall chấp nhận nó bằng luật place đích (fixture
`fixtures/borrow/field_disjoint.loki`):

```vyn
struct Rect { int32 w; int32 h; };

void grow(Rect& r) {
    int32& width  = r.w;
    int32& height = r.h;   // Vyn 0.7 (theo tên): cùng entry 'r'
    width = width + 1;
    height = height + 1;
}
```

Lab phải chấp nhận chương trình này. Nếu không, giá trị của toàn bộ dự án bằng 0.

---

## 2. Kiến trúc

```text
.loki ──lex──► .loki ──parse──► AST ──check──► HIR ──lower──► MIR ──► loans
                                                                     │
                                               NLL-lite ◄────────────┘
                                                  │
                                          diagnostics (text/JSON)
                                                  │
                                          emit C++17 ──► clang++ (chạy thật)
```

Frontend có hai tier, dùng chung phần sau HIR:

| Tier | Frontend | Dùng để | Trạng thái |
|---|---|---|---|
| **B** (chính) | subset C++-shaped tự viết | đổi luật thoải mái, thí nghiệm ngữ nghĩa | L1 |
| **A** (kiểm chứng) | `clang -Xclang -ast-dump=json` | chạy luật trên C++ thật, đo false positive | L6 |

Bắt đầu bằng B vì luật còn đang đổi; A chỉ để trả lời "luật này có sống với C++ thật không".

| Module | Trách nhiệm |
|---|---|
| `research/heimdall/lex.loki` | token, `//@` directive |
| `research/heimdall/parse.loki` | AST subset |
| `research/heimdall/hir.loki` | type, place, move/borrow facts |
| `research/heimdall/mir.loki` | CFG, basic block, statement |
| `research/heimdall/borrow.loki` | loans, regions, conflict, move state |
| `research/heimdall/emit.loki` | C++17 |
| `research/heimdall/cli.loki` | `check`, `emit`, `--json` |

Ngôn ngữ của lab **không** phải Vyn: nó là subset C++-shaped, cú pháp lấy từ Vyn để
kết quả port được. Không có codegen LLVM — emit C++17 rồi để clang biên dịch.

---

## 3. Bảng delta ngữ nghĩa

Đây là artifact quan trọng nhất của L0. Mỗi dòng phải có fixture.

| # | Cấu trúc | C++ hôm nay | Luật Loki | Phán quyết |
|---|---|---|---|---|
| 1 | `int32& r = a;` | hợp lệ | một mutable borrow tại một thời điểm | ✅ safe |
| 2 | `const T& r = f();` | hợp lệ | temporary + TLE | ✅ safe |
| 3 | `T& r = f();` | **không** hợp lệ | giữ nguyên | ❌ reject |
| 4 | `&a.x` + `&a.y` | hợp lệ | hai place rời nhau | ✅ safe |
| 5 | `Shape& s = sq;` | hợp lệ | reborrow cùng loan | ✅ safe |
| 6 | method gọi method trên `this` | hợp lệ | reborrow `*this` | ✅ safe |
| 7 | callback gọi ngược vào `this` | hợp lệ | reborrow, không phải loan mới | ✅ safe |
| 8 | `mutable` ghi qua `const&` | hợp lệ | interior mutability | ⚠️ `unverified` |
| 9 | copy-ctor giữ `&other.field` | hợp lệ | copy là effect | ❌ reject (L0170) |
| 10 | object graph có chu trình | hợp lệ | không chứng minh được | ⚠️ `unverified` |
| 11 | `v.push(v[0])` | UB | two-phase + loan của `v` | ✅ safe / ❌ reject theo ca |
| 12 | `T&&` param | hợp lệ | move effect trên chữ ký | ✅ safe có điều kiện |
| 13 | `v8::Local<T>` | hợp lệ | foreign handle + scope token | ✅ safe |
| 14 | lưu `Local` vào field | UB | phải `Global<T>` | ❌ reject (L0150) |
| 15 | trả `&local` | UB | B2 | ❌ reject (L0140) |

---

## 4. OOP: place và các luật

> **Trạng thái 0.7.0 (v2, M0)**: đây là **đích thiết kế** của M1/M3, không phải mô
> tả hành vi hiện tại của Vyn hay của Heimdall L1. Vyn 0.7.0 vẫn borrow theo tên
> (`BorrowState.name`, `check_borrow` `mir_builder.vyn:1368`), chưa có place/`this`;
> xem G1–G4 trong [research/baseline-vyn.md](research/baseline-vyn.md) §3.

### 4.1. Place

```text
place := root ('.' field | '[' index ']' | '*')*
root  := local | temp | this | foreign
```

- **Hai place chồng nhau** khi place này là tiền tố của place kia (`a` ⊃ `a.x`).
- **Rời nhau** khi là anh em ruột (`a.x` ⊥ `a.y`) hoặc khác root.
- Borrow được ghi nhận trên **place**, không trên tên biến.
- **Hiện thực**: M1a (`TypeTable` tối thiểu, `Place` `root.field`, `overlaps()`
  — [research/m1a-type-place.md](research/m1a-type-place.md)), M1b (L0120 theo
  place, reborrow receiver method + two-phase —
  [research/m1b-receiver-reborrow.md](research/m1b-receiver-reborrow.md)), M1c
  (2 fixture `this` mới + mutation test —
  [research/m1c-fixtures-mutation.md](research/m1c-fixtures-mutation.md)) và M1d
  (đo `S = 7/10 = 0.70` trên 10 pattern —
  [research/m1d-s-measurement.md](research/m1d-s-measurement.md), METRICS M14 v2)
  đã có trong Heimdall. Lưu ý M14.3: upcast R4, two-phase R6 sâu và effect
  callback chưa được mô hình đầy đủ; Vyn 0.7.0 chưa có phần này nên R1–R6 dưới
  đây vẫn là luật đích.

### 4.2. Luật

| Mã | Luật | Ghi chú |
|---|---|---|
| **R1** | Loan ghi trên place; conflict chỉ khi chồng nhau và ít nhất một bên mutable | nền của mọi thứ |
| **R2** | `this` là borrow của receiver, sống suốt thân method, mutability theo `const` | `const` method ⇒ `this` là `&`. **Bổ sung (§9.1):** elide lifetime receiver → return type, nếu không mọi getter thành `L0140` |
| **R3** | Gọi method = **reborrow** `*this` (hoặc `this.field`), không tạo loan mới | method gọi method vẫn OK |
| **R4** | Upcast `Derived& → Base&` là reborrow **cùng loan** | không tính là hai borrow |
| **R5** | Field rời được borrow song song | bắt buộc cho OOP dùng được |
| **R6** | Receiver dùng two-phase: reservation khi eval args, activate tại call | cho `v.push(v.len())` |
| **R7** | `mutable` field ⇒ cần `unverified` | interior mutability phải khai báo |
| **R8** | Copy của type có copy-ctor tự viết ⇒ cần `unverified` nếu ctor giữ địa chỉ | copy không được tạo alias ngầm |
| **R9** | Chu trình sở hữu ⇒ `unique_ptr`/arena/index, hoặc `unverified` | không đoán |

### 4.3. Ví dụ

**Field rời (R1, R5):**

```vyn
struct Rect { int32 w; int32 h; };

void grow(Rect& r) {
    int32& w = r.w;
    int32& h = r.h;   // OK: place rời nhau
    w = w + 1;
    h = h + 1;
}
```

**`this` và reborrow (R2, R3):**

```vyn
struct Shape {
    virtual void update();
};

struct Square : Shape {
    int32 side;
    void update() override { this.reset(); }  // reborrow *this, OK
    void reset() { this.side = 0; }
};

void tick(Shape& s) { s.update(); }           // reborrow, không phải loan mới
```

**Upcast (R4):**

```vyn
Square sq = {4};
Shape& base = sq;      // cùng một loan, chỉ đổi view
int32 area = base.area();
// sq.side = 1;        // ❌ nếu base còn sống và mutable
```

**Callback (R3, ca khó nhất):**

```vyn
struct Button {
    void (*onClick)(Button&);
    void click() { this.onClick(this); }   // truyền reborrow, không treo
};
```

Ở đây `this` được truyền vào con trỏ hàm: nếu coi đó là loan thứ hai thì mọi GUI đều
bị reject. Luật: truyền `this` (hoặc `&field`) vào call là **reborrow**, chỉ cấm khi
callee lưu nó lại — và cái đó cần effect trên con trỏ hàm (xem §9).

---

## 5. Lvalue, rvalue, temporary

### 5.1. Phân loại

| Biểu thức | Có owner | Borrow được | Lifetime |
|---|---|---|---|
| `a` (lvalue) | `a` | có | scope của `a` |
| `f()` (prvalue) | chưa | có — materialize temp | full-expression, mở rộng theo TLE |
| `move(a)` (xvalue) | chuyển | chỉ để consume | tới cuối call |
| `T&& p` (param) | không | borrow + effect | thân callee |

### 5.2. Luật temporary

| Mã | Luật |
|---|---|
| **M1** | Temporary mặc định chết ở cuối full-expression |
| **M2** | TLE: bind vào initializer của biến reference local ⇒ sống bằng scope biến đó; áp dụng cho cả chuỗi member (`Foo().a`) và `?:` |
| **M3** | `return` **không** mở rộng; trả reference tới temp là lỗi `L0141` |
| **M4** | `range-for` mở rộng temporary của range tới hết vòng lặp (luật C++) |

```vyn
const Rect& r = makeRect();      // OK — TLE, r sống bằng scope
const int32& w = makeRect().w;   // OK — TLE qua member

const Rect& bad() {
    return makeRect();           // ❌ L0141: temporary không thoát được hàm
}

void sink(const Rect& r);
sink(makeRect());                // OK — temp sống hết full-expression
```

### 5.3. `T&&` — chỗ Rust không có

Trong Rust, move xảy ra **tại call site** và là toàn phần. Trong C++, move xảy ra
**bên trong callee**. Nếu bỏ qua điều này, checker sẽ bỏ sót đúng lớp lỗi
use-after-move mà dự án muốn diệt.

| Mã | Luật |
|---|---|
| **M5** | `T&&` param là borrow độc quyền + khai báo khả năng move |
| **M6** | Callee chỉ được move khỏi param nếu khai báo `[[vyn::moves(x)]]` |
| **M7** | ⚠️ **bị bác — xem §9.1.** `f(move(a))` ⇒ `a` moved-out **tại call site**; `f(a)` với `T&&` là lỗi như C++ |
| **M8** | Callee không khai báo ⇒ không được move; nếu move, đó là bug của thư viện, không phải của checker |

```vyn
void consume(int32&& x) [[vyn::moves(x)]];
void peek(int32&& x);              // chỉ đọc, không move

int32 a = 5;
consume(move(a));                  // a → moved-out
// int32 b = a;                    // ❌ L0101
peek(move(a));                     // ❌ L0101 — a đã moved-out
```

Đánh đổi: M6 đặt gánh nặng lên thư viện. Đó là lựa chọn có chủ ý — thà bắt thư viện
khai báo còn hơn để checker đoán sai.

---

## 6. Foreign và GC (V8)

### 6.1. Ba loại giá trị ngoại lai

| Loại | Ví dụ | Có owner? | Check? |
|---|---|---|---|
| **Handle** | `v8::Local<T>` | không | scope token |
| **Owner** | `v8::Global<T>`, `Persistent<T>` | có (RAII) | borrow bình thường |
| **Raw** | `T*` từ C | không | `unsafe` |

### 6.2. Luật

| Mã | Luật |
|---|---|
| **F1** | `foreign<T>` là handle `Copy`, **không** phải `&T`; không borrow-check |
| **F2** | Handle mang lifetime `$h` lấy từ `HandleScope`; không thoát được scope đó |
| **F3** | Không tồn tại `&T` trỏ vào bộ nhớ GC — chỉ handle |
| **F4** | Không giữ borrow vào bộ nhớ ngoại lai qua call có thể GC; phải pin trước |
| **F5** | `Global<T>` là owner RAII: `reset()` khi hủy, borrow-check như biến thường |
| **F6** | `extern "C"` không có summary ⇒ tham số coi như escape (`unverified`) |
| **F7** | Handle ngoại lai gắn với **thread sở hữu**: chỉ dùng trên thread đó. Chuyển sang thread khác phải qua `dispatch` (queue có cap). Không có đường tắt — đây là biên, không phải hộp |

```vyn
lifetime<$h>
v8::Local<$h, v8::Object> build(v8::Local<$h, v8::Object> proto) {
    v8::Local<$h, v8::Object> obj = proto.newInstance();
    return obj;                     // OK — cùng $h
}

v8::Local<$g, v8::Object> leak(v8::HandleScope& scope) {
    // ❌ L0150: $h của scope không thoát được ra $g
}

struct Cache {
    v8::Global<v8::Object> obj;     // ✅ owner, RAII
    void put(v8::Local<v8::Object> o) { this.obj = v8::Global(o); }
};
```

Điểm quan trọng: **không** cố borrow-check bộ nhớ GC. Cái cần tĩnh là *scope* của
handle — một lifetime động nhưng biên rõ ràng, đúng dạng bài mà lifetime parameter
giải được.

### 6.3. Bài học từ Zane: biên không phải hộp

Đo `D:\project\Zane\Zane` theo cùng bộ luật (M1/M2 trong `METRICS.md`): A% không đồng đều, và nó
không đồng đều theo **loại biên**, không theo kích thước module.

| Lớp | A% | Biên thật sự |
|---|---|---|
| `src/` (tự viết, chạy trên V8) | **87.1%** | GC của V8 — handle + `HandleScope` |
| `libs/http` (parser) | 66.7% | buffer byte, không sở hữu gì |
| `src/module/node` (fs/process/os/zlib/stream) | 37.9% | POSIX + zlib — API không có kiểu |
| `src/module/builtin/server` (HTTP/Server) | **31.5%** | **trantor** — event loop thứ hai |

> Số trong bảng đo bằng bộ đo **v3**. Bộ đo v6 (METRICS M1) gộp `src/module/*` thành một lớp
> `module` (**6.1%**), và cho `src/` 87.4%, `libs/http` 46.2%. Xu hướng — vỏ runtime dễ, lớp binding
> khó — không đổi; nhưng đừng trích các số lẻ trên như số hiện hành. Mọi `A%` ở đây là **thô**;
> theo M8, `A%` thật ≈ 0.94 × thô trên Zane (0.74 trên Poco, 0.93 trên pcg), nên 87.4% đọc là ≈82%,
> 46.2% đọc là ≈43%, 6.1% đọc là ≈6%. Con số gộp cho toàn bộ C++: **49–59%** (thô 66.0%) — dải này thay
> cho “≈49%” cũ; xem METRICS M11 và `PROPOSAL.md` bản 5 ask.

Ca `server` là ca quyết định. V8 đơn luồng; `trantor::TcpServer` chạy `EventLoopThread` riêng,
nên mọi side effect JS phải post về main thread qua `postToMainThread` — một queue có cap
(10 000 task / 64 MB) do tác giả tự viết. Và `Request*`/`Response*` là con trỏ **không sở hữu**:
quyền sở hữu được chuyển **vào V8 wrapper**, xoá bằng `SetWeak` + `weakCallback`.

Hai điều rút ra:

1. **Chiều sở hữu C++ → GC không có drop site.** Vyn giả định owner là giá trị hoặc `unique_ptr`,
   nên không có chỗ nào để treo `drop`. Ở seam này owner là **bộ thu gom rác của V8**, tức thời điểm
   hủy không phải thuộc tính tĩnh — chỉ *số handle* và *thread* là kiểm được. Đó là lý do F7 nói về
   thread chứ không nói về borrow.
2. **Queue dispatch là một kiểu, không phải quy ước.** Zane buộc phải viết đúng queue đó bằng tay,
   và không có gì trong C++ bắt nó đúng. Vyn phải làm ngược lại: `dispatch` là kiểu duy nhất chuyển
   được handle qua thread, còn mọi đường khác là lỗi compile-time.

Đây là chỗ **A/B/C không đủ**. Hộp chỉ mô tả *bộ nhớ thuộc về ai*; còn seam mô tả *ai được chạm vào lúc nào*.
Một handle GC trong `src/` là hộp B; cùng handle đó bị gọi từ trantor loop là lỗi F7 — cùng bộ nhớ,
khác quyền.

---

## 7. Thuật toán check

### 7.1. Loan

```text
Loan { place, mutability, origin_point, two_phase, region }
```

- `region` là **tập program point** nơi loan còn sống (NLL-lite), không phải scope.
- Với mỗi reference variable, chạy liveness ngược trên CFG ⇒ điểm bắt đầu/kết thúc của loan.
- Reborrow (`this`, upcast, `&*r`, `&r.field`) tạo loan con **thuộc** loan cha: cha
  không bị coi là conflict với con.

### 7.2. Conflict

Tại mỗi point, với mọi cặp loan còn sống:

```text
overlap(p, q) và (mut(p) hoặc mut(q))  ⇒  error
```

`overlap` là quan hệ tiền tố trên place. Reborrow được miễn trừ theo §7.1.

### 7.3. Move

| Sự kiện | Hệ quả |
|---|---|
| `move(p)` | `p` → `MovedOut`; loan vào `p` hoặc tổ tiên `p` bị chặn |
| gán `p = v` | `p` → `Initialized` |
| đọc `p` khi `MovedOut` | `L0101` |
| `move(p)` khi `p` đã `MovedOut` | `L0101` |

### 7.4. Drop

Luật dropck-lite: một giá trị giữ reference phải có lifetime param bao trùm thời điểm
hủy. Không mô phỏng đầy đủ dropck của Rust ở L2 — chỉ bắt trường hợp field reference
rõ ràng (xem §9).

### 7.5. Độ phức tạp

Naive `O(points × loans²)` là đủ cho lab (fixture ≤ 200 dòng). Không tối ưu trước L6.

---

## 8. Chẩn đoán và fixture

### 8.1. Định dạng

```text
fixtures/borrow/alias_field.loki:9:5: error[L0120]: cannot borrow 'r.w' as mutable: hai mutable borrow
  note: previous borrow of 'r.w' at 8:5
```

`--json` xuất cùng dữ liệu để script đếm `S`, `U`, `D`, `F`.

### 8.2. Mã lỗi

| Mã | Nghĩa |
|---|---|
| `L0101` | use of moved-out place — ✅ L1 |
| `L0110` | shared borrow while mutably borrowed |
| `L0111` | hai mutable borrow chồng nhau |
| `L0120` | borrow chồng place — ✅ L1 |
| `L0130` | dùng loan sau khi nguồn bị move/destroy |
| `L0140` | trả reference tới local |
| `L0141` | temporary thoát khỏi full-expression |
| `L0150` | foreign handle thoát scope — ✅ L1 (over-approximate) |
| `L0160` | ghi qua `mutable` ngoài `unverified` |
| `L0170` | copy-ctor giữ địa chỉ nguồn |

### 8.3. Fixture

Fixture là file `.loki` (subset Vyn) có header máy đọc được. Header là **hợp đồng**, không phải chú thích:

| Khóa | Nghĩa |
|---|---|
| `//@ expect: ok` / `reject` | file này phải qua, hoặc phải bị chặn |
| `//@ expect-box: A\|B\|C` | `classify_cpp.py` phải xếp hộp này |
| `//@ expect-error: L0120 @ 9:5` | mã **và** vị trí, dòng:tính từ đầu file |
| `//@ rules: R1, R5` | luật DESIGN đang được kiểm |

```vyn
// fixtures/borrow/alias_field.loki
//@ expect: reject
//@ expect-error: L0120 @ 9:5
//@ expect-box: A
//@ rules: R1, R5
struct Rect { int32 w; int32 h; };

void grow(Rect& r) {
    int32& w = r.w;
    int32& w2 = r.w;   // ❌ hai mutable borrow cùng place
    w = w + 1;
}
```

Hai tầng kiểm, chạy độc lập:

```text
python research/classify_cpp.py --fixtures fixtures/borrow   # hộp A/B/C theo cú pháp
python research/heimdall_l1.py --fixtures fixtures/borrow    # chẩn đoán L01xx theo luật
```

`heimdall_l1.py` hiện thực `L0101`, `L0120` và `L0150` trên một parser tối giản (struct, method, field
con trỏ hàm, biểu thức place). Nó **không** kiểm move/drop, không có region theo point, và
miễn trừ mọi call site (R3/R6), và coi move một field là move cả object — nên nó chứng minh ba mã
chạy đúng, không chứng minh R1–R9 đúng.

## 9. Phân lớp an toàn A/B/C (bản chỉnh lý sau L0)

Mục này thay ba dòng ở §4, §5 và §8. Lý do và nguồn ghi ở PLAN D7–D9.

### 9.1. Ba dòng bị bác

| Dòng cũ | Vì sao bác | Thay bằng |
|---|---|---|
| §5 M7 — kill `a` tại call site | Trong C++, move xảy ra *bên trong* callee. `f(move(a))` không cho biết callee có chuyển `a` đi hay không; đánh dấu moved-out tại call site vừa bỏ lọt vừa báo nhầm | §9.3 — relocation, trạng thái theo từng place |
| §4 R2 — không elide lifetime về receiver | Mọi getter trả `&this->field` sẽ thành `L0140`, tức reject gần hết OOP đọc | Elide receiver → return type như Rust; `L0140` chỉ khi không elide được (trả hai view khác nguồn, hoặc view vào tham số khác) |
| §8 `F = 0` | Không đo được, và là metric tự chấm: chính tác giả chọn pattern để đo | `A%` trên corpus thật + ngân sách `F` theo lớp (PLAN §5, D9) |

### 9.2. Ba hộp

| Hộp | Chứa | Được kiểm | Không kiểm |
|---|---|---|---|
| **A** | `T`, `T&`, `unique_ptr<T>`, `vector<T>` | chủ sở hữu, move, drop, vòng đời view | — |
| **B** | `shared_ptr<T>`, callback giữ `this`, field là view, intrusive list | neo còn sống (handle không sống quá scope token) | alias |
| **C** | `T*`, `T&&` ngữ nghĩa C++, FFI, handle V8 | — | tất cả; bắt buộc nằm trong `unsafe` |

Không có đường từ B/C về A nếu không viết lại. Mọi cạnh đồ thị phải có **tên kiểu** —
đó là khác biệt giữa "phân lớp" và "thêm `unverified`": quyết định thiết kế thay vì chỗ rò rỉ.

### 9.3. Relocation thay move-construction

- Kiểu chia hai lớp: **`relocatable`** (move = chuyển bit, không chạy code) và **`pinned`**
  (không được move theo giá trị; dựng tại chỗ và borrow thay vì move).
- Object `relocatable` đã move ở trạng thái **uninitialized**. Đọc hay ghi là lỗi compile-time,
  không phải UB.
- **`T&&` không tồn tại trong ngôn ngữ.** Move là `move(x)` tại call site. `T&&` chỉ còn ở hộp C
  khi gọi code C++.
- `unique_ptr` bị null sau move là hệ quả của move-construction. Vyn không có move-construction,
  nên không có lỗ hổng này.
- Emit C++17 vẫn đúng D6: check ở tầng Vyn, code emit không bao giờ chạm object đã move.

### 9.4. Vì sao `T&` vẫn nằm ở hộp A

Safe C++ kết luận không thể borrow-check `T&`/`T&&` legacy — nhưng vì **tương thích ngược**,
không phải vì bất khả thi kỹ thuật: exclusivity là invariant toàn chương trình, code cũ viết
không theo nó. Vyn không có code cũ để bảo vệ, nên **định nghĩa lại** `T&` thành view có
exclusivity. Đây là toàn bộ lợi thế của việc là ngôn ngữ mới, không phải của việc viết lại Rust.

Cái giá nằm ở code di cư: `vec.push_back(vec[0])` bị từ chối. `A%` đo đúng cái giá đó.

### 9.5. Bằng chứng: lớp lỗi nào ngoài tầm static analysis hiện tại

Đo 5 mẫu trên Clang 23.1 / GCC 16.2 / MSVC 19.51 (2026-11-06): Clang với `-Wlifetime-safety`
bắt 4/5, MSVC 3/5, GCC 0/5. Mẫu *field view trỏ vào payload rồi object bị move* thì **không
tool nào bắt**, kể cả `-Wlifetime-safety-all -strict -dangling-field-moved`.

Đó là lỗi **relocation**, không phải lỗi vòng đời view. Sửa bằng object model (§9.3), không
bằng thêm rule vào bộ luật hiện có.

---

## 10. Câu hỏi mở

| # | Câu hỏi | Ảnh hưởng |
|---|---|---|
| Q1 | Forwarding reference (`T&&` suy diễn) — cấm hay coi như `unverified`? | quyết định templates có vào L4 không |
| Q2 | Effect trên con trỏ hàm (callback lưu `this`)? | quyết định GUI/observer có sạch không |
| Q3 | `this` trong destructor: borrow gì? | dropck |
| Q4 | Closure capture trong subset? | có thể cắt khỏi L1–L4 |
| Q5 | Chính xác hoá dropck tới đâu? | false positive ở RAII phức tạp |
| Q6 | Có cần region inference (thay vì NLL-lite) ở L4? | độ phức tạp |

### Phương án đã loại

| Phương án | Vì sao loại |
|---|---|
| Giữ lexical counting của Vyn | over-reject đúng những chỗ C++ hay dùng (borrow có điều kiện, return sớm) |
| Chỉ dùng `&mut` kiểu Rust, bỏ `const T&` | phá cú pháp C++ — trái mục tiêu 1 |
| Coi `unsafe` là tắt mọi check | Vyn 0.7 đã tách `unverified`; lặp lại lỗi cũ |
| Borrow-check bộ nhớ GC | không chứng minh được, và không cần: handle + scope token là đủ |
| `T&&` không có effect | bỏ sót use-after-move — đúng lớp lỗi cần diệt |