# SPEC DELTA — Safe + OOP cho Vyn 0.7.0 (bản cuối M7)

- **Ngày**: 2026-12-25
- **Trạng thái**: **bản cuối M7** — sẵn sàng gửi thượng nguồn dưới dạng proposal,
  cùng bộ fixture `fixtures/proposed-upstream/` và issue
  [issues/0003-spec-delta-fixtures-proposal.md](issues/0003-spec-delta-fixtures-proposal.md).
- **Baseline**: Vyn 0.7.0 / Olympia, commit
  `106d8d24d9d1cfd9f0d8a2a8f0bc89a8ea959801` (ngày 2026-12-23; viết tắt
  `106d8d2`). Đối chiếu `D:\project\Ivy\ivyc\spec\ownership.md` cập nhật
  2026-12-20 (chỉ đọc). Bản `spec/ownership.md` trong Loki là snapshot 0.5 cũ,
  không dùng làm chuẩn.
- **Loki**: commit `bddb08a` (M0–M7; M2–M7 đã commit/push) + bản làm sạch tài liệu gửi lại Vyn ngày 2026-12-25. Mọi số đo và hash
  dụng cụ nằm trong `METRICS.md` mục v2 (M14–M21) và
  [research/safe-oop-report.md](research/safe-oop-report.md).
- **Vị trí đề xuất**: sửa `spec/ownership.md` (các mục §2.4 move, §3.3.1
  NLL-lite, §3.4 lifetime, §3.5 dangling) và thêm file mới
  `spec/safe-oop.md` (vòng đời hạng nhất, contract Tier 0, lowering/language
  boundary) hoặc gộp vào `spec/ownership.md` theo quyết định thượng nguồn.

> **Không có thay đổi nào ở cây Vyn.** Loki chỉ viết đề xuất, fixture và issue
> nháp trong repo này. Không sửa `D:\project\Ivy\ivyc`, không ghi vào
> `selfhost/corpus/`, không sửa golden.

## 0. Quy ước cú pháp và mức độ đề xuất

Mỗi ví dụ dưới đây là mã Vyn được kiểm cú pháp bằng
`research/vyn_front.py` (0 lỗi parse recovery). Các mức được ghi trong cột
`Kiểm chứng` / trường `syntax_status` của manifest:

| Mức | Nghĩa | Fixture đặt ở đâu (đề xuất) |
|---|---|---|
| `native` | Cú pháp Vyn 0.7.0 hiện có; ngữ nghĩa/kiểm tra là phần delta | `selfhost/corpus/mir/ownership_delta/` |
| `proposed-attr` | Thuộc tính đề xuất `[[vyn::requires(...)]]`, `[[vyn::ensures(...)]]`, `[[vyn::invariant(...)]]`, `[[vyn::outlives(...)]]` | `selfhost/corpus/parser/ownership_delta/` |
| `proposed-builtin` | Builtin đề xuất `drop(p)` (hiện là builtin của phòng thí nghiệm) | `selfhost/corpus/parser/ownership_delta/` |
| `lowering` | Fixture kiểm chứng reference lowering M5 (không phải cú pháp mới của ngôn ngữ) | `selfhost/corpus/mir/ownership_delta/` |

Quy ước thuộc tính đề xuất (Vyn 0.7.0 **chưa** có các attribute này trong
whitelist của parser thượng nguồn; đây là phần mở rộng được đề xuất):

- `[[vyn::requires(expr)]]` và `[[vyn::ensures(expr)]]` đặt trước chữ ký hàm
  hoặc method; lặp được nhiều lần, giữ nguyên thứ tự.
- `[[vyn::ensures(name: expr)]]` đặt tên kết quả; mặc định là `result`.
- `[[vyn::invariant(expr)]]` đặt trước `struct`/`class` hoặc member method;
  lặp được nhiều lần.
- `lifetime<$a, $b> [[vyn::outlives($a, $b)]] fn ...` — `outlives($a, $b)`
  nghĩa là vùng `$a` sống lâu hơn `$b`; đặt sau danh sách `lifetime<...>` và
  trước `fn`/chữ ký. Đây là thay thế đề xuất cho cú pháp lab `where $a: $b`
  (lab chỉ dùng trong `.loki`, không phải cú pháp Vyn).
- Không có `ignore`/`observe`, không có cú pháp tắt contract, không có escape
  hatch thứ ba (`@trusted`, `assume`, cờ tắt check).

Mỗi delta có hai fixture: `<id>_ok.vyn` (phải chấp nhận) và `<id>_bad.vyn`
(phải từ chối/trap theo mã ghi trong `expect-error`). Header fixture:

```text
//@ delta: D-Mx-y
//@ expect: ok | reject
//@ expect-error: Lxxxx | UnsupportedFeature   (chỉ với reject)
//@ syntax: native | proposed-attr | proposed-builtin | lowering
//@ stage: checker | runtime | lowering
```

`reject` ở tầng `checker` nghĩa là chẩn đoán tĩnh; ở tầng `runtime` nghĩa là
chương trình phải qua checker nhưng trap xác định khi chạy với đầu vào ghi
trong fixture/harness; ở tầng `lowering` nghĩa là lỗi tường minh của reference
lowering. Không có trường hợp nào được bỏ qua im lặng.

## 1. Quyết định mã `L0190` (chốt chính thức ở M7)

`L0190` được **chốt là mã trap runtime chính thức** cho lỗi của code emit
trong reference lowering M5, tách khỏi `L0183`:

