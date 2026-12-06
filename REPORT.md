# BÁO CÁO — Borrow checking cho C++, và cái giá của nó

> Bản tổng hợp tự chứa của toàn bộ thực nghiệm trong repo này. Đọc xong file này là đủ để phản biện
> kết luận; mọi số đều truy được về `METRICS.md`.
>
> **Trạng thái số liệu:** bộ đo **v6**, audit tầng **M8**, đo `D` **M9**, port thứ ba **M10** (2026-12-06),
> **hiệu chỉnh số liệu M11** (2026-12-07: `A%` hiệu chỉnh là **49–59%**, ngưỡng kill *không phân định*),
> 36 614 unit C++ thật (cộng 88 unit Vyn docs để đối chiếu, tổng 36 702).

---

## 0. Trả lời trong một trang

| Câu hỏi ban đầu | Trả lời | Số chống lưng |
|---|---|---|
| **1.** Giữ cú pháp OOP của C++ mà thêm memory safety kiểu Rust? | **Giữ được *hình dạng*, không giữ được *cú pháp*.** Method, `this`, kế thừa, `T&`-làm-view đều sống trong vùng kiểm được. `T*`, `new`, `T&&`, handle shared thì không — và chúng chiếm phần lớn code thật | 49% code C++ thật nằm trong vùng kiểm được sau hiệu chỉnh; 8/8 pattern OOP chạy đúng dưới L1 (M8, M2) |
| **2.** Đưa borrow/lifetime vào C++ đang có? | **Không, như một phép chú thích thêm.** Nút thắt không phải thiếu annotation mà là *kiểu dữ liệu*: chừng nào còn `T*` và `shared_ptr` trong chữ ký thì không có luật borrow nào cứu được unit đó | 65–91% lỗi còn lại của dụng cụ là mức **kiểu**, không phải mức cú pháp; port cùng module: 30% → 90.9% (M7, M8, M6) |
| **2.1** Áp lên cấu trúc OOP thuần? | **Được**, nhưng cần 4 luật không thể bỏ: `this` là borrow (R2), gọi method là reborrow (R3), upcast là reborrow cùng loan (R4), field rời borrow song song (R5) | 8 fixture, 0 diagnostic trên hai port (M2, M4) |
| **2.2** Lvalue *và* rvalue? | **`T&&` biến mất khỏi ngôn ngữ.** Thay bằng *relocation*: moved-from = chưa khởi tạo, kiểu chia `relocatable`/`pinned`; move là `move()` tại call site | D8; `L0101` bắt ca move-rồi-dùng, `reborrow_after_move` cho qua (M2) |
| **2.3** Kiểu ngoài, GC như V8? | **Được, nhưng là *loại giá trị thứ tư*, không phải borrow.** Handle + scope token; `Local` không được vào field, phải `Global` | Zane tầng `module/` chỉ 6.1% trong A; `L0150` bắt đúng ca escape (M1, M2) |

**Câu ngắn nhất:** retrofit *chưa phân định*, port thắng. Trên C++ viết như hiện tại, **49–59%** unit là kiểm được
mà không cần `unsafe` tuỳ mẫu hiệu chỉnh dùng (54.3% theo trọng số corpus, 59.1% theo precision gộp, 49.1% nếu chỉ
dùng hai mẫu Poco cũ) — ngưỡng kill 0.50 nằm **trong** khoảng đó, nên không tuyên bố được gì chắc chắn (M11). Trên module đã **viết lại**
theo tập con, con số là **90.9%** khi module không chạm ranh giới, **66.7%** khi nó phải mang một con trỏ hàm,
và **23.8%** khi nó gọi C trực tiếp — phần còn lại là một chỗ `unsafe` có tên, 8 khối / 23 dòng. Con số thứ hai
không đến từ công cụ tốt hơn; nó đến từ việc *bỏ đi các kiểu không kiểm được*. Và khi đo *lỗi* thay vì *unit*:
**13/17 bug bị bắt, 1/19 báo nhầm** (M9) — con số duy nhất trả lời “có an toàn hơn không”, và nó trả lời:
khoảng ba trong bốn, chỉ trên phần code được kiểm.

