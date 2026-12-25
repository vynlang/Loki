# Bản nháp spec delta — Vòng đời giá trị cho `spec/ownership.md`

- **Ngày**: 2026-12-24
- **Trạng thái**: **bản nháp M2** (PLAN §6: `SPEC-DELTA.md` hoàn chỉnh ở M7).
  Mục đích là chốt ngôn ngữ/luật M2 để M3 và M7 dựa vào, không phải văn bản
  gửi thượng nguồn cuối cùng.
- **Đối chiếu**: Vyn 0.7.0/Olympia `106d8d2`, `spec/ownership.md` cập nhật
  2026-12-20 (bản trong `D:\project\Ivy\ivyc`, chỉ đọc). Bản `spec/ownership.md`
  trong Loki là snapshot 0.5 cũ, không dùng làm chuẩn.
- **Bằng chứng lab**: `research/m2-lifecycle.md`,
  `fixtures/lifecycle/*.loki`, `research/test_m2.py`, `research/measure_d.py`.
- **Ký hiệu**: delta được viết bằng cú pháp Vyn; ví dụ `.loki` là phản chứng
  ngữ nghĩa. Ở M7 toàn bộ delta và ví dụ sẽ được kiểm cú pháp bằng
  `research/vyn_front.py`; `drop()` dưới đây là cú pháp **đề xuất**, hiện mới
  là builtin của lab.

## 1. Lỗ hổng hiện tại của Vyn 0.7.0 (tóm tắt từ baseline)

| # | Hiện trạng | Hệ quả |
|---|---|---|
| G5 | Chưa có vòng đời copy/move/drop hạng nhất; move-state chỉ là cờ `Initialized`/`MovedOut` theo **tên biến** (`hir_builder.vyn:3528`, `mir_builder.vyn:2244`), operand move chỉ nhận bare identifier (`mir_builder.vyn:3140`) | Không move `a.x` được; không drop flag; không drop elaboration |
| C1 | Trong `unsafe`, move guard bị tắt (`mir_builder.vyn:2822`, `:3148`; `check_store` trả sớm `:2477`) | `unsafe` đang tắt cả kiểm tra vòng đời, trái bảng O3 (A + C2) |
| — | `unsafe`/`unverified` theo `spec/ownership.md` §7.1: `unsafe` = A + C2, không tắt B1/B2; `unverified` chỉ suppress thông điệp B1 | Cần bảng hành vi rõ cho move/drop |

Bản nháp này không đề nghị sửa `selfhost/`; chỉ định nghĩa luật đích và
fixture để thượng nguồn quyết định.

## 2. Delta D-M2-1 — Owned place

**Định nghĩa.** Place là **owned** khi root là biến local mang giá trị (không
phải tham số reference/pointer, không phải `this`, không phải foreign handle
`v8::Local<T>`/`foreign<T>`/`MaybeLocal<T>`), và chuỗi field của place chỉ đi
qua field không phải reference/handle.

- Move/drop chỉ áp dụng cho owned place.
- Place của box B (view/reference) và box C (foreign handle/raw pointer) không
  có ngữ nghĩa move/drop; `move()`/`drop()` trên đó là lỗi `L0101`.

```vyn
struct Node { int32 v; };

void ok() {
    Node n = make();
    Node m = move(n);      // n, m là owned place
    use(m);
}
```

```vyn
void bad(Node& r) {
    move(r);               // ❌ L0101: non-owned place
}
```

## 3. Delta D-M2-2 — Move tường minh theo place

**Cú pháp.** `move(p)` (và dạng đủ `std::move(p)`) với `p` là owned place.

| Sự kiện | Hệ quả trạng thái |
|---|---|
| `move(p)` | `p` chưa khởi tạo (moved-out); mọi subplace của `p` bị coi là chưa khởi tạo theo |
| `move(p.a)` | chỉ `p.a` moved-out; `p.b` vẫn dùng được; đọc toàn `p` bị từ chối |
| gán `p = v` | `p` khởi tạo lại; không đọc giá trị cũ của `p` |
| đọc/move/drop place đã moved-out hoặc có tổ tiên moved-out | `L0101` |
| `T x = y;` | **copy** như Vyn hiện tại; `y` không bị move |