| Mã | Nghĩa chính thức | Sinh bởi | Ghi chú |
|---|---|---|---|
| `L0190` | Trap runtime của code emit: index ngoài bounds (`loki::at`) và chia/modulo 0 trong **thân hàm** (`loki::div`/`loki::mod`) | `research/lowering.py` (M5) | Message: `index out of bounds`, `division by zero`, `modulo by zero`; định dạng `LOKI-TRAP L0190 @ line:col: message` rồi `std::abort()` |
| `L0183` | Trap runtime tại biên contract/invariant: predicate false, thiếu giá trị, chia/modulo 0 **trong contract predicate**, operand sai kiểu, không khớp signature | `research/contract_runtime.py` (M4) và `loki::check` trong emit M5 | Giữ nguyên mã M4; chia/modulo 0 trong predicate contract là `L0183`, không phải `L0190` |

Hai mã không thay thế nhau: `L0183` thuộc contract Tier 0 tại biên, `L0190`
thuộc thân hàm được emit. Không mã nào là chẩn đoán tĩnh của checker
(`heimdall_l1.check_source`), và không mã nào bị `unverified` suppress.
`DESIGN.md` §8.2 và §9.6 dùng đúng quyết định này; fixture
`D-M5-2_bad.vyn` (bounds) và `D-M5-3_bad.vyn` (chia 0) kiểm cả hai message.

## 2. Lỗ hổng Vyn 0.7.0 mà delta này đóng (tóm tắt)

| # | Hiện trạng tại `106d8d2` | Delta |
|---|---|---|
| G1 | Borrow theo **tên** (`BorrowState` `mir_builder.vyn:45`, `check_borrow:1368`) | D-M1-1..3 |
| G2 | `this`/receiver chưa là place, chưa có reborrow method | D-M1-2, D-M1-3 |
| G3 | NLL-lite last-use trong statement-list, chưa point-set CFG | D-M3-1, D-M3-2, D-M3-4 |
| G4 | Lifetime params chưa outlives/free-region đầy đủ | D-M3-3, D-M3-5 |
| G5 | Move-state theo tên (`hir_builder.vyn:3528`, `mir_builder.vyn:2244`), operand move chỉ bare ident (`:3140`), không drop flag/elaboration | D-M2-1..7 |
| G6 | Chưa có contract/invariant/Liskov | D-M4-1..7 |
| C1 | `unsafe` vẫn tắt MIR move guard (`mir_builder.vyn:2822`, `:3148`); xem issue 0002 | D-M2-6, D-M3-5, D-M4-7 |
| Lwr | Chưa có chuẩn lowering/kiểm runtime cho bounds/chia 0/contract | D-M5-1..5 |
| G9 | `spec/ownership.md` §7 lệch số dòng so với mã; xem issue 0001 | Issues 0001, 0003 |

---

# 3. M1 — Place, bảng kiểu, receiver reborrow, foreign handle

### D-M1-1 — Place path và field-disjoint

- **Mã lỗi**: `L0120` (checker).
- **Cú pháp**: native.
- **Luật**: `overlaps(p, q)` là quan hệ tiền tố trên `root` + chuỗi
  `field`/`index`; hai field anh em (`r.w`, `r.h`) rời nhau; cùng place mà ít
  nhất một mutable thì xung đột. So sánh theo place, không theo tên biến/field.
- **Fixture**: `D-M1-1_ok.vyn`, `D-M1-1_bad.vyn`.

**Đúng**

```vyn
struct Rect { int32 w; int32 h; };

void grow(Rect& r) {
    int32& w = r.w;
    int32& h = r.h;
    w = w + 1;
    h = h + 1;
}
```

**Sai**

```vyn
struct Rect { int32 w; int32 h; };

void grow(Rect& r) {
    int32& w = r.w;
    int32& w2 = r.w;
    w2 = w + 1;
}
```

### D-M1-2 — Receiver reborrow và two-phase call

- **Mã lỗi**: `L0120` (checker).
- **Cú pháp**: native.
- **Luật**: method call là reborrow **tạm thời** của receiver; gọi hai method
  liên tiếp trên cùng receiver hợp lệ; mutable method trên receiver đang có
  loan ở field con bị từ chối; arguments được xét trước receiver (two-phase,
  R6) để không tạo xung đột oan `v.push(v[0])`. Literal/call argument không tạo
  loan mới trong phạm vi M1.
- **Fixture**: `D-M1-2_ok.vyn`, `D-M1-2_bad.vyn`.

**Đúng**

```vyn
struct Shape {
    virtual void update() = 0;
};

struct Square : public Shape {
    int32 side;
    void update() override { this.reset(); }
    void reset() { this.side = 0; }
};

void tick(Shape& s) {
    s.update();
    s.update();
}
```

**Sai**

```vyn
struct Cell {
    int32 v;
    void bump() { this.v = this.v + 1; }
};

void bad(Cell& c) {
    int32& r = c.v;
    c.bump();
    int32 x = r;
}
```

### D-M1-3 — Receiver `const`, shared borrow và receiver elision

- **Mã lỗi**: `L0140` (checker; `L0120` cũng được dùng khi gọi mutable method
  trên receiver `const`/shared — xem bảng §4).
- **Cú pháp**: native.
- **Luật**: method `const` có receiver shared, tương thích với shared borrow
  ở field; hai field rời qua `this` cùng sống được. Hàm/method trả reference
  vào `this` dùng receiver elision (không ghi lifetime tường minh cho `this`);
  trả reference tới local hoặc alias local là `L0140`.
- **Fixture**: `D-M1-3_ok.vyn`, `D-M1-3_bad.vyn`.

**Đúng**

```vyn
struct Pair {
    int32 left;
    int32 right;
    int32 sum() const { return this.left + this.right; }
};

void ok(Pair& p) {
    const int32& l = p.left;
    const int32& r = p.right;
    int32 s = p.sum();
}
```

**Sai**

```vyn
int32& bad() {
    int32 x = 1;
    return x;
}
```

### D-M1-4 — Scope của foreign handle