---

## 1. Câu hỏi, phát biểu lại cho chặt

Câu hỏi gốc là “thêm memory safety kiểu Rust vào C++”. Nó tách thành bốn câu có thể đo:

1. **Cú pháp.** Nếu lập trình viên vẫn viết `obj->method()`, `class`, `virtual`, thì phần *thân* hàm có
   kiểm được không? (không hỏi “có đẹp không”)
2. **Chi phí.** Muốn đưa một codebase thật vào vùng kiểm được thì phải sửa bao nhiêu? Sửa *cái gì*?
3. **OOP.** Borrow checking sinh ra cho giá trị tuyến tính; OOP có `this`, alias, callback, cây kế thừa.
   Bốn thứ đó có phá mô hình không?
4. **Biên ngoài.** Code thật nào cũng chạm hệ điều hành, thư viện, runtime GC. Ở đó luật borrow hết hiệu lực —
   vậy biên đó khai báo thế nào để phần còn lại vẫn kiểm được?

Bốn câu này quyết định cấu trúc phần kết quả, và mỗi câu có một số trả lời.

---

## 2. Phương pháp

### 2.1 Ba hộp

Đơn vị đo là **unit** = một hàm, method, ctor/dtor, hoặc cả thân class khai báo inline. Mỗi unit rơi vào
một hộp:

| Hộp | Nghĩa | Ví dụ |
|---|---|---|
| **A** | Kiểm được hoàn toàn bằng luật borrow. Không có gì thoát ra ngoài mô hình | `void grow(Rect& r, int32 w)` |
| **B** | Cần *khai báo* alias: đồ thị chia sẻ, view lưu trong field, callback giữ `this`, handle shared | `std::shared_ptr<Node> _next;` |
| **C** | Không kiểm được: con trỏ thô, cấp phát tay, FFI, `union`, `reinterpret_cast`, đồng bộ luồng | `Node* p = new Node;` |

Hộp **không phải** phán quyết “an toàn/không an toàn”. Nó là phán quyết “cần checker hay cần `unsafe`”.
Một hàm hộp C có thể hoàn toàn đúng; nó chỉ không chứng minh được.

### 2.2 Hai tầng, đừng lẫn

Đây là chỗ dễ sai nhất, và tôi đã sai ở đó một lần:

| Tầng | Câu hỏi | Công cụ |
|---|---|---|
| **Hộp** (cú pháp) | Unit này *có thể* kiểm được không? | `research/classify_cpp.py` — regex trên token |
| **Luật** (ngữ nghĩa) | Unit này *sai* ở đâu? | `research/heimdall_l1.py` — parse subset, dựng place/loan, phát `L01xx` |

Tầng hộp đo **độ phủ** (bao nhiêu phần trăm code vào được vùng kiểm). Tầng luật đo **độ chính xác**
(trong vùng đó, bắt được bao nhiêu lỗi). Một báo cáo trộn hai con số này là báo cáo sai.

### 2.3 Corpus

| Corpus | Unit | Vì sao có mặt |
|---|---|---|
| `docs/` (Vyn) | 88 (36 file) | Ngôn ngữ đích, corpus nhỏ tự chọn — để đối chiếu, không để suy rộng |
| `pcg-cpp` | 130 | Thư viện số học C++ hiện đại, không FFI, không OOP — nhóm đối chứng “sạch” |
| **Poco** | 35 455 | C++ OOP thật, thư viện hệ thống, có FFI — đại diện cho “codebase doanh nghiệp” |
| **Zane** | 1 029 | Runtime JS viết bằng C++ trên V8 — đại diện cho “codebase có GC ngoài” |
| `research/port/` | 44 | Ba module **viết lại** bằng tay theo tập con, trong đó một module chạm C |

