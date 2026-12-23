# Nghiên cứu Safe C / Safe C++ — và vì sao Vyn không quay lại con đường đó

- **Ngày**: 2026-12-23
- **Phạm vi**: đọc tài liệu công khai của `safe-c-project/safe-c` (alpha), đối chiếu với
  Vyn **0.7.0 (Olympia)** và README/history của Vyn.
- **Tính chất**: ghi chú tham khảo. Không phải đề xuất quay lại "safe subset of C++".

> **Đính chính so với bản thảo trước.** Bản thảo trước xếp "owner/view", "invalidate
> container", "lifetimebound" như *thứ Vyn vay từ Safe C*. Điều đó dễ đọc thành
> "Vyn làm giống Safe C" — tức quay lại con đường mà Vyn **đã bỏ**. Tài liệu này tách
> hai chuyện:
>
> 1. **Con đường** Safe C chọn — một tập con kiểm được của C++20/C hiện hữu, thêm
>    annotation tại chỗ, chạy cạnh compiler cũ — **Vyn không đi**.
> 2. **Kinh nghiệm luật** Safe C đã đo được (luật nào, bảng từ chối, chứng minh Lean
>    theo từng luật) — thứ Vyn 0.7 có thể **tham khảo** khi viết đặc tả và tài liệu
>    của chính nó, vì Vyn giờ là ngôn ngữ độc lập tự định nghĩa luật.
>
> Nói cách khác: vay *bài học luật* không phải vay *đường lối ngôn ngữ*.

---

## 0. Tuyên bố của đội Loki và Vyn

> **Vyn không làm subset an toàn như Safe C.** Đó là con đường đã đi và đã từ bỏ,
> vì nhiều lý do. Ivy/Vyn sẽ không quay lại làm việc sửa C++ — vốn rất phức tạp.
>
> Làm an toàn C++ từ gốc, hay từ trình biên dịch, là **không thể** nếu không ép người
> dùng. C++ đã quá lớn, quá phức tạp, tích tụ qua nhiều năm; làm an toàn nó mà cố
> giữ nhiều tính năng như vậy là gần như không thể. Nó đã đủ lớn để **dừng vá** rồi.

Vì Vyn là ngôn ngữ độc lập, nó tự định nghĩa luật — thứ C++ không thể làm mà không
phá code hợp lệ. Ví dụ cụ thể:

- **`lifetime<$a, $b>`**: Vyn tự thêm cú pháp nhãn sống cho chữ ký hàm, thứ C++ không
  có chỗ đặt nếu vẫn phải tương thích ISO.
- **Không cho `switch` rơi ngầm** — một case không rỗng là lỗi nếu không kết thúc
  tường minh bằng `break`, `return`, `continue`, hoặc `nextcase`:

```vyn
// Standard switch: mỗi case phải kết thúc tường minh
switch (value) {
    case 1: {
        io::print("One");
        break;
    }
    case 2: {
        io::print("Two");
        break;
    }
    default: {
        io::print("Other");
        break;
    }
}

// Fallthrough chỉ khi viết rõ: nextcase (tới case kế) / nextcase <label>
switch (i) {
    case 1:
        doSomething();
        nextcase; // nhảy tới case 2
    case 2:
        doSomethingElse();
        break;
    default:
        break;
}

switch MAIN: {
    case FOO: {
        nextcase BAR; // nhảy thẳng tới case BAR
    }
    case BAR: {
        io::print("BAR");
        break;
    }
    default:
        break;
}
```

C/C++ không cấm được fallthrough ngầm vì code C/C++ hiện hữu dựa vào nó. Vyn thì
được — cùng lý do Vyn thêm được `lifetime<$a, $b>`, tách `unverified` khỏi `unsafe`,
cấm `dynamic_cast`. Đó chính là lý do con đường safe-subset-of-C++ bị bỏ: không thể
vừa giữ C++ vừa ép những luật an toàn như vậy.

---

## 1. Safe C / Safe C++ là gì

