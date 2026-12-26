# Số liệu — Loki Research

Nguyên tắc P6: mỗi con số phải chỉ ra được chỗ đọc lại. Script đo: [`research/classify.py`](research/classify.py),
không phụ thuộc thư viện. Chạy `python research/classify.py --by-file` để tái tạo.

---

## M0 — Phân lớp A/B/C trên `docs/` + `spec/`

| | |
|---|---|
| Ngày đo | 2026-12-04 |
| Commit | không có (workspace chưa phải git repo) |
| Corpus | 36 file `.md`, 186 khối code, 1764 dòng |
| Đơn vị đếm | 77 unit, 88 thân hàm/phương thức |
| Script | `research/classify.py` |

### Luật phân lớp

| Hộp | Dấu hiệu (heuristic) |
|---|---|
| **A** — kiểm toàn bộ | mặc định: giá trị, tham số view, `unique_ptr` |
| **B** — khai báo, không kiểm alias | `shared_ptr`, `std::function`/lambda giữ `this`, field là `span`/`string_view`/`slice`, field là tham chiếu |
| **C** — không kiểm | `unsafe {}`, `extern "C"`, khai báo con trỏ thô, `alloc`/`malloc`/`free`, `void*`, `reinterpret_cast`, đồng bộ (`mutex`/`lock_guard`/`atomic`/`thread`), scope GC (`HandleScope`/`TryCatch`/`Locker`) |

### Kết quả

| Hộp | Số hàm | Tỉ lệ |
|---|---|---|
| A | 69 | **78.4%** |
| B | 1 | 1.1% |
| C | 18 | 20.5% |

Ghi chú: bộ đo v3 thêm hai lớp C (đồng bộ, scope GC), v4 thêm `v8::`/`ref_return` — corpus docs không dùng cái nào.
**78.4% giữ nguyên qua cả bốn đời bộ đo**, nên đây là con số duy nhất không bị ảnh hưởng bởi các lần sửa dụng cụ.

Toàn bộ hộp C nằm trong 8 file, và đều là chỗ *cố ý* nói về ranh giới:
`Interoperability/C_Interoperability.md`, `Interoperability/Cpp_Interoperability.md`,
`Languag_ Fundamentals/Functions.md` (`extern "C"`), `Languag_ Fundamentals/Structs_and_Classes.md` (`FileHandle`),
`Ownership/Unsafe_and_Casts.md`, `Ownership/Unsafe_vs_Unverified.md`, `spec/cast.md`, `spec/ownership.md`.

### Hạn chế — đọc trước khi trích dẫn

1. **Corpus tự chọn.** `docs/` do chính người viết Vyn viết, đã biết luật. Đây là **trần trên**, không phải câu trả lời cho RQ1.
2. **Không có C++ thật trong repo.** Chưa đo được chi phí di cư — mà đó mới là con số quyết định (`A%` trên code C++ viết *không* biết luật Vyn).
3. **Heuristic thô.** Đổi luật ranh giới ±1 đơn vị là đổi kết quả ±2 hàm. Không dùng để so sánh giữa các phiên bản script.
4. **`B ≈ 0` không có nghĩa là B hiếm.** Nó chỉ nói corpus này không dùng `shared_ptr`/callback giữ `this`. Code C++ thật thì dùng nhiều.

### Việc tiếp

- [ ] Corpus C++ thật ≥ 100 hàm (một project nhỏ, không sửa gì) → đo `A%` thật.
- [ ] Tách `U` theo từng feature (D9): đếm riêng cho `mutable`, callback, `shared_ptr`.
---

## M1 — A/B/C trên ba codebase C++ thật

| | |
|---|---|
| Ngày đo | 2026-12-05 (v5); đo lại 2026-12-06 (**v6**, sau audit mù M7) |
| Script | `research/classify_cpp.py` (cùng luật A/B/C với M0) |
| Kết quả thô | [`research/cpp-corpus.json`](research/cpp-corpus.json) — ba corpus, bản v6 |
| Revision | pcg-cpp `2902edd`, Zane `b8c54cc`, Poco `81338a5` |

### Phạm vi đo (quan trọng)

| Corpus | Lấy gì | Bỏ gì |
|---|---|---|
| **pcg-cpp** | toàn bộ repo, trừ test nặng | `test-high/` |
| **Zane** | **chỉ code tự viết**: `src/` + `libs/` | `deps/`, `V8/` (vendored), `build/`, `test/` |
| **Poco** | mọi module, kể cả `RemotingNG` | `dependencies/`, `samples`, `generated`, `test` |

Zane chỉ có 48 file được đo. Đây là **đại diện yếu**: nó đo phần vỏ runtime, không đo phần engine thật sự
(engine nằm trong `V8/` — vendored, không phải code của tác giả).

### Kết quả (v6, kèm v5…v2 để đối chiếu)

| Corpus | File | Unit | A | B | C | **A% (v6)** | v5 | v4 | v3 | v2 |
|---|---|---|---|---|---|---|---|---|---|---|
| Vyn docs (M0, tự chọn) | 36 | 88 | 69 | 1 | 18 | 78.4% | 78.4% | 78.4% | 78.4% | 78.4% |
| pcg-cpp | 56 | 130 | 115 | 1 | 14 | **88.5%** | 90.8% | 87.7% | 86.3% | 91.6% |
| Poco | 3 741 | 35 455 | 23 694 | 2 005 | 9 756 | **66.8%** | 77.2% | 75.7% | 78.3% | 83.9% |
| Zane (`src`+`libs`) | 48 | 1 029 | 355 | 9 | 665 | **34.5%** | 35.3% | 34.7% | 46.9% | 50.5% |
| **Gộp 3 corpus thật** | 3 881 | 36 614 | 24 164 | 2 016 | 10 453 | **66.0%** | 76.1% | 74.6% | 77.4% | 83.0% |
| *(+88 unit Vyn docs, cộng vào dòng gộp cũ)* | | *36 702* | *24 233* | | | *66.0%* | | | | |

Xu hướng qua năm đời bộ đo: docs 78.4 → … → 78.4 (không đổi); pcg 91.6 → 86.3 → 87.7 → 90.8 → **88.5**;
Poco 83.9 → 78.3 → 75.7 → 77.2 → **66.8**; Zane 50.5 → 46.9 → 34.7 → 35.3 → **34.5**;
gộp 83.0 → 77.4 → 74.6 → 76.1 → **66.0**.

Dòng gộp tính cả docs (88 unit) cho khớp các bảng trước. Cột v5 trở về trước là **lịch sử**, không trích lại:
v6 là bản duy nhất đếm `new`/`delete`, con trỏ trong chữ ký trả về, và FFI gọi thẳng syscall.

**v5 là lần đầu tiên số đi lên vì một lỗi cấu trúc, không vì một heuristic được nới.** Bốn đời trước đều
lạc quan dần; v5 *bớt* bi quan: một `unsafe` trong thân một method từng làm cả class thành C, kéo theo
mọi method anh em. Lỗi này chỉ lộ ra khi viết `http_parser.loki` (G2) — port một class 11 method mà một
method chạm `strtoll`, và thấy cả 11 unit thành C.

### Revision v6 — bốn lỗi cú pháp, tìm ra bằng audit mù (M7)

Audit M7 đọc 100 unit **không tầng**, không xem hộp của dụng cụ. Hai mươi sáu ca "dụng cụ A, người C/B"
lộ ra bốn lỗi mà mọi lần kiểm trước không thấy, vì cả bốn đều sống ở code *implementation* chứ không ở header:

| Lỗi | Biểu hiện (v5) | Sửa ở v6 | Unit Poco đổi hộp |
|---|---|---|---|
| `new`/`delete` không được đếm | `manual_alloc` chỉ có `malloc/calloc/realloc/free`; `AutoPtr<X> p(new X)` là A | luật C `free_store` | 3 267 |
| Chữ ký trả `T*`, hoặc nhận con trỏ **không tên** | `const PrivateKeyFactory* get()`, `void f(const Locator* /*loc*/)` | luật C `ptr_boundary`: chỉ xét phần trước `(` và danh sách tham số | 1 536 |
| Gọi thẳng syscall/POSIX | `::write`, `::open`, `fstat`, `pthread_*` | luật C `posix_ffi` | 159 |
| `return *this;` bị đọc là khai báo con trỏ | `[A-Za-z_]\w*` khớp cả từ khoá `return` | `raw_pointer` loại `return/delete/new/throw/case/sizeof/else/do` bằng lookahead | — (sửa false-C) |

| | v5 | v6 |
|---|---|---|
| pcg-cpp | 90.8% | **88.5%** |
| Poco | 77.2% | **66.8%** |
| Zane | 35.3% | **34.5%** |
| Gộp | 76.1% | **66.0%** |

Ba lỗi đầu đều là **bỏ sót dấu hiệu có thật**, không phải nới luật. Lỗi thứ tư đi ngược chiều (một false-C):
đây là lần đầu audit bắt được sai số cả hai chiều, và là lý do `raw_pointer` không còn tính `return *this;`
là con trỏ — chuyện làm `Timespan::assign` bị đếm C suốt bốn đời bộ đo.

Điều quan trọng hơn con số: **v6 không đóng được khoảng cách.** Đo lại trên một mẫu mù *mới* (seed khác)
cho 69.0% đồng thuận, không cao hơn 71.0% của mẫu cũ. Phần sai còn lại không phải cú pháp mà là **kiểu** — M7.

### Revision v5 — một `unsafe` không làm cả class thành C (G2 tìm ra)

Viết `research/port/http_parser.loki` (M6) thì lộ ra: `struct Parser` có 11 unit, trong đó **một** method
gọi `strtoll` trong `unsafe`. Dụng cụ cho cả 11 unit là C.

Nguyên nhân: khi tính hộp cho một `struct`/`class`, `classify_cpp.py` quét **toàn bộ thân class**, kể cả
thân các method. Thấy `unsafe` ở đâu trong class là class C, rồi mọi method thừa hưởng `inherited_c`.

Đúng phải là: hộp của một class do **khai báo thành viên** quyết định (kiểu field, chữ ký method) — vì
field là thứ mọi method chạm tới qua `this`. Còn thân method là việc riêng của method đó.

| | Trước v5 | Sau v5 |
|---|---|---|
| `struct Parser` (port G2) | C, 11/11 unit C | A, 10/11 unit A |
| pcg-cpp | 87.7% | **90.8%** |
| Zane | 34.7% | **35.3%** |
| Poco | 75.7% | **77.2%** |
| Gộp | 74.6% | **76.1%** |

Đây là lần sửa **đầu tiên làm số đi lên**, và nó không phải nới luật: `class` có field `std::mutex` vẫn C
(field nằm trong phần khai báo), `class` chỉ có một method dùng `std::lock_guard` thì method đó C, các
method khác A. M5 không bắt được lỗi này vì oracle lấy mẫu **unit**, không lấy mẫu **class**: một method
bị lan C trông y như một unit C thật.
### Revision v4 — bốn luật, tìm ra bằng cách đọc tay (M5)

v4 không phải sửa số cho đẹp; nó là hệ quả của lần kiểm chứng đầu tiên (M5). Bốn lỗi, hai theo hướng
lạc quan, hai theo hướng bi quan:

| Lỗi | Biểu hiện | Sửa |
|---|---|---|
| FFI glue chỉ chạm `v8::FunctionCallbackInfo&` | 9 unit A không đáng A; cả 4 ca Zane trong mẫu | luật C `ffi_v8`: `v8::FunctionCallbackInfo`/`PropertyCallbackInfo`, hoặc `GetReturnValue()` |
| Poco đặt tên đồng bộ riêng | `FastMutex::ScopedLock`, `RWLock::ScopedReadLock` lọt qua `\bmutex\b` | C: `(?:Fast\|RW\|Recursive)?Mutex`, `Scoped(Read\|Write\|Upgrade)?Lock`, `Semaphore`, `sigaction` |
| Accessor trả tham chiếu tới field | view thoát ra ngoài nhưng được tính A | B: `ref_return` (trả `&` + `return m_`) |
| `void*` và dòng `#` | `sizeof(void*)` và `#include <mutex>` bị đọc như khai báo | `void\s*\*\s*[A-Za-z_]\w*`; xoá dòng tiền xử lý trước khi mask |

v4 **không** còn đơn điệu theo hướng bớt A: pcg tăng 86.3 → 87.7 vì hai lỗi bi quan được sửa.

Còn Zane rơi 46.9 → 34.7 gần như toàn bộ vì **một** luật: tắt `ffi_v8` rồi đo lại thì Zane trở về
**46.8%** (A 482, B 27, C 520 — đúng bằng v3). Nghĩa là 125 unit đổi hộp, tất cả nằm ở lớp `module`,
và tất cả vì cùng một lý do: chúng là **lối vào FFI** (`FunctionCallbackInfo& args`) chứ không phải
logic. Một luật, một lớp, một lý do — không phải nhiễu.

Một ghi chú về quá trình: bản nháp v4 dùng `\bv8::` (mọi thứ chạm V8), và nó làm fixture `foreign_escape`
từ B thành C — tức là biến một *handle được khai báo* thành chỗ không kiểm được. Fixture bắt lỗi này ngay,
nên luật được thu về đúng dấu hiệu của *lời gọi vào VM* (`FunctionCallbackInfo`/`PropertyCallbackInfo`,
`GetReturnValue()`). Đây là lần thứ hai một fixture bắt được lỗi mà 3 000 unit code thật không bắt được.

Hệ quả lên lớp `module` của Zane: 26.6% → **6.1%** (597/610 unit nằm ngoài vùng kiểm được).
### Revision v3 — đổi dụng cụ đo, không đổi luật ngôn ngữ

Hai lỗi của v2, cả hai đều làm `A%` cao hơn thực tế:

1. **Không đọc chữ ký.** Luật chỉ chạy trên thân hàm; 320 ký tự trước `{` chỉ dùng để lấy tên.
   Hàm nhận `v8::Isolate*`, `void*`, `std::mutex&` trong chữ ký vẫn được tính A. v3 đưa chữ ký vào
   vùng quét (`sig_of`, cắt tại `;`/`}` gần nhất).
2. **Không có marker cho đồng bộ và đời sống handle GC.** Thêm hai lớp C: `thread_sync`
   (`mutex`, `lock_guard`, `atomic`, `std::thread`…) và `gc_scope` (`HandleScope`, `TryCatch`,
   `Locker`…). Lý do: Heimdall không kiểm được data race và không biểu diễn được vùng sống handle.

v3 **đơn điệu**: chỉ chuyển được A → B/C, không bao giờ ngược lại. Mọi delta dưới đây đều là "bớt A".

### Feature kéo code sang B/C (v6)

| Feature | pcg-cpp | Zane | Poco |
|---|---|---|---|
| `raw_pointer` | 11 | 451 | 4 265 |
| `free_store` (mới) | 3 | 44 | **3 267** |
| `thread_sync` | 0 | 20 | 1 739 |
| `ref_return` | 1 | 12 | 1 840 |
| `ptr_boundary` (mới) | 0 | 10 | **1 536** |
| `void*` | 0 | 5 | 484 |
| `reinterpret_cast` | 1 | 13 | 373 |
| `ffi_v8` | 0 | 450 | 0 |
| `foreign_handle` | 0 | 320 | 0 |
| `mem*()` | 0 | 36 | 214 |
| `ref_member` | 0 | 0 | 232 |
| `posix_ffi` (mới) | 0 | 0 | 159 |
| `shared_ptr` | 0 | 9 | 88 |
| `lambda_capture_this` | 0 | 2 | 63 |
| `manual_alloc` | 1 | 3 | 57 |
| `std_function` | 0 | 12 | 46 |
| `gc_scope` | 0 | 31 | 0 |
| `funcptr_member` | 0 | 0 | 26 |
| `union` | 0 | 0 | 13 |
| `weak_ptr` | 0 | 0 | 3 |
| `view_member` | 0 | 0 | 0 |


### Đọc số

1. **A% là thuộc tính của loại code, không của ngôn ngữ.** pcg 88.5% và Poco 66.8% thì cao;
   Zane 34.5% thì không. Nhưng đọc Zane theo lớp mới đúng: `.` (vỏ runtime + thư viện) 87.4%,
   `http` 46.2%, `module` **6.1%**. `module` là glue V8 (`ffi_v8` 450 + `foreign_handle` 320 +
   `raw_pointer` 451) — đúng chỗ D10 nói phải là FFI, không phải chỗ để cố kéo vào hộp A.
2. **Lớp `module` 6.1% là con số mạnh nhất trong cả file.** Trong một JS runtime, lớp binding gần như
   *toàn bộ* nằm ngoài vùng kiểm được — 573/610 unit. Đó không phải thất bại của Vyn; đó là ranh giới
   được đặt đúng chỗ, và là lý do hộp C phải có budget chứ không phải bị cấm.
3. **Ngưỡng kill `A% < 0.50` áp theo repo là sai.** Áp lên Zane nguyên khối thì nó bị giết, trong khi
   vỏ runtime 87.4%. Từ v3, ngưỡng áp **theo lớp**, và lớp phải được khai báo trước khi đo.
4. **Poco 66.8% là con số hai mặt, và mặt thứ hai mới quan trọng.** Thô thì đây là C++ kiểu cũ,
   thiên về giá trị; `NetSSL`/`Foundation` giữ hộp C (handle OS, socket, buffer). Nhưng qua hiệu chỉnh
   (mẫu tầng M8: precision 0.821) thì A% thật của Poco ≈ **54.9%**; mẫu cũ (M7-B) cho 44.6%. Hai mẫu lệch
   nhau 10 điểm, nên câu đúng là: Poco *quanh* ngưỡng kill, chưa phân định (xem M11).
   Ngay cả corpus "dễ" nhất cũng không tiến gần 0.75 khi đo bằng thước ngữ nghĩa thay vì thước cú pháp.
5. **Gộp 66.0% vẫn là con số dễ gây hiểu nhầm.** Nó bị Poco (35k unit) kéo; phân bố thật là hai cực.
   Sau hiệu chỉnh (M8) con số gộp là **54.3%** (trọng số theo corpus) hoặc **59.1%** (precision gộp); chỉ khi
   dùng precision gộp của riêng Poco ở mẫu cũ (0.74) mới ra 49.1%. Đọc kèm M11.
6. **1 739 unit Poco và 20 unit Zane rời hộp A chỉ vì chạm `mutex`/`atomic`.** Trước v3 chúng là A —
   ví dụ rõ nhất cho "`A%` thưởng cho việc giấu ranh giới" (M4).
7. **`view_member = 0` trên cả ba codebase.** C++ hiện đại gần như không lưu `span`/`string_view` trong
   field — nên lớp lỗi `moved_frame` (§9.5 DESIGN) không phổ biến *trong code hiện có*, nhưng đó là lỗi
   chưa tool nào bắt khi nó xuất hiện. Không được lấy tần suất thấp để biện minh cho việc bỏ qua.
8. **Sai số của dụng cụ lớn hơn ước lượng cũ, và không đều giữa các hộp.** M5 (mẫu *tầng*, 40 unit) cho
   97.5%; M7 (mẫu *mù*, 2 × 100 unit) cho 71.0% và 69.0%. Hai con số không mâu thuẫn — chúng trả lời hai
   câu khác nhau — nhưng con số dùng để tính sai số là **69–71%**, không phải 97.5%. Chênh lệch dưới
   3 điểm giữa hai lần chạy vẫn là nhiễu; chênh lệch giữa v5 và v6 thì không (cùng mẫu, cùng nhãn).

### Hạn chế — không được trích dẫn thiếu

1. **Heuristic, không phải frontend.** `raw_pointer` giờ bắt cả chữ ký, nên `A%` là **cận dưới** chặt
   hơn trước — nhưng vẫn có thể bắt nhầm một hàm chỉ *nhắc* tới con trỏ (ví dụ tham số để truyền tiếp).
2. **B chỉ được tính khi không có feature C nào.** B nhỏ là do luật ưu tiên C, không phải do C++ ít
   `shared_ptr`.