- **Mã lỗi**: `L0150` (checker).
- **Cú pháp**: native.
- **Luật**: `v8::Local<T>`/`foreign<T>`/`MaybeLocal<T>` là handle không sở
  hữu, chỉ dùng trong scope token của nó; truyền vào callee lạ hoặc trả ra
  ngoài scope là `L0150` (over-approximate ở M1; không bị `unverified`
  suppress).
- **Fixture**: `D-M1-4_ok.vyn`, `D-M1-4_bad.vyn`.

**Đúng**

```vyn
void ok() {
    v8::Local<Value> v = get();
    use(v);
}
```

**Sai**

```vyn
void bad() {
    v8::Local<Value> v = get();
    store(v);
}
```

---

# 4. M2 — Vòng đời giá trị hạng nhất (owned place, move, drop, O3)

### D-M2-1 — Owned place

- **Mã lỗi**: `L0101` (checker).
- **Cú pháp**: native (`move()` là builtin Vyn 0.7).
- **Luật**: place owned có root là biến local mang giá trị (không phải tham
  số reference/pointer, không phải `this`, không phải foreign handle) và
  chuỗi field không đi qua reference/handle. Chỉ owned place được `move()`/
  `drop()`; vi phạm là `L0101`.
- **Fixture**: `D-M2-1_ok.vyn`, `D-M2-1_bad.vyn`.

**Đúng**

```vyn
struct Node { int32 v; };

void ok() {
    Node n = make();
    Node m = move(n);
    use(m);
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad(Node& r) {
    move(r);
}
```

### D-M2-2 — Move tường minh theo place

- **Mã lỗi**: `L0101` (checker).
- **Cú pháp**: native.
- **Luật**: `move(p)` đánh dấu `p` chưa khởi tạo; `move(p.a)` chỉ làm mất
  `p.a`, `p.b` vẫn dùng được, đọc whole `p` khi partially moved là `L0101`;
  double move là `L0101`; gán `p = v` khởi tạo lại. `T x = y;` vẫn là copy.
  Không có uninit-by-default, không `rel`/`cpy` bắt buộc.
- **Fixture**: `D-M2-2_ok.vyn`, `D-M2-2_bad.vyn`.

**Đúng**

```vyn
struct Pair { int32 a; int32 b; };

void ok() {
    Pair p = make();
    int32 m = move(p.a);
    int32 x = p.b;
    use(m);
    use(x);
}
```

**Sai**

```vyn
struct Pair { int32 a; int32 b; };

void bad() {
    Pair p = make();
    int32 m = move(p.a);
    int32 x = p.a;
    use(m);
    use(x);
}
```

### D-M2-3 — `drop(p)` tường minh

- **Mã lỗi**: `L0101` (checker).
- **Cú pháp**: proposed-builtin (`drop(p)`; `std::drop(p)` là dạng lab).
- **Luật**: `drop(p)` trên owned place đánh dấu `p` chưa khởi tạo và ghi drop
  entry `explicit`; drop lần nữa hoặc dùng `p` sau đó là `L0101`; `p = v` sau
  `drop(p)` khởi tạo lại; move/drop khi đang borrow là `L0120`. Nếu thượng
  nguồn không muốn thêm builtin, luật drop flag/drop elaboration vẫn áp dụng
  cho destructor/drop cuối scope; `drop()` là công cụ lab để ép và kiểm.
- **Fixture**: `D-M2-3_ok.vyn`, `D-M2-3_bad.vyn`.

**Đúng**

```vyn
struct Node { int32 v; };

void ok() {
    Node n = make();
    drop(n);
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad() {
    Node n = make();
    drop(n);
    drop(n);
}
```

### D-M2-4 — Drop flag và drop elaboration trên CFG

- **Mã lỗi**: `L0101` (checker).
- **Cú pháp**: native.
- **Luật**: mỗi local owned có drop point khi rời scope theo thứ tự khai báo
  ngược. Trạng thái chưa khởi tạo có hai lượng: `any` (trên ít nhất một đường)
  và `all` (trên mọi đường). `if`/`else` gộp may/must; `if` không `else` gộp
  với trạng thái trước; loop gộp bảo thủ trước + thân. Drop flag:
  `always` (chưa move lần nào), `maybe` (chỉ một số đường đi), `none` (move/
  drop trên mọi đường đi).
- **Fixture**: `D-M2-4_ok.vyn`, `D-M2-4_bad.vyn`.

**Đúng**

```vyn
struct Node { int32 v; };

void ok(bool c) {
    Node n = make();
    if (c) { move(n); } else { move(n); }
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad(bool c) {
    Node n = make();
    if (c) { move(n); }
    use(n);
}
```

### D-M2-5 — Move/drop khi place đang borrow

- **Mã lỗi**: `L0120` (checker).
- **Cú pháp**: native.
- **Luật**: move/drop place (hoặc tổ tiên/field chồng lấn) khi loan đang hoạt
  động là `L0120`. Field rời nhau vẫn độc lập. (Thu hẹp theo last-use trên
  CFG thuộc M3.)
- **Fixture**: `D-M2-5_ok.vyn`, `D-M2-5_bad.vyn`.

**Đúng**

```vyn
struct Pair { int32 a; int32 b; };

void ok() {
    Pair p = make();
    int32& r = p.a;
    int32 x = r;
    move(p.b);
    use(x);
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad() {
    Node n = make();
    int32& r = n.v;
    move(n);
    int32 x = r;
}
```

### D-M2-6 — Ranh giới O3 cho move/drop

- **Mã lỗi**: `L0101` (checker).
- **Cú pháp**: native.
- **Luật**: `unsafe { }` = A + C2, **không** tắt kiểm move/drop (khác hành vi
  Vyn 0.7.0 hiện tại — issue 0002); `unverified { }` chỉ suppress B1 `L0120`,
  vẫn giữ `L0101`/`L0140`/`L0150`. Không thêm escape hatch thứ ba. Với
  `unverified`, lab tin lời khai nên không đánh dấu moved; đây là điểm mở ghi
  trong báo cáo.