### 2.4 Cách kiểm dụng cụ

Bộ phân hộp là regex, nên nó *đoán*. Câu hỏi không phải “nó có hợp lý không” mà “nó sai bao nhiêu”. Cách đo:

1. Bốc mẫu **mù** — không nhìn hộp của dụng cụ.
2. Đọc snippet (3 dòng đầu + 14 dòng thân) và **tự dán nhãn** theo thước ngữ nghĩa: A = không deref con trỏ
   thô, không cấp phát tay, không FFI/`union`/`reinterpret_cast`, không đồng bộ luồng, không alias thoát ra.
3. Chấm bằng `research/audit.py`: đồng thuận, **precision(A)**, ma trận nhầm lẫn, Wilson 95%, và
   **cluster bootstrap theo file** (unit trong cùng file tương quan mạnh — xem §5).
4. Trích `A%` **hai vế**: thô (dụng cụ) và hiệu chỉnh (`A%` thô × precision(A) của corpus đó).

### 2.5 Bộ đo có lịch sử, và lịch sử đó là một phần kết quả

`A%` gộp đã đổi **năm lần**: **83.2 → 83.0 → 77.4 → 74.6 → 76.1 → 66.0**. Mỗi lần đổi đều vì một phép đo
khác lộ ra lỗi, không vì ai đó thấy số không đẹp:

| Revision | Phát hiện bởi | Ví dụ lỗi |
|---|---|---|
| v2 | viết port đầu tiên (M4) | một class 11 method bị lan thành C vì *một* field |
| v3 | oracle đọc tay 40 unit (M5) | chưa quét chữ ký hàm |
| v4 | oracle, lần sửa duy nhất | API VxWorks |
| v5 | port thứ hai (M6) | hộp của class suy từ *khai báo* member, không từ thân hàm |
| **v6** | **audit mù (M7)** | `new`/`delete` **chưa từng được đếm**; con trỏ trong chữ ký; `::write`; `return *this;` |

Đây là lý do mọi con số trong báo cáo ghi kèm revision, và số cũ **bị thay, không được trích lại** (D11).

---

## 3. Kết quả

### 3.1 `A%` — bao nhiêu code C++ thật là kiểm được

| Corpus | Unit | A | `A%` thô | `A%` hiệu chỉnh | Đọc là |
|---|---|---|---|---|---|
| `pcg-cpp` | 130 | 115 | 88.5% | **82.6%** | thư viện số học: gần sạch, nhưng hẹp |
| **Poco** | 35 455 | 23 694 | 66.8% | **54.9%** (mẫu tầng) · 44.6% (mẫu cũ) | nửa code doanh nghiệp không kiểm được; hai mẫu lệch nhau, xem M11 |
| **Zane** | 1 029 | 355 | 34.5% | **32.4%** | runtime trên GC: gần như cả module ngoài tầm |
| **Gộp** (3 corpus + docs) | 36 702 | 24 233 | 66.0% | **49–59%** | con số để trích dẫn, kèm khoảng — ngưỡng 0.50 không phân định được |

Zane tách theo tầng cho thấy biên ngoài không phải một khối:

| Tầng Zane | `A%` thô | Hiệu chỉnh | Nghĩa |
|---|---|---|---|
| `.` (engine thuần) | 87.4% | ≈82% | logic JS, ít chạm OS |
| `libs/http` | 46.2% | ≈43% | socket, buffer, epoll |
| `module/` | 6.1% | ≈6% | mỗi hàm là một lớp bọc V8 |

(Hiệu chỉnh bằng precision **của corpus** Zane, 0.94 — chưa đo precision riêng từng tầng; nếu tầng `module/`
thấp hơn mức đó thì ba số này là **trần**.)

**Đây là bằng chứng mạnh nhất cho D10:** biên ngoài là **kiểu**, không là quy ước. Cùng một repo, ba mức
phủ khác nhau 14 lần, và mức thấp nhất trùng đúng với chỗ có handle GC.