3. **Zane 48 file** — mẫu nhỏ, và là vỏ runtime. Sai số lớn nhất trong bảng.
4. **Poco `RemotingNG`** (5 141 unit) là code sinh/template của generator — kéo số về phía 'dễ'.
5. **A% trong bảng là A% *thô*.** Audit mù (M7, M8) cho precision(A) = 0.65–0.82 tuỳ corpus. Dùng số đo
   từng corpus: pcg 0.93, Zane 0.94, Poco 0.82 (mẫu tầng) ⇒ gộp **54.3%** (thô 66.0%), Poco 54.9%, Zane 32.4%,
   pcg 82.6%. (Cách đọc cũ ≈49% dùng precision gộp Poco 0.74 của mẫu M7; xem M11.4.)
   Đừng trích 66.0% như "phần lớn C++ kiểm được" — nó chỉ nói *dấu hiệu cú pháp* không có mặt.

---

## M2 — fixture L0 và checker L1 chạy trên chính chúng

| | |
|---|---|
| Ngày đo | 2026-12-05 |
| Fixture | `fixtures/borrow/*.loki` (8 file) |
| Bộ phân hộp | `python research/classify_cpp.py --fixtures fixtures/borrow` → `box-match=8 mismatch=0` |
| Checker | `python research/heimdall_l1.py --fixtures fixtures/borrow` → `fails=0` |

### Hai tầng, đừng lẫn

1. **Hộp A/B/C** — suy từ cú pháp. Trả lời "unit này cần checker hay cần `unsafe`".
2. **Chẩn đoán `L01xx`** — suy từ luật. `heimdall_l1.py` parse subset Vyn, dựng `Place`/`Loan`,
   và bắt lỗi thật kèm dòng:cột.

### Kết quả

| Fixture | Hộp | Kỳ vọng | L1 |
|---|---|---|---|
| `field_disjoint` | A | ok | ok — `r.w` và `r.h` rời nhau |
| `method_reborrow` | A | ok | ok — `this.reset()`, upcast không tạo loan |
| `receiver_two_phase` | A | ok | ok — `v.push(v[0])` không bị chặn |
| `callback_this` | B | ok | ok — `this.onClick(this)` |
| `alias_field` | A | L0120 | **L0120 @ 9:5** |
| `foreign_escape` | B | L0150 | **L0150 @ 7:5** |
| `move_then_use` | A | L0101 | **L0101 @ 12:10** |
| `reborrow_after_move` | A | ok | ok — move rồi tái khởi tạo, dùng lại |

### Phát hiện

1. **Hai luật phân hộp thiếu, lộ ra bởi fixture.** `funcptr_member` (con trỏ hàm là field) và
   `foreign_handle` (`v8::Local<Value>` là handle, không phải A). Sửa luật làm đổi số đã công bố:
   docs 79.5 → **78.4%**, Zane 56.0 → **50.5%** (302 chỗ `v8::Local` từng bị đếm là A),
   gộp 83.2 → **83.0%**. pcg-cpp và Poco không đổi. Con số cũ bị thay, không trích lại.
2. **L1 chạy lần đầu: 3/6 (lúc đó mới có 6 fixture), và cả 3 lỗi là lỗi parser của chính mình** — không hỗ trợ con trỏ hàm
   không tên (`void (*cb)(Button&)`), không có toán tử nhị phân (`w + 1`), không có tham số không tên.
   Đây là lý do phải viết checker chứ không chỉ đọc fixture: đọc thì không ai thấy ba lỗ này.
3. **Move không phải `T&&`, và `L0101` rẻ hơn tưởng.** Chỉ cần `moved: dict[root, span]` và một
   luật: đọc root đã move ⇒ lỗi; gán lại cả object ⇒ sống lại. Hai fixture khoá đúng hai vế
   (`move_then_use` chặn, `reborrow_after_move` cho qua). Đây là mã thứ ba, và là mã đầu tiên
   cần trạng thái chứ không chỉ vị trí.
4. **Miễn trừ call site là quyết định thiết kế, không phải bug.** `v.push(v[0])` qua vì §4.2 R6 nói
   nó phải qua. Nghĩa là `receiver_two_phase` **không** kiểm logic two-phase — nó kiểm rằng L1
   không tự bịa ra xung đột ở call site. Hai chuyện khác nhau.
5. **Exemption reborrow theo tiền tố nghiêm ngặt.** `int32& w = r.w` trên param `Rect& r` không lỗi
   (con của `r`), nhưng `r.w` hai lần thì lỗi (bằng nhau). Đó đúng là ranh giới R1/R3/R5.

### L1 **không** chứng minh gì

- Không có region theo point: loan sống tới hết function → về lý thuyết có false positive, chưa gặp
  trên 8 fixture. NLL-lite là L2.
- Move chỉ ở mức *root*: move một field bị coi là move cả object (an toàn thừa), và chưa có drop,
  chưa có `L0130` (dùng loan sau khi nguồn bị move). Chưa có `L0140`, `L0141`, `L0160`, `L0170`.
  Hiện **3/9 mã** có fixture chạy được.
- Không có template, overload, kế thừa ảo thật; `this` là root tĩnh theo tên struct.
- `L0150` là over-approximation: mọi handle truyền vào hàm lạ đều bị coi là có thể thoát. Hàm lạ
  không ghi effect thì checker không thể biết — đó là lý do §6 đòi khai báo `foreign`.

### Việc tiếp

- [x] Move state (`uninitialized` sau move) → `L0101`.
- [ ] `L0130`: loan sống sót qua một move của nguồn.
- [ ] Region theo point set (NLL-lite) → L2, thay loan theo lexical scope.
- [ ] Fixture cho 6 mã còn lại; mỗi mã phải có ít nhất một ca `reject` *và* một ca `ok` gần giống.
---

## M3 — bộ parse L1 chịu được bao nhiêu code thật

| | |
|---|---|
| Ngày đo | 2026-12-05 |
| Script | `heimdall_l1.py` (dùng `check_source` trên từng file) |
| Phương pháp | parse thô, rồi parse lại sau khi xoá dòng tiền xử lý (`#...`) |

| Corpus | File | Parse thô | Sau khi xoá `#` | Tỉ lệ |
|---|---|---|---|---|
| fixtures | 8 | 8 | 8 | 100% |
| pcg-cpp `include` | 3 | 0 | 0 | 0% |
| Poco `Foundation/include` | 332 | 0 | 11 | 3.3% |
| Poco `Foundation/src` | 242 | 0 | 3 | 1.2% |
| Zane `src` | 42 | 1 | 2 | 4.8% |
| **Cộng code thật** | **619** | **1** | **16** | **2.6%** |

### Nghĩa là gì

1. **Tiền xử lý không phải chướng ngại lớn nhất.** Xoá `#` chỉ nâng 1 → 16 file. Chướng ngại thật là
   cú pháp C++ trong *khai báo*: template, attribute, operator, hàm bạn — 185/242 file Poco chết ở
   `expected '('`. Đó là chỗ subset tự viết sẽ phình tuyến tính theo code thật, không theo luật.
2. **Vì vậy `A%` (M1) và chẩn đoán (M2) đo hai thứ khác nhau trên hai thế giới khác nhau.**
   `classify_cpp.py` đọc được code thật vì nó chỉ *đếm dấu hiệu*, không hiểu cú pháp.
   `heimdall_l1.py` hiểu cú pháp nên chỉ đọc được fixture.
3. **Không được nói "Heimdall kiểm được Zane".** Nó kiểm được 8 chương trình 15 dòng do mình viết.
   Muốn kiểm code thật, trước hết phải *viết lại* code đó trong subset — và đó chính là luận điểm
   migration, không phải một bước kỹ thuật phụ.

### Việc tiếp

- [ ] Chọn: hoặc mở rộng parser (đo lại M3 sau mỗi 10 điểm %), hoặc chốt "Heimdall là oracle cho
      fixture + code đã chuyển", và bỏ tham vọng quét corpus.
- [ ] Nếu chọn mở rộng: ưu tiên template (185 file), rồi char literal / digit separator (`'`).
---

## M4 — port một module thật (bước (b) của kế hoạch)

| | |
|---|---|
| Ngày đo | 2026-12-05 |
| Nguồn | Zane `src/module/builtin/main_thread_dispatch.{hpp,cpp}` @ `b8c54cc` |
| Bản port | `research/port/main_thread_dispatch.loki` |
| L1 | `heimdall_l1.py --check` → **0 diagnostic** |
| Hộp (port, v3) | 12 unit: A 8 / B 1 / C 3 → **66.7%** |
| Hộp (bản gốc, v3) | 8 unit: A 3 / B 0 / C 5 → **37.5%** |
| Hộp (bản gốc, v2) | 7 A / 1 B / 0 C → 87.5% — **sai**, `mutex` và chữ ký vô hình |

### Cái gì đổi khi port

| | Bản gốc | Bản port |
|---|---|---|
| Dòng | 177 (`hpp` 56 + `cpp` 121) | 99 |
| Dòng tiền xử lý | 13 | 0 |
| `std::function` | 2 | 0 → con trỏ hàm + struct trạng thái |
| `std::mutex` / `lock_guard` / `atomic` | 9 / 4 / 2 | 0 → `unsafe` |
| `HandleScope` / `TryCatch` | 1 / 1 | 0 → `unsafe` |
| `v8::Isolate*` trong chữ ký | 3 hàm | 0 (đẩy vào `run_guarded`) |
| Khối `unsafe` | — | 3 (`set_loop`, `post`, `drain`) |

Luật borrow không chặn gì: `Thunk t = take_front(l.queue); run_guarded(t, l);` hợp lệ vì không có
alias nào — queue trả về bản copy, `l` chỉ được đọc. Phần dữ liệu của module là hộp A thật.

### Phát hiện 1 — cùng một logic, hai con số: 37.5% hay 66.7%

Bản gốc và bản port làm **cùng một việc**. Nhưng bản gốc trộn `mutex`/`atomic` vào *mọi* hàm, nên cả 5 hàm
là hộp C: 37.5%. Bản port đẩy đúng ba chỗ không kiểm được vào `unsafe` và giữ 8/12 unit sạch: 66.7%.

Đó là toàn bộ giá trị của việc tách ranh giới — port **không kiểm thêm được gì** bên trong `unsafe`, nhưng
nó biến "không kiểm được chỗ nào" thành "không kiểm được ba hàm, và biết là ba hàm nào".

Bài học cũ vẫn đúng nhưng phải nói ngược: dụng cụ **v2** thưởng cho việc giấu ranh giới (bản gốc 87.5% vì
`mutex` vô hình). Dụng cụ **v3** phạt đúng chỗ đó. `A%` chỉ có nghĩa khi ranh giới được *khai báo* — và khai
báo là việc của người viết, không của checker.

### Phát hiện 2 — chữ ký là chỗ ranh giới sống (đã sửa ở v3)

v2 chỉ chạy luật trên thân hàm, nên `setMainThreadLoop(v8::Isolate* p_isolate, …)` được tính là A.
v3 quét cả chữ ký (M1) và bản gốc rơi từ 87.5% xuống 37.5% — đúng ba hàm nhận `Isolate*`.

Đo mức ảnh hưởng trên hai lớp trước khi sửa: Zane `src` 13/455 unit A (2.9%) và Poco `Foundation/src`
209/2 477 (8.4%) đổi hộp nếu tính chữ ký. Nhỏ hơn kỳ vọng, nhưng nằm đúng chỗ FFI.
### Việc tiếp

- [x] Revision **v3**: đọc cả chữ ký + marker `mutex|atomic|lock_guard|HandleScope|TryCatch`.
- [x] Revision **v4**: hiệu chuẩn bằng oracle M5 — `ffi_v8`, tên đồng bộ của Poco, `ref_return`, `void*`.
- [ ] Không sửa thêm luật cho tới khi có mẫu audit thứ hai (≥ 100 unit).
- [ ] Không mở rộng parser. (b) cho thấy nút thắt là **khai báo ranh giới**, không phải cú pháp.
---

## M5 — Oracle: đọc tay 40 unit (cổng G1)

| | |
|---|---|
| Ngày đo | 2026-12-05 |
| Mẫu | 40 unit, seed `20261205`, **lấy tầng**: 20 unit hộp A + 20 unit hộp C của bộ đo v3 |
| Hai corpus | Zane `src` (909 unit) + Poco `Foundation/src` (2 843 unit) |
| Cách đọc | Không xem nhãn của dụng cụ. Mỗi unit: chữ ký + tối đa 12 dòng đầu của thân |
| Nhãn người | A = không chạm ranh giới; B = view/alias được lưu lại; C = chạm ranh giới |
| Script | `research/classify_cpp.py` + 40 dòng nhãn tay (không giữ script trong repo) |

### Kết quả

| Bộ đo | Đồng thuận | false-A (A nhưng người đọc C/B) | false-C |
|---|---|---|---|
| v3 | 30/40 = 75.0% | **9/20** | 1/20 |
| v4 | **39/40 = 97.5%** | **1/20** | 0/20 |

Cách tính: 40 nhãn tay, so với hộp dụng cụ cho đúng unit đó (khớp theo dòng, sau đó theo tên).
Hai ca bất đồng ở v4 được đọc lại **toàn file** để phân xử:

- `[03] MutexImpl::MutexImpl` — `semBCreate` của VxWorks. Dụng cụ A, người C. **Lỗi của dụng cụ.**
- `Request` (`builtin/server/request.hpp`) — người A, dụng cụ C. Đọc hết file: class có `v8::Global`
  và weak callback riêng, nên C đúng. **Lỗi của người đọc**, do mẫu chỉ hiện 12 dòng thân.

Vậy 39/40, và 1/40 lỗi thuộc về dụng cụ.

### Chín ca false-A của v3 — năm nguyên nhân

| Nguyên nhân | Ca | Sửa ở v4 |
|---|---|---|
| FFI glue chỉ chạm `v8::FunctionCallbackInfo&`, không có `Local` nào trong thân | `Process::on`, `readableIsDisturbedStatic`, `isGeneratorObject`, `toNamespacedPath` | C: `FunctionCallbackInfo`/`PropertyCallbackInfo`, `GetReturnValue()` |
| Poco đặt tên đồng bộ riêng | `UUIDGenerator::create` (`FastMutex::ScopedLock`), `NotificationCenter::observersToNotify` (`RWLock::ScopedReadLock`) | C: `(?:Fast\|RW\|Recursive)?Mutex`, `Scoped…Lock`, `Semaphore`, `sigaction` |
| Accessor trả tham chiếu tới field | `Request::headers` → `const std::map<…>&` | B: `ref_return` |
| Gọi API hệ điều hành, tên cố định | `SignalHandler::install` (`sigaction`) | C: `sigaction` |
| API OS riêng của một nền tảng không có trong corpus | `MutexImpl::MutexImpl` (VxWorks `semBCreate`) | **không sửa** — xem dưới |

Hai lỗi *ngược hướng* cũng lộ ra: `sizeof(void*)` bị đọc là khai báo con trỏ (Poco `Request::retainedBytes`),
và `#include <mutex>` lọt vào "chữ ký" nên `Timezone_UNIX` thành C. Cả hai bị sửa ở v4 — đó là lý do
pcg **tăng** 86.3 → 87.7 trong khi hai corpus còn lại giảm.

### Cái không sửa được, và tại sao

`MutexImpl::MutexImpl` gọi `semBCreate` — không heuristic nào đoán được API của một nền tảng không có
trong corpus. Đây là **sàn sai số của phương pháp**, không phải bug để vá. Muốn bắt nó phải khai báo
ranh giới theo *kiểu*, đúng như D10 nói: `foreign` là thuộc tính của kiểu, không của cú pháp.

Nhãn người cũng sai 1/40. Nên cận trên của độ chính xác phương pháp này, đo trên mẫu nhỏ, là khoảng
**97–98%**, và không được nói cao hơn.

### Hệ quả

1. **`A%` là ước lượng, không phải chứng minh.** Sau M5, nó là ước lượng *có hiệu chuẩn* — hơn hẳn v3,
   nhưng mẫu 40 không đóng được câu hỏi sai số toàn cục (khoảng tin cậy của 39/40 rất rộng).
2. **Hướng sai chủ yếu là lạc quan.** 9/20 unit A của v3 thật ra chạm ranh giới; chỉ 1/20 unit C bị
   đánh giá quá tay. Nghĩa là các con số `A%` cũ đều **cao hơn** thực tế — đúng chiều nguy hiểm.
3. **Không sửa luật thêm cho tới khi có mẫu ≥ 100 unit.** v4 đã chạm trần của việc tinh chỉnh bằng 40
   mẫu; sửa thêm chỉ là overfit vào đúng 40 unit này.

### Việc tiếp

- [ ] Mẫu audit thứ hai: ≥ 100 unit, lấy ngẫu nhiên **không tầng** (để ước lượng được `A%` toàn cục).
- [ ] Nếu mẫu đó xác nhận, đóng băng bộ đo ở v4 và không sửa nữa — mọi thay đổi sau đó phải là bộ đo mới, có tên riêng.

---

## M6 — Port module thứ hai: `http_parser` (cổng G2)

| | |
|---|---|
| Ngày đo | 2026-12-05 |
| Module | `Zane/libs/http/http_parser.{cpp,hpp}` — 275 + 96 dòng, **không có V8**, không FFI |
| Bản port | [`research/port/http_parser.loki`](research/port/http_parser.loki), 244 dòng |
| Đặc tả tập con | [`SUBSET.md`](SUBSET.md) |
| Điều kiện ra | ≥ 60% unit trên **đường dữ liệu** nằm hộp A; L1 `diagnostics = 0` |

### Kết quả

| | Unit | A | B | C | A% | L1 |
|---|---|---|---|---|---|---|
| Bản gốc C++ (`.cpp` + `.hpp`) | 20 | 6 | 0 | 14 | 30.0% | — |
| Bản port | 11 | 10 | 0 | 1 | **90.9%** | `diagnostics=0` |

Đường dữ liệu (`execute`, `parse_method`, `parse_url`, `parse_header_line`, `find_byte`, `is_token`, `eq`):
**7/7 hộp A**. Unit C duy nhất là `read_content_length` (`strtoll`). Cổng G2 **đạt**.

Đây là lần đầu `A%` tăng vì **viết lại**, không vì nới luật: cùng một hành vi, 14 unit ranh giới biến mất
vì con trỏ đi tuần tự (`const char* p; p < end; ++p`) trở thành chỉ số trên một view (`pos < end; pos += 1`).

### Cái port dạy thêm

1. **Bug của dụng cụ, không phải của code (→ v5).** `struct Parser` có 11 unit, một method `unsafe`;
   dụng cụ cho *cả 11* là C. Sửa xong (hộp class lấy từ khai báo, không từ thân method) thì pcg 87.7 → 90.8,
   Poco 75.7 → 77.2, Zane 34.7 → 35.3. M5 không thấy được vì oracle lấy mẫu *unit*, không lấy mẫu *class*.
2. **Không có borrow nào để kiểm.** Port không mượn gì: `Span` truyền theo giá trị, `str`/`Map` sở hữu.
   Nghĩa là với code kiểu này, L1/L2 không phải thứ làm nó an toàn — *kiểu dữ liệu* làm nó an toàn.
   Đây là bằng chứng cho D10, không phải cho L2.
3. **Chỗ khó nhất không phải con trỏ, mà là API container.** `m_headers.rbegin()->second += ...` (lấy
   tham chiếu tới phần tử cuối rồi sửa) phải thành `Map::append_last(value)`. Đây là mẫu chung khi port:
   **đẩy thao tác vào trong container** thay vì mượn ra ngoài.
4. **Giá phải trả nằm ở stdlib, không ở ngữ pháp.** Thiếu `Span`/`str`/`Map` thì cùng file này rơi về 0% A.
   `SUBSET.md` §3 liệt kê bốn thứ bắt buộc.

### Cái M6 không chứng minh

