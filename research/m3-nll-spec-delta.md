# Bản nháp spec delta M3 - NLL-lite, loan/region, invalidating action, lifetime

- **Ngày**: 2026-12-24
- **Trạng thái**: **bản nháp M3** (PLAN §6: `SPEC-DELTA.md` hoàn chỉnh ở M7).
  Mục đích là chốt ngôn ngữ/luật M3 để M4 và M7 dựa vào, không phải văn bản gửi
  thượng nguồn cuối cùng.
- **Đối chiếu**: Vyn 0.7.0/Olympia `106d8d2`, `spec/ownership.md` cập nhật
  2026-12-20 (bản trong `D:\project\Ivy\ivyc`, chỉ đọc). Bản `spec/ownership.md`
  trong Loki là snapshot 0.5 cũ, không dùng làm chuẩn.
- **Bằng chứng lab**: `research/m3-nll.md`, `fixtures/nll/*.loki`,
  `research/test_m3.py`, `research/measure_borrow.py`.
- **Ký hiệu**: delta viết bằng cú pháp Vyn; ví dụ `.loki` là phần chứng ngữ
  nghĩa. `lifetime<...>`, `$a`, và `drop()` dưới đây là phần đặc tả
  **đề xuất/lab**; parser lab nhận cú pháp native `lifetime<$a>` / `$a` nhưng
  Vyn 0.7.0 chưa có đủ luật thực thi tương ứng. Ở M7 toàn bộ delta và ví dụ sẽ
  được kiểm cú pháp bằng `research/vyn_front.py`.

## 1. Lỗ hổng hiện tại của Vyn 0.7.0 liên quan M3

| # | Hiện trạng | Hệ quả |
|---|---|---|
| A5 | NLL-lite của Vyn 0.7.0 là last-use trong một statement-list, không phải tập điểm trên CFG; không path-sensitive qua nhánh/vòng lặp | Bỏ lọt xung đột ở nhánh/vòng lặp hoặc báo oan khi loan đã hết dùng |
| B2 | Chưa có lifetime params/outlives/free-region đầy đủ cho borrow checker; lỗi trả reference tới local và mismatch lifetime còn hạn chế | Không chứng mình được hàm trả reference an toàn; `L0140` mới ở mức lab |
| - | Chưa có invalidating action thống nhất (đọc/ghi/move/drop/reborrow trên loan đang sống) và chưa có chẩn đoán B/A/U | Người dùng khó lần từ nguồn loan tới hành động và điểm dùng |
| - | Variance/SCC/constraint solver chưa model | Các ca nested reference/variance nằm ngoài mô hình, phải ghi rõ thay vì đoán |

Bản nháp này không đề nghị sửa `selfhost/`; chỉ định nghĩa luật đích và fixture
để thượng nguồn quyết định.

## 2. Delta D-M3-1 - Vùng sống của loan từ liveness trên CFG (NLL-lite)

**Định nghĩa.** Với mỗi reference local `r`, một `refkey` được gán tại khai báo;
mọi lần đọc `r` là một `use`. Trên CFG câu lệnh (có `if`/`else`, `loop` với
back-edge), liveness ngược được tính tới điểm bất động:

```text
live_in(n)  = use(n) ∪ (live_out(n) \ def(n))
live_out(n) = ⋃ live_in(s) với mọi successor s của n
```

- `region(loan)` của reference local là tập điểm mà `refkey` của nó còn
  `live_in`; loan của `param`/`this` sống suốt thân hàm.
- Loan chỉ gây conflict khi **đang hoạt động** tại điểm hiện tại. Do đó
  `move(n)`/ghi/borrow mới **sau lần dùng cuối** của `r` là hợp lệ.
- `if`/`else` gộp tại join; nhánh dùng `r` làm `r` live ở nhánh đó; vòng lặp có
  back-edge nên `r` dùng trong thân vẫn live ở đầu vòng kế tiếp.
- **Fallback bảo thủ (lab)**: reference local không có use nào giữ loan tới hết
  scope khai báo (use tổng hợp tại scope exit). Đây là lựa chọn tương thích
  M1/M2, không phải luật tối ưu; cần thượng nguồn quyết định có giữ không.

**Ví dụ NLL hợp lệ:**