- **Fixture**: `D-M2-6_ok.vyn`, `D-M2-6_bad.vyn`.

**Đúng**

```vyn
struct Node { int32 v; };

void ok() {
    Node n = make();
    unsafe {
        move(n);
    }
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad() {
    Node n = make();
    unsafe {
        move(n);
        use(n);
    }
}
```

### D-M2-7 — Giữ nguyên ngữ nghĩa copy

- **Mã lỗi**: `L0101` (checker, cho trường hợp chỉ `move()` tường minh mới tạo
  moved-out).
- **Cú pháp**: native.
- **Luật**: `T x = y;` là copy, `y` vẫn dùng được; gán `x = y` không tự move
  `y`. Chỉ `move()` tường minh mới đánh dấu moved-out. Không vay
  uninit-by-default, `rel`/`cpy` bắt buộc hay `#feature on safety`.
- **Fixture**: `D-M2-7_ok.vyn`, `D-M2-7_bad.vyn`.

**Đúng**

```vyn
struct Node { int32 v; };

void ok() {
    Node a = make();
    Node b = a;
    use(a);
    use(b);
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad() {
    Node a = make();
    Node b = move(a);
    use(a);
    use(b);
}
```

---

# 5. M3 — NLL-lite trên CFG, invalidating action, lifetime, B/A/U

### D-M3-1 — Vùng sống của loan từ liveness trên CFG (NLL-lite)

- **Mã lỗi**: `L0120` (checker).
- **Cú pháp**: native.
- **Luật**: với mỗi reference local `r`, liveness ngược trên CFG:
  `live_in(n) = use(n) ∪ (live_out(n) \ def(n))`,
  `live_out(n) = ⋃ live_in(s)` trên mọi successor. Loan của reference local
  hoạt động khi `refkey ∈ live_in[current]`; loan của `param`/`this` sống suốt
  thân hàm. `if`/`else` gộp tại join; `loop` có back-edge. Reference local
  không có use nào nhận synthetic use tại scope exit (fallback bảo thủ tương
  thích M1/M2 — cần thượng nguồn quyết định).
- **Fixture**: `D-M3-1_ok.vyn`, `D-M3-1_bad.vyn`.

**Đúng**

```vyn
struct Node { int32 v; };

void ok() {
    Node n = make();
    int32& r = n.v;
    int32 x = r;
    move(n);
    use(x);
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad(bool c) {
    Node n = make();
    int32& r = n.v;
    if (c) { move(n); }
    int32 x = r;
}
```

### D-M3-2 — Invalidating action và reborrow

- **Mã lỗi**: `L0120` (checker).
- **Cú pháp**: native.
- **Luật**: tại điểm hiện tại, chỉ xét loan đang hoạt động; `overlaps` theo
  tiền tố place. Đọc place khi có loan mutable chồng lấn; ghi/khởi tạo lại,
  `move(p)`, `drop(p)`, hoặc tạo borrow/reborrow khi xung đột exclusivity đều
  là `L0120`. Field rời nhau song song được. Tại khai báo `T& r = init`,
  conflict của loan mới báo tại câu lệnh khai báo; initializer không báo trùng.
- **Fixture**: `D-M3-2_ok.vyn`, `D-M3-2_bad.vyn`.

**Đúng**

```vyn
struct Box { int32 v; };

void ok(Box& b) {
    int32& r = b.v;
    int32 x = r;
    b.v = 2;
    use(x);
}
```

**Sai**

```vyn
struct Box { int32 v; };

void bad(Box& b) {
    const int32& r = b.v;
    b.v = 2;
    int32 x = r;
}
```

### D-M3-3 — Lifetime params, outlives và receiver elision

- **Mã lỗi**: `L0140` (checker).
- **Cú pháp**: proposed-attr (`[[vyn::outlives($a, $b)]]`; `lifetime<...>` và
  `$a` là cú pháp native).
- **Luật**: `$a` là hậu tố lifetime trên kiểu reference; `outlives($a, $b)`
  nghĩa là vùng `$a` sống lâu hơn `$b`, bắc cầu qua các outlives. Chỉ dùng
  lifetime do người viết khai báo + receiver elision; chưa có free-region
  inference/constraint solver. Nguồn trả reference:
  local/alias local → `L0140` (dangling); `this` không ghi lifetime → OK
  (elision), ghi lifetime tường minh → `L0140`; param không có return
  lifetime → `L0140` ambiguous; param không có lifetime → `L0140` unknown;
  param có `src_lt == ret` hoặc `src_lt → ... → ret` → OK; ngược lại
  mismatch → `L0140`; call/unknown chưa có tóm tắt → bỏ qua (not modeled).
- **Fixture**: `D-M3-3_ok.vyn`, `D-M3-3_bad.vyn`.

**Đúng**

```vyn
lifetime<$a, $b>
[[vyn::outlives($a, $b)]]
fn ok(const int32& $a x, const int32& $b y) -> const int32& $b {
    return x;
}
```

**Sai**

```vyn
lifetime<$a, $b>
[[vyn::outlives($a, $b)]]
fn bad(const int32& $a x, const int32& $b y) -> const int32& $a {
    return y;
}
```

### D-M3-4 — Chẩn đoán ba điểm B/A/U

- **Mã lỗi**: `L0120` (checker).
- **Cú pháp**: native.
- **Luật**: mọi chẩn đoán borrow `L0120` chỉ ba điểm: **(B)** nơi tạo loan,
  **(A)** hành động gây xung đột, **(U)** điểm dùng cuối giữ loan sống
  (`last use at L:C`, `scope end`, hoặc `function end`). Vị trí chính
  `line:col` và `msg` giữ tương thích M1/M2; không in toàn bộ chuỗi ràng buộc.