- Port **chưa chạy**, chưa so hành vi với bản gốc ⇒ chưa nói gì về tính đúng.
- Không đo công sức: mỗi vòng lặp con trỏ viết lại bằng tay; module 5 000 dòng không làm một lượt.
- Một module là một mẫu. Port này do người viết *biết trước* đáp án, nên 90.9% là cận trên lạc quan.

### Việc tiếp

- [ ] Chạy port trên bộ test HTTP của Zane (khi có compiler) — điều kiện để tin con số 90.9%.
- [ ] Port thứ ba **có** FFI, để đo cột `unsafe` mà M6 chưa có.

---

## M7 — Audit mù 2 × 100 unit: sai số thật của dụng cụ (cổng G4)

| | |
|---|---|
| Ngày đo | 2026-12-06 |
| Câu hỏi | `66.0%` (M1) có phải là *tỉ lệ code không chạm ranh giới* không? |
| Khung mẫu | 36 614 unit, đúng khung M1 (pcg-cpp + Poco + Zane) |
| Mẫu | **hai mẫu độc lập, không tầng**, n = 100 mỗi mẫu: seed `20261206` (mẫu A) và `424242` (mẫu B) |
| Lấy mẫu | `python research/audit.py sample --n 100 --seed 20261206 --out research/audit-100.json` |
| Cách đọc | chữ ký + tối đa 14 dòng thân, **không** hiện hộp của dụng cụ |
| Nhãn | viết tay trong [`research/audit-labels.txt`](research/audit-labels.txt), [`-200.txt`](research/audit-labels-200.txt) |
| Chấm | `python research/audit.py score <mẫu> <nhãn>` — in ma trận nhầm lẫn + Wilson 95% |

### Thước ngữ nghĩa (khác thước cú pháp của M1)

| Hộp | Điều kiện |
|---|---|
| **A** | không deref con trỏ thô, không cấp phát thủ công (`new`/`delete`/`malloc`), không FFI/`extern "C"`/`union`/`reinterpret_cast`/`void*`, không đồng bộ, không alias thoát khỏi call |
| **B** | chỉ vi phạm *một* điều: trả `T&`/view, field là tham chiếu, handle `shared_ptr`/`Ptr`, callback giữ `this` |
| **C** | bất kỳ điều nào ở nhóm đầu |

Khác M5 ở chỗ: M5 hỏi *“phán quyết này có bảo vệ được bằng đoạn code đang thấy không”*; M7 hỏi
*“unit này có chạm ranh giới theo nghĩa rộng không”*. Một method của class giữ `SocketImpl* _pSocket`
là **C** ở M7 dù thân nó không nhắc dấu `*` — vì nó chạm một object nằm ngoài vùng kiểm. Đây là thước
đúng cho câu hỏi của dự án (`A%` = phần code Heimdall kiểm được), nên nó là thước dùng để chấm dụng cụ.

### Thành phần mẫu — và vì sao đọc theo corpus là sai

| Mẫu | Poco | Zane | pcg | Hộp A (dụng cụ) | Hộp A (người) |
|---|---|---|---|---|---|
| A (seed 20261206, đo bằng v5) | 96 | 3 | 1 | 75.0% | 52.0% |
| B (seed 424242, đo bằng v6) | 97 | 3 | 0 | 68.0% | 47.0% |

Poco chiếm 96.8% khung mẫu, nên mẫu ngẫu nhiên *không tầng* gần như chắc chắn toàn Poco. Hai mẫu này
trả lời câu hỏi **con số gộp**, không trả lời từng corpus: Zane chỉ có 3 unit/mẫu, pcg có 1 và 0.
Muốn có sai số riêng cho Zane phải lấy mẫu tầng theo corpus — chưa làm, và không được giả vờ đã làm.

### Kết quả

| Mẫu | Bộ đo | Đồng thuận | Wilson 95% | false-A | false-C | precision(A) | `A%` sau hiệu chỉnh |
|---|---|---|---|---|---|---|---|
| A | v5 | 71/100 = **71.0%** | 61.5–79.0% | **26/75** | 2 | 65.3% | 49.7% (thô 76.1%) |
| B | v6 | 71/100 = **71.0%** | 61.5–79.0% | **23/68** | 4 | 66.2% | 43.7% (thô 66.0%) |

Ma trận nhầm lẫn (dòng = người, cột = dụng cụ):

| Mẫu | A | B | C |
|---|---|---|---|
| A: người A | 49 | 1 | 2 |
| A: người B | 9 | 2 | 0 |
| A: người C | 17 | 0 | 20 |
| B: người A | 45 | 1 | 1 |
| B: người B | 10 | 4 | 3 |
| B: người C | 13 | 1 | 22 |

**Hai mẫu độc lập cho cùng một con số: 71.0%.** Đó là kết quả chính của M7. Nó không phải nhiễu của
một lần bốc thăm — và nó không nhúc nhích sau khi thêm bốn luật (v6), vì phần sai còn lại không phải cú pháp.

Tái tạo: dòng **B** chạy lại được nguyên vẹn bằng lệnh ở đầu mục. Dòng **A** thì không — nó là biên bản
lúc đo: bộ đo khi đó là v5, và 7 nhãn sau đó được sửa (liệt kê ở dưới). Chạy lại hôm nay sẽ ra một số khác;
đừng lấy sự khác đó làm mâu thuẫn.

### Sai số một chiều, và nó nằm ở đâu

| Hướng | Số ca | Nghĩa |
|---|---|---|
| false-A (dụng cụ A, người C/B) | 26 / 23 | nguy hiểm: **code chạm ranh giới được báo là kiểm được** |
| false-C (dụng cụ C, người A/B) | 2 / 4 | nhẹ: chỉ làm `A%` thấp hơn thực tế, không tạo an toàn giả |
| false-B | 1 / 2 | nhẹ |

Tỉ lệ false-A trên số unit A là 34.7% (mẫu A) và 33.8% (mẫu B). Vì thế `A%` thô phải nhân với
**precision ≈ 0.65** trên mẫu này (M8 gộp cả ba corpus: 0.74 cho Poco, 0.94 cho Zane), và mọi trích dẫn
`A%` phải nói rõ là *thô* hay *đã hiệu chỉnh*.

### 23 ca false-A của mẫu B — 91% là lỗi *kiểu*, không phải lỗi *cú pháp*

| Nguyên nhân | Ca | Sửa được bằng cú pháp? |
|---|---|---|
| Deref member con trỏ, hoặc dùng member có kiểu lạ: `_pSession->`, `_pImpl->`, `_pRecordSet->`, `_pFunc->`, `_pServiceObject->`, `const_cast<Type*>(_pType)->`, `_pNext++`, `_pNames = rNames`, `_mutex.lock()`, `_address` (10) | 10 | **Không** — kiểu member khai báo ở file khác |
| Handle do thư viện đặt tên: `Object::Ptr`, `RowFormatter::Ptr`, `Context::Ptr`, `JSValue::Ptr`, `RemoteObject::Ptr`, `ITester::Ptr`, `make_shared` (7) | 7 | **Không** — `Ptr` là typedef, không phải `shared_ptr` |
| Kiểu trả về của hàm được gọi, hoặc kiểu của functor member (`const std::string&` bind vào ref cục bộ, `ReadGuard` giữ lambda, functor member) (3) | 3 | Không |
| Con trỏ trong **khai báo** method (`static CppUnit::Test* suite();`) — v6 chỉ xét chân hàm | 1 | **Có** — nhưng phải sửa thêm một luật |
| Mảng cục bộ rồi cộng: `uint8_t tmp[8]; insert(..., tmp + n)` | 1 | **Có** |
| Tham số con trỏ mà kiểu do nơi khác khai báo | 1 | Không |

Nghĩa là: **21/23 ca không thể sửa bằng regex.** Muốn bắt chúng phải biết kiểu của member và typedef của
thư viện — tức là phải *resolve tên*, tức là phải có frontend. Đây đúng là luận điểm D10 (biên ngoại lai
là thuộc tính của **kiểu**, không của cú pháp), giờ có số liệu: dụng cụ cú pháp thuần tuý có **sàn sai số
~30% số unit**, và mọi tinh chỉnh thêm chỉ là overfit lên chính mẫu đã nhìn.

### Vì sao v6 không cứu được — và một ghi chú về tính trung thực của số

Trên **cùng mẫu A**, sau khi thêm v6 và sửa 7 nhãn sai (2 do cửa sổ 14 dòng hiển thị lệch unit, 5 do
chuẩn hoá thước đo — xem dưới), đồng thuận lên **92.0%**. Con số đó **không dùng**: nó là *trong mẫu*,
và nó bị nhiễm ở hai chỗ (luật thêm sau khi nhìn mẫu; nhãn sửa sau khi nhìn kết quả dụng cụ). Mẫu B là
mẫu duy nhất vừa mù vừa sạch, và nó nói 71.0%.

7 nhãn đã sửa trong mẫu A, ghi lại để người đọc hoàn nguyên được: `1 A→C` (có `FastMutex::ScopedLock`
nằm ngoài cửa sổ), `2 C→A` (cửa sổ hiển thị lệch unit — không có mutex nào trong thân), `19 A→B`
(method của class hộp B thì thừa hưởng B), `25 B→C`, `81 B→C` (`new` là cấp phát thủ công, kể cả khi
đích là `AutoPtr`), `42 A→B` (chữ ký trả `T&`), `46 B→C` (cùng unit còn `new Notification`).

### Sự cố dụng cụ lộ ra khi audit (và đã sửa)

Bản nháp đầu tiên của `audit.py` cắt snippet theo **offset ký tự**, nhưng `mask()` không giữ nguyên độ dài
(comment/string bị thu thành một dấu cách), nên snippet hiển thị **unit trước đó**. Hệ quả: hai nhãn đầu
tiên sai theo kiểu *nhìn thấy mutex của hàm bên cạnh*. Sửa bằng cách cắt theo **chỉ số dòng**
(`sigline/jline/body`, newline được `mask` giữ nguyên). Bài học giống M5: công cụ đọc mẫu cũng phải được
kiểm, không chỉ bộ phân hộp.

### Cái M7 không chứng minh

1. **Không có sai số riêng cho Zane/pcg** — ở *mục này*. 3 và 1 unit là không đủ, và `Zane ≈ 22%` chỉ là
   suy ra bằng hệ số chung. M8 đo lại bằng mẫu tầng: Zane 32.4%, pcg 82.6%.
2. **Người dán nhãn là người viết dụng cụ.** Nhãn được viết *không* nhìn hộp của dụng cụ, nhưng người
   viết luật vẫn biết luật. Ca `[46]` (dụng cụ C, người B) là ví dụ nhãn người sai vì cửa sổ 14 dòng.
3. **Cửa sổ 14 dòng bất đối xứng có lợi cho dụng cụ**: người chỉ thấy đầu thân, dụng cụ thấy cả thân. Vì thế
   false-A là bằng chứng *chắc* (người thấy ranh giới trong phần thân mà dụng cụ vẫn nói A), còn false-C
   có thể là người bị cắt mất phần sau. Điều này **không** làm yếu kết luận, vì kết luận dựa trên false-A.
4. **Không đo được cái quan trọng nhất: bug.** Audit đo *nhãn hộp*, không đo việc Heimdall bắt được lỗi
   thật. `D` (tỉ lệ bug bị bắt) vẫn chưa có số.

### Hệ quả cho dự án

1. **Bỏ cách trích `A%` thô.** Mọi câu như “77% code C++ nằm trong vùng kiểm được” phải thành
   “66% theo dấu hiệu cú pháp, **49–59%** theo thước ngữ nghĩa” (M11 chốt dải này; mục này đo ra 43%,
   M7 đo ra 43.7%, cách đọc cũ ≈49% chỉ đúng khi dùng precision gộp của riêng Poco ở mẫu cũ).
   Bản port giữ 90.9% vì nó không còn
   hạng mục nào để phạt — nên khoảng cách giữa C++ viết như hiện tại (49–59%) và code đã port (90.9%)
   **lớn hơn** ta tưởng, không nhỏ đi.
2. **Ngưỡng kill `A% < 0.50` rơi vào giữa khoảng tin cậy của Poco.** Sau hiệu chỉnh, Poco ∈ [44.6%, 54.9%]
   (M8 mẫu tầng 54.9%, mẫu M7-B 44.6%, gộp precision 0.74 ⇒ 49.4%), tức *sát* ngưỡng: với 100 unit
   không thể tuyên bố “qua” cũng không thể tuyên bố “trượt”. Điều chắc chắn: **không phải 77%**, và không
   corpus C++ nào (trừ pcg, thư viện số học 130 unit) tiến gần 0.75. Cách đọc đúng vẫn là D17: đường đi là
   **viết lại**, không phải **chú thích thêm**.
3. **Đóng băng dụng cụ ở v6.** Sàn sai số 30% là của *phương pháp*, không của bản cài đặt; sửa thêm luật
   chỉ dịch chuyển số trong phạm vi ±3 điểm và tăng nguy cơ overfit.
4. **Bản port vẫn đứng vững.** Kiểm lại 18 unit hộp A của hai port (`research/port/*.loki`): không có
   `new`, không có `->`, không có con trỏ thô ngoài **một** function pointer khai báo trong struct `Thunk`
   (đã tính là C). Nên `90.9%` của `http_parser.loki` không phải là ảo giác của dụng cụ: nó đúng theo
   cả hai thước, vì bản port *không còn* hạng mục mà thước ngữ nghĩa phạt.

### Việc tiếp

- [ ] Nếu cần sai số theo corpus: lấy mẫu **tầng** 100 unit/corpus (Zane 1 029 unit thì lấy hết cũng được).
- [ ] Ghi `A%` kèm cặp (thô, hiệu chỉnh) trong mọi tài liệu — kiểm bằng cách grep “A%” trước khi công bố.
- [x] Đo `D` (bug bị bắt) — **76.5%** (13/17), `F` = 1/19; xem M9.
- [x] Port thứ ba chạm FFI (`Poco::Thread`) — xem M10.

---

## M9 — Đo `D`: Heimdall có bắt được bug thật không? (cổng G5)

| | |
|---|---|
| Ngày đo | 2026-12-06 |
| Câu hỏi | `A%` đo *phân bố*; M7/M8 đo *đồng thuận chẩn đoán trên code đúng*. Còn **bug** — thứ duy nhất biện minh cho việc có checker — thì bắt được bao nhiêu? |
| Đơn vị | **ca**, không phải unit: mỗi ca = một file đúng một lỗi, ở hộp A/B (thứ ta *khai báo* là kiểm được) |
| Dương tính | **17**: 3 fixture `expect: reject` + 14 ca trong `research/bugs/*_bug.loki` |
| Âm tính | **19**: 5 fixture `expect: ok` + 14 bản sao `*_ok.loki` (cùng hình dạng, kiểm đã khôi phục) |
| Chạy | `python research/report_d.py --md` → bảng thô [`research/d-report.md`](research/d-report.md) |
| Dụng cụ | L1 hiện tại, **không sửa sau khi nhìn kết quả** (đóng băng, cùng tinh thần D18) |

### Định nghĩa

Mỗi ca dương tính là một file **hộp A hoặc B** — `T`, `T&`, `T*`-không, `unique_ptr`/handle khai báo — với **đúng một**
lần kiểm bị bỏ. Bản `_ok` là chính file đó, khôi phục lần kiểm ấy. Nên:

```
D = số ca dương tính có ≥ 1 diagnostic / 17      F = số ca âm tính bị báo nhầm / 19
```

Định nghĩa này cố tình **không** tính ca nằm trong `unsafe` hoặc hộp C: ở đó ngôn ngữ đã *khai báo* là không kiểm,
nên một lỗi nằm trong đó là chuyện của người viết, không phải của dụng cụ. Nhưng nó cũng có nghĩa `D` chỉ nói về
phần code mà `A%` bảo là hộp A — và M8 nói phần đó là **49–59%** (M11).

### Kết quả

| Luật | Bắt | Ca |
|---|---|---|
| `L0120` (hai borrow chồng) | 6 | `alias_field`, `b01`, `b02`, `b08`, `b11`, `b12` |
| `L0101` (dùng chỗ đã move) | 4 | `move_then_use`, `b03`, `b04`, `b05` |
| `L0150` (handle thoát scope token) | 3 | `foreign_escape`, `b13`, `b14` |
| **Tổng** | **13/17** | **`D` = 76.5%** (Wilson 95%: 52.7–90.4) |
| `F` | **1/19** = 5.3% | `b01_ok` — xem dưới |

Một luật (`L0120`) gánh 6/13 ca. Phân bố lệch hẳn về phía alias, đúng như việc L1 được xây quanh loan/place.

### 4 ca trượt

| Ca | Lỗi | Vì sao mù |
|---|---|---|
| `b07` | handle truyền vào callee không rõ effect, viết `Local<Value>` | tập handle chỉ nhận `v8::Local`; alias từ `using namespace v8` **vô hình** |
| `b06` | handle trả ra khỏi scope token, viết `Local<Value>` | cùng lý do |
| `b09` | `int32& w = getRef();` — tham chiếu buộc vào kết quả call | call không có *place*, nên không tạo loan, nên không ai kiểm |
| `b10` | handle gán vào field của struct (`holder.h = v;`) | `assign` chỉ đi qua RHS, không hỏi “RHS có phải handle không” |

`b13`/`b14` là **cặp đối chứng có kiểm soát**: cùng một lỗi, cùng một luật, chỉ khác `v8::Local` so với `Local`.
Bản có tiền tố `v8::` **bị bắt**, bản không có **lọt**. Đây là cùng một cơ chế với M8: không phải *luật* sai, mà là
*không biết kiểu*. 65–91% ca false-A của M8 là kiểu; **3/4** ca trượt ở đây cũng là kiểu (`b06`, `b07`, `b10`
đều khai `Local<Value>`; chỉ `b09` là ca temporary-binding không liên quan). Hai phép đo độc lập chỉ
cùng một điểm yếu — đó là kết luận đáng tin nhất của cả bộ tài liệu này.

### 1 ca báo nhầm — và nó là ca quan trọng nhất

`b01_ok` là code **đúng**:

```
void f(Rect& r) {
    Rect& a = r;      // đặt tên ngắn cho cùng object
    a.w = 1;
}
```

L1 báo `L0120` ở `4:5` vì tham số `r` đã tạo loan, và `Rect& a = r` bị coi là **loan thứ hai trên cùng place**.
`strict_inner` chỉ cho phép reborrow của **một phần** (`r.w`), không cho phép reborrow **toàn place** qua tham chiếu —
trong khi đó lại đúng là cách viết C++ phổ biến nhất để rút gọn tên. Về ngữ nghĩa, `let a = &mut *r` là *move*
tham chiếu, không phải mượn thêm; L1 lexical nên không thấy `r` hết dùng ngay sau đó.

Đây là giới hạn đã ghi trong docstring L1 (“regions are lexical, not point sets”) — **không phải tai nạn**. Nhưng
nó có giá: một mẫu code hộp A *phổ biến* bị từ chối, tức `F` không phải 0 và người dùng thật sẽ gặp nó trong
phút đầu tiên. Sửa rẻ: `T& a = b` với `b` là tham chiếu ⇒ **move** loan của `b`, đừng thêm loan mới. Đó là `v2`
của L1, không phải việc của hôm nay.

### Cái M9 không chứng minh

1. **Ca do tôi viết, sau khi đã biết luật.** 14 ca mới được viết *trước* khi chạy (cả b06/b07 sai dự đoán của tôi),
   nhưng tôi vẫn là người chọn hình dạng. Người khác viết ca thì `D` khác.
2. **n=17.** Wilson 52.7–90.4. Con số dùng được là “**khoảng ba trong bốn** lỗi hình dạng cú pháp”, không phải 76.5%.
3. **`D` không đo phần ranh giới.** `D`=76.5% trên phần hộp A (49–59% code) không làm C++ viết như hiện tại an toàn;
   nó nói dụng cụ **đáng có**, không nói nó **đã đủ**. Câu “an toàn” vẫn là câu của L2 chưa tồn tại.