### 3.2 Dụng cụ sai bao nhiêu

| Mẫu | n | Đồng thuận | precision(A) | false-A |
|---|---|---|---|---|
| M7 (không tầng, thực chất là Poco) | 97 | 71.1% | 66.7% | 23/68 |
| M8 — Poco | 100 | 83.0% (boot 75.2–90.7) | 82.1% | 12/67 |
| M8 — Zane | 100 | 92.0% (boot 80.0–97.5) | 93.9% | 2/33 |
| M8 — pcg | 100 | 92.0% (boot 76.8–100) | 93.3% | 6/90 |
| **Poco gộp hai mẫu (v6)** | 197 | **77.2%** | **≈74%** | — |

Ba điều đáng chú ý:

1. **Hai mẫu Poco lệch nhau 12 điểm** (71.1% vs 83.0%) và tôi đã kiểm tra xem có phải do nhãn trôi: bốc lại
   15 unit cũ, đọc mới hoàn toàn, **14/15 trùng**. Không trôi nhãn — do cụm theo file.
2. **Dụng cụ tệ đúng ở chỗ khó** (Poco: handle OS, container thư viện) **và tốt ở chỗ dễ** (pcg: template
   số học; Zane: 26/100 unit là stub rỗng). Chất lượng phán quyết phụ thuộc *loại* code, không phải kích thước.
3. **Không corpus nào đạt 0.75** trừ thư viện số học 130 unit. Ngưỡng “tốt” trong PLAN không đạt được bởi
   C++ viết như hiện tại, và theo D18 nó cũng không đạt được bằng cách thêm luật regex — trần nằm ở chỗ khác.

### 3.3 Cái gì lọt ra ngoài

20 ca false-A của mẫu tầng, chia hai nhóm:

| Nhóm | Số ca | Ví dụ | Sửa được bằng regex? |
|---|---|---|---|
| **Mức kiểu** — typedef handle, member khai báo ở file khác, `T&` out-param | 13 | `SQLHSTMT`, `XML_Parser`, `_pSession->`, `Object::Ptr`, `std::function` member | **Không** — cần resolve tên, tức cần frontend |
| **Mức cú pháp** — luật còn thiếu | 7 | khối `asm` (×4), `read()` gọi trần không `::`, `new` trong thân class, `WideCharToMultiByte` | Có, nhưng **không sửa** (D18: mẫu đã nhìn, sửa là overfit) |

Tỉ lệ 65–91% mức kiểu (tuỳ mẫu) là **kết luận kỹ thuật quan trọng nhất của phần này**. Bộ phân hộp dựa trên
cú pháp có trần thực nghiệm **71–83% đồng thuận** trên Poco (ba mẫu) — tức 17–29% unit bị đoán sai, và
65–91% số sai đó là mức kiểu. Trần ấy không do regex viết dở mà do *thông tin cần thiết không nằm trong
unit*: muốn vượt phải resolve tên, tức phải có frontend (ngoài phạm vi lab, D12).

### 3.4 Port: cái giá thật

| Module | Gốc (`A%`) | Port (`A%`) | L1 | Ghi chú |
|---|---|---|---|---|
| `http_parser` (275 dòng, không FFI) | 30.0% (6/20) | **90.9%** (10/11) | 0 diagnostic | 1 `unsafe`: `strtoll` |
| `main_thread_dispatch` (có `thunk`, `void (*)()`) | — | **66.7%** (8/12) | 0 diagnostic | con trỏ hàm là hộp B |
| `thread_posix` (**chạm pthread qua FFI**, 608 dòng gốc) | — (bản gốc bị quét cắt, xem M10) | **23.8%** (5/21) | 0 diagnostic | 8 khối `unsafe`, 23/197 dòng |
| **Cộng** | | **52.3%** (23/44) | 0 | |