- **Tác giả**: Chad Smith (LLVM contributor, tác giả gdbgui/pipx); alpha.
- **Hình dạng**: một **fork của Clang** với cờ riêng `-fsafe-c` (`safecc`) và
  `-fsafe-cxx` (`safec++`), hoặc một **static analyzer chạy cạnh compiler hiện có**
  (`safec++ -fsyntax-only`). Mục tiêu: "nếu `safec++` biên dịch được thì an toàn như
  Rust" trên **tập con C++20 đóng** (và tập con C tương ứng).
- **Nền**: các tính năng sẵn có của Clang/LLVM —
  - Apple `-fbounds-safety` (RFC LLVM),
  - nullability attributes của Clang,
  - Clang lifetime analysis (Google RFC),
  - thread safety analysis,
  - libc++ hardening (bounded iterators), UBSan trap mode, API notes.
- **Thêm mới của fork**: các keyword/attribute như `_Owned`, `_View`, `_Noescape`,
  `_Static`, `_Unchecked`, `_Take`, `_Empties`, `__counted_by`, `__bounds_proven`,
  `__unsafe`, `_Private`, `[[clang::lifetimebound]]`, `lifetime_params`,
  `lifetime_capture_by`, `[[gsl::Owner]]`, `[[gsl::Pointer]]`.

### Mô hình ngữ nghĩa

| Thành phần | Cách Safe C nói |
|---|---|
| **Owner** | value, `std::unique_ptr`, container, `std::string`, `std::optional`, `std::variant`, `std::function`, `std::any` |
| **Borrow** | reference, raw pointer, `std::string_view`, `std::span`, iterator, class `[[gsl::Pointer]]` (view class) |
| **Move** | `std::move`; biến moved-from **không dùng lại được** cho tới khi được gán lại |
| **Borrow ↔ owner** | borrow không được sống quá owner; borrow vào container **kết thúc khi container bị đổi** (`push_back`, `erase`, assignment, **mọi call nhận container bởi non-const ref**) |
| **Call** | hai argument không được chồng nhau nếu một bên ghi được: `f(v, v[0])`, `std::swap(v[i], v[j])` bị từ chối |
| **Vòng đời** | owner phải được giải phóng/trả/chuyền trước khi hết; field sở hữu an toàn theo thứ tự (drop trước khi owner của nó bị giải phóng) |

### Luật được tổ chức thế nào

Trang rules chia 7 nhóm:

1. Bộ nhớ có kích thước (bounds, count đi cùng pointer, chuỗi terminated).
2. Bộ nhớ được ghi trước khi đọc.
3. Pointer chỉ đúng kiểu nó khai (cast, nullability, union tagged, không "byte thành pointer").
4. Mỗi block có một owner (`_Owned`, `_Take`, `_Owned_by`, out-param, giải phóng trước khi hết).
5. Borrow kết thúc trước thứ nó mượn (owner đổi ⇒ borrow cùng root chấm dứt; `_View`; call qua function pointer; `_Unchecked` chỉ trong `__unsafe`; `getenv`…).
6. Các file đồng ý (annotation của shared function/global phải giống nhau ở mọi file, nếu không **link lỗi**).
7. Thread (lock, atomic, signal, `_Send`).

Kèm **danh sách trắng**: 72 statement/expression, 33 cast, 18 declaration kind,
14 type, 67 declaration attribute, 24 type attribute; **thứ không có trong danh sách
là lỗi**, kể cả vô hại. Có **140 mã lỗi** được liệt kê.

### Biên tin cậy

- `__unsafe { ... }`: các luật Sema (cast, pointer arithmetic, gọi thư viện, field
  `_Private`…) được gỡ, nhưng **ownership vẫn được kiểm** — double free trong block
  vẫn là lỗi.
- `__unsafe` cả function: bỏ cả kiểm ownership của thân; người gọi vẫn bị ràng bởi
  chữ ký. Có cảnh báo `-Wunused-unsafe` nếu thân vốn đã qua kiểm.
- **Types file** (`#pragma clang safe_c types`): khai báo contract của thư viện ngoại
  lai, được tin — giống "một chỗ được tin có tên".