4. **`F`=1/19 nghe tốt nhưng đừng tin thang đo.** 19 ca âm tính đều do tôi viết để *gần* với ca dương tính; một
   checker hẹp thì dễ có `F` thấp. `F` thấp ở đây là lập luận cho chiến lược hẹp, không phải bằng chứng nó đủ rộng.
5. **Không so sánh được với `D` của công cụ khác** (Clang, Rust, …) vì bộ ca là của riêng dự án này.

> **Cập nhật (M8).** Mẫu **tầng** 3 × 100 (mục dưới) đã trả lời câu “sai số theo corpus”: 71.0% là *đầu thấp*
> của Poco (gộp hai mẫu Poco (v6): 77.2%), Zane 92.0%, pcg 92.0%, và `A%` hiệu chỉnh của toàn bộ C++ là
> **49–59%** (viết ở đây là ≈49% là cách đọc cũ; xem M11.4).
> Các số ở mục này giữ nguyên làm biên bản; trích dẫn thì dùng M8.

---

## M8 — Audit tầng 3 × 100 unit: sai số theo từng corpus (cổng G4b)

| | |
|---|---|
| Ngày đo | 2026-12-06 |
| Câu hỏi | M7 trả lời *con số gộp*; vậy **từng corpus** đúng đến đâu? |
| Mẫu | tầng, **100 unit mỗi corpus**, seed `777` → `research/audit-strat.json` (300 unit, 129 file) |
| Nhãn | [`research/audit-labels-strat.txt`](research/audit-labels-strat.txt), cùng thước với M7 |
| Chấm | `python research/audit.py score research/audit-strat.json research/audit-labels-strat.txt` |
| Bộ đo | v6 (đóng băng — không luật nào được thêm sau khi nhìn mẫu này) |

### Kết quả

| Corpus | n | Đồng thuận | Wilson 95% | Bootstrap theo file | false-A | precision(A) | `A%` thô | `A%` hiệu chỉnh |
|---|---|---|---|---|---|---|---|---|
| Poco | 100 | 83.0% | 74.3–89.4 | **75.2–90.7** | 12/67 | 82.1% | 66.8% | **54.9%** |
| Zane | 100 | 92.0% | 85.0–96.5 | **80.0–97.5** | 2/33 | 93.9% | 34.5% | **32.4%** |
| pcg | 100 | 92.0% | 85.0–96.5 | **76.8–100.0** | 6/90 | 93.3% | 88.5% | **82.6%** |
| **Gộp** | 300 | **89.0%** | 85.0–92.1 | **82.0–93.6** | 20/190 | 89.5% | 66.0% | **54.3%** |

Dòng gộp 89.0% **không** phải ước lượng cho corpus: mẫu tầng lấy đều 100 mỗi corpus, nên Poco (96.8% khung)
bị đại diện quá ít. Dòng **54.3%** áp precision *của từng corpus* lên `A%` thô *của từng corpus* rồi cộng theo
số unit (pcg 130×0.933 + Poco 35 455×0.821 + Zane 1 029×0.939 = 54.3%). Cách khác — precision gộp 89.5% ×
66.0% — cho **59.1%**. Cách cũ ra 49.1% là do lấy precision gộp *của riêng Poco* (0.74) trong khi hai corpus
kia giữ precision mẫu tầng; nó không phải một phép tính thuần nhất. Ba con số đều hợp lệ về mặt số học, khác
nhau về **giả định**; vì vậy chỉ được trích dải **49–59%** và phải nói rõ cách tính (M11).

### Hai mẫu cho Poco — và một lần tự kiểm nhãn

| Mẫu | n | Đồng thuận | precision(A) |
|---|---|---|---|
| M7-B (không tầng, Poco 97/100) | 97 | 69/97 = 71.1% | 66.7% |
| M8 (tầng) | 100 | 83/100 = 83.0% | 82.1% |
| **Gộp** | 197 | **152/197 = 77.2%** | **≈74%** |

Hai mẫu Poco lệch nhau 12 điểm. Kiểm tra xem có phải do **nhãn trôi** không: bốc lại 15 unit Poco của M7-B,
đọc mới hoàn toàn (không mở file nhãn cũ), rồi so — **14/15 trùng**. Không phải trôi nhãn. Nguyên nhân là
**cụm theo file**: unit trong một file phụ thuộc nhau (`SQLExecutor.cpp` một mình có hàng chục method
cùng `_pSession->`), nên hiệu dụng cỡ mẫu thấp hơn n. Bootstrap theo file cho đúng độ rộng đó (bảng trên).
Vì vậy con số công bố cho Poco là **77.2% (95% ~66–86)**, không phải 71.0% của một lần bốc.

### 20 ca false-A — 13 do kiểu, 7 do cú pháp thiếu luật

| Nhóm | Ca | Ví dụ |
|---|---|---|
| Kiểu: typedef handle / member khai báo nơi khác | 13 | `SQLHSTMT`, `SQLPOINTER`, `XML_Parser`, `Event::tryWait`, `Object::Ptr`, `RemoteObject::Ptr`, `NameVecPtr`, `_pSession->`, `_pOstr->`, `_pStreamSocketImpl->`, `_pNames->`, `const Var&`, `std::function` member, `external_advance(result_type&)` |
| Cú pháp: `asm` khối | 4 | `rotr()` trong `pcg_extras.hpp` — asm không có trong bảng luật nào |
| Cú pháp: POSIX gọi **không** `::` | 1 | `read()`/`write()` trần trong `spew.cpp` (luật đòi `::read`) |
| Cú pháp: `new` trong **thân class** | 1 | `createRequestHandler() { return new TestRequestHandler(); }` — unit là cả class, không phải hàm |
| Cú pháp: API Win32 | 1 | `WideCharToMultiByte` |

Nếu tính `asm` là A (thay vì C), pcg lên 96/100 (96.0%), precision 96.2%, gộp 89.7%. Tôi **không** sửa: mẫu đã
nhìn rồi, thêm luật bây giờ là overfit — đúng D18. Hai luật ứng viên cho một `v7` *trong tương lai* (nếu có ai
đo lại từ đầu): `asm` và POSIX không `::`. Đừng thêm rồi trích lại chính mẫu này.

### Đọc số — và số nào thay số nào

1. **`A%` hiệu chỉnh của toàn bộ C++ là 49–59%, không phải 43% và cũng không phải một con số.** M7 (hai mẫu
toàn-Poco) cho 43.7%; mẫu tầng cho Poco 54.9%; trọng số theo corpus ⇒ **54.3%**, precision gộp ⇒ **59.1%**,
và chỉ khi áp precision gộp của riêng Poco (0.74) ⇒ **49.1%**. Ngưỡng kill 0.50 nằm trong dải đó, nên kết
luận đúng là *chưa phân định*, không phải “≈49% ⇒ retrofit thua”. Xem M11 để biết chốt cuối.
2. **Zane 32.4% và pcg 82.6% giờ là số đo, không phải suy ra.** M7 từng phải nhân hệ số chung cho Zane;
   giờ có 100 unit: Zane precision 93.9% (dụng cụ đúng trên phần lớn code nó gặp — vì 26/100 unit là stub
   `temporal_rs_*` rỗng, và cả class `http` thiên về giá trị), nhưng `A%` thô đã thấp sẵn (34.5%).
3. **pcg 82.6% là corpus duy nhất “gần như sạch”, và nó là thư viện số học.** Đừng dùng nó để nói C++ nói chung.
4. **Dụng cụ tốt hơn ở chỗ khó hơn ta tưởng, và tệ hơn ở chỗ dễ hơn ta tưởng.** Trên Poco nó sai 1/5 số unit
   nó gọi A; trên Zane/pcg sai 1/15. Nghĩa là: chất lượng phán quyết phụ thuộc vào *loại* code (handle OS,
   container thư viện, template số học), đúng như D10.

### Cái M8 không chứng minh

1. **pcg lấy 100/130 unit**, không phải điều tra toàn bộ — nên vẫn có sai số lấy mẫu dù nhỏ.
2. **Zane có cụm 26 stub rỗng** (`temporal_shims.cpp`) — code thật, nhưng làm mẫu “dễ” hơn corpus Zane thật.
   Nếu loại chúng, Zane agreement tụt về **89.2%** (66/74).
3. **Nhãn vẫn do người viết dụng cụ dán** (đã kiểm 15 unit: 14/15 ổn định, nhưng đó là tự kiểm, không độc lập).

---

## M10 — Port thứ ba: module buộc phải chạm C (cổng G6)

| | |
|---|---|
| Ngày đo | 2026-12-06 |
| Câu hỏi | Hai port trước (`http_parser`, `main_thread_dispatch`) **không có FFI**. Câu "port thắng" có còn đúng khi module bắt buộc gọi C, và cái giá là gì? |
| Đơn vị | `Poco::Thread`: `Thread_POSIX.cpp` (608 dòng) + glue `Thread.cpp`. Chọn vì nó nhỏ, bẩn, và `pthread_create(..., this)` là ca M8 đã chỉ mặt ([122] `EventLoop*` + capture `this`) |
| Viết lại | [`research/port/thread_posix.loki`](research/port/thread_posix.loki), 267 dòng, không biên dịch, không chạy |
| Kết quả | 21 unit: **A = 5 (23.8%)**, C = 16. Gộp ba port: **44 unit, A = 23 (52.3%)** (trước đó 18/23 = 78.3%) |
| Island | **8 khối `unsafe`, 23/197 dòng code = 11.7%** |
| L1 | `diagnostics=0` |

### Bốn thứ ngôn ngữ buộc phải có, và đều không có

| Cần | Poco có | Tập con có | Port lách bằng |
|---|---|---|---|
| State dùng chung với C | `AutoPtr<ThreadData>` + `void*` | **không** | `SharedPtr<ThreadState>` — kiểu **không tồn tại** trong `docs/` của Vyn |
| Khoá tự nhả | `ScopedLock<FastMutex>` (6 chỗ) | **không** | `lock()`/`unlock()` tay: 7 lần khoá, **8 điểm thoát** |
| Báo lỗi | `throw SystemException` (8 chỗ) | **không** | 5 mã lỗi + `last_error`, caller tự kiểm |
| `this` đi qua C | `void*` | chỉ trong `unsafe` | `void*` + cast, một hàm `thread_entry` |

Điểm thứ hai là điểm khó chịu nhất, và nó **ngược chiều** với câu chuyện an toàn: bản C++ có `ScopedLock`
(RAII, không quên được), bản port **không thể** có guard vì tập con không có destructor. Nên port *an toàn hơn
ở chỗ kiểm borrow* nhưng *kém an toàn hơn ở chỗ khoá* — 7 lần khoá với 8 đường ra là 8 chỗ mà một `return`
đặt sai sẽ treo chương trình, và compiler không nói gì. Đây là **thoái lui do chính tập con gây ra**, không
phải do C++.

### Hai lỗi dụng cụ phát hiện trong lúc đo (v7, chưa sửa)

Đo port thì vấp hai lỗi của bộ phân hộp v6. Cả hai đều đã đóng băng theo D18, nên ghi lại chứ không sửa:

1. **`SharedPtr` không khớp `\bshared_ptr\b`.** Tập `B_RULES` chỉ biết chữ thường. Đây là **lần thứ ba** cùng một
   lỗi: M9 (`Local` vs `v8::Local`, làm trượt 2/17 ca), M8 (65–91% false-A là mức kiểu), và giờ là chính bản port
   của tôi. Nghĩa là con số `B = 0` của port **không phải sự thật** mà là điểm mù; đếm tay thì **3 unit**
   (`ThreadState`, `Thread`, `start`) có handle chia sẻ.
2. **Ngoặc không cân thì quét im lặng dừng.** `Thread_POSIX.cpp` sau khi bỏ `#if` còn 68 `{` và 67 `}`; `scan_region`
   gặp `namespace Poco {` ở dòng 113 rồi `close_brace` trả −1 và **return**, nên chỉ thấy **5/24 unit** của file.
   Kiểm toàn bộ: 11/1 756 file `.cpp` của Poco bị quét dưới 50% số định nghĩa, ước **~587 unit thiếu (~2%)**.
   Hệ quả trực tiếp: con số "Thread_POSIX 51.5% A" tôi định dùng làm đối chứng là **sai** — 33 unit đó phần lớn
   đến từ `Thread.cpp`. Không có số đối chứng gốc cho port này.

### Năm điều M10 không chứng minh

1. **Một module không nói được gì về hộp B nói chung.** `Thread` được chọn vì nó xấu, không vì nó đại diện.
2. **Port là bản phác của tôi**, viết trong một phương ngữ tôi tự đặt ở vài chỗ (`SharedPtr`). Chi phí chuyển
   là **ước lượng theo hình dạng**, không phải đo giờ công.
3. **`A%` của port và của bản gốc không so được**: định nghĩa unit khác nhau, và bản gốc bị quét cắt.
4. **11.7% `unsafe` là của một file 267 dòng.** Tỉ lệ này sẽ giảm khi file lớn lên (island gần như cố định theo
   số điểm chạm C), nên đừng suy ra "module lớn sẽ có ít C hơn".
5. **Không chạy.** Chưa có compiler, nên chưa biết port có đúng hành vi không — như hai port trước.

### Kết luận dùng được

Port vẫn thắng, nhưng thắng **hẹp hơn** nhiều so với con số 78.3% gợi ý: khi module chạm C, `A%` rơi về mức
của C++ thường (52.3% gộp, 23.8% riêng module). Cái port mua được không phải "nhiều hộp A hơn" mà là **ranh
giới hiện rõ**: 8 khối, 23 dòng, một hàm `void*`. Đổi lại nó đòi ba thứ ngôn ngữ chưa có — shared handle,
guard, và một đường hợp pháp cho `this` qua C. Đó là danh sách tính năng, không phải danh sách luật.
4. **Cùng thước với M7**, tức thước *ngữ nghĩa*, không phải “Heimdall có bắt được bug không” — đo ở M9.

---

## M11 — Kiểm chứng độc lập và hiệu chỉnh số liệu (2026-12-07)

Toàn bộ mục này đo lại từ một checkout **chỉ đọc** của `vynlang/vyn`, và sửa những chỗ sai trong các mục
trên. Không có dòng nào trong `selfhost/` của Vyn bị sửa; `git status --porcelain` sau mọi lần chạy là rỗng.

### M11.1 Pin

| Thành phần | Giá trị |
|---|---|
| upstream HEAD | `a1fac0373b77298fa6468195c4bdcaaa626031fe` (2026-12-04 19:02 +0700) |
| seed | `selfhost/bootstrap/vyn-stage0.exe` SHA-256 `89405b0d…893c`, khớp `vyn-stage0.sha256` |
| driver stage1 | `vyn_selfhost.exe` SHA-256 `C93637A7…C9EE`, 27 257 344 byte, stage1 ≡ stage2 |

### M11.2 Kiểm chứng bộ đo của chính Loki (tất cả **tái lập được**)

| Lệnh | Kết quả in ra | Khớp tài liệu |
|---|---|---|
| `python research/classify_cpp.py --fixtures fixtures/borrow` | `fixtures=8 box-match=8 mismatch=0` | ✅ |
| `python research/heimdall_l1.py --fixtures` | `fixtures=8 fails=0` | ✅ |
| `python research/report_d.py` | `D = 13/17 = 76.5% (Wilson 52.7–90.4%)`, `F = 1/19 = 5.3%` | ✅ |

### M11.3 Kiểm chứng bộ đo của upstream (`--audit-unsafe` tại `a1fac03`)

| Corpus | site | A | B1 | B2 | C1 | C2 | file | diagnostics |
|---|---|---|---|---|---|---|---|---|
| `selfhost` (trừ corpus) | 5 608 | 5 481 | 109 | 0 | 0 | 30 | 31 | 0 |
| `std` | 179 | 179 | 0 | 0 | 0 | 0 | 13 | 2 |
| `selfhost/corpus` | 413 | 403 | 18 | 2 | 0 | 4 | 1 158 | 398 |

**Lệch với bảng trong `selfhost/I_NOTES.md`:** compiler+std 5 787 vs 5 737 (+50); `selfhost` A 5 481 vs
5 438 (+43); B1 109 vs 102 (+7); corpus 413 vs 328 (+85). `std` 179 khớp chính xác. Bảng của I_NOTES
không tái lập ở HEAD — đây là khiếm khuyết của **tài liệu upstream**, không phải của phép đo; mọi con số
trích từ nay phải kèm commit + SHA driver (xem `PROPOSAL.md` §5).

Đếm độc lập (`research/measure_vyn.py`): `unsafe {` = **1 663** khối trong 31 file `selfhost/`, **61** trong
13 file `std/` (I_NOTES: 1 646/1 707 — lệch do quy tắc đếm); `unverified {` = **0** trên cả ba cây, tức
migration I3b chưa bắt đầu. (Bản đầu của mục này ghi 1 662; xem M12.2 — bộ strip khi đó chưa biết char
literal và bỏ sót một khối.)

### M11.4 Ba con số trong tài liệu Loki bị sai — và số đúng

| Chỗ | Viết cũ | Đúng |
|---|---|---|
| `A%` hiệu chỉnh (README, REPORT, PLAN, DESIGN, PROPOSAL cũ) | **≈49%**, “sát ngưỡng kill, retrofit thua” | **49–59%**: 54.3% (trọng số corpus), 59.1% (precision gộp), 49.1% (chỉ với precision gộp Poco 0.74 ở M7). Ngưỡng 0.50 nằm trong dải ⇒ **chưa phân định** |
| Poco, đồng thuận mẫu tầng (README:85) | **77%** | **83.0%** (Wilson 74.3–89.4; bootstrap theo file 75.2–90.7), false-A 12/67 = 17.9% |
| 4 ca bug trượt (METRICS M9, PROPOSAL cũ) | **2/4** là `Local` | **3/4**: `b06`, `b07`, `b10` đều `Local<Value>`; chỉ `b09` không |
| Dòng gộp bảng M2 | 36 702 unit / 24 233 A (đã gộp cả 88 unit docs) | 3 corpus thật = **36 614 / 24 164**; 36 702 là khi cộng 88 unit Vyn docs |

Phép tính 49.1% **không sai về số học** — nó là 66.0% × precision, với precision lấy từ mẫu khác nhau cho
từng corpus (Poco: gộp 0.74; Zane/pcg: mẫu tầng 0.939/0.933). Nhưng nó *không thuần nhất*, nên không được
trình bày như “con số duy nhất”. Cùng dữ liệu cho 54.3% nếu dùng mẫu tầng cho cả ba, và 59.1% nếu dùng
precision gộp. Viết “≈49%” như một chốt là **over-claim**.

### M11.5 Hệ quả cho luận điểm

1. **“Retrofit thua” phải hạ thành “retrofit chưa phân định”.** Cái còn đứng: gán nhãn bằng cú pháp thổi
   `A%` lên ít nhất 10 điểm, và chỗ sai là mức **kiểu**, không phải mức dấu câu. Ngưỡng 0.50 không được
   vượt qua hay bị chặn bởi mẫu 300 unit này.
2. **Port vẫn thắng**, vì port thắng bằng cơ chế (bỏ kiểu không kiểm được), không bằng ngưỡng kill.
3. Question chuyển sang Vyn 0.7: 5 787 site, 97.8% là lớp A, và 99.3% lớp A là *đi qua con trỏ*
   (index 3 128, cast 1 536, decl 577, arith 127, reinterpret 76). Đòn bẩy là abstraction có kiểm, không
   phải borrow checker — xem `EXTENSION.md` §5 (H1–H6) và `PROPOSAL.md` (5 ask).

### M11.6 Ba tầng

- **Đo được:** mọi bảng ở M11.2 và M11.3; 1 663/61 khối `unsafe`; 0 `unverified`; 0 `Mutex`/`thread`
  trong `selfhost/`+`std/`; 14 `expected<`, 0 `must_use`.
- **Suy ra:** 54.3/59.1/49.1% là ba cách hiệu chỉnh trên cùng dữ liệu; “retrofit chưa phân định” là kết luận
  từ dải đó.