```vyn
struct Node { int32 v; };

void f() {
    Node n = make();
    int32& r = n.v;
    int32 x = r;           // lần dùng cuối của r
    move(n);               // OK: loan của r đã hết sống
}
```

**Ví dụ nhánh/vòng lặp bị từ chối:**

```vyn
void bad_if(bool c) {
    Node n = make();
    int32& r = n.v;
    if (c) { move(n); }    // ❌ L0120: r còn dùng sau join
    int32 x = r;
}

void bad_for() {
    Node n = make();
    int32& r = n.v;
    for (int32 i = 0; i < 2; i = i + 1) {
        int32 x = r;       // use trong thân
        move(n);           // ❌ L0120: back-edge giữ r live
    }
}
```

## 3. Delta D-M3-2 - Invalidating action, reborrow và self-access

Tại điểm hiện tại, chỉ xét các loan **đang hoạt động**; `overlaps(p, q)` theo
tiền tố place như M1/M2:

| Hành động | Điều kiện xung đột | Mã |
|---|---|---|
| Đọc place | có loan mutable đang hoạt động chồng lấn | `L0120` |
| Ghi/khởi tạo lại place | có loan đang hoạt động (shared hoặc mutable) chồng lấn | `L0120` |
| `move(p)` / `drop(p)` | có loan đang hoạt động chồng lấn | `L0120` |
| Tạo borrow mới / reborrow receiver | xung đột exclusivity với loan đang hoạt động | `L0120` |

- Field rời nhau vẫn được borrow/ghi song song.
- Self-access của `param`/`this`: đọc root của chính loan được phép; ghi chỉ
  được phép khi loan mutable (ghi qua `const T&`/`const` method bị chặn).
- Tại khai báo `T& r = init`, conflict của loan mới được báo bởi luật tạo loan
  (vị trí câu lệnh khai báo); initializer không bị báo trùng như một read-conflict.
- **Chưa model**: reborrow cha/con đầy đủ, loan lồng nhiều tầng, variance của
  tham số kiểu, SCC và constraint solver. Các ca này phải nằm ngoài `D`, không
  được báo bừa.

## 4. Delta D-M3-3 - Lifetime params, outlives, free-region tối thiểu và `L0140`

**Cú pháp (native-style Vyn):**

```vyn
lifetime<$a, $b where $a: $b>
const int32& $b get(const int32& $a x, const int32& $b y) { return x; }
```

- Clause `lifetime<...>` đứng trước function/method; danh sách tham số lifetime,
  tùy chọn `where $a: $b, ...`; `$a` là hậu tố trên kiểu reference.
- `$a: $b` nghĩa là vùng `$a` sống lâu hơn (outlives) `$b`; quan hệ bắc cầu qua
  đồ thị `where`.
- **Free-region mức tối thiểu**: chỉ dùng biến lifetime do người viết khai báo và
  receiver elision; chưa suy diễn region tự do/constraint solver.

**Luật `L0140` (mã lab gộp; Vyn 0.7.0 có thông điệp riêng):**

| Nguồn trả reference | Điều kiện | Kết quả |
|---|---|---|
| local giá trị hoặc alias một cấp của local | — | reject `L0140` (dangling) |
| `this` | kiểu trả không ghi lifetime tường minh | OK — receiver elision |
| `this` | kiểu trả ghi lifetime tường minh | reject `L0140` (không khớp) |
| `param` | không có return lifetime | reject `L0140` (ambiguous) |
| `param` | param không có lifetime | reject `L0140` (unknown) |
| `param` | `src_lt == ret` hoặc `src_lt → … → ret` trong `where` | OK |
| `param` | ngược lại | reject `L0140` (mismatch) |
| call/unknown | chưa có tóm tắt hàm | bỏ qua (not modeled) |

```vyn
int32& bad() {
    int32 x = 1;
    return x;              // ❌ L0140: trả reference tới local
}
```

```vyn
lifetime<$a, $b where $a: $b>
const int32& $b ok(const int32& $a x, const int32& $b y) { return x; }
```

```vyn
struct Box {
    int32 v;
    int32& get() { return this.v; }   // OK: receiver -> return elision
};
```