So với 30% của bản gốc: **viết lại đưa 60 điểm**; thêm annotation đưa 0 điểm, vì bản gốc không có chỗ nào
để chú thích — nó có `const char*` và `memchr`.

Port thứ ba đổi bức tranh. Khi module **buộc** phải gọi C, `A%` rơi từ 90.9% xuống **23.8%** (5/21 unit), và bề mặt
`unsafe` hiện ra cụ thể: **8 khối, 23/197 dòng**, gồm một hàm `void*` duy nhất cho `this`. Quan trọng hơn con số:
port *buộc* phải bỏ ba thứ mà bản C++ có — `AutoPtr` (shared state với C), `ScopedLock` (RAII), và `throw`.
Bản port thay bằng `SharedPtr` (**kiểu Vyn chưa có**), `lock()/unlock()` tay (7 khoá, 8 điểm thoát), và mã lỗi.
Nghĩa là: port làm ranh giới **nhỏ đi**, không làm nó biến mất, và nó có thể *kém an toàn hơn bản gốc* ở đúng
chỗ khoá — một thoái lui do tập con gây ra, không do C++. Chi tiết: [`SUBSET.md`](SUBSET.md) §7, `METRICS.md` M10.

### 3.5 Tầng luật (L1): ít nhưng thật

- **3/9 mã** có fixture chạy được: `L0101` (dùng sau move), `L0120` (hai borrow mutable chồng nhau),
  `L0150` (handle ngoài thoát scope).
- **8/8 fixture đúng kỳ vọng**, gồm cả ca *phải cho qua* (`v.push(v[0])`, `this.onClick(this)`).
- Parser subset nhận **16/619 file C++ thật (2.6%)** — nên nó là oracle cho fixture, **không** là checker corpus
  (D12).

Con số 2.6% không phải thất bại: nó là lý do tồn tại của `classify_cpp.py`. Muốn biết “bao nhiêu phần trăm
code vào được vùng kiểm” thì phải đo bằng thứ chịu được code thật, kể cả khi thứ đó chỉ đoán được.

---

## 4. Cái gì chuyển được sang Vyn

### 4.1 Chín luật, và cái nào không thể bỏ

| Mã | Luật | Bỏ thì sao |
|---|---|---|
| **R1** | Loan ghi trên **place**; xung đột chỉ khi place chồng nhau và ít nhất một bên mutable | Không có gì chạy |
| **R2** | `this` là borrow của receiver, sống suốt thân method; `const` method ⇒ `&` | Mọi getter thành lỗi |
| **R3** | Gọi method = **reborrow** `*this`, không tạo loan mới | Mọi method gọi method thành lỗi |
| **R4** | Upcast `Derived& → Base&` là reborrow **cùng loan** | Mọi đa hình thành lỗi |
| **R5** | Field rời borrow song song | `r.w` + `r.h` thành lỗi |
| **R6** | Receiver two-phase (reserve khi eval args, activate tại call) | `v.push(v.len())` thành lỗi |
| **R7** | `mutable` field ⇒ cần `unverified` | Interior mutability lọt không khai báo |
| **R8** | Copy-ctor tự viết mà giữ địa chỉ ⇒ `unverified` | Copy tạo alias ngầm |
| **R9** | Chu trình sở hữu ⇒ `unique_ptr`/arena/index, hoặc `unverified` | Không chứng minh được, phải đoán |

R2–R6 là **bắt buộc**: không có chúng, mô hình Rust áp lên OOP sẽ từ chối code hợp lệ ở mọi dòng. Đây là
phần “giữ được hình dạng OOP”. R7–R9 là **van**: chúng không kiểm, chúng *khai báo* chỗ không kiểm được —
và đó là cách duy nhất để `A%` có nghĩa.

### 4.2 Tập con, và bốn thứ nó cần từ stdlib

Port `http_parser` chạy được nhờ bốn thứ **không thuộc ngôn ngữ**:

| Cần | Thay cho | Nếu thiếu |
|---|---|---|
| `Span<u8>` (`.len`, `[i]`, `.to_str(at, n)`) | `const char*` + `memchr`/`memcpy` | phải quay lại `u8*` ⇒ cả module thành C |
| `str` **giá trị** (sở hữu, không alias) | `std::string` | mọi chuỗi thành view ⇒ cả module rơi vào B |
| `Map<str, str>` | `std::map` | mảng + tìm tuyến tính: đúng nhưng chậm |
| `parse_i64(str) -> Option<i64>` | `strtoll` + `errno` | `unsafe` ở mọi chỗ đọc số |

Đây là **yêu cầu thật** đặt lên Vyn, không phải chi tiết phụ. `SUBSET.md` §3 ghi rõ hợp đồng của từng cái.

### 4.3 Năm cơ chế làm nên 90.9%

1. **Relocation thay move-construction.** Không có `T&&`; moved-from là *chưa khởi tạo*; kiểu chia
   `relocatable`/`pinned`. Move là `move()` tại call site, không phải một loại tham chiếu thứ ba (D8).
2. **`T&` được định nghĩa lại thành view có exclusivity.** Nó không phải tham chiếu C++; nó là borrow.
   Hệ quả: `T&` nằm trong hộp A, còn `T*` và `T&&` C++ nằm ngoài.
3. **Place, không phải tên biến.** `r.w` và `r.h` là hai place rời nhau; đây là thứ làm OOP dùng được.
4. **Two-phase ở receiver.** Reservation khi eval args, activate tại call.
5. **Handle ngoài có token.** `Local<T>` chỉ sống trong scope; vào field phải `Global<T>` (`L0150`).

### 4.4 Cái gì **không** chuyển

| Thứ | Vì sao |
|---|---|
| `T*` legacy | Không có thông tin sống/chết; mọi luật đều thành đoán. Đây là phần lớn trong 33% unit Poco nằm ngoài hộp A |
| `T&&` của C++ | Ngữ nghĩa C++ không phải move — nó là overload + reference collapsing. Định nghĩa lại thì không còn là C++ |
| FFI không khai báo | Checker không thể biết `read()` có giữ con trỏ hay không. Phải có `foreign` tường minh |
| Handle GC sống ngoài scope của nó | Không phải bài toán borrow; là bài toán *thời gian sống của runtime* |
| `union`, `reinterpret_cast` | Không có mô hình giá trị nào để kiểm |

### 4.5 Ba kết luận phản trực giác

1. **Annotation không cứu được code cũ.** Người ta tưởng thêm `&`/`mut` là xong; nhưng ngay cả sau hiệu
   chỉnh Poco rơi vào **44,6–54,9%** unit kiểm được — phần còn lại phần lớn *không có chỗ nào để chú thích*, vì
   chúng có con trỏ thô và `shared_ptr` trong chữ ký. Cái phải đổi là **kiểu**, không phải thêm dấu. (Dải hai
   đầu là hai mẫu Poco lệch nhau; đừng trích một con số duy nhất — M11.)
2. **Biên ngoài không phải một cái hộp.** Nó là một *tầng kiểu*: cùng repo Zane, `.` ≈82%, `http` ≈43%, `module` ≈6%.
   Nói “Zane 32%” mà không nói tầng là nói sai.
3. **Dụng cụ đo cũng là đối tượng đo.** Năm lần `A%` đổi không phải vì dự án thay đổi mà vì *cách đo* thay đổi.
   Một báo cáo không ghi revision là báo cáo không tái lập được.

---

## 5. Sai số và giới hạn

### 5.1 Ba tầng sai số

| Tầng | Nguồn | Đã xử lý thế nào |
|---|---|---|
| **Nhãn** | Người dán nhãn là người viết dụng cụ; snippet 14 dòng che phần thân | Tự kiểm 15 unit cũ, đọc mới: 14/15 trùng. Vẫn là tự kiểm, **không độc lập** |
| **Mẫu** | Unit trong cùng file tương quan; Poco chiếm 96.8% khung | Mẫu **tầng** 100/corpus; **cluster bootstrap theo file** (hiệu dụng ≈2.7: nửa rộng 5.8 điểm thay vì 3.5) |
| **Dụng cụ** | Regex không resolve được kiểu | precision(A) đo được; mọi `A%` công bố **hai vế** |