- **Chưa biết:** Poco đúng là 44.6% hay 54.9% (hai mẫu lệch nhau, chưa có phép đo phân xử); số bug thật
  trong 109 ca B1; mọi tuyên bố về hành vi runtime — READ ONLY không đo được hành vi.
## M12 — Front-end Heimdall đọc được Vyn (2026-12-07)

**Câu hỏi:** Loki có đọc được chính compiler Vyn 0.7 mà không sửa một dòng nào của nó không? Trước đợt này
câu trả lời là **0/44 file** (chết ở `#pragma`). Mục này ghi cái đã làm và cái đã đo.

### M12.1 Pin

| Thứ | Giá trị |
|---|---|
| Upstream | `D:\tmp\vyn-upstream`, HEAD `a1fac0373b77298fa6468195c4bdcaaa626031fe`, `git status --porcelain` = 0 dòng |
| Nguồn đọc | `selfhost/` (31 file, 45 877 dòng) + `std/` (13 file, 1 910 dòng) |
| Code mới | `research/vyn_front.py` (906 dòng: lexer ~250, parser ~450, driver ~200) |
| Ghi ra ngoài | chỉ stdout; không file upstream nào bị mở để ghi |

### M12.2 Dụng cụ đo của Loki cũng sai — và sai ở đâu

Trong lúc đối chiếu AST với regex, hai bên lệch **1** khối `unsafe`. Truy ra: `strip_comments_and_strings`
không biết *char literal*, nên `c != '"'` (`selfhost/codegen/emitter.vyn:1064`) mở một chuỗi chạy tới
dòng 1094 và nuốt mất một khối `unsafe` thật ở dòng 1087. Sửa bộ strip (thêm char literal và block comment)
rồi đo lại:

| Số | Cũ | Đúng | Vì sao |
|---|---|---|---|
| `unsafe {` (selfhost) | 1 662 | **1 663** | char literal ở `emitter.vyn:1064` |
| `unsafe {` (tổng phải migrate) | 1 723 | **1 724** | +1 ở trên |
| ép kiểu `(T*)` | 1 116 | **1 118** | hai ca trong vùng bị nuốt |
| kiểu con trỏ `T*` | 2 900 | **2 906** | sáu ca trong vùng bị nuốt |
| generic `Name<T>` | 936 | **939** | ba ca |

Các số **site** (5 608 / 5 481 / 109 / 30) **không đổi**: chúng đến từ `--audit-unsafe` của upstream, không
đến từ bộ strip này. Đây đúng là lý do phải có hai phép đo độc lập cho cùng một đại lượng.

### M12.3 Kết quả

```text
$ python research/measure_vyn.py --up D:\tmp\vyn-upstream --check
parse: 44/44 files clean, 0 statements recovered, 0 lex errors
  ast unsafe=1724 unverified=0
```

`clean` = lexer nhận file **và** không câu nào phải đi qua đường phục hồi. 44/44 nghĩa là 31/31 `selfhost/`
(mục tiêu 42/44) và 13/13 `std/` — không phải dùng ngoại lệ nào cho hai file mà upstream cũng không parse.

**Cái phải làm nhiều hơn dự phóng:** bảng §3.2 của `EXTENSION.md` dự phóng 14 cấu trúc; chạy thật cần
**22**. Tám cái phát sinh, kèm số chỗ đo được:

| # | Cấu trúc | Số chỗ |
|---|---|---|
| 15 | char literal `'x'` | 286 (6 file) |
| 16 | kiểu nhiều từ `unsigned long long` | 200 |
| 17 | hàm dựng `vector() { … }` | mỗi struct 1–2 |
| 18 | hàm huỷ `~T()` | 5 |
| 19 | nạp toán tử `operator[]` | 7 |
| 20 | `import c <header>` | 10 |
| 21 | `reinterpret_cast<T>(x)` | 76 |
| 22 | khai báo mảng `T x[N];` | 9 |

### M12.4 Phản chứng (cái giữ cho "parse sạch" khỏi là vô nghĩa)

| Phản chứng | Kết quả |
|---|---|
| AST đếm `unsafe` = regex đếm `unsafe` trên cùng cây | **1 724 = 1 724**, lệch 0 |
| `std/` riêng: AST 61 = regex 61 | khớp |
| Số câu phải phục hồi (recovery) | **0** trên 44 file |
| Thời gian chạy cả cây | **8,4 s** (một tiến trình Python, không song song) |
| Issue mở ở upstream (chỉ tài liệu, không sửa `selfhost/`) | [vynlang/vyn#3](https://github.com/vynlang/vyn/issues/3) |

### M12.5 Ba tầng

- **Đo được:** 44/44 file parse sạch, 0 recovery; AST `unsafe` = 1 724 khớp regex; 1 663/61; danh sách 22
  hạng mục kèm số chỗ; 8,4 s.
- **Suy ra:** parser hiểu *cấu trúc* đủ để một phân tích place/loan chạy trên đó; "đủ để L1 chạy" là suy ra,
  chưa thử — L1 hiện vẫn là checker C++.
- **Chưa biết:** AST có đúng *nghĩa* không (chưa so với `--hir` của Vyn); có bao nhiêu câu bị hiểu sai kiểu
  mà vẫn "parse sạch" (một biểu thức bị đọc thành khai báo không làm parser kêu).

### M12.6 Bài học

1. **Đo bằng AST phải khớp đo bằng regex**, nếu không thì một trong hai cái sai — và lần này cái sai là
   regex của chính tôi, không phải upstream.
2. **Không thể suy grammar từ 3 file mẫu.** Ba trong tám cái phát sinh (`unsigned long long` 200 chỗ,
   `reinterpret_cast` 76, `import c <…>` 10) không xuất hiện trong các file mẫu đã đọc.
3. **Backtracking là cái bẫy hiệu năng thật.** Bản đầu thử cast ở mọi `(` và thử khai báo ở mọi câu:
   `interpreter.vyn` (4 413 dòng) chạy quá 90 s không xong. Thay bằng quét tuyến tính (`scan_type`,
   `scan_generic_call`): cả cây 8,4 s.
## M13 — So token với chính compiler Vyn (2026-12-07)

**Câu hỏi:** "44/44 file parse sạch" nói được gì? Nó nói parser không vấp. Nó không nói lexer giống lexer của
Vyn. Mục này so **từng token** với driver, để tách hai chuyện đó ra.

### M13.1 Cách đo

Driver có `--lex` (token trước tiền xử lý). `research/ast_diff.py` chạy nó rồi so với `vyn_front.lex()` theo
bộ ba `(dòng, cột, chữ)`. Driver ghi một `.vym` cạnh mỗi file nó biên dịch, nên phép so chạy trên bản copy
`selfhost/` + `std/` ở `D:\tmp\loki-ast`; checkout chỉ được đọc. Tạo bản copy bằng một lệnh:

```powershell
New-Item -ItemType Directory -Force D:\tmp\loki-ast | Out-Null
Copy-Item -Recurse D:\tmp\vyn-upstream\selfhost, D:\tmp\vyn-upstream\std D:\tmp\loki-ast\
```

```powershell
python research\ast_diff.py --up D:\tmp\vyn-upstream --copy D:\tmp\loki-ast --driver <stage1>
```

### M13.2 Kết quả

```text
compared 44/44 files, 282042 tokens
exact token match: 44 files
interface decls: 327 in 12 files, missing from our AST: 0
  5 files export no functions, 27 files the driver could not dump
checkout dirty lines: 0
```

282 042 token, khớp **cả** dòng, cột và chữ, trên toàn bộ 31 file `selfhost/` + 13 file `std/`. Đây là phép đo
mạnh nhất hiện có về front-end: nó chứng minh phần *lex*, không phải phần *parse*.

### M13.3 Ba lỗi của Loki mà phép so bắt được

| # | Triệu chứng | Nguyên nhân | Sửa |
|---|---|---|---|
| 1 | Lệch 3 token/file | `#pragma vyn cnumber` là 1 token của Loki, 4 token của Vyn (`#` ở cột 1, `pragma` cột 2) | tách chỉ thị trong bộ so |
| 2 | `1e-9` thành 3 token | lexer số không đọc số mũ có dấu | thêm nhánh `e±d` |
| 3 | Lệch 1 token/file | lexer phát token `eof` rỗng ở cuối | bỏ sentinel khi so |

Thêm một khác biệt **không phải lỗi**: Vyn đếm cột bằng **byte UTF-8**, Loki đếm **ký tự**. Một em dash
(`—`, 3 byte) ở `selfhost/app/cli.vyn:295` làm lệch +2 cho phần còn lại của dòng. Bộ so đổi cột của Loki sang
byte để phép so nói về token, không nói về hai định nghĩa "cột" đều bảo vệ được.

### M13.4 `--ast` không cho cây, nên tiêu chí P0.4 phải viết lại

`--ast` trên file module in *module interface* — chỉ các `extern` mà module export — chứ không in cây cú
pháp. Vì vậy tiêu chí "AST khớp `--hir`/`--tokens` về số node khai báo" **không thực hiện được như đã viết**:

| Loại file | `--ast` in gì | Số file |
|---|---|---|
| file module | interface: `327` khai báo, `0` thiếu trong AST của Loki | 12 |
| file module không export hàm | không gì | 5 |
| file module thiếu interface của module import | lỗi `module 'x' not found` | 27 |
| chương trình trong `corpus/` | **cây thật**, định dạng cột, không có số dòng | — |

Thay thế: tiêu chí 4 chuyển thành **so token** (§M13.2), và ghi rõ "so cây" là việc P2 cần adapter.

### M13.5 Corpus: 547/1 158, và vì sao không phải mục tiêu

| Số | Giá trị |
|---|---|
| file `selfhost/corpus` parse sạch | **547 / 1 158** |
| câu phải phục hồi | 924 |
| lỗi lex **có chủ ý** (`corpus/lexer/err/*`) | 15 |

Lý do chính: `for` (compiler không dùng), `enum`, `do-while`, `#define` kiểu hàm, cú pháp trong
`hir/borrow/`. Không phải thiếu sót của P0: P0 chỉ cần compiler + `std`, và cả hai đã 44/44.

### M13.6 Một lần vi phạm quy ước, và cách phát hiện

Lần chạy `--ast` đầu tiên tôi để `cwd` trong checkout: driver ghi `selfhost/parsing/token.vym` **vào chính
checkout**. File đó nằm trong `.gitignore`, nên `git status --porcelain` vẫn rỗng — tức là kiểm tra cũ
**không** bắt được. Tôi phát hiện bằng cách liệt kê `*.vym`, xoá file, và từ đó chạy trên bản copy. Bài học:
`git status` không đủ để chứng minh "không ghi vào checkout"; phải kiểm cả file bị ignore.

### M13.7 Ba tầng

- **Đo được:** 282 042 token khớp 44/44; 327 khai báo interface, 0 thiếu; corpus 547/1 158; 15 lỗi lex có chủ ý.
- **Suy ra:** parser gán cấu trúc *hợp lý* cho câu (lexer đúng + 0 recovery), nhưng đó là suy luận, không phải
  phép đo — không có phép so cây nào chạy được.
- **Chưa biết:** bao nhiêu câu bị gán *sai* cấu trúc mà vẫn parse sạch; AST có khớp HIR của Vyn không.

---

## M14 (v2) — `S` lần đầu: 10 pattern OOP trên Heimdall place-based (2026-12-24)

| | |
|---|---|
| Ngày đo | 2026-12-24 |
| Baseline Vyn | `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc) |
| Loki | `6d18c1c` + working tree M1a–M1d (chưa commit) |
| Dụng cụ | `research/heimdall_l1.py` SHA-256 `80f3211509ab…`; `research/measure_s.py`; `research/classify_cpp.py` |
| Pattern | 10 file trong `research/m1d-patterns/` (DESIGN/L0 §3 dòng 4–11, R1–R9, 2 ca âm) |
| Metric | `S` = pattern check sạch, không cần `unverified`; ≥ 0.70 tốt, < 0.50 kill |
| Kết quả | **7/10 = 0.70** |

> Đây là mục **v2** (kế hoạch 2026-12-23), tách khỏi M0–M13 v1 ở trên; số v1 không
> được trộn vào. M12/M13 đã bị v1 dùng nên mục v2 đầu tiên lấy số **M14**.

### M14.1 Định nghĩa và cách đếm

Archive L0 (`archive/loki-l0-l6`) không có file danh sách 10 pattern riêng; nó
có bảng delta ngữ nghĩa DESIGN §3 và các ví dụ §4.3. Tập đo hiện thực hóa 10
pattern OOP thành file trong `research/m1d-patterns/`:

| # | Pattern | Nguồn DESIGN/L0 | Kỳ vọng | Hộp | Kết quả | Sạch? |
|---|---|---|---|---|---|---|
| 1 | `p01_field_disjoint` | R1/R5, dòng 4 | safe | A | none | ✅ |
| 2 | `p02_alias_field` | R1, ca âm dòng 4 | reject `L0120` | A | `L0120` | ✅ |
| 3 | `p03_upcast` | R4, dòng 5 | safe | A | none | ✅ |
| 4 | `p04_method_reborrow` | R2/R3, dòng 6 | safe | A | none | ✅ |
| 5 | `p05_callback_this` | R3, dòng 7 | safe | B | none | ✅ |
| 6 | `p06_two_phase` | R6, dòng 11 | safe | A | none | ✅ |
| 7 | `p07_interior_mutable` | R7, dòng 8 | `unverified` | A | `PARSE` | ❌ |
| 8 | `p08_copy_ctor_alias` | R8, dòng 9 | reject `L0170` | A | `PARSE` | ❌ |
| 9 | `p09_ownership_cycle` | R9, dòng 10 | `unverified` | A | none | ❌ |
| 10 | `p10_this_alias_mut_method` | R1/R2/R3, ca `this` âm | reject `L0120` | A | `L0120` | ✅ |

Quy tắc: `safe` sạch khi parse được và không có chẩn đoán; `reject` sạch khi
parse được và có đúng mã kỳ vọng; `unverified` không bao giờ sạch theo định
nghĩa `S` (không cần `unverified`).

### M14.2 Kết quả

```text
clean=7/10  S=0.70  (good>=0.70, kill<0.50)
```

- **`S = 0.70`**, mép dưới ngưỡng "tốt" (≥ 0.70); trên ngưỡng kill (< 0.50).
- Cổng fixture/unit: `run_fixtures.py` 10/10 PASS; `test_m1a.py` 16 OK;
  `test_m1b.py` 15 OK; `test_m1c.py` 8 OK.
- Kill criteria **không** bị kích hoạt; M1 đạt cổng ra.

### M14.3 Cảnh báo: `S = 0.70` đang tựa vào đâu

Ba pattern sạch cần đọc kèm giới hạn M1:

- `p03_upcast`: R4 (reborrow cùng loan khi `Derived& → Base&`) chưa được mô
  hình thật; checker chỉ không báo oan.
- `p06_two_phase`: argument không tạo loan + receiver reborrow tạm thời — đúng
  phạm vi M1 ("không tạo xung đột oan"), không chứng minh đủ R6.
- `p05_callback_this`: box B; effect lưu `this` của con trỏ hàm vẫn là Q2 mở.
- Nếu chỉ tính các pattern có luật được mô hình thực sự (`p01`, `p02`, `p04`,
  `p10`) thì là **4/10**; đây là cảnh báo độ sâu, không phải định nghĩa `S`.

Ba pattern không sạch đúng dự kiến M1: `p07`/`p09` thiết kế L0 đã cần
`unverified` (interior mutability, chu trình sở hữu) và M1 chưa có cú pháp/phân
tích; `p08` cần `L0170` và parser chưa hỗ trợ copy-ctor.

### M14.4 Tái lập

```text
python research/measure_s.py
python research/run_fixtures.py
python research/test_m1a.py
python research/test_m1b.py
python research/test_m1c.py
```

Chi tiết: `research/m1d-s-measurement.md`.

### M14.5 Kết luận và bước tiếp

M1 đạt cổng ra, không kill; `S` lần đầu = **0.70** (sát ngưỡng, còn 3 pattern
chưa sạch và 3 pattern sạch còn giới hạn mô hình). Bước tiếp theo **M2**:
owned place, move-state theo place, drop flag + drop elaboration, báo lỗi
move/drop; giữ 10 fixture và 10 pattern M1d xanh.


---

## M15 (v2) - Vòng đời giá trị: lifecycle fixtures và `D` lần đầu (2026-12-24)

| | |
|---|---|
| Ngày đo | 2026-12-24 |
| Baseline Vyn | `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc) |
| Loki | `c729d7f` + working tree M2 (chưa commit) |
| Dụng cụ | `research/heimdall_l1.py` SHA-256 `1d714cba4f9a...`; `research/measure_d.py`; `research/run_fixtures.py`; `research/test_m2.py` |
| Fixture | `fixtures/lifecycle/` 13 file + `fixtures/borrow/` 10 file (M1 giữ nguyên) |
| Metric | `D` = tỉ lệ bug lifecycle tiêm vào bị bắt trên tập phân loại được; mục tiêu = 1.00 |
| Kết quả | **D = 14/14 = 1.00**; fixture 23/23 PASS; `test_m2.py` 31 OK; `S` giữ 0.70 |

> Đây là mục **v2** (kế hoạch 2026-12-23), tiếp sau M14; không trọn với M0-M13 v1.

### M15.1 Định nghĩa `D` và cách đo

`research/measure_d.py` có 14 ca phân loại được, mỗi ca gồm:

- chương trình **safe** phải check sạch (0 chẩn đoạn);
- **mutant** có dòng `// BUG`; tính là bắt khi có chẩn đoán đúng mã kỳ vọng
  trên đúng dòng `// BUG`.

Ca chỉ tính vào `D` khi safe sạch **và** mutant bị bắt. 5 ca ngoài mô hình M2
được liệt kê riêng, không giấu trong `D`:

| Ca không phân loại | Lý do |
|---|---|
| `dangling_return_ref` | `L0140` chưa hiện thực (M3) |
| `raw_pointer_use_after_free` | box C, raw pointer ngoài mô hình an toàn |
| `copy_ctor_alias` | `L0170` chưa hiện thực |
| `interior_mutability` | R7 thiết kế cần `unverified` |
| `ownership_cycle` | R9 thiết kế cần `unverified` |

### M15.2 Kết quả

```text
D = 14/14 = 1.00 (classified lifecycle bugs; target 1.00)
unclassified: 5 (documented separately)
```

| Lớp bug | Ca | Bắt |
|---|---|---|
| double-move | 2 | 2 |
| use-after-move | 3 | 3 |
| wrong-field-after-move | 2 | 2 |
| drop-error | 4 | 4 |
| dangling (move/drop khi borrowed, borrow sau move) | 3 | 3 |
| **Tổng** | **14** | **14** |

Cổng kèm theo:

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **23/23 PASS** (10 borrow + 13 lifecycle) |
| `python research/test_m2.py` | **31 tests OK** |
| `python research/test_m1a.py` | 16 tests OK |
| `python research/test_m1b.py` | 15 tests OK |
| `python research/test_m1c.py` | 8 tests OK |
| `python research/measure_s.py` | `clean=7/10 S=0.70` (không hồi quy) |

### M15.3 Ghi chú và cảnh báo

- `D = 1.00` chỉ đúng trên **14 ca lifecycle phân loại được** của M2; không phải
  tuyên bố bắt mọi bug bộ nhớ. Các ca ngoài mô hình ở M15.1 vẫn mở.
- O3: `unsafe` không còn tắt check (không tái tạo lỗ hổng C1 của Vyn 0.7.0,
  vẫn ghi riêng ở `issues/`); `unverified` chỉ suppress B1 `L0120`, không
  suppress `L0101`/`L0150`. Hệ quả: move/drop khi borrowed trong `unverified` không
  báo và không đổi move-state - ghi trong spec delta nháp như điểm mở.