Không có move ngầm, không có uninit-by-default, không có `rel`/`cpy` bắt buộc
(D26). `T&&` và relocation constructor để mở.

```vyn
struct Pair { int32 a; int32 b; };

void ok() {
    Pair p = make();
    int32 m = move(p.a);
    int32 x = p.b;         // ✅ field rời, vẫn sống
}
```

```vyn
struct Pair { int32 a; int32 b; };

void bad() {
    Pair p = make();
    int32 m = move(p.a);
    int32 x = p.a;         // ❌ L0101
    Pair q = p;            // ❌ L0101 nếu tới đây: p bị partially moved
}
```

```vyn
struct Node { int32 v; };

void bad_double() {
    Node n = make();
    Node m = move(n);
    Node k = move(n);      // ❌ L0101: double move
}
```

## 4. Delta D-M2-3 — `drop(p)` tường minh

**Cú pháp đề xuất (lab):** `drop(p)` / `std::drop(p)` với `p` là owned place.
Vyn 0.7 chưa có builtin này; trong lab nó buộc hủy tại điểm gọi và cho phép
kiểm double-drop/drop-after-move/drop-khi-borrowed mà không cần chờ destructor.

| Sự kiện | Hệ quả |
|---|---|
| `drop(p)` | `p` chưa khởi tạo; ghi drop entry `explicit`; drop cuối scope thành `none` (hoặc `maybe` nếu chỉ một nhánh) |
| `drop(p)` lần nữa | `L0101` |
| dùng `p` sau `drop(p)` | `L0101` |
| `p = v` sau `drop(p)` | hợp lệ, `p` khởi tạo lại |
| move/drop khi `p` (hoặc tổ tiên) đang được borrow | `L0120` |

Nếu thượng nguồn không muốn thêm `drop()` như cú pháp người dùng, luật drop
flag/drop elaboration dưới đây vẫn áp dụng cho destructor và drop ngầm cuối
scope; `drop()` chỉ là công cụ lab để ép và kiểm.

## 5. Delta D-M2-4 — Drop flag và drop elaboration trên CFG

1. Mỗi local owned khi rời scope có một drop point, theo thứ tự khai báo
   **ngược** (khớp thứ tự hủy hiện tại của Vyn/C++).
2. Trạng thái "chưa khởi tạo" có hai lượng: **có trên ít nhất một đường đi**
   (đọc/move/drop phải khởi tạo trên mọi đường đi) và **có trên mọi đường đi**
   (drop elaboration).
3. Drop flag tại drop point:

| Flag | Điều kiện | Hành vi |
|---|---|---|
| `always` | khởi tạo trên mọi đường đi, chưa drop/move lần nào | hủy không điều kiện |
| `maybe` | chưa khởi tạo trên một số đường đi (drop/move trong nhánh) | cần drop flag; chỉ hủy nếu còn khởi tạo |
| `none` | đã drop/move trên mọi đường đi | bỏ qua |

4. `if`/`else` gộp trạng thái theo may/must; `if` không `else` gộp với trạng
   thái trước `if`; vòng lặp gộp bảo thủ trạng thái trước vòng lặp với cuối
   thân; block lồng elaborate drop khi kết thúc block.
5. Không đổi ngữ nghĩa khởi tạo mặc định hay copy của Vyn; drop elaboration
   chỉ quyết định có gọi destructor tại drop point hay không.

Ví dụ drop nhánh `if` (chỉ một nhánh drop → flag `maybe` ở cuối scope):

```vyn
struct Node { int32 v; };

void f(bool c) {
    Node n = make();
    if (c) {
        drop(n);           // explicit
    }
    // cuối scope: drop point của n có flag maybe
}
```

Ví dụ moved trên mọi đường đi → không drop:

```vyn
struct Node { int32 v; };

void f(bool c) {
    Node n = make();
    if (c) { move(n); } else { move(n); }
    // cuối scope: flag none
}
```

## 6. Delta D-M2-5 — Mã chẩn đoán