- **Từng file**: file checked gọi được file unchecked; file checked dùng định nghĩa
  file khác phải cùng chữ ký/annotation/layout, nếu không link lỗi với kí hiệu
  `__safecxx_defined_without_safe_cxx_or_differently.<name>.<hash>`.

### Bằng chứng và Lean

- Port thật: json11 (~1 000 dòng, 4.3% dòng đổi, 4 hàm `__unsafe`), argparse
  (~2 700 dòng, 25%, 4 `__unsafe`, phát hiện **172 hazard thật** ở upstream), markus
  (~9 000 dòng, ~40%, 0 `__unsafe`, 727 test pass).
- Gate P4415R0: 18/19 case dangling/use-after-free bị từ chối lúc biên dịch
  (16 bởi luật, 2 vì `new` bị cấm); case 19 (reference vào `std::map` qua insert) hợp
  lệ và chạy sạch dưới ASan.
- `safe-c-lean/`: Lean chứng minh **model của từng rule** (không phải code Clang),
  bảng rules có cột "Lean" và ghi rõ chỗ **"not modeled"**.
- Cửa sổ Windows: gói `safe-cxx-windows-x64` **chỉ check** (`-fsyntax-only`); build
  bằng MSVC sau đó có kiểm tĩnh nhưng **không** có runtime bounds check của libc++.

### Giới hạn thấy được (chính họ nêu)

- Safe C++ phụ thuộc **libc++** (hardened); dùng stdlib khác bị từ chối.
- Bounded iterator **to hơn iterator thường** ⇒ ABI khác: function nhận/trả iterator
  bị mangle khác, struct chứa iterator có size khác giữa file checked và file thường
  mà **không báo lỗi**; phải build cùng cờ `_LIBCPP_ABI_BOUNDED_ITERATORS`.
- Virtual call trên class có method định nghĩa ở file unchecked **chưa được kiểm**
  qua vtable.
- Dùng `std::move`, `new`/`delete`, cast, pointer arithmetic, union, `mutable`… là
  bị từ chối — tức phải viết lại code C++ hiện có.

---

## 2. Vì sao Vyn không đi con đường "safe subset of C++"

Trích README của Vyn (`vynlang/vyn`):

> Vyn began as a safe subset of C++. Strict C++ backwards compatibility soon became
> the limiting factor: ISO/IEEE standardization constraints blocked syntax
> modernizations and deeper compile-time safety guarantees. Vyn therefore grew into
> an independent language, keeping C++'s ergonomics, interop model and library model
> while defining its own specification.

Đó là lý do được viết ra. Dưới đây là **các lý do còn lại** (phân tích, tổng hợp từ
README, `spec/`, và kinh nghiệm Loki), xếp theo sức nặng:

### 2.1. Tương thích ngược C++ / ràng buộc ISO-IEEE — lớn nhất

- Một "safe subset" muốn thay thế code C++ phải **chấp nhận mọi cú pháp/ngữ nghĩa C++
  hợp lệ khác** hoặc chứng minh an toàn *trong khi vẫn là C++*. Chuẩn C++ quyết định
  cú pháp, ngữ nghĩa, thư viện; ISO/IEEE không cho phép sửa chúng để phục vụ an toàn
  bộ nhớ.
- Hệ quả: muốn thêm `lifetime<$a>`, `unverified`, `T&`/`const T&` có luật riêng,
  `expected` + `discard`, … thì **không có chỗ** trong C++ — hoặc phải viết thành
  attribute (như Safe C làm), hoặc phải chịu bị từ chối code C++ hợp lệ (như Safe C
  làm với `new`, cast, pointer arithmetic, union, `mutable`).
- Một ngôn ngữ độc lập có thể **đổi cú pháp và ngữ nghĩa** vì lợi ích an toàn mà không
  hỏi C++: Vyn làm đúng vậy (`lifetime<$a>`, `T&` exclusive / `const T&` shared,
  `unverified` là keyword, `T*` chỉ còn ở `unsafe`/FFI, `dynamic_cast` bị cấm…).
- Đây là lý do gốc: nó kéo theo tất cả các lý do dưới đây.