- `drop()`/`std::drop()` là cú pháp lab để ép drop tường minh; Vyn 0.7 chưa có builtin này.
- Hạn chế M2 đã ghi: chưa có NLL point-set (M3); chưa có `L0140`/`L0170`/dropck-lite;
  không split ancestor khi khởi tạo lại từng field sau whole move; gán khi đang
  borrowed chưa kiểm conflict; `analyze_source` chỉ trả drop plan của hàm cuối.
- Không đổi ABI, không sửa Vyn/Iris: `git status` của `D:\project\Ivy\ivyc` và
  `D:\project\vyn-iris` sạch trước và sau M2.
- Hash `heimdall_l1.py` ở M15 là của cây M2; M14 lịch sử giữ hash cũ, không sửa.

### M15.4 Tái lập

```text
python research/measure_d.py
python research/run_fixtures.py
python research/test_m2.py
python research/test_m1a.py
python research/test_m1b.py
python research/test_m1c.py
python research/measure_s.py
```

Chi tiết: `research/m2-lifecycle.md`; delta nháp: `research/m2-lifecycle-spec-delta.md`.

### M15.5 Kết luận và bước tiếp

M2 đạt cổng ra, không kích hoạt kill criteria; `D = 1.00` trên 14 ca lifecycle
phân loại được và `S = 0.70` không hồi quy. Bước tiếp theo **M3**:
NLL-lite trên CFG + loan/region, bắt nhánh `if`/`for` cho borrow, `L0140` tối thiểu,
`D = 1.00` trên tập borrow phân loại được; giữ M1/M2 xanh. M5 có thể chạy
song song sau M2 theo PLAN.

---

## M16 (v2) - NLL-lite trên CFG, invalidating action, `L0140` tối thiểu (2026-12-24)

| | |
|---|---|
| Ngày đo | 2026-12-24 |
| Baseline Vyn | `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc) |
| Loki | `c729d7f` + working tree M2/M3 (chưa commit) |
| Dụng cụ | `research/heimdall_l1.py` SHA-256 `6bbb4c0a...`; `research/measure_borrow.py`; `research/run_fixtures.py`; `research/test_m3.py` |
| Fixture | `fixtures/nll/` 28 file + `fixtures/borrow/` 10 + `fixtures/lifecycle/` 13 = 51 file |
| Metric | `D` = tỉ lệ bug borrow/lifetime tiêm vào bị bắt trên tập phân loại được; target = 1.00 |
| Kết quả | **D = 16/16 = 1.00**; fixture 51/51 PASS; `test_m3.py` 42 OK; M1/M2 không hồi quy (`S = 0.70`, `measure_d.py` 1.00) |

> Đây là mục **v2** tiếp sau M15; không trộn với M0-M13 v1.

### M16.1 Phạm vi và định nghĩa `D`

M3 hiện thực NLL-lite trên CFG câu lệnh (liveness ngược fixed point cho từng
reference local), loan hoạt động theo `live_in`, invalidating action
(đọc/ghi/move/drop/reborrow), carry-state vòng lặp cho use-after-move, lifetime
params/`where` outlives/receiver elision kèm `L0140` tối thiểu, và ghi chú
chẩn đoán ba điểm B/A/U. Variance/SCC/constraint solver và free-region inference
tự động được ghi rõ **not modeled**.

`research/measure_borrow.py` có 16 ca phân loại được; mỗi ca gồm:

- chương trình **safe** phải check sạch (0 chẩn đoán);
- **mutant** có dòng `// BUG`; tính là bắt khi có chẩn đoán đúng mã kỳ vọng
  (`L0120`/`L0101`/`L0140`) trên đúng dòng `// BUG`.

5 ca ngoài mô hình được liệt kê riêng, không giấu vào `D`:

| Ca không phân loại | Lý do |
|---|---|
| `raw_pointer_use_after_free` | box C, raw pointer ngoài mô hình an toàn |
| `copy_ctor_alias` | `L0170` chưa hiện thực |
| `interior_mutability` | R7 thiết kế cần `unverified` |
| `ownership_cycle` | R9 thiết kế cần `unverified` |
| `variance_nested_ref` | variance / nested-reference region solver not modeled (M3 limit) |

### M16.2 Kết quả

```text
D = 16/16 = 1.00 (classified borrow/lifetime bugs; target 1.00)
unclassified: 5 (documented separately)
```

| Lớp bug | Ca | Bắt |
|---|---|---|
| borrow-conflict (invalidating action + nhánh `if`/`for` + reborrow) | 8 | 8 |
| use-after-move (nhánh `if`, loop-carried `for`) | 2 | 2 |
| dangling-return (`L0140`) | 2 | 2 |
| lifetime-mismatch (`L0140`) | 4 | 4 |
| **Tổng** | **16** | **16** |

Ca NLL hợp lệ: 8 fixture `nll_*.loki` PASS (yêu cầu ≥ 3); fixture reject cho
`if`/`for`/invalidating action/lifetime PASS đúng vị trí.

Cổng kèm theo:

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **51/51 PASS** (10 borrow + 13 lifecycle + 28 nll) |
| `python research/test_m3.py` | **42 tests OK** |
| `python research/test_m2.py` | 31 tests OK |
| `python research/test_m1a.py` | 16 tests OK |
| `python research/test_m1b.py` | 15 tests OK |
| `python research/test_m1c.py` | 8 tests OK |
| `python research/measure_borrow.py` | `D = 16/16 = 1.00` |
| `python research/measure_d.py` | `D = 14/14 = 1.00` (lịch sử M2, không đổi) |
| `python research/measure_s.py` | `clean=7/10 S=0.70` (không hồi quy) |

### M16.3 Ghi chú và cảnh báo

- `D = 1.00` chỉ dùng cho **16 ca borrow/lifetime phân loại được** của M3; không
  phải tuyên bố bắt mọi bug borrow/lifetime. Variance/SCC/constraint solver,
  free-region inference, tóm tắt call và `for` header vẫn ngoài mô hình.
- Fallback bảo thủ: reference local không có use nào vẫn giữ loan tới scope exit
  (use tổng hợp) để giữ tương thích M1/M2; NLL chỉ giải phóng khi có last-use rõ.
- `L0140` là mã lab gộp nhiều ca (dangling/mismatch/unknown/ambiguous/`this`
  explicit); không bị `unverified` suppress. `unverified` chỉ suppress B1 `L0120`;
  `unsafe` vẫn kiểm đầy đủ.
- Ghi chú B/A/U thêm vào `note` của `L0120` (`B borrow ...; A action ...;
  U last use ...`); `msg` và vị trí chính giữ tương thích M1/M2.
- Liveness là statement-level; classifier box là heuristic cú pháp nên fixture
  `L0140` có hậu tố lifetime `& $a` được xếp A dù là trả reference (gate khớp
  classifier).
- Không đổi ABI, không sửa Vyn/Iris: `git status` của `D:\project\Ivy\ivyc`
  và `D:\project\vyn-iris` sạch.
- Hash `heimdall_l1.py` ở M16 là của cây M3; M14/M15 giữ hash lịch sử, không sửa.

### M16.4 Tái lập

```text
python research/measure_borrow.py
python research/run_fixtures.py
python research/test_m3.py
python research/test_m2.py
python research/test_m1a.py
python research/test_m1b.py
python research/test_m1c.py
python research/measure_s.py
python research/measure_d.py
```

Chi tiết: `research/m3-nll.md`; delta nháp: `research/m3-nll-spec-delta.md`.

### M16.5 Kết luận và bước tiếp

M3 đạt cổng ra, không kích hoạt kill criteria (kể cả criterion 5: variance/SCC/
solver được ghi `not modeled`, không giả vờ đã làm). Bước tiếp theo **M4**:
contracts Tier 0 (`requires`/`ensures`, `invariant`, Liskov override, fragment
pure/decidable, giao borrow ở biên hàm); M5 có thể chạy song song.

---

## M17 (v2) - Contracts Tier 0: `requires`/`ensures`, `invariant`, Liskov, runtime trap (2026-12-24)

| | |
|---|---|
| Ngày đo | 2026-12-24 |
| Baseline Vyn | `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc) |
| Loki | `c729d7f` + working tree M2/M3/M4 (chưa commit) |
| Dụng cụ | `research/heimdall_l1.py` SHA-256 `3924486d...`; `research/contract_runtime.py` `be3e8c46...`; `research/test_m4.py` `698ee71a...`; `research/measure_contract.py` `6f6816e1...`; `research/run_fixtures.py` `0bcc9791...` |
| Fixture | `fixtures/contracts/` 22 file + `fixtures/borrow/` 10 + `fixtures/lifecycle/` 13 + `fixtures/nll/` 28 = 73 file |
| Metric | `D_contract` = tỉ lệ bug contract phân loại được bị bắt (chẩn đoán tĩnh/borrow đúng mã trên dòng `// BUG`, hoặc trap runtime `L0183`); target = 1.00 |
| Kết quả | **D_contract = 19/19 = 1.00** (static/borrow=15, runtime=4); fixture 73/73 PASS; `test_m4.py` 38 OK; M1-M3 không hồi quy |

> Đây là mục **v2** tiếp sau M16; không trộn với M0-M13 v1.

### M17.1 Phạm vi, định nghĩa `D_contract` và hash

M4 hiện thực **Contracts Tier 0** trên trục độc lập với borrow/lifetime:

- cú pháp lab `requires`/`ensures` (alias `pre`/`post`, named result `r: ...`),
  `invariant` trong struct/class;
- fragment pure/decidable: hằng số, tham số/field/result scalar, toán tử số
  học/so sánh/logic, `this.field`/bare field; từ chối call/index/`old`/string/
  deref/address/non-scalar/`result` sai ngữ cảnh/định danh lạ bằng `L0180`;
- chứng tĩnh tối thiểu: hằng false/trap tĩnh `L0181`, hằng true/`ensures` từ
  single constant return/call-site `requires` với tham số hằng; còn lại status
  `runtime` trong `contract_plan`;
- Liskov ordered syntactic identity `L0182` cho override (so `expr_key` của
  danh sách `requires`/`ensures` theo thứ tự);
- runtime boundary evaluator `research/contract_runtime.py`: predicate false,
  thiếu arg/field/result, chia/modulo 0, operand sai kiểu hoặc không khớp
  signature → trap xác định `L0183` (không UB); kiểm invariant → `requires` →
  `ensures` → invariant cho method, và invariant base chain;
- contract trực giao borrow: không tạo loan, không cấp quyền mutation, không bị
  `unsafe`/`unverified` suppress và không suppress `L0120`/`L0101`/`L0140`.

`research/measure_contract.py` có 19 ca phân loại được; mỗi ca có chương trình
**safe** (phải sạch, và không trap runtime nếu có invocation) và **mutant**:

- mutant tĩnh được tính bắt khi có chẩn đoán đúng mã kỳ vọng trên đúng dòng
  `// BUG`;
- mutant runtime được tính bắt khi plan tạo trap `L0183` với args/fields/result
  cung cấp.

Hash M4 (SHA-256 đầy đủ):

```text
heimdall_l1.py              3924486dd2ad7ad1c71b0ed81ca26e306a3d9ff719717e8eee2675645b414977
run_fixtures.py             0bcc9791f8574eb9982d5b06c70a092fe0c5be85f8cd2c81c6ee5bf50d533aa6
contract_runtime.py         be3e8c462240248c2a179f1182431af66515aa3bcabd38137227a5d0a3bfa791
test_m4.py                  698ee71acb7d1c8a5b0dd52ba5edfb18b2dc173a626a1c3992ff2d83a0cf851a
measure_contract.py         6f6816e1a2484b82715b04bd13e1e5a0f9c8b4b3872366246b7bd911032578d0
m4-contracts.md             f503d23cd0c259db329e9b148bf286518297c3d57d993ca9a758cd57d5b4869f
m4-contracts-spec-delta.md  f572798c7e0f949842c58d6243818f508442e267229f5c8094315c980010d3e0
```

6 ca ngoài mô hình được liệt kê riêng, không giấu vào `D_contract`:

| Ca không phân loại | Lý do |
|---|---|
| `const_method_call_predicate` | gọi const method trong predicate ngoài fragment M4 |
| `length_index_predicate` | `length`/index array/slice ngoài fragment M4 |
| `old_state_predicate` | `old`-state / cặp trạng thái trước-sau ngoài fragment M4 |
| `quantifier_recursive_predicate` | lượng từ/đệ quy/inductive predicate ngoài fragment M4 |
| `nested_call_virtual_dispatch` | lan truyền contract qua call lồng tùy ý / virtual dispatch chưa model |
| `tier1_verified_proof` | nhánh Tier 1 `verified` chưa làm |

### M17.2 Kết quả

```text
D_contract = 19/19 = 1.00 (classified contract bugs; static/borrow=15, runtime=4)
unclassified: 6 (documented separately)
```

| Lớp bug | Ca | Bắt |
|---|---|---|
| `requires-static` | 2 | 2 |
| `requires-call-site` | 2 | 2 |
| `ensures-static` | 1 | 1 |
| `liskov` | 3 | 3 |
| `fragment` | 3 | 3 |
| `o3-boundary` | 2 | 2 |
| `borrow-boundary` | 1 | 1 |
| `ensures-runtime` | 2 | 2 |
| `requires-runtime` | 1 | 1 |
| `invariant-static` | 1 | 1 |
| `invariant-runtime` | 1 | 1 |
| **Tổng** | **19** | **19** |

Fixture contract: 22 file trong `fixtures/contracts/` (8 accept, 14 reject) PASS;
bao gồm static false/call-site, fragment `L0180`, Liskov `L0182`, O3
`unsafe`/`unverified`, biên borrow `L0120`, runtime invariant/method và named
result.

Cổng kèm theo:

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **73/73 PASS** (10 borrow + 13 lifecycle + 28 nll + 22 contracts) |
| `python research/run_fixtures.py --fixtures fixtures/contracts` | **22/22 PASS** |
| `python research/test_m4.py` | **38 tests OK** |
| `python research/test_m3.py` | 42 tests OK |
| `python research/test_m2.py` | 31 tests OK |
| `python research/test_m1a.py` / `test_m1b.py` / `test_m1c.py` | 16 / 15 / 8 tests OK |
| `python research/measure_contract.py` | `D_contract = 19/19 = 1.00` |
| `python research/measure_borrow.py` | `D = 16/16 = 1.00` (M3 không hồi quy) |
| `python research/measure_d.py` | `D = 14/14 = 1.00` (lịch sử M2, không đổi) |
| `python research/measure_s.py` | `clean=7/10 S=0.70` (không hồi quy) |

### M17.3 Ghi chú và cảnh báo

- `D_contract = 1.00` chỉ dùng cho **19 ca contract phân loại được** của M4;
  không phải tuyên bố bắt mọi bug contract/OOP. 6 ca ngoài mô hình ở M17.1 vẫn
  mở và không được báo bừa.
- Fallback M4 (hạ xuống Tier 0 chỉ runtime nếu fragment không phân loại được
  phần lớn contract hợp lệ) **không kích hoạt trên tập M4**, nhưng fragment rất
  hẹp: không const-method call/index/`length`/`old`/lượng từ/đệ quy, không
  string/address/deref/non-scalar. Giới hạn ghi rõ thay vì tuyên bố phủ rộng.
- Chứng tĩnh tối thiểu (hằng, single constant return cho hàm top-level,
  call-site `requires` hằng), không SMT/symbolic/interval/flow-sensitive, không
  chứng minh thân method hay bảo toàn invariant.
- Runtime là boundary evaluator, không phải full interpreter: caller cung cấp
  args/field snapshot/result; thiếu giá trị hoặc chia 0 bị trap xác định nhưng
  module không tự chạy thân hàm.
- Liskov là **ordered syntactic identity** theo tên + arity; chưa so sánh ngữ
  nghĩa mạnh/yếu, chưa xử lý đầy đủ overload/`virtual`/`final`/dispatch. Invariant
  chưa gắn constructor/destructor/dropck. Tier 1 `verified` **chưa làm**.
- Cú pháp M4 là **lab**: Vyn 0.7.0 chưa có contract/invariant gốc; `vyn_front.py`
  không nhận cú pháp lab (chỉ phục hồi lỗi parse), nên M7 phải chốt lại cú pháp
  Vyn và kiểm bằng `vyn_front.py`.
- Contract và borrow là hai trục độc lập: contract không tạo loan/cấp quyền
  mutation, không suppress `L0120`/`L0101`/`L0140`; `unsafe` vẫn kiểm contract;
  `unverified` chỉ suppress B1 `L0120`, không suppress contract.
- Không đổi ABI, không sửa Vyn/Iris: `git status` của `D:\project\Ivy\ivyc`
  (`106d8d2`) và `D:\project\vyn-iris` sạch.
- Hash `heimdall_l1.py` ở M17 là của cây M4; M14-M16 giữ hash lịch sử, không sửa.

### M17.4 Tái lập

```text
python research/measure_contract.py
python research/run_fixtures.py
python research/run_fixtures.py --fixtures fixtures/contracts
python research/test_m4.py
python research/test_m3.py
python research/test_m2.py
python research/test_m1a.py
python research/test_m1b.py
python research/test_m1c.py
python research/measure_borrow.py
python research/measure_d.py
python research/measure_s.py
```

Chi tiết: `research/m4-contracts.md`; delta nháp:
`research/m4-contracts-spec-delta.md`.

### M17.5 Kết luận và bước tiếp

M4 đạt cổng ra, không kích hoạt kill/fallback trên tập phân loại: 22 fixture
contract, contract sai bị bắt tĩnh đúng mã/vị trí hoặc trap runtime xác định,
bảng giao cắt contract × borrow có bằng chứng, `verified` không bị tuyên bố.
Bước tiếp theo **M5** (Python→C++17 reference lowering), **M6** (Lean narrow
spike), **M7** (spec delta cuối + fixture đề xuất + kiểm cú pháp Vyn); M5 có thể
chạy song song.

## M18 v2 — M5 reference lowering C++17, trap runtime, mutation test

- **Ngày**: 2026-12-24
- **Loki**: `c729d7f` + working tree M2/M3/M4/M5 (chưa commit)
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Phạm vi**: reference lowering subset `.loki` đã qua checker M1–M4 sang C++17,
  harness chạy thật, trap runtime bounds/chia-modulo 0 (`L0190`) và
  contract/invariant (`L0183`), mutation test. Không phải backend sản xuất,
  không ABI/MIR/LLVM.

### M18.1 Kết quả đo

| Hạng mục | Kết quả |
|---|---|
| Toolchain | `clang++` qua PATH (`D:\Cpp\Clang\bin\clang++.exe`), `-std=c++17 -O0 -w`; `g++` không có |
| Fixture dương chạy thật | **29/29** (6 borrow, 3 lifecycle, 12 nll, 8 contracts) compile + run exit 0, không trap |
| Fixture âm trước lowering | **44/44** bị checker từ chối với đúng mã (73 − 29) |
| `D_m5` (mutation) | **12/12 = 1.00** (checker = 6, runtime trap = 6) |
| `F_m5` (positive) | **0/29 = 0.00** (29/29 OK) |
| `test_m5.py` | **22 tests OK** (gồm compile/run 29 fixture, 12 mutation) |
| Tổng test M1–M5 | **172 OK** (16+15+8+31+42+38+22) |

Phân loại mutation `D_m5`: dangling 1, double-move 1, use-after-move 1,
wrong-field 2, contract-static 1 (checker `L0140`/`L0101`/`L0120`/`L0181`);
runtime bounds 1, chia 0 1, modulo 0 1 (`L0190`), requires/ensures/invariant 3
(`L0183`). Mọi nửa safe của cặp mutation đều checker-clean và compile/run OK.

### M18.2 Lệnh kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **73/73 PASS** (10 borrow + 13 lifecycle + 28 nll + 22 contracts) |
| `python research/test_m5.py` | **22 tests OK** |
| `python research/measure_lowering.py` | `D_m5 = 12/12 = 1.00`, `F_m5 = 0/29 = 0.00` |
| `python research/test_m4.py` | 38 tests OK |
| `python research/test_m3.py` | 42 tests OK |
| `python research/test_m2.py` | 31 tests OK |
| `python research/test_m1a.py` / `test_m1b.py` / `test_m1c.py` | 16 / 15 / 8 tests OK |
| `python research/measure_contract.py` | `D_contract = 19/19 = 1.00` |
| `python research/measure_borrow.py` | `D = 16/16 = 1.00` |
| `python research/measure_d.py` | `D = 14/14 = 1.00` |
| `python research/measure_s.py` | `clean=7/10 S=0.70` |