| Mã | Nghĩa | Lớp |
|---|---|---|
| `L0101` | dùng/move/drop place đã moved-out, partially moved hoặc non-owned; double-drop; drop sau move | lifecycle |
| `L0120` | move/drop khi place đang được borrow (và borrow chồng place của M1/M3) | B1-class borrow |

- `L0101` không phải B1 nên **không** bị `unverified` suppress.
- `L0120` là B1 nên bị `unverified` suppress (xem D-M2-6).
- `L0150` (foreign handle thoát scope token) không bị `unverified` suppress.

## 7. Delta D-M2-6 — O3 boundary cho move/drop

Bảng hành vi đích, khớp `spec/ownership.md` §7.1:

| Vùng | A (borrow place) | B1 (`L0120`) | B2 (lifetime) | C1 (move/drop) | C2 |
|---|---|---|---|---|---|
| thường | kiểm | kiểm | kiểm (khi có) | kiểm | kiểm |
| `unsafe { }` | kiểm | kiểm | kiểm | **kiểm** | không kiểm |
| `unverified { }` | kiểm | **suppress** | kiểm | kiểm | kiểm |

- `unsafe` **không** tắt kiểm move/drop. Đây là khác biệt có chủ đích so với
  Vyn 0.7.0 hiện tại (lỗ hổng C1 trong `unsafe`); lỗ hổng được ghi trong
  `issues/` và không tự vá.
- Trong `unverified`, khi một move/drop chỉ xung đột ở lớp B1 (place đang được
  borrow), chẩn đoán `L0120` bị suppress và lời khai `unverified` được tin:
  lab không đánh dấu place là moved. M3/M7 cần chốt xem `unverified` có nên
  vẫn cập nhật move-state hay không; M2 ghi nhận đây là điểm mở, không giấu.
- Không thêm escape hatch thứ ba (`@trusted`, `assume`, cờ tắt check).

Ví dụ `unsafe` vẫn báo move-after-move:

```vyn
struct Node { int32 v; };

void f() {
    Node n = make();
    unsafe {
        move(n);
        use(n);            // ❌ L0101 vẫn báo theo O3
    }
}
```

## 8. Delta D-M2-7 — Giữ nguyên ngữ nghĩa copy

- `T x = y;` là copy, không move; `y` vẫn dùng được.
- Gán `x = y` không tự move `y`.
- Chỉ `move()` tường minh mới tạo moved-out state.
- Không vay uninit-by-default, `rel`/`cpy` bắt buộc, opt-in `#feature on safety`
  của D3390 (D26).

## 9. Not modeled / câu hỏi mở (bắt buộc ghi kèm)

| Mục | Trạng thái |
|---|---|
| NLL point-set trên CFG, loan/region | M3 |
| `L0140` trả reference tới local, lifetime params/outlives | M3/M7 |
| `L0170` copy-ctor alias, `mutable` (R7), chu trình sở hữu (R9) | M7 / theo thiết kế cần `unverified` |
| Pin, relocation constructor, `T&&` move effect | để mở, chưa model |
| Dropck-lite cho field reference | chưa làm |
| Khởi tạo lại từng field sau khi move cả object | M2 bảo thủ (ancestor vẫn uninit) |
| Gán khi place đang borrowed | chưa kiểm conflict ở M2 |
| `unverified` có cập nhật move-state không | điểm mở (D-M2-6) |
| Hạ C++17 / ABI / trap runtime | M5 |
| Chứng minh hình thức | M6 (spike hẹp, chưa có) |

## 10. Bằng chứng và kiểm chứng

- Fixture: `fixtures/lifecycle/` (13 file, tất cả PASS trong
  `python research/run_fixtures.py`).
- Test: `python research/test_m2.py` (31 tests OK).
- Đo `D`: `python research/measure_d.py` → `D = 14/14 = 1.00` trên 14 ca
  lifecycle phân loại được; 5 ca ngoài mô hình được liệt kê riêng.
- Hồi quy: `fixtures/borrow/` 10/10 PASS; `research/measure_s.py`
  `clean=7/10 S=0.70`.
- Bản cuối `SPEC-DELTA.md` ở M7 sẽ gộp delta này với M1/M3/M4/M5, viết bằng
  cú pháp Vyn và kiểm cú pháp bằng `research/vyn_front.py`.
