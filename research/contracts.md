# Contracts trong Vyn — từ C++26 đến chứng minh kiểu Rattle

- **Ngày**: 2026-12-23
- **Phạm vi**: đề xuất nghiên cứu cho Vyn 0.7.x+ (dựa trên Vyn 0.7.0 / Olympia).
- **Trạng thái**: đề xuất. **Không có cú pháp nào dưới đây là cú pháp Vyn 0.7.0
  hiện có** — mọi đoạn `pre`/`post`/`invariant`/`verified` đều là bản nháp.
- **Câu hỏi gốc**: có nên đưa C++26 contracts vào Vyn không, và nếu có thì ghép được
  với mô hình an toàn bộ nhớ như thế nào; contracts có thể là "chứng minh toán học"
  kiểu [Rattle](https://github.com/anthropics/rattle) không.

> **Đính chính phạm vi.** Contracts là *hợp đồng*, không phải *chứng minh*. C++26
> contracts là predicate có thể tắt lúc chạy; Rattle mới thực sự là chứng minh, và đạt
> được điều đó nhờ một proof assistant (AnTT) + formal semantics trên MIR + backend đã
> chứng minh. Tài liệu này tách ba tầng và **không** gọi tầng mặc định là "chứng minh".

---

## 1. C++26 contracts là gì

C++26 (P2900) thêm thuộc tính hợp đồng cho hàm:

- `pre(expr)` — điều kiện người gọi phải bảo đảm;
- `post(expr)` — điều kiện khi hàm trả về;
- `contract_assert(expr)` — kiểm giữa thân hàm.

Điểm quan trọng về ngữ nghĩa:

- **Evaluation semantics** chọn lúc build/call: `ignore` / `observe` / `enforce`.
  `ignore` xoá kiểm tra; `observe` (mặc định trong nhiều bản nháp) có thể gọi handler
  rồi **chạy tiếp**; `enforce` mới dừng chương trình.
- Predicate là **biểu thức C++ bất kỳ** (có thể gọi hàm, thậm chí có side effect hoặc
  UB); không nằm trong hệ thống kiểu.
- Contracts **không** nói về alias, borrow, lifetime, move, drop. `pre(x != y)` không
  thay borrow checker; `pre(n > 0)` không thay bounds check.
- Cùng một chương trình, cùng một mã nguồn, có thể được build ra hành vi khác nhau
  tuỳ mức enforcement.

Với Vyn, mô hình "cùng code, tuỳ cờ build mà bỏ hợp đồng" là **trái nguyên tắc an
toàn mặc định + biên khai báo rõ**. Vì vậy không thể đưa C++26 contracts vào nguyên
trạng.

Những gì Vyn 0.7.0 **đã** có, trùng vai với contracts:

| Vai trò | Vyn 0.7.0 |
|---|---|
| Chữ ký nói điều kiện sống | `lifetime<$a>`, `T&`/`const T&` |
| Lỗi tường minh, không ngoại lệ | `expected<T, E>` + `discard` (O4) |
| Biên khai báo | `unsafe`, `unverified`, `extern`, `import c`, `import cpp` |
| Luật thời gian gọi | two-phase call, reborrow, NLL-lite (O5) |
| Bất biến giá trị (`n > 0`, `index < len`, …) | **chưa có** ← đất của contracts |

## 2. Rattle là gì

[Rattle](https://github.com/anthropics/rattle) — research preview của Anthropic
(2026), không maintained, không security-audited. Nó là ngôn ngữ **dependently typed**
kiểu Rust, với mục tiêu "end-to-end verification xuống tới byte thực thi trên CPU".

Cấu trúc:

| Thành phần | Vai trò |
|---|---|
| `rattle/` | ngôn ngữ Rattle, compiler, program logic, thư viện chuẩn, ví dụ |
| `antt/` | **AnTT** — dependent type theory / proof assistant, nơi viết contracts và proofs |
| `x86-model/` | model hình thức của x86 và Linux process, viết bằng Lean và AnTT |

Cách hoạt động (theo README):

- Hàm có `requires` / `ensures`, **viết bằng AnTT**.
- Rattle có **formal semantics đầy đủ trên MIR**; contracts được nâng thành
  **proof obligations** trên MIR; proof checker của AnTT kiểm chứng minh.
- Backend hạ MIR → x86 Linux, và mỗi backend phải chứng minh nó bảo toàn ngữ nghĩa
  chương trình gốc (theo hướng CompCert).
- **Frontend (source → MIR) vẫn được tin** — vì surface language chưa có semantics
  hình thức.
- **FFI/C** coi contract khai báo là **axiom**; không có định lý nào phủ executable
  kết quả.

Ví dụ trong README (bản rút gọn):

```rattle
#[total]
pub fn at(&self, index: usize) -> &T
    requires { index < length self.now }
    ensures { specs.IsAt self.now index result.now }
{
    unsafe { &*self.buffer.as_ptr().add(index) }
}
```

Điểm đáng học: thân hàm dùng `unsafe` **không cần bounds check**, vì người gọi đã
chứng minh `index < length`; `unsafe` được miễn trừ *có điều kiện*, điều kiện là một
định lý. Nhưng đổi lại, Rattle phải trả giá bằng:

- viết contracts bằng một proof assistant (AnTT), không phải cú pháp đời thường;
- formal semantics MIR + backend chứng minh (nhiều năm nghiên cứu;
  Iris/RustBelt/Polonius/CertCompCert là nền);
- trusted base mà Rattle tự khai trong threat model: AnTT toolchain, frontend,
  model x86/Linux (giả định được test, không chứng minh), giả định về CPU/kernel.
- chỉ x86-64 Linux, không glibc; không package registry; không scale cross-crate.

## 3. Contracts ≠ chứng minh: cái thang ba tầng

| Tầng | Tên | Hình dạng | Bảo đảm gì | Trạng thái |
|---|---|---|---|---|
| **0** | Hợp đồng thực thi (executable contract) | `pre`/`post`/`invariant` trên fragment thuần; tĩnh khi chứng minh được, còn lại trap | chặn vi phạm tại ranh giới gọi, **không** phải định lý | mặc định cho mọi code Vyn safe |
| **1** | Hợp đồng chứng minh (verified contract) | cùng cú pháp, gắn `verified`/`proof`; sinh proof obligation; checker (thí dụ Lean) kiểm bằng chứng | có bằng chứng máy-kiểm cho từng hợp đồng — **nhánh đặc biệt, opt-in** | đề xuất spike |
| **2** | Chứng minh đầu-cuối kiểu Rattle | formal semantics MIR + program logic + backend đã chứng minh + model phần cứng/OS | "byte chạy đúng đặc tả" dưới các giả định khai báo | dài hạn, chưa thực tế |

Tầng 1 là chỗ hợp lý nhất cho Vyn hiện tại: nó **là chứng minh toán học thật** (nếu
checker nhỏ và định lý hẹp), nhưng không đòi chứng minh cả compiler, cả x86, cả libc.

## 4. Tầng 0 — contracts mặc định của Vyn

Mục tiêu: một người viết code Vyn bình thường có thể nói `pre(n > 0)` và được bảo vệ,
không cần biết proof assistant.

### 4.1. Fragment predicate

Chỉ nhận biểu thức **thuần, dừng được, không tác dụng phụ**:

- số học/so sánh/**logic trên số nguyên, boolean**, biến tham số, field;
- `const` method thuần (đánh dấu bằng cách đã có: `const` overload / `this` const);
- `length`/`size`/kích thước của mảng, slice, vector (field hoặc method const);
- hằng số, `true`/`false`.

Từ chối trong predicate: alloc, `unsafe`, `unverified`, FFI, gọi method mut, cast thô,
vòng lặp, đệ quy. Không đủ sạch thì báo lỗi — không "tự bỏ qua".

### 4.2. Kiểm gì, khi nào

- **Chứng minh tĩnh được** (hằng số, guard `if (n > 0)` trước đó, nhánh `expected`,
  bất biến đã biết): chứng minh, không phát mã kiểm.
- **Sai chắc chắn**: lỗi biên dịch (như `pre(false)` ở chỗ gọi hằng).
- **Chưa chứng minh được**: **trap lúc chạy** — cùng triết lý với bounds check / tràn
  số: giữ hợp đồng thì chạy, vi phạm thì dừng xác định, không phải UB.
- **Không có `ignore`/`observe`/cờ build tắt** trong safe code. Bỏ kiểm chỉ khi code
  nằm trong `unsafe`/`unverified` — biên khai báo nhìn thấy được.

### 4.3. Chữ ký nháp

```vyn
// bản nháp — chưa phải Vyn 0.7.0
pre(n > 0)
post(r: r <= n)
int32 safe_div(int32 a, int32 n) { ... }

class Account {
    invariant(balance >= 0)
    int64 balance;
    // ...
}

// method: pre/post + invariant
pre(amount > 0)
post(balance >= 0)
void deposit(int64 amount) { ... }
```

`post(r: ...)` đặt tên kết quả; nếu cần nói về trạng thái cũ (trước khi hàm chạy)
phải có cú pháp rõ (ví dụ `old(this.balance)` hoặc trạng thái `pre` / `post`), không
để mơ hồ như C++26. Với `T&` receiver, nên tách rõ `pre` nói về trạng thái vào và
`post` nói về trạng thái ra.

### 4.4. Hợp đồng với OOP

- **Encapsulation**: `invariant` của class đúng tại mọi điểm code ngoài nhìn thấy
  object — tức sau constructor, sau mỗi method public, trước/sau field access nếu
  field public (Vyn cho field public mặc định trong safe code). Invariant chỉ là
  hình thức hoá "object giữ bất biến của nó".
- **Inheritance**: override **không được siết `pre`**, **không được nới `post`**
  (Liskov). So sánh predicate tổng quát là bài toán khó → giai đoạn đầu chỉ chấp
  nhận **giống hệt theo cú pháp** hoặc chứng minh được trên fragment; còn lại báo
  lỗi/chưa kiểm, không đoán.
- **Polymorphism**: gọi method ảo qua `this` check invariant của kiểu tĩnh/cụ thể
  theo hợp đồng khai báo; contract đi theo method trong vtable — cần ghi rõ trong đặc
  tả ABI/IR khi triển khai.
- **Abstraction**: người gọi chỉ thấy `pre`/`post`/`invariant`; không thấy bằng
  chứng hay trap sinh ra.

### 4.5. Ghép với an toàn bộ nhớ (borrow/lifetime)

Contracts **không thay** borrow checker và **không được** nói thay nó:

- `lifetime<$a>` / NLL-lite vẫn quyết định tham chiếu sống bao lâu, ai đọc/ghi được;
  contracts chỉ quyết định "giá trị trông như thế nào".
- Hai thứ gặp nhau ở **biên**:
  - `pre` có thể nói điều kiện mà `unsafe` cần (ví dụ `index < length`, căn lề,
    con trỏ khác null, vùng không chồng nhau);
  - `post` có thể nói điều kiện mà code safe bên ngoài dựa vào sau khi gọi `unsafe`
    (ví dụ "sau lời gọi này, length mới đã khởi tạo", "không còn alias").
- Ngược lại, không cho `pre`/`post` can thiệp vào việc cấp/thu hồi loan; nếu predicate
  cần đọc `length` của container, đọc qua method `const` — không tạo borrow mới.

### 4.6. Hợp đồng ở biên khai báo

- `extern` / `import c` / `import cpp`: **không có contract = không được dùng trong
  code safe**, hoặc rơi xuống tầng unsafe.
- Khai báo contract cho API ngoại lai là **hợp đồng tin cậy có tên** (giống types file
  của Safe C): ai đọc cũng thấy cái gì được giả định, không phải hộp đen.
- Trong `unsafe { ... }`: được phép `pre`/`assume` như giả định của khối; `unsafe`
  có trách nhiệm xác lập `post` mà code safe bên ngoài dựa vào.
- `unverified`: không cho dùng contract để "miễn kiểm" — `unverified` vẫn chỉ là biên
  khai báo, contract không biến nó thành an toàn.

## 5. Tầng 1 — nhánh "Vyn Verified" (opt-in, spike)

Mục tiêu: chứng minh hẹp, máy kiểm, không đụng ngữ nghĩa mặc định.

### 5.1. Nguyên tắc

- Cùng cú pháp `pre`/`post`/`invariant` với tầng 0; thêm dấu hiệu `verified` (hoặc
  module `verified`) để người viết tuyên bố "tôi muốn chứng minh, không muốn trap".
- Hàm `verified`:
  - sinh **proof obligation** cho mọi `post`/`invariant` từ `pre` + semantics của thân;
  - không có proof hợp lệ ⇒ **lỗi biên dịch**, không hạ xuống trap;
  - `pre` đã chứng minh là **giấy phép** cho thao tác trong `unsafe`/`unverified` bên
    trong (mô hình `Vec::at` của Rattle: `requires { index < length }` cho phép thân
    dùng `unsafe` không bounds check).
- `verified` không được gọi `unverified`/FFI trừ khi FFI có contract và contract đó
  được xem là **axiom**; axiom phải khai báo trong threat model của module.
- Trusted base phải viết rõ, tối thiểu: (a) frontend Vyn → MIR (tin),
  (b) proof checker (nhỏ, học từ AnTT/Lean), (c) semantics của fragment lõi
  (place/loan/lifetime, số học, mảng), (d) backend/ABI/linker (tin hoặc chứng minh
  sau).

### 5.2. Lean làm checker thí nghiệm

- Trước mắt dùng **Lean** (đã có Lean spike cho borrow state machine): mỗi luật/định
  lý một lemma, proof obligation sinh ra dưới dạng mệnh đề Lean; chưa tối ưu thì
  người dùng có thể viết bằng chứng tay hoặc checker tự discharge phần quyết định
  được.
- Model lean **thí nghiệm** cho lõi trước (place/loan, NLL-lite, `mutable_depth`,
  `shared_count`), rồi mở sang contracts (số học, mảng, invariant class).
- Ghi rõ "model của rule, không phải compiler" như `safe-c-lean` làm (cột "not
  modeled").

### 5.3. Định lý hẹp đầu tiên (đề xuất)

Không bắt đầu bằng "chứng minh cả chương trình". Ví dụ các mệnh đề vừa sức:

1. **Accounting borrow** (đã đề xuất trong Lean spike): `mutable_depth`/`shared_count`
   không âm, không double-release, accepted ⇒ không có loan xung đột còn sống.
2. **Bounds theorem**: hàm có `pre(i < len(a))` và thân chỉ truy cập `a[i]` trong
   fragment đơn giản ⇒ không truy cập ngoài mảng (mô hình mảng nhỏ, sau mở rộng).
3. **Invariant preservation**: nếu thân method giữ `post` từ `pre` + `invariant`, thì
   gọi nối tiếp giữ `invariant`.
4. **Trap-freedom dưới `pre`**: hàm `verified` không trap vì vi phạm contract khi
   người gọi thoả `pre` (trên fragment đã model).

### 5.4. Kill criteria

- Nếu model lõi (place/loan/NLL-lite + fragment số học/mảng + invariant) không gói
  trong cỡ ~1 500–2 000 dòng Lean, hoặc proof obligation nổ không viết tay được,
  hoặc phải thêm axiom ngoài đặc tả ⇒ **bỏ nhánh tầng 1**, giữ tầng 0, ghi thành thí
  nghiệm thất bại. Không kéo dài.

## 6. Tầng 2 — vì sao chưa làm Rattle-style

Muốn "end-to-end xuống byte x86" như Rattle cần:

- formal operational semantics cho **toàn bộ** MIR Vyn (chưa có);
- program logic đủ mạnh (Iris/RustBelt-level) cho borrow, OOP, virtual dispatch;
- backend đã chứng minh bảo toàn ngữ nghĩa;
- model x86 + Linux (Rattle có `x86-model`, cõng cả Lean lẫn AnTT);
- proof assistant + checker trong trusted base.

Đó là dự án nhiều năm, không phải mục tiêu của Vyn 0.7.x. Nhưng nó cho **đích** để
thiết kế tầng 0/1 không đi chệch: cú pháp contract hôm nay nên viết được thành mệnh
đề hình thức ngày mai (fragment thuần, không side effect, không phụ thuộc runtime).

## 7. Không nên làm

1. **Không** `ignore`/`observe`/cờ build tắt trong safe code — mất "an toàn mặc định".
2. **Không** để contracts thay borrow/lifetime: `pre(len > 0)` không nói được loan
   sống bao lâu; `lifetime<$a>` không nói `n > 0`. Hai hệ trực giao, chỉ gặp ở biên.
3. **Không** cho predicate gọi `unsafe`/FFI/alloc/method mut/đệ quy — hợp đồng mà tự
   gây UB thì vô nghĩa.
4. **Không** nhận "mọi biểu thức" làm predicate của tầng 1; fragment nhỏ mới chứng
   minh được. Muốn rộng hơn thì là nghiên cứu mở, không phải đặc tả.
5. **Không** làm contracts trước **vòng đời giá trị** (copy/move/drop — chuỗi V của
   Iris). Invariant trên object có tài nguyên mà dtor chưa gọi thật là trang trí.
6. **Không** gọi tầng 0 là "chứng minh toán học"; chỉ tầng 1/2 mới đúng tên đó, và
   phải kèm trusted base.

## 8. Câu hỏi mở (chưa chốt)

- `post` có được nói về trạng thái cũ không? Nếu có, cú pháp nào (`old(...)`,
  `pre`/`post` state loại)? C++26 chưa có, Vyn nên tự định nghĩa.
- Invariant class check ở đâu: entry/exit mỗi method public, sau field public ghi
  (Vyn cho field public mặc định)? Hiệu năng ra sao?
- Override: chấp nhận predicate giống cú pháp trước, hay đòi chứng minh `pre_derived
  ⇒ pre_base` (và `post_base ⇒ post_derived`) trên fragment?
- `verified` là từ khoá hay thuộc tính module/chữ ký? Có thể `impl` cho trait/generic
  chứng minh được không?
- Contracts có được dùng trong `expected`/`discard` (O4) làm điều kiện của nhánh
  lỗi không? Ví dụ `pre` bắt thay cho lỗi thay vì trap.
- Quan hệ với golden: để model Lean kiểm tách rời, hay thêm bước trong golden gate?
  (Đề xuất: tách rời lúc spike, chưa đụng golden.)

## 9. Thứ tự đề xuất

1. Chốt **vòng đời giá trị** (copy/move/drop hạng nhất, đóng chuỗi V).
2. **Tầng 0** contracts: đặc tả fragment + luật check/trap + diagnostic + fixture
   positive/negative (đúng kỷ luật "mỗi mã lỗi có fixture"), bảng "bị từ chối → viết
   thay".
3. **Lean spike** mở rộng: model borrow (đã bàn) + fragment số học/mảng + invariant,
   chạy cạnh Python reference trên cùng fixture.
4. **Tầng 1** `verified`: thử trên 2–3 hàm nhỏ (ví dụ `safe_div`, một method có
   invariant, một accessor kiểu `Vec::at`) với Lean làm checker tay; đo công sức.
5. Chỉ khi (4) sống: mở đặc tả tầng 1; nếu chết theo kill criteria: giữ tầng 0, ghi
   kết quả.

## 10. Nguồn

- C++26 contracts (P2900) — tài liệu chính sách/ngữ nghĩa evaluation semantics:
  giấy P2900R… / cppreference contracts; tóm tắt trong bài này là phần ổn định đã biết
  (pre/post/contract_assert, ignore/observe/enforce, không phải hệ thống kiểu).
- Rattle: <https://github.com/anthropics/rattle> (README, `rattle/docs/GUIDE.md`,
  `rattle/docs/THREAT_MODEL.md`, `antt/docs/primer.md`, `x86-model/`).
- Vyn 0.7.0 (Olympia): <https://github.com/vynlang/vyn/releases/tag/0.7.0>;
  `D:\project\Ivy\ivyc\spec\ownership.md`; `OLYMPIA_PLAN.md`.
- Safe C study (kỷ luật types file/contract biên, "not modeled"):
  [research/safe-c.md](safe-c.md).