- **Fixture**: `D-M3-4_ok.vyn`, `D-M3-4_bad.vyn`.

**Đúng**

```vyn
struct Node { int32 v; };

void ok() {
    Node n = make();
    int32& r = n.v;
    int32 x = r;
    use(x);
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad() {
    Node n = make();
    int32& r = n.v;
    move(n);
}
```

### D-M3-5 — O3 và phân lớp mã chẩn đoán

- **Mã lỗi**: `L0140` (checker).
- **Cú pháp**: native.
- **Luật**: `unsafe { }` vẫn chạy đầy đủ borrow/lifecycle/lifetime (không tái
  tạo lỗ hổng C1). `unverified { }` chỉ suppress BỊ `L0120`; `L0101`,
  `L0140`, `L0150` vẫn báo. `L0140` là mã lab gộp nhiều thông điệp
  (dangling/mismatch/unknown/ambiguous/this explicit); đề xuất thượng nguồn
  cân nhắc tách mã/thông điệp khi triển khai.
- **Fixture**: `D-M3-5_ok.vyn`, `D-M3-5_bad.vyn`.

**Đúng**

```vyn
lifetime<$a>
const int32& $a ok(const int32& $a x) {
    return x;
}
```

**Sai**

```vyn
int32& bad() {
    int32 x = 1;
    unverified {
        return x;
    }
}
```

---

# 6. M4 — Contracts Tier 0, invariant, Liskov, trap runtime

### D-M4-1 — Cú pháp contract và invariant

- **Mã lỗi**: `L0181` (checker).
- **Cú pháp**: proposed-attr.
- **Luật**: `[[vyn::requires(expr)]]`/`[[vyn::ensures(expr)]]` đặt trước chữ
  ký hàm/method, lặp được nhiều lần, giữ thứ tự; `[[vyn::ensures(name: expr)]]`
  đặt tên kết quả (mặc định `result`). `[[vyn::invariant(expr)]]` đặt trước
  `struct`/`class` (và có thể trước member method), lặp được. Không có
  `ignore`/`observe`, không có cú pháp tắt contract.
- **Fixture**: `D-M4-1_ok.vyn`, `D-M4-1_bad.vyn`.

**Đúng**

```vyn
[[vyn::requires(n > 0)]]
[[vyn::ensures(result >= 0)]]
int32 ok(int32 n) {
    return n;
}
```

**Đúng**

```vyn
[[vyn::invariant(balance >= 0)]]
struct Account {
    int64 balance;
    [[vyn::requires(delta > 0)]]
    [[vyn::ensures(result >= 0)]]
    int64 add(int64 delta) {
        return this.balance + delta;
    }
};
```

**Sai**

```vyn
[[vyn::requires(false)]]
int32 bad(int32 n) {
    return n;
}
```

### D-M4-2 — Fragment pure/decidable và `L0180`

- **Mã lỗi**: `L0180` (checker).
- **Cú pháp**: proposed-attr.
- **Luật**: predicate phải thuần, quyết định được, không side effect. Được
  phép: hằng số scalar, tham số scalar, field scalar của `this`/bare field,
  `result`/tên kết quả chỉ trong `ensures`, toán tử số học/so sánh/logic/`!`/
  unary `-`/dấu ngoặc. Bị từ chối với `L0180`: mọi call (kể cả const
  method/`old`/`alloc`/FFI), indexing, deref/`&x`, string/non-scalar,
  reference/handle, `this` trần, field object khác, `result` trong
  `requires`/`invariant`, định danh không xác định, lượng từ/đệ quy/inductive.
- **Fixture**: `D-M4-2_ok.vyn`, `D-M4-2_bad.vyn`.

**Đúng**

```vyn
[[vyn::requires(n > 0 && n < 100)]]
int32 ok(int32 n) {
    return n;
}
```

**Sai**

```vyn
[[vyn::requires(check(n))]]
int32 bad(int32 n) {
    return n;
}
```

### D-M4-3 — Chứng tĩnh và call-site `requires`

- **Mã lỗi**: `L0181` (checker).
- **Cú pháp**: proposed-attr.
- **Luật**: `requires`/`invariant` hằng false hoặc trap tĩnh (chia/modulo 0)
  → `L0181`; hằng true → status `static`. `ensures` hằng hoặc single-return
  constant được chứng tĩnh; false/trap → `L0181`. Call-site `requires` khi
  mọi tham số hằng (hàm top-level hoặc method có receiver type tĩnh) được
  evaluate; vi phạm/trap → `L0181` tại call. Còn lại là obligation `runtime`.
  Không có SMT/symbolic/interval/flow-sensitive proof.
- **Fixture**: `D-M4-3_ok.vyn`, `D-M4-3_bad.vyn`.

**Đúng**

```vyn
[[vyn::requires(n > 0)]]
fn ok(int32 n) -> int32 {
    return n;
}

void caller() {
    int32 x = ok(1);
}
```

**Sai**

```vyn
[[vyn::requires(n > 0)]]
fn bad(int32 n) -> int32 {
    return n;
}

void caller() {
    int32 x = bad(0);
}
```

### D-M4-4 — Trap runtime xác định `L0183`

- **Mã lỗi**: `L0183` (runtime, `research/contract_runtime.py` / `loki::check`).
- **Cú pháp**: proposed-attr.
- **Luật**: runtime evaluator kiểm plan **runtime** tại biên, không phải
  interpreter thân hàm và không tạo UB. Caller cung cấp args, snapshot field
  trước/sau, `result`. Thứ tự: hàm `requires` → `ensures`; method invariant
  trước → `requires` → `ensures` → invariant sau. Mọi vi phạm hoặc không thể
  evaluate xác định (predicate false, thiếu giá trị, chia/modulo 0 trong
  predicate, operand sai kiểu, không signature khớp) đều trap `L0183` xác
  định. Entry `static` bỏ qua.