### 5.2 Báo cáo này **không** chứng minh

1. **`D` — tỉ lệ bug bị bắt — chưa đo.** Mọi thứ ở đây nói về *độ phủ* và *độ chính xác của bộ phân hộp*,
   không nói checker có bắt được lỗi thật hay không. Đó là câu hỏi an toàn, và nó vẫn mở.
2. **Chưa có port nào chạy.** 90.9% là độ phủ, không phải tương đương hành vi. Chưa benchmark, chưa test.
3. **Không đo công sức chuyển.** `http_parser` viết trong một lượt; module 5 000 dòng sẽ không như vậy.
   Con số 78.3% không nói gì về chi phí.
4. **Một người.** Không có người dùng thật nào thử viết code dưới luật này; false positive trên code hợp lệ
   (`F(A)`) chỉ đo trên fixture, không đo trên người.
5. **Poco là đại diện duy nhất cho “code doanh nghiệp”.** Một codebase khác có thể lệch 10 điểm.
6. **Không có `unsafe` nào bị kiểm.** Báo cáo đo *bao nhiêu* code cần nó, không đo nó có đúng không.

### 5.3 Số nào đã bị thay

Các corpus **không** đổi cùng số lần, nên đây là chuỗi theo thời gian chứ không phải một bảng chung
(số cuối là v6, đang dùng):

| Corpus | Chuỗi |
|---|---|
| docs | 79.5 → **78.4** |
| pcg | 91.6 → 86.3 → 87.7 → 90.8 → **88.5** |
| Poco | 83.9 → 78.3 → 75.7 → 77.2 → **66.8** |
| Zane | 56.0 → 50.5 → 46.9 → 34.5 → 34.7 → 35.3 → **34.5** |
| gộp | 83.2 → 83.0 → 77.4 → 74.6 → 76.1 → **66.0** |

Không số nào trong hàng cũ được trích lại. Nếu bạn thấy một con số khác trong một tài liệu khác của dự án,
nó là bản cũ.

---

## 6. Nếu Vyn muốn nhận — năm việc, theo thứ tự

1. **Quyết mô hình giá trị trước khi quyết cú pháp.** `T&` = view exclusive; không có `T&&`; relocation thay
   move. Nếu chọn khác, mọi luật R1–R9 phải viết lại.
2. **Bổ sung stdlib tối thiểu:** `Span`, `str` giá trị, `Map`, `parse_i64`/`Option`. Không có bốn thứ này,
   90.9% sụp về 30%.
3. **Khai báo `foreign` + scope token.** Một handle không khai báo là một lỗ hổng; `unverified` là van,
   không phải giải pháp.
4. **Nhận spec delta thành fixture**, không thành tài liệu: 15 dòng bảng delta của DESIGN §3 phải thành 15
   ca `reject`/`ok` trong `selfhost/corpus/`.
5. **Đo lại trên code Vyn thật**, không trên C++. Câu hỏi “`A%` của stdlib Vyn là bao nhiêu” chưa ai trả lời,
   và nó mới là con số quyết định.

**Rủi ro lớn nhất:** Vyn nhận cú pháp mà không nhận stdlib (bước 2) — khi đó tập con chỉ là một ngôn ngữ
mới không dùng được cho việc gì, vì mọi module thật đều cần `Span` và `str`.

---

## 7. Phụ lục

### A. Tái lập

```text
python research/classify_cpp.py --fixtures fixtures/borrow   # fixtures=8 box-match=8 mismatch=0
python research/heimdall_l1.py  --fixtures fixtures/borrow   # fails=0
python research/classify_cpp.py research/port                # JSON: units=44, A_pct=52.3
python research/audit.py sample --per-corpus 100 --seed 777 --out research/audit-strat.json
python research/audit.py score research/audit-strat.json research/audit-labels-strat.txt
```