### M18.3 Hash công cụ M5

| File | SHA-256 |
|---|---|
| `research/lowering.py` | `9d215efa7456bdcf9fae6091a7dff6adc9e247724bc75bb389c9a6c9eab98fa7` |
| `research/heimdall_l1.py` | `06508d02974b05037aad9d3612abea4984ae25f77546f0ffae8f4a1252cd6a80` |
| `research/test_m5.py` | `063e3d415910ad03ce6c8d8cb75e796e43124da13bbad67e53eaaff090c1e641` |
| `research/measure_lowering.py` | `cee33e04042b933dc44317b5598f01dc961c6640e160d525e84acd37787619e4` |
| `research/run_fixtures.py` | `0bcc9791f8574eb9982d5b06c70a092fe0c5be85f8cd2c81c6ee5bf50d533aa6` (không đổi từ M4) |

### M18.4 Ghi chú và cảnh báo

- Lowering có cổng checker: `lower(src)` từ chối input còn diagnostic; cấu trúc
  ngoài subset raise `UnsupportedFeature`, không bỏ qua im lặng. Parser thay đổi
  nhỏ (lưu params funcptr, giữ token header `for`, không bỏ `const` kiểu trả về
  top-level) không đổi 73 fixture và 150 test M1–M4.
- `unsafe`/`unverified` chỉ là ranh giới phía checker: emit chỉ hạ thân an toàn,
  không sinh từ `unsafe` hay escape hatch thứ ba; contract vẫn được emit.
- Trap runtime in `LOKI-TRAP <code> @ <line>:<col>: <message>` rồi `abort()`.
  `L0190` là mã **lab** cho bounds/chia-modulo 0 của code emit; `L0183` tái dùng
  mã contract/invariant M4. M7 phải chốt mã chính thức và cú pháp cuối.
- **Không có runtime moved-state trap**: move-state do checker M2/M3 quyết định;
  `nll_for_move_ref_before_loop.loki` cố ý move trong vòng lặp và được chấp
  nhận, nên trap runtime sẽ báo giả. Không có runtime borrow/alias check; không
  dynamic dispatch propagation/template/operator overloading; không ABI/MIR/LLVM.
- Harness gọi hàm top-level và method không abstract với đối số mặc định, stub
  hàm extern chưa định nghĩa; method dùng funcptr chưa khởi tạo (`Button.click`)
  vẫn được compile nhưng bỏ lời gọi runtime. `Item`/`save` là placeholder/extern
  tường minh cho fixture-only, không bịa ngữ nghĩa.
- Thiếu compiler: ca runtime bị đánh dấu `SKIP` (không tính là bắt được), `F_m5`
  báo skipped; `test_m5.py` skip nhóm compile/run bằng `skipUnless`.
- Fallback M5 (quay lại M2/M3 nếu cần `unsafe` ngầm) **không kích hoạt**: mọi
  fixture dương đều biểu diễn được bằng C++17 an toàn + prelude trap tường minh.
- Không đổi ABI, không sửa Vyn/Iris: `git status` của `D:\project\Ivy\ivyc`
  (`106d8d2`) và `D:\project\vyn-iris` sạch.

### M18.5 Tái lập

```text
python research/measure_lowering.py
python research/test_m5.py
python research/run_fixtures.py
python research/test_m4.py
python research/test_m3.py
python research/test_m2.py
python research/test_m1a.py
python research/test_m1b.py
python research/test_m1c.py
python research/measure_contract.py
python research/measure_borrow.py
python research/measure_d.py
python research/measure_s.py
```

Chi tiết: `research/m5-lowering.md`; delta nháp:
`research/m5-lowering-spec-delta.md`.

### M18.6 Kết luận và bước tiếp

M5 đạt cổng ra: 29/29 fixture dương biên dịch + chạy đúng với C++17; 44/44
fixture âm bị chặn trước lowering; 12/12 mutation bị bắt bởi checker hoặc trap
runtime xác định; `F = 0/29`; không có `unsafe` ngầm. Bước tiếp theo **M6** (Lean
narrow spike), **M7** (spec delta cuối + fixture đề xuất + kiểm cú pháp Vyn bằng
`vyn_front.py`).

## M19 v2 — M5 gia cố: predicate trap `L0183`, harness funcptr, mutation mở rộng

- **Ngày**: 2026-12-24
- **Loki**: `c729d7f` + working tree M2/M3/M4/M5 (chưa commit; tiếp nối M18)
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Phạm vi**: giữ nguyên M5 reference lowering, bổ sung hai điểm nhất quán:
  arithmetic chia/modulo 0 trong contract predicate trap `L0183` (khớp M4
  `contract_runtime.py`) thay vì `L0190`; harness khởi tạo funcptr field bằng
  stub no-op cùng chữ ký để method như `Button.click` thực sự chạy. Thêm 2 ca
  mutation (`drop_after_move`, `predicate_division_by_zero`) và test tương ứng.

### M19.1 Kết quả đo

| Hạng mục | Kết quả |
|---|---|
| Toolchain | `clang++` qua PATH (`D:\Cpp\Clang\bin\clang++.exe`), `-std=c++17 -O0 -w`; `g++` không có |
| Fixture dương chạy thật | **29/29** (6 borrow, 3 lifecycle, 12 nll, 8 contracts) compile + run exit 0, không trap; `Button.click` đã được gọi thật |
| Fixture âm trước lowering | **44/44** bị checker từ chối với đúng mã (73 − 29) |
| `D_m5` (mutation) | **14/14 = 1.00** (checker = 7, runtime trap = 7) |
| `F_m5` (positive) | **0/29 = 0.00** (29/29 OK) |
| `test_m5.py` | **23 tests OK** (thêm test predicate trap code và harness funcptr stub) |
| Tổng test M1–M5 | **173 OK** (16+15+8+31+42+38+23) |

Phân loại mutation `D_m5`: dangling 1, double-move 1, use-after-move 1,
wrong-field 2, drop-error 1, contract-static 1 (checker
`L0140`/`L0101`/`L0120`/`L0181`); runtime bounds 1, chia 0 1, modulo 0 1
(`L0190`), predicate chia 0 1, requires/ensures/invariant 3 (`L0183`). Mọi nửa
safe của cặp mutation đều checker-clean và compile/run OK.

### M19.2 Lệnh kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **73/73 PASS** (10 borrow + 13 lifecycle + 28 nll + 22 contracts) |
| `python research/test_m5.py` | **23 tests OK** |
| `python research/measure_lowering.py` | `D_m5 = 14/14 = 1.00`, `F_m5 = 0/29 = 0.00` |
| `python research/test_m4.py` | 38 tests OK |
| `python research/test_m3.py` | 42 tests OK |
| `python research/test_m2.py` | 31 tests OK |
| `python research/test_m1a.py` / `test_m1b.py` / `test_m1c.py` | 16 / 15 / 8 tests OK |
| `python research/measure_contract.py` | `D_contract = 19/19 = 1.00` |
| `python research/measure_borrow.py` | `D = 16/16 = 1.00` |
| `python research/measure_d.py` | `D = 14/14 = 1.00` |
| `python research/measure_s.py` | `clean=7/10 S=0.70` |

### M19.3 Hash công cụ M5

| File | SHA-256 |
|---|---|
| `research/lowering.py` | `d34af77976502840d20eeb1e8581162ab3b94940a8d3ec0599d56bf0baa747c4` |
| `research/heimdall_l1.py` | `06508d02974b05037aad9d3612abea4984ae25f77546f0ffae8f4a1252cd6a80` (không đổi từ M18) |
| `research/test_m5.py` | `75e2a4723ca2347a42afb493bd1d0295ebbac42c688fabd0ffeaf0d451b38e66` |
| `research/measure_lowering.py` | `f81d8a54c4cc8ebc06fc7351d64292d078a81947ec2f50b07a144b0d344f8029` |
| `research/run_fixtures.py` | `0bcc9791f8574eb9982d5b06c70a092fe0c5be85f8cd2c81c6ee5bf50d533aa6` (không đổi từ M4) |

### M19.4 Ghi chú và cảnh báo

- `loki::div`/`loki::mod` nhận thêm tham số `code` tuỳ chọn (mặc định
  `"L0190"`); emit trong contract predicate truyền `"L0183"` để message/code
  khớp M4 `contract_runtime.py`. Chia/modulo 0 trong thân hàm vẫn `L0190`.
- Harness sinh stub no-op cùng chữ ký cho mọi funcptr field của struct không
  abstract, gán trước khi gọi method; `callback_this.loki` giờ chạy cả
  `Button.click`. Ngoại lệ duy nhất: funcptr trả về tham chiếu (không sinh được
  giá trị trả về an toàn) vẫn compile/type-check nhưng bỏ lời gọi runtime.
- Không đổi kết quả M1–M4, không đổi 73 fixture; không thêm runtime
  moved-state/borrow trap; không dynamic dispatch/template/operator
  overloading; không ABI/MIR/LLVM.
- `METRICS.md` giữ CRLF; mục M18 vẫn là bản ghi lịch sử trước gia cố M19.

### M19.5 Tái lập

```text
python research/measure_lowering.py
python research/test_m5.py
python research/run_fixtures.py
python research/test_m4.py
python research/test_m3.py
python research/test_m2.py
python research/test_m1a.py
python research/test_m1b.py
python research/test_m1c.py
python research/measure_contract.py
python research/measure_borrow.py
python research/measure_d.py
python research/measure_s.py
```

Chi tiết: `research/m5-lowering.md`; delta nháp:
`research/m5-lowering-spec-delta.md`.

### M19.6 Kết luận và bước tiếp

M5 vẫn đạt cổng ra sau gia cố: 29/29 fixture dương biên dịch + chạy đúng với
C++17 (gồm method dùng funcptr), 44/44 fixture âm bị chặn trước lowering,
14/14 mutation bị bắt bởi checker hoặc trap runtime xác định đúng mã, `F = 0/29`;
không có `unsafe` ngầm. Bước tiếp theo **M6** (Lean narrow spike), **M7** (spec
delta cuối + fixture đề xuất + kiểm cú pháp Vyn bằng `vyn_front.py`).

## M20 v2 — M6 Lean narrow spike: drop elaboration / drop flags

- **Ngày**: 2026-12-24
- **Loki**: `c729d7f` + working tree M2–M6 (chưa commit; tiếp nối M19)
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Phạm vi**: **một** luật hẹp của M2 — drop elaboration/drop flag — model và
  chứng minh trong Lean 4 core (không mathlib). Không phải chứng minh toàn bộ
  mô hình an toàn Loki/Vyn hay lowering M5.

### M20.1 Kết quả đo

| Hạng mục | Kết quả |
|---|---|
| Lean toolchain | Lean 4.37.1 (`lean --version`, x86_64-w64-windows-gnu), core; `lean` qua elan trên PATH |
| File model | `lean/M6DropElaboration.lean`, **491 dòng** (giới hạn ~2.000) |
| Biên dịch | `lean lean/M6DropElaboration.lean` **exit 0**, không lỗi, không `sorry`, không khai báo `axiom` mới |
| Axiom của định lý chính | `propext`, `Classical.choice`, `Quot.sound`; **không có `sorryAx`** |
| Định lý bảo toàn chính | `dropElaboration_sound` (abstract-sound + epilogue `avail=false` + conditional drop safety + moved-or-dropped exactly once); bổ trợ `checked_run_sound`, `dropPlan_matches_avail`, `epilogue_drop_safe`, `epilogue_balanced`, `epilogue_accounts_exactly_once`, `run_balanced` |
| Ví dụ M2 | `ite (move 0) skip` → place 0 `maybeInit` (`maybe` drop); chuỗi cả hai nhánh move 0 rồi move 1 → `knownUninit` cho cả hai (`none` drop), còn lại `knownInit` (`always`) |
| `not modeled` | `lean/README.md` mục "Explicitly not modeled": loop/CFG, tái khởi tạo sau move, partial move field/index, borrow/NLL/lifetime, scope lồng nhau/thứ tự drop, destructor/ABI/trap, `unsafe`/`unverified`, pin/relocation/`T&&`, contracts, OOP/generic/call, Vyn parser/HIR/CFG, lowering M5, toàn bộ mô hình an toàn |
| `test_m6.py` | **7 tests OK** (files, line budget, no `sorry`/new `axiom`, theorem names, not-modeled list, M2 branch examples, Lean compile + axioms) |
| Tổng test M1–M6 | **180 OK** (173 M1–M5 + 7 M6) |
| Không hồi quy | 73/73 fixture; M1–M5 tests và `D`/`F` giữ nguyên |

### M20.2 Lệnh kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `lean lean/M6DropElaboration.lean` | exit 0; in 3 dòng `#print axioms`, không `sorryAx` |
| `python research/test_m6.py` | **7/7 OK** |
| `python research/run_fixtures.py` | **73/73 PASS** |
| `python research/test_m5.py` | 23 OK |
| `python research/test_m4.py` | 38 OK |
| `python research/test_m3.py` | 42 OK |
| `python research/test_m2.py` | 31 OK |
| `python research/test_m1a.py` / `test_m1b.py` / `test_m1c.py` | 16 / 15 / 8 OK |
| `python research/measure_lowering.py` | `D_m5 = 14/14 = 1.00`, `F_m5 = 0/29 = 0.00` |
| `python research/measure_contract.py` | `D_contract = 19/19 = 1.00` |
| `python research/measure_borrow.py` | `D = 16/16 = 1.00` |
| `python research/measure_d.py` | `D = 14/14 = 1.00` |
| `python research/measure_s.py` | `clean=7/10 S=0.70` |

### M20.3 Hash công cụ M6

| File | SHA-256 |
|---|---|
| `lean/M6DropElaboration.lean` | `b7d9ab96a42316db3a96b1ff4b8e7a897e581e76cfedcf7de7ae0c0cb1141678` |
| `lean/README.md` | `28259ec099e0e2eb7b88341c4827e28b0279889e366f2ae128ff0e4697ab55f7` |
| `research/test_m6.py` | `482a00891fe649b52c3dcd78a726c6a3dad02e1397b75d4479b2a94e21774096` |
| `research/m6-lean-spike.md` | `7462d066f777c49545bcc956bb07ad1840af3c36383236e81341da463256ab6f` |
| `research/lowering.py` | `d34af77976502840d20eeb1e8581162ab3b94940a8d3ec0599d56bf0baa747c4` (không đổi từ M19) |
| `research/heimdall_l1.py` | `06508d02974b05037aad9d3612abea4984ae25f77546f0ffae8f4a1252cd6a80` (không đổi từ M19) |

### M20.4 Ghi chú và cảnh báo

- Đây là **narrow spike**: place là biến độc lập (không place path/field/index),
  không loop/back-edge, không thứ tự drop giữa nhiều biến, không destructor ABI.
  Định lý không được dùng để tuyên bố toàn bộ mô hình an toàn Loki/Vyn.
- Axiom `Classical.choice`/`Quot.sound` xuất hiện do hạ tầng chứng minh của Lean
  core, không phải giả định thêm của model; `epilogue_drop_safe` chỉ phụ thuộc
  `propext`. Không có `sorryAx`.
- Vẫn giữ các quyết định M2–M5: không thêm runtime moved-state/borrow trap,
  không `unsafe` ngầm, không sửa Vyn/Iris.
- `METRICS.md` giữ CRLF; M19 vẫn là bản ghi lịch sử M5.

### M20.5 Tái lập

```text
lean lean/M6DropElaboration.lean
python research/test_m6.py
python research/run_fixtures.py
python research/test_m5.py
python research/test_m4.py
python research/test_m3.py
python research/test_m2.py
python research/test_m1a.py
python research/test_m1b.py
python research/test_m1c.py
python research/measure_lowering.py
python research/measure_contract.py
python research/measure_borrow.py
python research/measure_d.py
python research/measure_s.py
```

Chi tiết: `research/m6-lean-spike.md`, `lean/README.md`.

### M20.6 Kết luận và bước tiếp

M6 đạt cổng ra của PLAN §5: chọn một luật hẹp (drop elaboration/drop flag),
model trong Lean 4 core 491 dòng ≤ ~2.000, chứng minh định lý bảo toàn
`dropElaboration_sound` không `sorry`, và ghi đầy đủ danh sách `not modeled`.
Bước tiếp theo **M7**: hoàn thiện `SPEC-DELTA.md`, fixture đề xuất, kiểm cú
pháp Vyn bằng `research/vyn_front.py`.

## M21 v2 — M7: chốt `SPEC-DELTA.md`, fixture đề xuất, issue và báo cáo v2 (2026-12-25)

### M21.1 Phạm vi và định nghĩa

M7 là cổng ra cuối của PLAN v2: delta bằng cú pháp Vyn 0.7 (kèm thuộc tính đề
xuất `[[vyn::...]]`), fixture đề xuất trong Loki, kiểm cú pháp bằng
`research/vyn_front.py` (chỉ đọc), hoàn thiện `issues/`, và báo cáo
`research/safe-oop-report.md`. Loki **không** sửa `D:\project\Ivy\ivyc`,
**không** ghi vào `selfhost/corpus/`, **không** sửa golden, và **không**
build/chạy Vyn 0.7.0 thật.