- **Fixture**: `D-M4-4_ok.vyn`, `D-M4-4_bad.vyn` (stage `runtime`; fixture xấu
  gọi qua hàm `zero()` để giá trị không bị chứng tĩnh, khi chạy trap `L0183`).

**Đúng**

```vyn
[[vyn::requires(n > 0)]]
fn ok(int32 n) -> int32 {
    return n;
}

int32 one() { return 1; }

void caller() {
    int32 x = ok(one());
}
```

**Sai**

```vyn
[[vyn::requires(n > 0)]]
fn bad(int32 n) -> int32 {
    return n;
}

int32 zero() { return 0; }

void caller() {
    int32 x = bad(zero());
}
```

### D-M4-5 — `invariant` và Liskov override `L0182`

- **Mã lỗi**: `L0182` (checker).
- **Cú pháp**: proposed-attr.
- **Luật**: override trùng tên + arity với method trong base chain phải lặp
  danh sách `requires` (theo thứ tự) và `ensures` (theo thứ tự) có cấu trúc
  biểu thức **giống hệt** base (ordered syntactic identity, bỏ vị trí nguồn).
  Khác/biến đổi/tắt/thêm/đổi thứ tự/đổi tên kết quả/base không contract mà
  derived thêm → `L0182` tại khai báo method derived. Đây là bước đầu, chưa so
  sánh ngữ nghĩa mạnh/yếu; invariant kiểm cả base chain ở runtime.
- **Fixture**: `D-M4-5_ok.vyn`, `D-M4-5_bad.vyn`.

**Đúng**

```vyn
struct Shape {
    [[vyn::requires(x > 0)]]
    [[vyn::ensures(result >= x)]]
    virtual int32 area(int32 x) const = 0;
};

struct Square : public Shape {
    int32 side;
    [[vyn::requires(x > 0)]]
    [[vyn::ensures(result >= x)]]
    int32 area(int32 x) const override {
        return x;
    }
};
```

**Sai**

```vyn
struct Shape {
    [[vyn::requires(x > 0)]]
    virtual int32 area(int32 x) const = 0;
};

struct Square : public Shape {
    int32 side;
    [[vyn::requires(x >= 0)]]
    int32 area(int32 x) const override {
        return x;
    }
};
```

### D-M4-6 — Giao cắt contract × borrow ở biên

- **Mã lỗi**: `L0120` (checker).
- **Cú pháp**: proposed-attr.
- **Luật**: contract không tạo/tiêu loan, không cấp quyền alias/mutation,
  không kéo dài/rút ngắn lifetime. Method `const` có contract khi đang có
  shared borrow là reborrow receiver (R3), chấp nhận nếu contract đạt. Gọi
  method mutable hoặc ghi field khi field đang shared-borrow vẫn `L0120` —
  contract không "thắng" borrow. `L0183` runtime trap độc lập, không suppress
  borrow/lifetime.
- **Fixture**: `D-M4-6_ok.vyn`, `D-M4-6_bad.vyn`.

**Đúng**

```vyn
struct Box {
    int32 value;
    [[vyn::requires(value >= 0)]]
    int32 get() const { return this.value; }
};

void ok() {
    Box b;
    const int32& r = b.value;
    int32 x = b.get();
    int32 y = r;
    use(x);
    use(y);
}
```

**Sai**

```vyn
struct Box {
    int32 value;
    [[vyn::requires(value >= 0)]]
    void set(int32 v) { this.value = v; }
};

void bad() {
    Box b;
    const int32& r = b.value;
    b.set(1);
    int32 y = r;
}
```

### D-M4-7 — Ranh giới O3 cho contract

- **Mã lỗi**: `L0181` (checker).
- **Cú pháp**: proposed-attr.
- **Luật**: `unsafe` vẫn kiểm contract; `unverified` chỉ suppress B1 `L0120`,
  **không** suppress `L0180`/`L0181`/`L0182`. Contract violation không suppress
  chẩn đoán borrow/lifetime; hai trục độc lập.
- **Fixture**: `D-M4-7_ok.vyn`, `D-M4-7_bad.vyn`.

**Đúng**

```vyn
[[vyn::requires(n > 0)]]
int32 check_pos(int32 n) {
    return n;
}

void ok() {
    unverified {
        int32 x = check_pos(1);
    }
}
```

**Sai**

```vyn
[[vyn::requires(n > 0)]]
int32 check_pos(int32 n) {
    return n;
}

void bad() {
    unverified {
        int32 x = check_pos(0);
    }
}
```

---

# 7. M5 — Reference lowering C++17 và trap runtime

### D-M5-1 — Cổng checker trước lowering

- **Mã lỗi**: `L0101` (checker; lowering từ chối chương trình còn diagnostic).
- **Cú pháp**: lowering (dùng cú pháp native).
- **Luật**: đường sản phẩm **bắt buộc** chạy checker M1–M4 trước; còn bất kỳ
  diagnostic nào thì không lower và trả lỗi mang mã/vị trí đầu tiên
  (`LowerError`). Cấu trúc ngoài subset là lỗi tường minh
  (`UnsupportedFeature`), không bỏ qua/cắt bỏ/thay bằng `unsafe`. Chế độ
  `check=False` chỉ là công cụ kiểm thử.
- **Fixture**: `D-M5-1_ok.vyn`, `D-M5-1_bad.vyn`.

**Đúng**

```vyn
fn ok() -> void {
    Node n = make();
    Node m = move(n);
    use(m);
}
```

**Sai**

```vyn
fn bad() -> void {
    Node n = make();
    Node m = move(n);
    use(n);
}
```

### D-M5-2 — Ánh xạ kiểu và biểu thức sang C++17