Không thêm escape hatch thứ ba. `L0140` **không** phải B1 nên không bị
`unverified` suppress; `unsafe` vẫn kiểm.

## 5. Delta D-M3-4 - Chẩn đoán ba điểm B/A/U

Mọi chẩn đoán borrow (`L0120`) nên chỉ ba điểm, theo mẫu D3390 §4.4:

- **(B) Borrow** — nơi tạo loan (`B borrow at line:col` / `B previous borrow of
  'place' at line:col`);
- **(A) Action** — hành động gây xung đột (`A action at line:col`);
- **(U) Use** — điểm dùng cuối kéo dài liveness qua hành động
  (`U last use at line:col`), hoặc `scope end`/`function end`.

```text
L0120 @ 5:5: cannot move 'n': place is borrowed
  note: B borrow at 4:5; A action at 5:5; U last use at 6:15
```

Vị trí chính `line:col` và `msg` giữ tương thích M1/M2; không in toàn bộ chuỗi
ràng buộc.

## 6. Delta D-M3-5 - O3 và mã chẩn đoán

| Mã | Nghĩa | Lớp | `unverified` |
|---|---|---|---|
| `L0120` | conflict borrow/invalidating action theo loan đang hoạt động | B1 | suppress |
| `L0101` | dùng/move/drop moved-out, partially moved, non-owned | lifecycle | không suppress |
| `L0140` | trả reference dangling / lifetime mismatch / unknown / ambiguous / `this` explicit | B2 (lab) | không suppress |
| `L0150` | foreign handle thoát scope | M1 | không suppress |

- `unsafe { }` vẫn chạy đầy đủ borrow/lifecycle/lifetime (không tái tạo lỗ hổng C1).
- `unverified { }` chỉ suppress `L0120`; `L0140`/`L0101`/`L0150` vẫn báo.
- Không thêm cơ chế tắt check thứ ba.

## 7. Not modeled / câu hỏi mở (bắt buộc ghi kèm)

| Mục | Trạng thái |
|---|---|
| Variance/SCC/constraint solver; nested reference/region | **not modeled** ở M3 (kill criterion 5) — ca `variance_nested_ref` nằm ngoài `D` |
| Free-region inference tự động | chưa có; chỉ lifetime param + `where` + receiver elision |
| Liveness phía trong biểu thức / point-set đầy đủ | statement-level; chưa tách point trong một biểu thức |
| `for` header (`init`/`cond`/`update`) | parser lab bỏ qua header; thân có back-edge/carry-state |
| Fallback lexical cho reference không dùng | lab giữ loan tới scope exit để tương thích M1/M2; cần quyết định |
| Tóm tắt lifetime của call (`return f(...)`) | bỏ qua, không báo oan |
| Dropck-lite cho field reference | M4+ (chưa làm) |
| `L0130`/`L0141`/`L0160`/`L0170` | chưa làm đầy đủ |
| Pin/relocation/`T&&`, contracts (M4), C++ lowering (M5), Lean (M6) | ngoài M3 |
| `L0140` là mã lab gộp nhiều thông điệp | cần tách mã/thông điệp khi gửi thượng nguồn (M7) |

## 8. Bằng chứng và kiểm chứng

- Fixture: `fixtures/nll/` 28 file; tổng `fixtures/` 51 file, tất cả PASS trong
  `python research/run_fixtures.py`.
- Test: `python research/test_m3.py` — 42 tests OK.
- Đo `D`: `python research/measure_borrow.py` → `D = 16/16 = 1.00` trên 16 ca
  borrow/lifetime phân loại được; 5 ca ngoài mô hình liệt kê riêng.
- Hồi quy: `fixtures/borrow/` 10/10, `fixtures/lifecycle/` 13/13,
  `research/test_m1a.py` 16, `test_m1b.py` 15, `test_m1c.py` 8, `test_m2.py` 31
  tests OK; `research/measure_s.py` `clean=7/10 S=0.70`;
  `research/measure_d.py` giữ `D = 14/14 = 1.00` (lịch sử M2).
- Bản cuối `SPEC-DELTA.md` ở M7 sẽ gộp delta M1/M2/M3/M4/M5, viết bằng cú pháp
  Vyn và kiểm cú pháp bằng `research/vyn_front.py`.