### M21.2 Kết quả

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| Delta ID cuối | **28** (M1 4, M2 7, M3 5, M4 7, M5 5; M6 không thêm delta ID) | `SPEC-DELTA.md` |
| Fence ```vyn trong spec | **57** (56 cặp + ví dụ hợp lệ thứ hai của D-M4-1); parse **0 recovered** | `research/test_m7.py`, `research/vyn_front.py` |
| Fixture đề xuất | **56** `.vyn` (28 cặp ok/bad) + `manifest.tsv` 56 dòng, đúng 6 cột | `fixtures/proposed-upstream/` |
| `syntax_status` | `native` 28, `proposed-attr` 16, `proposed-builtin` 2, `lowering` 10 | `manifest.tsv` + header |
| `stage` | `checker` 48, `runtime` 6, `lowering` 2 | header fixture |
| Cổng cú pháp Vyn 0.7 | **39/51 clean** (27/37 `selfhost/`, 12/14 `std/`), 258 recovered | `python research/vyn_front.py --up D:\project\Ivy\ivyc` |
| Cổng cú pháp trước sửa M7 | 35/51 clean, 307 recovered | M7 parser delta; không sửa upstream |
| Test M7 | **10 OK** | `python research/test_m7.py` |
| Tổng test M1–M7 | **190 OK** (16+15+8+31+42+38+23+7+10) | M1a–M7 |
| Fixture `.loki` | 73/73 PASS (không hồi quy) | `python research/run_fixtures.py` |
| `S` | 7/10 = 0.70 (không hồi quy) | `python research/measure_s.py` |
| `D` lifecycle | 14/14 = 1.00 (không hồi quy) | `python research/measure_d.py` |
| `D` borrow/lifetime | 16/16 = 1.00 (không hồi quy) | `python research/measure_borrow.py` |
| `D_contract` | 19/19 = 1.00 (không hồi quy) | `python research/measure_contract.py` |
| `D_m5` / `F_m5` | 14/14 = 1.00 / 0/29 = 0.00 (không hồi quy) | `python research/measure_lowering.py` |
| Lean M6 | 491 dòng, `dropElaboration_sound`, không `sorryAx` | `lean/M6DropElaboration.lean` |

Các ca `runtime`/`lowering` phải được harness thượng nguồn kích hoạt:
`D-M4-4_bad.vyn` → `L0183`, `D-M5-2_bad.vyn` → `L0190` (bounds),
`D-M5-3_bad.vyn` → `L0190` (chia 0), `D-M5-5_bad.vyn` → `UnsupportedFeature`.
Loki **chưa** chạy các fixture này trên Vyn 0.7.0 thật; đây chỉ là kiểm cú
pháp và chỉ mục.

### M21.3 Quyết định `L0190`

`L0190` được chốt là **mã trap runtime chính thức của code emit** cho bounds
(`loki::at`) và chia/modulo 0 trong thân hàm (`loki::div`/`loki::mod`), định
dạng `LOKI-TRAP L0190 @ line:col: message` rồi `std::abort()`. `L0183` giữ
nghĩa trap tại biên contract/invariant (kể cả chia/modulo 0 trong predicate).
Không mã nào là chẩn đoán tĩnh của checker và không mã nào bị `unverified`
suppress. Quyết định ghi tại `SPEC-DELTA.md` §1, đồng bộ `DESIGN.md` §8.2.

### M21.4 Ghi chú và cảnh báo

- Mọi số M7 là kiểm **tĩnh, chỉ đọc** bằng `vyn_front.py` của Loki; không phải
  kết quả build/chạy Vyn 0.7.0. Không tuyên bố upstream đã chấp nhận delta hay
  fixture.
- `39/51` là số file đọc được của front-end Loki, không phải tỉ lệ compile Vyn.
- Golden upstream, parser whitelist, diagnostics thật và ABI/Iris chưa được đo
  lại. Các danh sách "chưa đo được / not modeled" trong
  `research/safe-oop-report.md` §6, `SPEC-DELTA.md` §8–§9 và `lean/README.md`
  vẫn là một phần bắt buộc của giao nộp.
- Không thay đổi số lịch sử M14–M20; `METRICS.md` giữ CRLF.
- M7 nằm trong working tree **chưa commit** trên HEAD `c729d7f` (cùng M2–M6);
  số liệu M2–M7 gắn với revision này và hash dụng cụ dưới đây.

### M21.5 Hash dụng cụ và artefact M7 (SHA-256)

| File | SHA-256 |
|---|---|
| `research/vyn_front.py` | `922fae5b028717872e4628ffb95928e58b85974765a5bfd4be00fd6e8ce12293` |
| `research/test_m7.py` | `117cf932e25f08bb015596a257a8b7fb21232ea7f4ce033fc5c94faf7f6ed9e8` |
| `SPEC-DELTA.md` | `8bc90d63fd3ff6dea4aa32f2db5c723fbccc3d9b92fc68e4da1fb58dc63acea8` |
| `fixtures/proposed-upstream/manifest.tsv` | `f273a148faf0772854cd3cd7fa0ed22fb42adb076edf36a7b1442103aef92ccb` |
| `fixtures/proposed-upstream/README.md` | `c3344dfc4206c6867ca80de2e39400fe080ab2c2464a8888c57d39314ca3b621` |
| `issues/0003-spec-delta-fixtures-proposal.md` | `0e888a433d5010444c851a21441df95919646b60ba20cf91d70cd9e9dc45a274` |
| `issues/README.md` | `63bb08d725b03d04efec8009c17324f7f10904a15b465d6c62581a41d5635c50` |
| `research/safe-oop-report.md` | `b015ae42931186bb3360ced6d0df4daa08afdedc6f79115ee11b07cc056472bf` |
| `research/heimdall_l1.py` | `06508d02974b05037aad9d3612abea4984ae25f77546f0ffae8f4a1252cd6a80` |
| `research/lowering.py` | `d34af77976502840d20eeb1e8581162ab3b94940a8d3ec0599d56bf0baa747c4` |
| `research/contract_runtime.py` | `be3e8c462240248c2a179f1182431af66515aa3bcabd38137227a5d0a3bfa791` |
| `research/run_fixtures.py` | `0bcc9791f8574eb9982d5b06c70a092fe0c5be85f8cd2c81c6ee5bf50d533aa6` |
| `research/measure_s.py` | `e85d8ec9ea742a21d2036e0020b1bda522fc9b31492e03b1152620f02732625e` |
| `research/measure_d.py` | `cebae19ccb6eaf22cbbfed23e4302e8206ccd1f9da68506a21b6b15faeeda12a` |
| `research/measure_borrow.py` | `acf4688ad98c81d9588de924e9314a1d18a369ce02f59124de86d3b8f4ed7f61` |
| `research/measure_contract.py` | `6f6816e1a2484b82715b04bd13e1e5a0f9c8b4b3872366246b7bd911032578d0` |
| `research/measure_lowering.py` | `f81d8a54c4cc8ebc06fc7351d64292d078a81947ec2f50b07a144b0d344f8029` |
| `research/test_m6.py` | `482a00891fe649b52c3dcd78a726c6a3dad02e1397b75d4479b2a94e21774096` |
| `lean/M6DropElaboration.lean` | `b7d9ab96a42316db3a96b1ff4b8e7a897e581e76cfedcf7de7ae0c0cb1141678` |

### M21.6 Tái lập

```text
python research/test_m7.py
python research/vyn_front.py --up D:\project\Ivy\ivyc
python research/run_fixtures.py
python research/test_m1a.py
python research/test_m1b.py
python research/test_m1c.py
python research/test_m2.py
python research/test_m3.py
python research/test_m4.py
python research/test_m5.py
python research/test_m6.py
python research/measure_s.py
python research/measure_d.py
python research/measure_borrow.py
python research/measure_contract.py
python research/measure_lowering.py
lean lean/M6DropElaboration.lean
git diff --check
```

Chi tiết: `SPEC-DELTA.md`, `fixtures/proposed-upstream/README.md`,
`issues/0003-spec-delta-fixtures-proposal.md`, `research/safe-oop-report.md`.

### M21.7 Kết luận

M7 đạt cổng ra của PLAN §5: delta + 56 fixture tương ứng + hướng dẫn đặt +
issue nháp + báo cáo v2; mọi fence ```vyn và fixture parse sạch bằng
`vyn_front.py`; danh sách "chưa đo được" bắt buộc có mặt; `L0190` được chốt.
Không có thay đổi nào ở cây Vyn hoặc Iris. Chương trình M0–M7 hoàn tất ở
working tree chưa commit.

## M22 — Bản làm sạch gửi lại Vyn sau phản hồi 2026-12-25

### M22.1 Thay đổi

- M0–M7 đã commit/push trong `bddb08a`; M21 v2 giữ nguyên các câu lịch sử
  ghi working tree trước commit, không sửa số M14–M21.
- Issue 0003: sửa mô tả runtime/lowering thành đúng **4 reject rows** (3
  `runtime`: `D-M4-4_bad.vyn` → `L0183`, `D-M5-2_bad.vyn` → `L0190`,
  `D-M5-3_bad.vyn` → `L0190`; 1 `lowering`: `D-M5-5_bad.vyn` →
  `UnsupportedFeature`), đổi tiêu đề đoạn thành “The `runtime`/`lowering`
  rows…”, cập nhật bước 5 (0001 đã xử lý thượng nguồn, chỉ giữ 0002).
- `SPEC-DELTA.md` và `research/safe-oop-report.md`: thay tham chiếu
  `c729d7f + working tree M2–M7 (chưa commit)` bằng `bddb08a` (M1 lịch sử
  vẫn giữ `c729d7f`); ghi baseline Vyn `c2914b2` cho phần kiểm lại issue 0001.
- `README.md`, `EXTENSION.md`, `PLAN.md`: ghi rõ **44/44 file, 0 recovered**
  là số lịch sử tại `vynlang/vyn@a1fac03` (2026-12-04); trên baseline Vyn
  0.7.0 / Olympia `106d8d2`, M7 đo **39/51 clean, 258 recovered** (27/37
  `selfhost/`, 12/14 `std/`).
- Issue 0001: thượng nguồn đã sửa tại `vynlang/vyn` commit
  `c2914b2820a94d739088d110321a7e4b5aa04c56` (`c2914b2`, 2026-12-25, chỉ
  `spec/ownership.md`). Loki kiểm lại toàn bộ bảng issue 0001 và các tham
  chiếu Vyn bổ sung (entry gate, thứ tự `for` increment, pool stride,
  `parsing/parser.vyn`) trên checkout `c2914b2`: không còn tham chiếu lệch.
- Issue 0002: thượng nguồn xác nhận tại `c2914b2` (`mir_builder.vyn:2822`,
  `:3148`; nhánh audit `:2827`, `:3153`); chưa quyết đóng lỗ hay chỉ tài
  liệu hoá, chưa sửa mã.
- Bổ sung bộ giải thích tương tác `research/interactive/` (8 file: hub + 5
  kịch bản + `viz.css` + `viz.js`); đây là mô phỏng lab, không phải Vyn 0.7.0
  thật và không thay đổi proposal.
- Không sửa `D:\project\Ivy\ivyc`, `D:\project\vyn-iris`, không ghi vào
  `selfhost/corpus/`, không sửa golden. 56 fixture đề xuất vẫn **chưa chạy
  trên Vyn 0.7.0 thật**.

### M22.2 Kiểm chứng

| Kiểm tra | Kết quả | Ghi chú |
|---|---|---|
| `python research/test_m7.py` | **10/10 OK** | Chạy lại sau bản làm sạch 2026-12-25 |
| `python research/run_fixtures.py` | **73/73 PASS** | Fixture lab M1–M4 |
| `python research/vyn_front.py --up D:\project\Ivy\ivyc` | **39/51 clean** (27/37 `selfhost/`, 12/14 `std/`), **258 recovered** | Checkout Vyn `c2914b2`; front-end Loki chỉ đọc |
| Kiểm lại issue 0001 trên `c2914b2` | Không còn lệch | Đối chiếu line refs với mã nguồn `selfhost/` |
| Bộ `research/interactive/` | Đã kiểm tĩnh + Chrome headless | Không sửa nội dung kịch bản sau lần kiểm |

### M22.3 Hash bản làm sạch (SHA-256)

| File | SHA-256 |
|---|---|
| `HANDOFF-VYN.md` | `6bf18a9f4b2ccaa95378224342f86b36a1ef35d40ff494ae7c32e5fa04d2cc6f` |
| `SPEC-DELTA.md` | `7b151b32edb32b1796321bd7b5a3b5b9b0b32d463f1293a6a195ae49342bc3c0` |
| `README.md` | `90572621f5d0c7345a2119f7ae6960a94b0ac49cfcb4ca31e39070b0b7d9b7e8` |
| `EXTENSION.md` | `063cc5ef02236b20f470dab543bf36ea1331701d7c1ae1aa837a712c018e8958` |
| `PLAN.md` | `ed7ca8886909357639a552d02b02fb484029c985356d2b940ece55ffda5103e1` |
| `research/safe-oop-report.md` | `5146e36937b1af4f483ba35f084c1c91ec1a21f384a5b4667bd3a73091b579e7` |
| `issues/README.md` | `13dec92fb057fe26a99ba4fea867a191a4e2443831f6b72396da02e485374884` |
| `issues/0001-ownership-spec-line-refs.md` | `66f296d2e071ea198a7b4648b97d15d36d753ff6d4c66ba44e51df6a41daa985` |
| `issues/0002-unsafe-c1-move-guard.md` | `dee3ed769d440de0a113332959a842e129f3ea9f2047f9eb05a067803d0f2fd0` |
| `issues/0003-spec-delta-fixtures-proposal.md` | `62b771dcb700e39acbc0f33691fc888d5cc46d9b3986dd72c9bf7e59ce565c79` |
| `research/interactive/viz.css` | `96028caf4f9ba385eef22b1f9d6ae3d94e432a716624427056c40e60ef4da984` |
| `research/interactive/viz.js` | `e760f887b9c28da4743b7fd794b97d4bc69657c5aaa40552bfb167c60806d6b4` |
| `research/interactive/index.html` | `aae0c4608825265827642e1bbd3845d85bdc457221c75a42fd10ac690ad9a92d` |
| `research/interactive/lifecycle.html` | `b52c81c9312fa0b85fc1f14a853b7ac40a7e832015008588d8719e0bf2cb7e27` |
| `research/interactive/borrow.html` | `e647f86ed1ce00d0aaba53559bad8cf1e98d1866d6110589080c6d74b11bef4b` |
| `research/interactive/nll.html` | `be1f13ea87de2e9c072127b19d5cea1c23e0b9f66f183c219b51880efd46b3b7` |
| `research/interactive/contracts.html` | `f5fcd798783e04d7c17476987eb846b18b457e21827740b4be4655fad055a016` |
| `research/interactive/lowering.html` | `d45b658570d5da8f4a150d3ca42518c67e6e073cebfa9aad516bb7f99f197d9a` |

Các artifact không đổi giữ hash ở M21.5 (gồm `fixtures/proposed-upstream/manifest.tsv`
`f273a148…`, `fixtures/proposed-upstream/README.md` `c3344dfc…`,
`research/vyn_front.py` `922fae5b…`, `research/test_m7.py` `117cf932…`).

### M22.4 Trạng thái Git

M0–M7 đã ở `bddb08a` / `origin/main`. Bản làm sạch M22 đã commit/push lên
`vynlang/Loki` trong `b48a27d` (commit kế tiếp chỉ cập nhật trạng thái Git trong
`HANDOFF-VYN.md`/`METRICS.md`, kèm hash `HANDOFF-VYN.md` đã cập nhật). Riêng
`research/interactive/` được để lại **chưa commit/push** theo yêu cầu người dùng;
hash của bộ file đó vẫn ghi ở M22.3 cho bản local hiện tại.

## M23 — Bàn giao cuối (2026-12-26): đóng băng 56 fixture, đóng issue 0002, báo cáo cuối

### M23.1 Thay đổi

- **Vyn 0.7.1**: Vyn mở nhánh `0.7.1` từ `c2914b2`; tag `0.7.0` = `3cb3c78`
  giữ nguyên, chỉ đọc. Vyn chốt issue 0002 theo **phương án A**: MIR move guard
  C1 chạy cả trong `unsafe` trên `0.7.1` — `493eac2` (bỏ bypass
  `unsafe_depth_ == 0`/audit-only ở `ex_ident` và `ex_call`), `4f45937`
  (pin cả `unverified` lẫn `unsafe` trong
  `selfhost/corpus/mir/lifetime/o3_move_c1_rejected.vyn` + golden), docs
  `14f7020`. Loki kiểm read-only tại `14f7020` ngày 2026-12-26: đúng như mô tả.
- **Trạng thái issue cuối**: 0001 resolved upstream (`c2914b2`, verified
  2026-12-25); 0002 resolved upstream trên `0.7.1` (verified 2026-12-26);
  0003 acknowledged + đóng băng để Vyn chạy trên `0.7.1` sau I4/I5. **Không
  còn issue nào đang mở.** Không mở finding/issue mới sau báo cáo này.
- **Đóng băng gói fixture**: `manifest.tsv` và 56 fixture không đổi byte so với
  `bddb08a`; thêm `fixtures/proposed-upstream/FREEZE.sha256` (58 dòng checksum
  kiểu `sha256sum -c`: manifest + README + 56 `.vyn`). Manifest SHA-256
  `f273a148faf0772854cd3cd7fa0ed22fb42adb076edf36a7b1442103aef92ccb`;
  aggregate 56 fixture SHA-256
  `47719a94f969da9badf9c11122d237164e5714989c5034e90d6db5fc206f47d5`;
  `FREEZE.sha256` SHA-256
  `bfd442eacb33daf7cc6bc549847e83f6da2b2809a9f3c23810f72701f2aa7041`.
- **Báo cáo cuối**: thêm `FINAL-REPORT.md` (trạng thái cuối, checksum, số liệu,
  giới hạn đã biết, mục "Để sau", cam kết đóng băng và tạm dừng đề xuất mới tới
  khi Vyn phát hành `0.7.1`).
- Cập nhật `HANDOFF-VYN.md`, `README.md`, `issues/README.md`,
  `issues/0002-unsafe-c1-move-guard.md`,
  `issues/0003-spec-delta-fixtures-proposal.md`, `research/safe-oop-report.md`.
- Không sửa `D:\project\Ivy\ivyc`, `D:\project\vyn-iris`, không ghi vào
  `selfhost/corpus/`, không sửa golden.
- `research/interactive/` vẫn **chưa commit/push** (để lại theo yêu cầu người
  dùng); không nằm trong gói bàn giao.
- M22.3 là snapshot hash ngày 2026-12-25; hash hiện tại của các file đã cập
  nhật/ thêm mới ghi ở M23.3.

### M23.2 Kiểm chứng

| Kiểm tra | Kết quả | Ghi chú |
|---|---|---|
| `python research/test_m7.py` | **10/10 OK** | Chạy lại 2026-12-26 sau cập nhật |
| `python research/run_fixtures.py` | **73/73 PASS** | Fixture lab M1–M4 |
| `python research/vyn_front.py --up D:\project\Ivy\ivyc` | **39/51 clean** (27/37 `selfhost/`, 12/14 `std/`), **258 recovered** | Checkout Vyn `0.7.1` (`14f7020`), không đổi so với baseline `106d8d2`; front-end Loki chỉ đọc |
| `FREEZE.sha256` | **58/58 khớp** | Kiểm bằng Python trên manifest + README + 56 `.vyn` |
| Issue 0002 trên Vyn `0.7.1` | Resolved (phương án A) | `493eac2` bỏ bypass ở `ex_ident`/`ex_call`; `4f45937` pin cả `unverified` + `unsafe` trong `o3_move_c1_rejected.vyn` + golden; `14f7020` docs |

### M23.3 Checksum gói đóng băng và file cập nhật (SHA-256)

| File | SHA-256 |
|---|---|
| `fixtures/proposed-upstream/manifest.tsv` | `f273a148faf0772854cd3cd7fa0ed22fb42adb076edf36a7b1442103aef92ccb` |
| `fixtures/proposed-upstream/README.md` | `c3344dfc4206c6867ca80de2e39400fe080ab2c2464a8888c57d39314ca3b621` |
| `fixtures/proposed-upstream/FREEZE.sha256` | `bfd442eacb33daf7cc6bc549847e83f6da2b2809a9f3c23810f72701f2aa7041` |
| 56 fixture `.vyn` (aggregate) | `47719a94f969da9badf9c11122d237164e5714989c5034e90d6db5fc206f47d5` |
| `FINAL-REPORT.md` | `b01471f8aa58e639120ab4d7a11112f513742fa2c435956ff210587b79fb5735` |
| `HANDOFF-VYN.md` | `ffd89afbb33ee9f285c2c219ca347714580c0ebdf0ab87770be123dfde08006a` |
| `README.md` | `431db3f061dac77ea5a269566d4aba7fbfe11ad856385dab6f02b3b463aa1246` |
| `issues/README.md` | `6f82c3c1f33b63fb1218dff160709640b6ef48152a8d0338a3f80874b2bd7323` |
| `issues/0002-unsafe-c1-move-guard.md` | `80d79f655dc0895e5bb661cbb5474ad8517f876222d36cdcf9c9d20b85090ff7` |
| `issues/0003-spec-delta-fixtures-proposal.md` | `175dc8abc8784ab20b9ba1966732d60aa5083caa2cb829faccfc88f41f402433` |
| `research/safe-oop-report.md` | `7af7e5322d2d9e67b4e8dc61e9ce07d3fee1b8259cc8bfac1bbc8d1f23264e0f` |

Aggregate 56 fixture: sort theo tên file, hash lần lượt `tên` + NUL + `nội dung
file` + NUL. M22.3 vẫn là snapshot lịch sử ngày 2026-12-25; bảng trên là hash
hiện tại sau bàn giao cuối.

### M23.4 Trạng thái Git

M0–M7: `bddb08a`; làm sạch 2026-12-25: `b48a27d`, `0297eb1`; bàn giao cuối
2026-12-26: `c2577d6ed899db3711434ead906470bd326eb412` (`c2577d6`, commit nội dung)
đã push lên `vynlang/Loki` `origin/main`; commit kế tiếp chỉ cập nhật trạng thái
Git + hash tài liệu trong `HANDOFF-VYN.md`/`FINAL-REPORT.md`/`METRICS.md`.
`research/interactive/` để lại **chưa commit/push** theo yêu cầu người dùng.