- **Mã lỗi**: `L0190` (runtime; fixture xấu triggers bounds qua `loki::at`).
- **Cú pháp**: lowering.
- **Luật**: `int32` → `std::int32_t`, `vector<T>` → `std::vector<T>`, giữ
  `const`/`&`/`*` sau khi xoá lifetime; `move(x)` → `std::move(x)`,
  `drop(x)` → `loki::drop(x)`, `T x = make()` → `T x = T{}`, `v[i]` →
  `loki::at(v, i, line, col)`, `/`/`%` → `loki::div`/`loki::mod`, method
  abstract → `= 0;`, override → `const override`, funcptr field giữ nguyên
  chữ ký. Lifetime bị xoá sau khi checker chấp nhận. `move(x)` chỉ emit trên
  object chưa moved; emitter không chèn đọc/ghi object đã moved. Qualifier C++
  hợp lệ (`virtual` trước kiểu trả, `override` sau `const`).
- **Fixture**: `D-M5-2_ok.vyn`, `D-M5-2_bad.vyn` (stage `runtime`; fixture xấu
  đọc `a[5]` trên mảng 2 phần tử nên trap `L0190`).

**Đúng**

```vyn
void ok() {
    int32 a[2];
    a[0] = 10;
    int32 x = a[0];
    int32 y = x / 2;
    use(x);
    use(y);
}
```

**Sai**

```vyn
void bad() {
    int32 a[2];
    a[0] = 10;
    int32 x = a[5];
    use(x);
}
```

### D-M5-3 — Định dạng trap và mã `L0190` chính thức

- **Mã lỗi**: `L0190` (runtime; chia/modulo 0 trong thân hàm).
- **Cú pháp**: lowering.
- **Luật**: trap emit theo dạng
  `LOKI-TRAP <code> @ <line>:<col>: <message>` rồi `std::abort()`.
  `line:col` lấy từ AST nguồn. `L0190` cho index ngoài bounds và chia/modulo
  0 trong thân hàm; `L0183` cho contract/invariant (kể cả chia/modulo 0 trong
  predicate contract). Trap phải xác định, không dựa vào UB của C++. Chỉ
  clause contract được M4 phân loại runtime mới sinh `loki::check`; clause
  tĩnh vẫn do checker chứng/báo.
- **Fixture**: `D-M5-3_ok.vyn`, `D-M5-3_bad.vyn` (stage `runtime`; fixture xấu
  gọi `bad(1, zero())` nên chia 0 lúc chạy, trap `L0190`).

**Đúng**

```vyn
int32 ok(int32 a) {
    return a / 2;
}
```

**Sai**

```vyn
int32 bad(int32 a, int32 b) {
    return a / b;
}

int32 zero() { return 0; }

int32 trigger() {
    return bad(1, zero());
}
```

### D-M5-4 — Không có `unsafe` ngầm khi emit

- **Mã lỗi**: `L0101` (checker; chương trình còn diagnostic thì không được
  emit).
- **Cú pháp**: lowering.
- **Luật**: không tồn tại đường emit `unsafe` ngầm. `unsafe { ... }` và
  `unverified { ... }` là phạm vi phía checker; emitter chỉ hạ thân an toàn
  bên trong và vẫn emit contract/invariant. Không thêm escape hatch thứ ba
  hay cú pháp tắt kiểm khi emit. Contract và borrow là hai trục độc lập, không
  dùng nhau để bỏ qua kiểm.
- **Fixture**: `D-M5-4_ok.vyn`, `D-M5-4_bad.vyn`.

**Đúng**

```vyn
struct Node { int32 v; };

void ok() {
    Node n = make();
    unsafe {
        move(n);
    }
}
```

**Sai**

```vyn
struct Node { int32 v; };

void bad() {
    Node n = make();
    unsafe {
        move(n);
        use(n);
    }
}
```

### D-M5-5 — Tên fixture-only và harness kiểm thử

- **Mã lỗi**: `UnsupportedFeature` (lowering error; không có mã `Lxxxx`).
- **Cú pháp**: lowering.
- **Luật**: hàm chưa định nghĩa chỉ được nhận khi signature đến từ đích
  funcptr đã biết; emitter sinh prototype tường minh và harness cung cấp stub
  rỗng, không bịa thân hàm hay bỏ lời gọi. Kiểu fixture-only chưa định nghĩa
  được emit thành placeholder struct rỗng có chú thích rõ. Harness `main` là
  driver test sinh tự động, không phải phần ngôn ngữ; gọi hàm/method với đối
  số mặc định hợp lệ, storage riêng cho tham số reference, thử
  `true`/`false` cho hàm một tham số bool, stub funcptr no-op cùng chữ ký
  (trừ funcptr trả reference thì bỏ lời gọi runtime nhưng vẫn
  compile/type-check).
- **Fixture**: `D-M5-5_ok.vyn`, `D-M5-5_bad.vyn` (fixture xấu gọi hàm không
  có signature funcptr nên lowering trả `UnsupportedFeature`).

**Đúng**

```vyn
struct Button {
    void (*onClick)(Button&);
    void click() { this.onClick(this); }
};

void save(Button& b) {
}

void install(Button& b) {
    b.onClick = &save;
}
```

**Sai**

```vyn
void bad() {
    unknown_fn(1);
}
```

---

# 8. M6 — Bằng chứng Lean (không thêm luật ngôn ngữ)

M6 không thêm delta ID mới. Đây là bằng chứng hình thức hẹp cho **một** luật
của M2 — drop elaboration/drop flag:

- Model: `lean/M6DropElaboration.lean` (491 dòng), Lean 4.37.1 core, không
  mathlib; định lý chính `dropElaboration_sound`; axiom
  `[propext, Classical.choice, Quot.sound]`, không `sorryAx`.
- Phạm vi: một scope từ vựng, place đơn là biến độc lập, lệnh
  `skip`/`move`/`drop`/`seq`/`ite`, trạng thái `knownInit`/`maybeInit`/
  `knownUninit`, drop plan `always`/`maybe`/`none`, runtime
  `avail`/`moved`/`dropped`, epilogue drop flags.