### 2.2. Bộ luật C++ quá rộng để đóng thành tập con kiểm được

- C++ có quá nhiều đường alias và thoát an toàn: con trỏ số học, cast các loại,
  union, varargs, reference capture của lambda, exception, RTTI, `mutable`,
  `std::move`… Safe C phải phản ứng bằng **danh sách trắng** và **140 mã lỗi**;
  trang luật chính của họ dài hàng nghìn dòng.
- Một ngôn ngữ độc lập đóng cửa từ đầu: Vyn **không có** `new`/`delete`, pointer
  arithmetic, union tagged (0.8 mới bàn), `dynamic_cast`, exception. Số luật phải
  định nghĩa ít hơn hẳn.
- Nếu Vyn từng là "subset of C++" thì mọi luật an toàn mới buộc phải tương thích
  với các đường alias này — đúng cái bế tắc đã gặp.

### 2.3. Annotation tại chỗ làm hỏng ABI và làm mơ hồ ngữ nghĩa

- Safe C phải dùng attribute (`[[gsl::Owner]]`, `lifetimebound`…) vì C++ không có cú
  pháp cho chúng. Kèm theo: bounded iterator đổi kích thước/mangle; struct chứa
  iterator khác layout giữa file checked và file thường; phải bật cùng cờ ở cả hai
  phía; mới đảm bảo được **một file một lúc**, và file unchecked vẫn là lỗ hổng ngầm.
- Vyn có đặc tả riêng, có golden keyed theo nền tảng (Win64 1 195 fixture / Linux
  1 211), có ABI gate O6a/O6b. Nếu luật an toàn là attribute trên C++ thì hai thứ
  này mâu thuẫn: mỗi attribute mới lại phải định nghĩa cách nó không đổi ABI.

### 2.4. Tự chủ compiler: Vyn tự host, C++ đã bị loại

- Vyn tự host từ 22/11/2026: compiler C++ bị gỡ, `vyn` tự build chính nó. Một
  "safe subset of C++" gắn số phận vào Clang/ISO — không còn là con đường của Vyn
  sau khi compiler đã là Vyn 100%.
- Safe C vẫn phải sống trong hệ sinh thái compiler C++ (Clang fork, libc++, ninja,
  CMake, SDK Windows…). Vyn chọn một toolchain duy nhất: `vyn` vừa là compiler vừa
  là package manager, file `.vyn`/`.vym`.

### 2.5. Sửa ngôn ngữ hiệu quả hơn sửa từng file C++

- Kinh nghiệm Loki trên chính Vyn 0.7: **97.8%** site `unsafe` là "mức A" —
  chuyện đi qua con trỏ (index 3 128, cast C-style 1 536, khai báo 577, số học
  127, `reinterpret_cast` 76). Leverage nằm ở **cho ngôn ngữ một đường checked để
  chạm bộ nhớ** (slice/index/arena), không phải ở việc thêm luật lên trên code cũ.
- Safe C đạt được nhiều trên code viết mới (json11 4.3% đổi) nhưng trên code C++
  thật (argparse 25%, markus 40%) phải viết lại đáng kể. Vòng lặp "chuyển code cũ
  sang subset" là vòng lặp học mãi không hết.
- Một ngôn ngữ tự định nghĩa có thể **thêm cú pháp mới** để code đúng ngắn hơn, thay
  vì bắt code cũ viết dài hơn cho vừa luật.

### 2.6. Biên ngoại lai vẫn cần, nhưng nó là *biên*, không phải *ngôn ngữ*

- Vyn giữ C++ interop ở ABI (mục tiêu "zero-FFI", O6a/O6b đã gate) — chỗ này
  **không** phải safe subset. Nó là hợp đồng ABI: hai bên gọi nhau mà không cần
  binding; an toàn nằm ở phía Vyn và ở **biên khai báo** (`extern`, `import c`,
  `import cpp`, `unsafe`/`unverified`).
- Safe C trộn "kiểm code C++" với "tương thích C++": cả hai đến từ cùng một quyết
  định (ở trong C++). Vyn tách chúng: **ngôn ngữ an toàn mặc định** + **biên ABI
  khai báo** + **mã ngoại lai là hộp C**.
