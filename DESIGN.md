# Thiết kế — Heimdall

> Lab checker cho **Vyn Loki Research**. Đây là thiết kế *đề xuất*, chưa có dòng code nào.
> Mọi luật dưới đây phải được chứng minh bằng fixture trước khi port về Vyn.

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

`selfhost/mir/mir_builder.vyn` giữ:

```text
borrowScopes_ : stack<{ states: map<string, BorrowState>, activeRefs: vector<ActiveRef> }>
BorrowState   : { sharedCount: int, hasMutable: bool }
ActiveRef     : { refVar, sourceVar, isMutable }
```

Bốn diagnostic (`check_borrow`, `check_assign_borrow`, `check_return`,
`check_ref_binding`) chạy theo tên biến; `release_borrows_in_scope` trả state khi pop
scope. Move state (`MoveState::MovedOut`) là một stack map riêng, cũng theo tên.

Ba hệ quả trực tiếp:

1. **Không có place.** `p.x` và `p.y` dùng chung một entry `p`.
2. **Không có `this`.** Method chỉ thấy tham số, không thấy receiver như một place.
3. **Borrow sống theo block.** Reference dùng xong ở dòng 3 vẫn bị tính tới cuối block.

Ví dụ dưới đây bị Vyn 0.6 từ chối, nhưng là code C++ hoàn toàn hợp lệ:

```vyn
struct Rect { int32 w; int32 h; };

void grow(Rect& r) {
    int32& width  = r.w;
    int32& height = r.h;   // Vyn: 'r' đã borrow mutable — reject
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

### 4.1. Place

```text
place := root ('.' field | '[' index ']' | '*')*
root  := local | temp | this | foreign
```

- **Hai place chồng nhau** khi place này là tiền tố của place kia (`a` ⊃ `a.x`).
- **Rời nhau** khi là anh em ruột (`a.x` ⊥ `a.y`) hoặc khác root.
- Borrow được ghi nhận trên **place**, không trên tên biến.

### 4.2. Luật

| Mã | Luật | Ghi chú |
|---|---|---|
| **R1** | Loan ghi trên place; conflict chỉ khi chồng nhau và ít nhất một bên mutable | nền của mọi thứ |
| **R2** | `this` là borrow của receiver, sống suốt thân method, mutability theo `const` | `const` method ⇒ `this` là `&` |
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
| **M7** | `f(move(a))` ⇒ `a` moved-out **tại call site**; `f(a)` với `T&&` là lỗi như C++ |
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
fixtures/borrow/field_disjoint.loki:12:9: error[L0120]: cannot borrow 'r.w' as mutable
  note: 'r' is already mutably borrowed here
fixtures/borrow/field_disjoint.loki:11:5: note: previous borrow of 'r.w'
```

`--json` xuất cùng dữ liệu để script đếm `S`, `U`, `D`, `F`.

### 8.2. Mã lỗi

| Mã | Nghĩa |
|---|---|
| `L0101` | use of moved-out place |
| `L0110` | shared borrow while mutably borrowed |
| `L0111` | hai mutable borrow chồng nhau |
| `L0120` | borrow chồng place |
| `L0130` | dùng loan sau khi nguồn bị move/destroy |
| `L0140` | trả reference tới local |
| `L0141` | temporary thoát khỏi full-expression |
| `L0150` | foreign handle thoát scope |
| `L0160` | ghi qua `mutable` ngoài `unverified` |
| `L0170` | copy-ctor giữ địa chỉ nguồn |

### 8.3. Fixture

```vyn
// fixtures/borrow/field_disjoint.loki
//@ expect: ok
struct Rect { int32 w; int32 h; };
void grow(Rect& r) {
    int32& w = r.w;
    int32& h = r.h;
    w = w + 1;
    h = h + 1;
}
```

```vyn
// fixtures/borrow/alias_field.loki
//@ expect-error: L0120 @ 7:18
struct Rect { int32 w; int32 h; };
void grow(Rect& r) {
    int32& w = r.w;
    int32& w2 = r.w;   // ❌ hai mutable borrow cùng place
    w = w + 1;
}
```

---

## 9. Câu hỏi mở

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