- **Không model** (danh sách đầy đủ ở `lean/README.md`): loop/CFG, tái khởi
  tạo sau move, partial move field/index, borrow/NLL/lifetime, scope lồng
  nhau/thứ tự drop, destructor/ABI/trap, `unsafe`/`unverified`,
  pin/relocation/`T&&`, contracts, OOP/generic/call, parser/HIR/CFG Vyn,
  lowering M5, và toàn bộ mô hình an toàn Loki/Vyn. **Không** dùng M6 để tuyên
  bố đã chứng minh cả hệ thống.

---

# 9. Danh sách không model / câu hỏi mở (bắt buộc)

| Mục | Trạng thái / ghi chú |
|---|---|
| Variance tham số kiểu, nested reference/region, SCC/constraint solver | **not modeled** (M3; ca `variance_nested_ref` ngoài `D`) |
| Free-region inference tự động | chưa có; chỉ lifetime param + outlives + receiver elision |
| Liveness bên trong biểu thức / point-set đầy đủ | statement-level; chưa tách point trong biểu thức |
| `for` header | parser lab bỏ qua header (khảo sát M3); cú pháp Vyn có `for` |
| Fallback lexical cho reference local không dùng | lab giữ loan tới scope exit; thượng nguồn cần quyết định |
| Tóm tắt lifetime của call (`return f(...)`) | bỏ qua, không báo oan |
| `unverified` có cập nhật move-state không | điểm mở D-M2-6 |
| `L0140` gộp nhiều thông điệp | lab; đề xuất tách mã/thông điệp khi triển khai |
| `L0170` copy-ctor giữ địa chỉ nguồn | chưa model |
| `L0130`/`L0141`/`L0160` đầy đủ | chưa model (temporary/TLE/mutable) |
| Pin/relocation/`T&&`, dropck-lite | để mở, chưa model |
| Contracts: const-method call/index/`length`/`old`/lượng từ/đệ quy trong predicate | ngoài fragment M4 |
| Contracts: chứng minh bảo toàn invariant, constructor/destructor/dropck, virtual dispatch propagation, overload theo kiểu | chưa model |
| Tier 1 `verified` | chưa làm |
| Runtime moved-state/borrow trap trong lowering | không có; checker quyết định trước lowering |
| Dynamic dispatch/overload/template/operator overload, ABI/MIR/LLVM | ngoài M5 |
| M6 not modeled | xem §8 và `lean/README.md` |
| Chạy fixture đề xuất trên Vyn 0.7.0 thật / golden upstream | **chưa chạy**; Loki chỉ đọc Vyn, kiểm cú pháp bằng `research/vyn_front.py` |

**Câu hỏi mở cho thượng nguồn**: (1) cú pháp contract/invariant cuối cùng và
vị trí attribute; (2) policy Liskov ngữ nghĩa hay syntactic identity lâu dài;
(3) có cho phép const method thuần trong fragment không; (4) mô hình
`old`/trạng thái trước-sau; (5) invariant gắn constructor/destructor/dropck tới
đâu; (6) có thêm Tier 1 `verified`; (7) `unverified` có cập nhật move-state hay
không; (8) `L0140` có tách thành nhiều mã; (9) `L0190` có được giữ tách khỏi
`L0183` trong bảng mã Vyn; (10) relocation/uninitialized state kiểm ở MIR/native
hay có trap runtime bổ sung, và xử lý ca loop-move đã được chấp nhận thế nào;
(11) ABI layout cho struct kế thừa/virtual, funcptr field, placeholder
fixture-only khi có backend thật; (12) qualifier `virtual`/`const`/`override`
và return `const T&` có cần đưa vào spec nguồn hay chỉ là chi tiết emit C++17.

## 10. Bằng chứng và kiểm chứng

- **Fixture đề xuất**: 56 file `.vyn` (28 cặp ok/bad) trong
  `fixtures/proposed-upstream/`, manifest `manifest.tsv`, hướng dẫn đặt vào
  `selfhost/corpus/` ở `fixtures/proposed-upstream/README.md`.
- **Kiểm cú pháp**: `python research/test_m7.py` kiểm mọi fence ```vyn trong
  tài liệu này và mọi fixture bằng `research/vyn_front.py` (`parse_source`,
  0 recovered), kiểm thuộc tính đề xuất được đánh dấu `proposed: True`, kiểm
  manifest phủ đủ 28 delta ID + 56 fixture.
- **Kiểm cú pháp Vyn 0.7 thượng nguồn**: `python research/vyn_front.py --up
  D:\project\Ivy\ivyc` → selfhost 27/37 clean, std 12/14 clean, tổng 39/51
  clean, recovered 258 (baseline trước sửa M7: 35/51 clean, recovered 307);
  không sửa upstream.
- **Số lab**: `S = 7/10 = 0.70` (M1, `c729d7f`); `D = 14/14 = 1.00` (M2, `bddb08a`);
  `D = 16/16 = 1.00` (M3); `D_contract = 19/19 = 1.00` (M4);
  `D_m5 = 14/14 = 1.00`, `F_m5 = 0/29 = 0.00` (M5); M6 491 dòng Lean +
  `dropElaboration_sound`; 180 test M1–M6; 73/73 fixture `.loki`.
  Chi tiết, commit và hash: `METRICS.md` M14–M21 và
  [research/safe-oop-report.md](research/safe-oop-report.md).
- **Issue nháp**: `issues/0001-ownership-spec-line-refs.md` (G9),
  `issues/0002-unsafe-c1-move-guard.md` (C1), và
  `issues/0003-spec-delta-fixtures-proposal.md` (đề xuất này). Loki không tự
  mở/sửa issue hay cây thượng nguồn.