- Vì vậy Vyn không cần học cách "kiểm C++" của Safe C; Vyn chỉ cần học cách **đặt
  biên** cho rõ.

### 2.7. Chuyện nội bộ: lộ trình và nợ kỹ thuật

- Olympia (0.7.0) đã đóng O0–O6b; lộ trình ngôn ngữ chuyển sang 0.7.1/0.7.2. Không
  có chỗ nào trong lộ trình quay lại C++ subset; ngược lại còn các việc "thuần Vyn"
  như vòng đời giá trị (copy/move/drop), `expected` API, thread (sau 6.4).
- Giữ tương thích cú pháp C++ 80–90% là **ergonomics** (giữ thói quen C++), không
  phải **nghĩa vụ chuẩn**. README nói rõ: "independent language, keeping C++'s
  ergonomics, interop model and library model **while defining its own
  specification**."

### Tóm lại

| | Safe C / Safe C++ | Vyn 0.7.0 |
|---|---|---|
| Ngôn ngữ | tập con đóng của C++20/C hiện hữu | ngôn ngữ độc lập, tự đặc tả |
| Thêm luật an toàn | attribute/keyword tại chỗ (`[[gsl::Owner]]`, `lifetimebound`, `_Owned`…) | cú pháp native (`lifetime<$a>`, `T&`/`const T&`, `unverified`, `expected`+`discard`) |
| Pointer số học / cast / union / `new` | bị từ chối trong tập con, phải viết lại | không có trong ngôn ngữ (chỉ `unsafe`/FFI) |
| Biên tin cậy | `__unsafe` block/function, types file, API notes, file unchecked | `unsafe` (quyền thô), `unverified` (B1+B2, không quyền thô), `extern`/`import c`/`import cpp` |
| Cách kiểm | fork Clang + analyzer cạnh compiler, file-by-file | compiler tự host (`.vyn` → golden) |
| ABI | libc++ hardened, bounded iterator đổi size/mangle | golden theo nền tảng, O6a MSVC / O6b Itanium, interop gate |
| "An toàn như Rust" đến đâu | mục tiêu mục tiêu: memory-safe subset; còn hole/false positive đang sửa | mục tiêu: an toàn mặc định + biên khai báo, chưa xong vòng đời giá trị |
| Chứng minh | Lean model từng rule, cột "not modeled" | (đề xuất) Lean spike hẹp, cùng cách làm |

**Kết luận**: Vyn không quay lại làm "safe subset of C++". Cái bị bỏ là *đường lối*
(bị C++/ISO ràng buộc, phải giữ tương thích ngược, phải annotation tại chỗ, phụ thuộc
toolchain C++). Cái còn giá trị từ Safe C chỉ là **cách kể luật** và **bài học luật** —
và đó là phần sau.

---

## 3. Có thể tham khảo gì từ Safe C (cho đặc tả và tài liệu Vyn)

Coi đây là *kinh nghiệm đọc được*, không phải "Vyn vay từ C++ subset". Mỗi mục ghi rõ
vì sao nó sống được trong ngôn ngữ độc lập.

### 3.1. Owner / View là hai loại khai báo rõ

- Safe C: class `[[gsl::Owner]]` vs `[[gsl::Pointer]]` (view); **field chỉ giữ
  borrow trong view class được khai báo**.
- Với Vyn: phân loại `unique_ptr`/`vector`/`string` (owner) vs `slice`/`string_view`
  (view); cấm `struct S { T& r; }` ở class thường, buộc gom vào view class. Trả lời
  trực tiếp câu "áp cơ chế an toàn lên class Object thế nào": class sở hữu **không**
  giữ tham chiếu mượn; class view mới giữ.

### 3.2. Borrow vào container kết thúc khi container bị đổi

- Safe C: `push_back`, `erase`, assignment, **mọi call nhận container bởi non-const
  ref** đều kết thúc borrow vào phần tử.