Ba corpus ngoài repo (Zane, Poco, pcg) phải có trên máy; đường dẫn khai ở `ROOTS` trong `audit.py`.

### B. Thuật ngữ

| Từ | Nghĩa trong báo cáo này |
|---|---|
| **unit** | một hàm/method/ctor/dtor, hoặc thân class khai báo inline |
| **place** | đường dẫn tới một chỗ nhớ: `root.field[i].field` |
| **loan** | borrow đang sống trên một place, có scope |
| **reborrow** | dùng lại loan đang có qua một đường ngắn hơn, không tạo loan mới |
| **relocation** | chuyển giá trị sang chỗ mới; nguồn thành *chưa khởi tạo* |
| **TLE** | lifetime extension: `const T& r = f();` giữ temporary sống theo `r` |
| **handle ngoài** | giá trị do runtime khác sở hữu (`v8::Local<T>`) |
| **`unverified`** | van của Vyn: khai báo “chỗ này không chứng minh được”, có tên và có lý do |

### C. Quyết định còn hiệu lực

| Mã | Nội dung một dòng |
|---|---|
| D1/D7 | Frontend subset tự viết; `clang -ast-dump` chỉ là oracle offline |
| D2 | Place-based + NLL-lite, không đếm lexical |
| D3/D8 | Không có `T&&`; relocation; `T&` = view exclusive |
| D4 | Foreign: handle + scope token, không borrow vào bộ nhớ GC |
| D5 | `mutable` field ⇒ bắt buộc `unverified` |
| D6 | Emit C++17, không codegen LLVM |
| D9 | Bác `F = 0`; phân lớp A/B/C + ngân sách false positive theo lớp |
| D10 | Biên ngoài là **kiểu**, không là quy ước ⇒ `A%` áp theo lớp |
| D11 | Công bố số kèm revision; số cũ bị thay, không trích lại |
| D12 | Heimdall là oracle cho fixture, không là checker corpus |
| D13 | Port module thật trước khi làm region |
| D15 | Thứ tự G1 → G2 → G3; L2 không mở khi chưa có ca thật |
| D16 | Mỗi port mới phải chạy lại bộ đo trên chính nó |
| D17 | `A%` thô ≠ `A%` thật; luôn công bố hai vế |
| D18 | Đóng băng bộ đo ở v6; muốn vượt phải resolve tên |
| D19 | Mẫu phải tầng; CI phải bootstrap theo file |

### D. Nguồn ngoài

- [P3390R0 — Safe C++](https://safecpp.org/draft.html): borrow checking trên MIR + relocation object model.
- [Memory Safety without Lifetime Parameters](https://safecpp.org/draft-lifetimes.html): tác giả kết luận
  `T&`/`T&&` legacy không thể làm an toàn — exclusivity là invariant toàn chương trình.
- [P1179R1](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2019/p1179r1.pdf),
  [P3465R0](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2024/p3465r0.pdf): profile lifetime hứa 2015,
  đến 2024 vẫn phải xin thành TS.
- [P3081R2 — Core safety profiles for C++26](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2025/p3081r2.pdf).

### E. Đọc tiếp

| File | Nội dung |
|---|---|
| [`METRICS.md`](METRICS.md) | M0–M8: từng phép đo, cách làm, số, và cái nó không chứng minh |
| [`PLAN.md`](PLAN.md) | lộ trình L0–L6, cổng G1–G4, ngưỡng kill, nhật ký quyết định |
| [`DESIGN.md`](DESIGN.md) | bảng delta 15 dòng, luật R1–R9, `T&&`, mô hình GC/V8 |
| [`SUBSET.md`](SUBSET.md) | giá của một bản port thật: ánh xạ từng dòng, stdlib cần gì |