- Với Vyn: O5 mới làm NLL-lite trong thân hàm (last-use + reborrow). Luật xuyên
  container là mảnh còn thiếu: method non-const (receiver `T&`) trên owner làm chấm
  dứt loan vào phần tử; `const` method thì không. O5 đã có `const` overload để gắn
  luật này.

### 3.3. Hai đối số không chồng nhau nếu một bên ghi được

- `f(v, v[0])` với `v` non-const ref bị từ chối.
- Vyn đã có two-phase call (Loki R6). Safe C cho **cách diễn đạt một dòng** + cách
  sửa (`iter_swap`) — đưa vào bảng "bị từ chối → viết gì thay" của tài liệu.

### 3.4. Nhãn lifetime: mặc định ở đâu, viết khi nào

- Safe C: `lifetimebound` mặc định cho borrow trả về theo receiver / tham số borrow
  đầu tiên; `lifetime_params` khi cần nhiều nhãn; `lifetime_capture_by` cho callback.
- Với Vyn: đó chính là `lifetime<$a>`. Quy ước nên nói được cho người mới:
  - mặc định: kết quả sống theo receiver (method) / tham số borrow đầu (hàm);
  - viết `lifetime<$a, $b>` **chỉ khi** kết quả có thể đến từ nhiều nguồn:
    `lifetime<$a, $b> const int32& $a foo(const int32& $a x, const int32& $b y)` —
    `return x` OK, `return y` lỗi;
  - `lifetime` trên class cho view class.
- Đây là chỗ nối hai nửa Vyn đang thiếu trong tài liệu Loki: nhãn ở chữ ký (A5) và
  vùng suy ra trong thân (O5 NLL-lite).

### 3.5. Vòng đời giá trị hạng nhất

- Safe C: owner bị tiêu thụ khi dùng; moved-from local không dùng lại được cho tới
  khi gán lại; owner giải phóng/trả trước khi hết; struct có field sở hữu phải nhả
  đúng thứ tự (drop trước khi owner của nó bị giải phóng).
- Với Vyn: C1 `MoveState::MovedOut` đã có; bổ sung "gán lại thì dùng lại được" và
  **drop glue đệ quy** — đúng chuỗi V của Iris còn hở (copy ctor bị bỏ qua, dtor
  chưa gọi thật).

### 3.6. "Các file đồng ý" — biến biên thành lỗi máy thấy được

- Safe C: chữ ký/annotation của shared function/global phải giống nhau ở mọi file,
  nếu không link lỗi (`__safecxx_defined_without_safe_cxx_or_differently.<hash>`).
- Với Vyn: khai báo `lifetime`, owner/view, `extern`/`import` phải khớp tuyệt đối
  giữa các module (`.vyn`/`.vym`), lệch là lỗi link — không âm thầm tin.

### 3.7. Types file / declaration contract cho mã ngoại lai

- Safe C: header `#pragma clang safe_c types` khai contract thư viện, tin nhưng có
  tên và có chỗ.
- Với Vyn: mỗi `import c`/`extern` đi kèm contract khai báo (lifetime, kích thước,
  ai giải phóng). Thiếu contract thì rơi xuống tầng unsafe. Thư viện C hết là hộp đen.

### 3.8. `-Wunused-unsafe`

- Safe C: `__unsafe` block mà thân không cần unsafe thì cảnh báo.
- Với Vyn: audit `unsafe` đã đếm được (1 951 khối ở 0.7.0); thêm cảnh báo "unsafe/
  unverified không cần thiết" biến nó thành nợ dọn dần thay vì lan rộng.

### 3.9. Kỷ luật luật → test → tài liệu

- Safe C: **mỗi error code có ít nhất một chương trình bị từ chối** (docs check fail
  nếu thêm mã chưa có test); feature mới phải đi cùng luật; trang rules có bảng
  "refused → write instead".
- Với Vyn: mỗi mã lỗi `L01xx` có fixture âm (corpus âm của Vyn đang đo
  `R-false-accept`); feature mới phải kèm luật + fixture âm. Với tài liệu: mỗi trụ
  cột OOP có bảng "bị từ chối → viết thay" + bản C++ tương đương.

### 3.10. Lean theo từng rule, có cột "not modeled"

- Safe C: `safe-c-lean` chứng minh model của từng rule; bảng ghi rõ cái nào chưa
  model (`not modeled`).
- Với Vyn: tổ chức Lean spike y hệt — mỗi luật một lemma (accounting
  `mutable_depth`/`shared_count` không âm, không double-release; field-disjoint;
  fixed-point NLL-lite dừng; `accepted ⇒ không có loan xung đột sống`), kèm danh
  sách "chưa model" rõ ràng. Nói rõ đây là chứng minh *model*, không phải compiler.

### 3.11. Chọn lựa chưa vay: trap lúc chạy thay vì UB

- Safe C: quá chỉ số, tràn signed, chia 0 → **trap lúc chạy** (libc++ hardening /
  UBSan trap), không phải UB.
- Vyn hiện dựa vào kiểm tĩnh + `unsafe`. Đáng bàn một chính sách: vùng safe mà không
  chứng minh được thì traphoặc từ chối, thay vì để thành UB. Chưa quyết.

### 3.12. Không vay (vì thuộc C, hoặc chưa cần)

- Phần C thuần: con trỏ số học, `__counted_by`, `__bounds_proven`, `_Take`,
  `_Owned_by`, nullability, cast, union, varargs, malloc/free, `__null_terminated`…
  Vyn không có `new`/`delete`/pointer math; chỉ liên quan ở contract `extern "C"`.
- Luật thread/lock/atomic (§7 của Safe C): Vyn chưa có `spawn`/thread (Iris xếp sau
  Olympia §6.4) — để dành, nhưng bảng của họ là mẫu khi mở.
- `dynamic_cast`: Vyn đã cấm.
- Runtime hardening bằng libc++: hướng khác Vyn; Vyn cần tự định nghĩa vùng trap thay
  vì phụ thuộc stdlib C++.

---

## 4. Những gì KHÔNG được kết luận

1. **Không** phải "Vyn làm safe subset C++ giống Safe C". Không quay lại attribute
   tại chỗ, không chấp nhận C++ hợp lệ vì "phải tương thích ngược", không dựa vào
   Clang/libc++.
2. **Không** phải "luật của Safe C là đúng cho Vyn". Luật của họ sinh ra để **vá
   C++/C** (pointer, cast, union, malloc…). Vyn chỉ giữ những luật phù hợp mô hình
   owner/view/lifetime của mình.
3. **Không** thay đổi quyết định: Vyn độc lập, tự đặc tả, giữ ergonomics + interop +
   library model của C++, không giữ nghĩa vụ ngôn ngữ C++.
4. **Không** áp dụng cơ chế `__unsafe` của Safe C làm khái niệm của Vyn: Vyn đã có
   `unsafe` (quyền thô) + `unverified` (B1+B2, không quyền thô) tách từ O3 — cấu trúc
   này chi tiết hơn Safe C.

---

## 5. Nguồn

- Safe C / Safe C++: <https://github.com/safe-c-project/safe-c>
- Cách hoạt động: <https://safe-c-project.github.io/docs/how-it-works/>
- Bảng luật (kèm cột Lean, danh sách trắng, 140 mã lỗi):
  <https://safe-c-project.github.io/docs/rules/>
- Safe C++ guide (mô hình, ABI bounded iterator, bằng chứng, P4415):
  <https://safe-c-project.github.io/docs/safe-cxx/>
- Safe C++: bị từ chối và viết thay:
  <https://safe-c-project.github.io/docs/safe-cxx-rules/>
- Lean model: `safe-c-lean/SafeCxx`, `safe-c-lean/THREADS.md`, `OUTARGS.md` trong repo
- Vyn 0.7.0 (Olympia): <https://github.com/vynlang/vyn/releases/tag/0.7.0>
- Vyn README (History, Why Vyn): `D:\project\Ivy\ivyc\README.md`
- Vyn 0.7 Olympia plan: `D:\project\Ivy\ivyc\OLYMPIA_PLAN.md`
- Spec ownership: `D:\project\Ivy\ivyc\spec\ownership.md`
