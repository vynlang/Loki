# Mở rộng Loki: từ C++ sang Vyn 0.7, chỉ đọc

> **Trạng thái:** thiết kế + số đo lại tại `vynlang/vyn@a1fac03` (2026-12-04); P0.1–P0.2 xong (2026-12-07,
> front-end 44/44 ở §3.1). Không có dòng nào trong
> `selfhost/` của Vyn bị sửa, không có fixture nào được thêm vào upstream, không có commit/push lên
> `vynlang/vyn`. Mọi artifact tạm nằm ngoài repo (`D:\tmp\loki-ext`).
>
> **Ghi chú lịch sử (2026-12-25):** các số **44/44 file, 0 statements recovered** trong tài liệu này
> là đo tại `vynlang/vyn@a1fac03` (2026-12-04), trước M7. Trên baseline Vyn 0.7.0 / Olympia
> `106d8d2`, M7 đo **39/51 clean, 258 recovered** (27/37 `selfhost/`, 12/14 `std/`) — xem
> `METRICS.md` M21 v2 và `SPEC-DELTA.md`. Không ghi đè số lịch sử ở đây.

Tài liệu này thay cho hướng cũ ("đo C++ rồi suy ra Vyn"). Hướng mới: **đo Vyn 0.7 như nó đang là**, và
chỉ dùng corpus C++ làm đối chứng lịch sử. Câu hỏi đổi từ *"retrofit có chạy không"* thành *"Vyn 0.7 còn
lỗ an toàn nào, và cái nào trong đó Loki đo được mà không cần sửa compiler"*.

## 0. Tóm tắt

1. Oracle đã có sẵn trong Vyn: `--audit-unsafe` phân loại từng site theo `spec/ownership.md` §7. Loki
   không cần (và không nên) tự phát minh lại lớp năng lực — nó phải **đọc lại** phân loại đó.
2. Nhưng bảng số của oracle trong `selfhost/I_NOTES.md` **không tái lập được ở HEAD**: cùng lệnh, cùng
   commit, ra 5 608 site thay vì 5 558 (+50), corpus 413 thay vì 328 (+85). Đo lại là việc P0, không phải
   việc trang trí.
3. Front-end của Loki đã **đọc được cả cây** (số đo lịch sử tại `a1fac03`): 44/44 file `selfhost/` + `std/` parse sạch, 0 câu phải
   phục hồi, và AST đếm lại đúng 1 724 khối `unsafe` (§3.5–§3.6). Trước đợt này là 0/44 — chết ở `#pragma`.
   Đọc được chưa phải hiểu đúng: chưa có phép so AST với output của Vyn.
4. 97,7% site của compiler là lớp A (quyền thao tác thô), và 99,3% trong đó là *đi qua con trỏ* (index
   3 128, ép kiểu 1 536, khai báo 577, số học con trỏ 127, reinterpret 76). Đòn bẩy là **abstraction có
   kiểm** (slice/arena/index), không phải một borrow checker mới.
5. Vyn không có `Mutex`/`Atomic`/`thread` trong `std/`, và 0 chỗ dùng `pthread` — nên hai ask về khoá và
   `this` qua C của bản proposal cũ không có đích. Chúng phải đóng/hẹn, không phải sửa câu chữ.

## 1. Hợp đồng READ ONLY

### 1.1. Cái được làm

| Việc | Cho phép | Ghi chú |
|---|---|---|
| `git clone --depth 1` ra ngoài repo | ✅ | `D:\tmp\vyn-upstream`, không phải sibling của Loki |
| Đọc mọi file của upstream | ✅ | kể cả `selfhost/`, `spec/`, `std/` |
| `selfhost/build.ps1 -TempRoot <ngoài repo>` | ✅ | build sinh ra stage1/stage2 trong `-TempRoot` |
| `audit_unsafe.ps1 -Driver <stage1>` | ✅ | script tự pin `TEMP`/`TMP`; driver ghi `.ll` vào đó |
| Chép số liệu, đường dẫn, SHA vào Loki | ✅ | đây là sản phẩm |

### 1.2. Cái bị cấm

- Ghi, sửa, xoá bất cứ file nào trong checkout upstream (kể cả `selfhost/corpus/` — thêm fixture là ghi).
- `git checkout`, `git switch`, `git stash`, `git apply`, `git add`. Checkout là **một commit, đọc một chiều**.
- Build không có `-TempRoot`: `build.ps1` mặc định ghi vào `%TEMP%` của máy, vẫn ngoài repo, nhưng mất khả
  năng kiểm "không ghi vào checkout" bằng đường dẫn tuyệt đối.
- Bất kỳ bước nào cần `--allow-dirty` hoặc chạm vào `.git/` của upstream.

### 1.3. Bằng chứng giữ hợp đồng (chạy sau mỗi lượt)

```powershell
$pin = 'a1fac0373b77298fa6468195c4bdcaaa626031fe'
$up  = 'D:\tmp\vyn-upstream'
if ((git -C $up rev-parse HEAD) -ne $pin) { throw 'HEAD drift' }
if ((git -C $up status --porcelain) -ne '') { throw 'checkout dirty' }
```

Sau lượt đo hôm nay: `git status --porcelain` trả **rỗng** ✅, `HEAD = a1fac03` ✅.

### 1.4. Pin driver, không chỉ pin commit

`--audit-unsafe` là hành vi của **bản build**, không phải của spec. Hai build từ cùng source có thể ra số
khác nhau nếu seed khác. Vì vậy mỗi bảng số phải ghi kèm:

| Thành phần | Giá trị đo được |
|---|---|
| upstream HEAD | `a1fac0373b77298fa6468195c4bdcaaa626031fe` (2026-12-04 19:02 +0700) |
| seed | `selfhost/bootstrap/vyn-stage0.exe` SHA-256 `89405b0d…893c`, khớp `vyn-stage0.sha256` ✅ |
| driver (stage1) | `vyn_selfhost.exe` SHA-256 `C93637A7…C9EE`, 27 257 344 byte, stage1 ≡ stage2 (bootstrap PASS) |

## 2. Số đo lại (tự chạy, không tin bảng có sẵn)

### 2.1. Lệnh

```powershell
# seed, một file, không cần build
selfhost\bootstrap\vyn-stage0.exe selfhost\parsing\ast.vyn --audit-unsafe -c -o D:\tmp\loki-ext\t\a.obj

# stage1, đúng như I_NOTES:815-828
powershell -NoProfile -File selfhost/build.ps1 -TempRoot D:\tmp\loki-ext\build -Stage1File D:\tmp\loki-ext\stage1.txt
$d = (Get-Content -Raw D:\tmp\loki-ext\stage1.txt).Trim()
powershell -NoProfile -File selfhost/audit_unsafe.ps1 -Driver $d -Corpus selfhost -Exclude corpus -VymDir (Split-Path $d -Parent)
powershell -NoProfile -File selfhost/audit_unsafe.ps1 -Driver $d -Corpus selfhost/corpus -VymDir (Split-Path $d -Parent)
powershell -NoProfile -File selfhost/audit_unsafe.ps1 -Driver $d -Corpus std -VymDir (Split-Path $d -Parent)
```

### 2.2. Kết quả tại `a1fac03` (stage1 build từ chính commit đó)

| Corpus | site | A | B1 | B2 | C1 | C2 | file | diagnostics |
|---|---|---|---|---|---|---|---|---|
| `selfhost` (trừ corpus) | **5 608** | 5 481 | 109 | 0 | 0 | 30 | 31 | 0 |
| `std` | **179** | 179 | 0 | 0 | 0 | 0 | 13 | 2 (`alloc.vyn`, `start.vyn`) |
| `selfhost/corpus` | **413** | 403 | 18 | 2 | 0 | 4 | 1 158 | 398 |
| **tổng compiler + std** | **5 787** | 5 660 | 109 | 0 | 0 | 30 | 44 | 2 |

(5 608 + 30 = 5 638 > 5 608: 12 site mang cả hai lớp A và B1 — cùng quy ước với I_NOTES:1001.)

### 2.3. Lệch với bảng trong `selfhost/I_NOTES.md`

| Con số | I_NOTES | đo lại | lệch |
|---|---|---|---|
| selfhost site | 5 558 | 5 608 | **+50** |
| selfhost A | 5 438 | 5 481 | **+43** |
| selfhost B1 | 102 | 109 | **+7** |
| compiler + std | 5 737 | 5 787 | **+50** |
| corpus site | 328 | 413 | **+85** |
| std site | 179 | 179 | 0 ✅ |

Ba khả năng, chưa tách được: (a) bảng I_NOTES chốt ở commit trước `a1fac03`; (b) bảng gộp theo một cách khác
(ví dụ đếm site sau khi đã merge hai lớp); (c) driver khác. **Đây là lý do phải ghi commit + SHA driver cạnh
mọi con số** — và là lý do bảng trong I_NOTES cần được đo lại trước khi ai trích dẫn nó.

### 2.4. Cấu trúc lớp tại HEAD

| Lớp A (5 481) | số | | Lớp B1 (109) | số |
|---|---|---|---|---|
| `pointer indexing` | 3 128 | | `returned reference has unknown lifetime` | 85 |
| `C-style cast` | 1 536 | | `&` thô + second mutable reference | 12 |
| `raw pointer variable declaration` | 577 | | `assignment to a mutably borrowed variable` | 8 |
| `pointer arithmetic` | 127 | | `returning a reference to a local variable` | 4 |
| `reinterpret_cast` | 76 | | | |
| `address-of '&'` (thô) | 19 | | **Lớp C2 (30)** | `array bounds check` |
| `address-of` + second mutable ref | 12 | | | |
| `pointer dereference` | 6 | | | |

**99,3% site A là *đi qua con trỏ*** (index + cast + decl + arithmetic + reinterpret = 5 444/5 481). Đây là
con số định hình cả tài liệu: vấn đề không phải "checker yếu", mà là **không có kiểu nào để kiểm**.

### 2.5. Khối `unsafe` (đếm bằng strip comment/string, yêu cầu `unsafe` theo sau là `{`)

| Cây | file | khối `unsafe {}` |
|---|---|---|
| `selfhost` (trừ corpus) | 31 | **1 663** |
| `std` | 13 | **61** |
| `selfhost/corpus` | 1 158 | 122 |
| **phải migrate (I3b)** | 44 | **1 724** |

I_NOTES ghi 1 646/30 + 61 = 1 707. Chênh 56 khối do quy tắc đếm (có tính `unsafe` trong comment, `unsafe`
không kèm ngoặc, hay file trong `corpus/`). Quy tắc ở đây chép lại được bằng một script 20 dòng — xem
`research/measure_vyn.py` (mục 5.4).

Con số 1 663 là **sau khi sửa một lỗi của chính dụng cụ đo**: bộ strip cũ không biết *char literal*, nên
`c != '"'` ở `emitter.vyn:1064` mở một "chuỗi" chạy 30 dòng và nuốt mất một khối `unsafe` thật. Đếm bằng
AST (§3.5) và đếm bằng regex sau khi sửa cho cùng kết quả 1 663 + 61. Bài học ghi lại vì nó lặp đúng loại
lỗi mà M11 đã bắt được ở phía upstream: **dụng cụ đo cũng phải có phản chứng**.

### 2.6. Mật độ cú pháp Vyn (`research/measure_vyn.py`, đếm trên code: đã bỏ comment và string)

| Cấu trúc | `selfhost` (31 file, 45 877 dòng) | `std` (13 file) | `corpus` (1 158 file) |
|---|---|---|---|
| `unsafe {` | **1 663** | 61 | 122 |
| `#pragma` | **31** (1/file) | 8 | 128 |
| `export module` | 18 | 12 | 3 |
| `export struct` | 101 | 1 | 2 |
| `import` | 143 | 5 | 18 |
| `extern "C"` (đếm trên raw, vì `"C"` là string) | **268** | 146 | 81 |
| ép kiểu `(T*)` | **1 118** | 133 | 15 |
| kiểu con trỏ `T*` | **2 906** | 178 | 101 |
| generic `Name<T>` | 939 | 30 | 466 |
| `template<` | **0** | 7 | 194 |
| `lifetime<$a>` | **0** | 0 | 39 |
| `nullptr` | **0** | 0 | 26 |
| `move(` | **0** | 0 | 82 |
| `unverified {` | **0** | 0 | 0 |

Hai điều bảng này nói mà bảng cũ nói sai:

1. **Compiler Vyn 0.7 gần như không dùng cú pháp sở hữu.** `nullptr`, `move(`, `lifetime<$a>` xuất hiện
   **0 lần** trong code của `selfhost/` — chúng chỉ có trong **comment, chuỗi chẩn đoán, và corpus fixture**.
   Đếm thô (không bỏ comment/string) cho `nullptr` = 56, `lifetime<` = 26 — toàn bộ nằm trong string/comment.
   Vì vậy front-end *phải* lex chúng, nhưng **không cần parse ngữ nghĩa** để đọc được compiler.
2. Cái compiler dùng là **con trỏ thô + ép kiểu C**: 2 906 `T*`, 1 118 `(T*)`, 1 663 `unsafe`. Đây đúng là
   hình dạng mà ask #1 và ask #5 nói tới, và là lý do H1 đáng theo.

`unverified` = 0 trên cả ba cây: migration I3b **chưa bắt đầu**. Đây là thời điểm đúng để chốt baseline.

## 3. Front-end: grammar phải thêm

### 3.1. Hiện trạng: trước và sau P0

Trước (lexer C++-shaped của `research/heimdall_l1.py`), bốn file thật:

```text
selfhost/parsing/token.vyn     parse error: lex: unexpected char '#' at 9:1
selfhost/app/cli.vyn           parse error: lex: unexpected char '#' at 36:1
selfhost/hir/hir.vyn           parse error: lex: unexpected char '#' at 8:1
selfhost/mir/mir_builder.vyn   parse error: lex: unexpected char '#' at 33:1
```

Không phải "parse được 60%": **0%**. Lexer của Loki là lexer của subset C++-shaped, không phải của Vyn.

Sau (`research/vyn_front.py`, viết trong đợt này), cùng cây nguồn:

```text
$ python research/measure_vyn.py --up D:\tmp\vyn-upstream --check
parse: 44/44 files clean, 0 statements recovered, 0 lex errors
  ast unsafe=1724 unverified=0
```

`clean` nghĩa là lexer nhận file **và** không câu nào phải đi qua đường phục hồi (recovery). Con số `1724` là
phản chứng: AST đếm `unsafe` độc lập với regex, và hai bên khớp tuyệt đối (1 663 + 61).

### 3.2. Bảng hạng mục (thứ tự làm = thứ tự bảng, mỗi dòng là một commit)

| # | Cấu trúc | Ví dụ | `selfhost` | `std` | `corpus` | Cần trong lexer | Cần trong parser |
|---|---|---|---|---|---|---|---|
| 1 | `#pragma` | `#pragma vyn cnumber` | **31** | 8 | 128 | `#` + directive + arg | dòng chỉ thị, bỏ qua có kiểm |
| 2 | `export module` | `export module token;` | **18** | 12 | 3 | — | khai báo module + tên |
| 3 | `import` | `import vector;` | **143** | 5 | 18 | — | danh sách import, giải `-I` |
| 4 | `extern "C"` | `extern "C" void* f(int);` | **268** | 146 | 81 | chuỗi `"C"` | khai báo hàm ngoại lai, không cần body |
| 5 | `export struct` | `export struct Token { … };` | **101** | 1 | 2 | — | `export` như modifier khai báo |
| 6 | kiểu con trỏ | `char* kind;` | **2 900** | 178 | 101 | `*` (đã có) | `T*` và `T**` là kiểu |
| 7 | cast C-style | `(Token*) __vyn_alloc(n)` | **1 116** | 133 | 15 | — | *cast-expression* vs *paren-expr* (phân giải nhờ bảng kiểu) |
| 8 | `unsafe { }` | `unsafe { … }` | **1 663** | 61 | 122 | từ khoá | block-expression |
| 9 | generic | `vector<Token>`, `Hashmap<K, V>` | **936** | 30 | 466 | — | tham số kiểu sau tên, `>>` phải tách được |
| 10 | `template<…>` | `export template <typename T, typename E>` | 0 | **7** | 194 | — | khai báo generic (chỉ `std/` + corpus) |
| 11 | `lifetime<$a>` | `T& lifetime<$a> f()` | 0 | 0 | **39** | `$` | tham số lifetime, ràng buộc `$a: $b` |
| 12 | `move(x)` | `b = move(a);` | 0 | 0 | **82** | — | call đặc biệt |
| 13 | `nullptr` | `if (p == nullptr)` | 0 | 0 | **26** | từ khoá | literal |
| 14 | `unverified { }` | (0 chỗ hôm nay) | 0 | 0 | 0 | từ khoá | block-expression; **phải có trước khi Vyn migrate** |

Hạng mục 1–9 là **bắt buộc** để đọc compiler; 10–14 chỉ bắt buộc để đọc `stdlib` và corpus, nên xếp P0/P1
tương ứng. Đừng đảo thứ tự: parse `#pragma` và `export module` trước mới có file nào để parse tiếp.

**Trạng thái:** cả 14 hạng mục đã xong trong `research/vyn_front.py`. Nhưng bảng này đếm *cấu trúc người ta
thấy khi đọc file mẫu*, không phải *cái làm parser dừng*; khi chạy thật, danh sách phải làm dài hơn: xem §3.5.

### 3.3. Tiêu chí "xong" của P0 — đối chiếu

| # | Tiêu chí | Kết quả |
|---|---|---|
| 1 | `--check` hết **31/31** file `selfhost/` (trừ corpus), không lỗi lexer/parser | **đạt**: 31/31, 0 recovery |
| 2 | `std/` **13/13** (ngưỡng đặt ra ≥ 42/44 = 95,5%, cho phép trượt 2 file mà upstream cũng không parse) | **đạt và vượt**: 13/13, không phải dùng ngoại lệ nào |
| 3 | AST đếm lại **1 663 + 61 = 1 724** khối `unsafe`, lệch 0 so với script độc lập | **đạt**: 1 724, lệch 0 |
| 4 | AST của 3 file mẫu khớp `--hir`/`--tokens` của Vyn về số node khai báo và dòng | **đạt, nhưng khác cách viết ban đầu**: `--ast` của Vyn trên file module chỉ in *module interface*, không in cây. Thay bằng so **token từng cái** với `--lex`: 44/44 file, 282 042 token khớp cả dòng, cột, chữ. Xem §3.7 |

Điểm 4 quan trọng hơn nó trông. 44/44 nói *lexer và parser không vấp*; nó **không** nói AST đúng. Cái đang
giữ cho AST khỏi sai là ba phản chứng hẹp: số khối `unsafe` khớp regex, `std` = 61 khớp, và không câu nào
phải phục hồi. Ba cái đó loại được lỗi *cấu trúc*, không loại được lỗi *gán nhãn* (một câu bị hiểu thành
khai báo thay vì biểu thức vẫn "parse sạch").

### 3.4. Không làm

- Không viết lại compiler Vyn. Loki chỉ **đọc** AST và chạy phân tích local.
- Không hỗ trợ evaluate/constant-fold/template expansion đầy đủ: tính đến `lifetime<$a>` là đủ cho các kiểm
  tra hình dạng; phần còn lại ghi vào mục "chưa biết".

### 3.5. Bảng dự phóng thiếu 8 thứ — danh sách thật

§3.2 dự phóng 14 cấu trúc. Khi chạy thật trên 44 file, parser cần **22**. Tám cái không có trong bảng:

| # | Cái thật sự làm parser dừng | Ví dụ | Số chỗ (`selfhost` + `std`, code) |
|---|---|---|---|
| 15 | char literal | `c != '"'` | **286** (6 file) |
| 16 | kiểu nhiều từ | `unsigned long long n` | **200** |
| 17 | hàm dựng | `vector() { … }` | (mỗi struct 1–2) |
| 18 | hàm huỷ | `~vector() { … }` | **5** |
| 19 | nạp toán tử | `V& operator[](K key)` | **7** |
| 20 | `import c <header>` | `import c <llvm-c/Core.h>;` | **10** |
| 21 | cast có tên | `reinterpret_cast<const char*>(p)` | **76** |
| 22 | khai báo mảng | `char digits[32];` | **9** |

Ba trong tám cái này **không thể đoán từ file mẫu** mà chỉ lộ khi parse cả cây: `unsigned long long` (200),
`reinterpret_cast` (76), `import c <…>` (10). Đó là lý do phải parse toàn bộ chứ không parse 3 file rồi suy ra.

Chi phí thật: **906 dòng** (`research/vyn_front.py`), trong đó ~250 dòng là lexer và ~450 dòng là parser.
Không có dòng nào ghi ra ngoài stdout, và không file nào của checkout bị mở để ghi.

### 3.6. Cái 44/44 *không* chứng minh

| Tuyên bố | Tầng |
|---|---|
| 44/44 file không lỗi lexer/parser, 0 câu phải phục hồi | **đo được** |
| AST đếm `unsafe` = 1 724, khớp regex độc lập | **đo được** (phản chứng cấu trúc) |
| Token của Loki = token của driver, từng cái | **đo được**: 282 042/282 042, 44/44 file (§3.7) |
| Parser gán đúng *cấu trúc* cho từng câu | **chưa biết** — chưa có phép so cây: `--ast` của Vyn không in cây cho file module (chỉ in interface) |
| Đủ để chạy L1 place/loan trên `selfhost` | **suy ra**, và chưa thử: L1 hiện vẫn là checker C++ |

Nói cách khác: front-end đã **đọc được** và **lex đúng như compiler**; phần *gán cấu trúc* thì chưa có gì
kiểm. Mọi con số ở §4–§5 vẫn là số của Vyn đo bằng dụng cụ của Vyn, không phải số của Loki tự tính.

### 3.7. So token với driver: 282 042/282 042

`research/ast_diff.py` chạy driver `--lex` (token *trước* tiền xử lý) rồi so với lexer của Heimdall theo bộ ba
(dòng, cột, chữ). Driver ghi `.vym` cạnh file nguồn, nên phép so chạy trên **bản copy** của `selfhost/` +
`std/` ở `D:\tmp\loki-ast` (tạo bằng `Copy-Item -Recurse` hai thư mục, 35 MB); checkout không bị chạm.

```text
$ python research/ast_diff.py --up D:\tmp\vyn-upstream --copy D:\tmp\loki-ast --driver <stage1>
compared 44/44 files, 282042 tokens
exact token match: 44 files
interface decls: 327 in 12 files, missing from our AST: 0
  5 files export no functions, 27 files the driver could not dump
checkout dirty lines: 0
```

Ba thứ phải sửa mới khớp được — cả ba là lỗi của **Loki**, không phải của Vyn:

1. `#pragma vyn cnumber`: Vyn tách thành 4 token (`#`, `pragma`, `vyn`, `cnumber`), với `#` và `pragma` ở hai
   cột liền nhau (1 và 2). Loki gộp thành một token.
2. `1e-9`: lexer của Loki cắt thành `1e`, `-`, `9` — thiếu số mũ có dấu. Đây là **lỗi thật**, đã sửa.
3. Cột: Vyn đếm **byte UTF-8**, Loki đếm **ký tự**. Một em dash (`—`, 3 byte) làm phần còn lại của dòng lệch
   +2. Không bên nào sai; phải chọn một định nghĩa để so, và bộ so đổi cột của Loki sang byte.

**`--ast` không cho cây.** Với file module, `--ast` chỉ in *module interface* (các `extern` mà module export):
12 file cho interface, 327 khai báo, 0 khai báo thiếu trong AST của Loki; 5 file không export hàm nào; 27 file
driver từ chối vì thiếu interface của module được import (cần `build.ps1` dựng cả cây trước). Với *chương
trình* (`corpus/` có `main`) thì `--ast` in cây thật, nhưng định dạng là cột và không có số dòng — muốn so
cây phải viết adapter, việc P2, chưa làm.

**Corpus thì front-end chưa đọc hết:** 547/1 158 file sạch, 924 câu phải phục hồi, 15 lỗi lex *có chủ ý*
(`corpus/lexer/err/*` là test âm). Lý do chính: `for` (compiler không dùng), `enum`, `do-while`, `#define`
kiểu hàm, cú pháp trong `hir/borrow/`. Đó là phạm vi P1; P0 chỉ cần compiler + `std`.

## 4. Ánh xạ lớp năng lực

### 4.1. Vấn đề: hai bộ chữ cái, nghĩa ngược nhau

| | Loki (cũ) | Vyn 0.7 (`spec/ownership.md` §7) |
|---|---|---|
| `A` | **an toàn**, được kiểm đầy đủ | **quyền thao tác thô** (con trỏ, `nullptr`, deref, `reinterpret_cast`) |
| `B` | đồ thị sở hữu khai báo (`shared_ptr`) | `B1` chẩn đoán borrow, `B2` sổ sách state borrow |
| `C` | mù (`T*`, FFI, `unsafe`) | `C1` guard move ở MIR, `C2` bỏ bounds check |

`A` của Loki là *tốt*; `A` của Vyn là *xấu*. Nếu giữ nguyên tên, mọi câu "A% cao" trong tài liệu Loki sẽ
đọc ngược khi cạnh bảng của Vyn. **Đổi tên ngay từ bản này.**

### 4.2. Bảng tên mới

| Loki mới | Nghĩa | Ví dụ | Nhóm Vyn tương ứng |
|---|---|---|---|
| **S** (safe) | kiểm được từ cú pháp, không cần biết kiểu ngoài | `T v = T{}; w = &v;` | không cấp năng lực nào (code an toàn) |
| **G** (graph) | đồ thị sở hữu khai báo | `shared_ptr<T>`, `AutoPtr`, `SharedPtr` | `B2` (sổ sách) + một phần `B1` |
| **X** (escape) | mù: con trỏ thô, FFI, `unsafe` | `T*`, `void*`, `new/delete`, handle v8 | `A` + `C2` (+ `C1` khi move nằm trong `unsafe`) |

Ánh xạ **không** phải song ánh, và phải nói rõ ba chỗ lệch:

1. `S` của Loki là "kiểm được bằng cú pháp"; code an toàn của Vyn còn kiểm *ngữ nghĩa* (B1/B2/C1). Hai
   nghĩa khác nhau — `S` không được dùng để tuyên bố "Vyn an toàn".
2. `X` gộp `A` + `C2` + (`C1` trong unsafe). Muốn tách thì đọc thẳng nhãn của oracle, đừng suy từ `X`.
3. `G` không có nhóm tương ứng bên Vyn vì Vyn **không có** kiểu sở hữu chia sẻ — đó chính là nội dung ask #1.

### 4.3. Oracle

- Nguồn duy nhất: `vyn_selfhost.exe --audit-unsafe -c`, tổng hợp bằng `selfhost/audit_unsafe.ps1`.
- Định nghĩa **agreement** mới: tỉ lệ site mà `(S/G/X của Loki)` sau khi *chiếu* sang nhãn oracle trùng với
  `(A/B1/B2/C1/C2)` của oracle. Chiếu: `X ⇔ A ∨ C2`, `G ⇔ B2`, `S ⇔ ¬A ∧ ¬B2 ∧ ¬C1 ∧ ¬C2`.
- Ngưỡng chấp nhận trước khi dùng để tuyên bố: **≥ 95%** trên toàn bộ site của `selfhost` + `std`
  (5 787 site), đo trên **cùng** driver SHA. Dưới ngưỡng thì Loki chỉ được báo *delta*, không được báo *số tuyệt đối*.

### 4.4. Cái không ánh xạ được (ghi vào "chưa biết", không được lấp)

- `has_mutable` là **boolean** chứ không phải counter (`spec/ownership.md` §7.3, I4): nesting hai mutable borrow
  không được mô hình. Loki sẽ báo "không thấy lỗi" ở đúng chỗ này — phải in cảnh báo, không in "sạch".
- `check_store` bị bypass trong `unsafe` có chủ đích (§7.1 ghi chú): không phải lỗi, không phải feature.
- `C1` không chạy trong `unsafe` hôm nay (§7.4): chương trình move-trong-`unsafe` biên dịch được; audit bắt,
  nhưng **code thật không bị chặn**. Đây là lỗ thật, không phải giới hạn đo.
- `C2` là nợ có tên (`I10`): 30 site tự động bỏ bounds check.

## 5. Giả thuyết H1–H6

Mỗi dòng: phát biểu → phép đo → **phản chứng** (điều gì sẽ làm nó sai) → trạng thái ba tầng.

| # | Giả thuyết | Phép đo | Phản chứng | Trạng thái |
|---|---|---|---|---|
| **H1** | Đòn bẩy lớn nhất là một abstraction **có kiểm** cho bộ nhớ (slice/chỉ số/arena), không phải borrow checker | Cơ cấu A: index 3 128 + cast 1 536 + decl 577 + arith 127 + reinterpret 76 = 5 444/5 481 (99,3%) | Nếu một nửa site A có thể viết lại bằng kiểu hiện có (`vector`, `slice`) mà không đổi kết quả audit → H1 yếu đi | **đo được** (cơ cấu), **suy ra** (đòn bẩy), **chưa biết** (số site thực sự viết lại được) |
| **H2** | 85 ca `unknown lifetime` là **thiếu chú thích**, không phải lỗi thiết kế: 26 chỗ `lifetime<$a>` cho thấy cú pháp đã có, chỉ chưa dùng đủ | 85/109 B1 (78%) cùng một thông điệp; 26 annotation trong 31 file | Nếu thêm annotation vào 5 file thử mà B1 **không** giảm (vì kiểu trả về là `T*` chứ không phải `T&`) → H2 sai | **đo được** (phân bố), **chưa biết** (có sửa được không) |
| **H3** | `C2` = 30 site là **nợ thật**, không phải chi tiết codegen | 30 site `array bounds check` trong compiler, đều nằm trong `unsafe` | Nếu mọi site C2 đều có index đã được chặn trước bằng `if` → nợ hình thức | **đo được** (số), **chưa biết** (có khai thác được không) |
| **H4** | `unsafe` đang che **109** ca B1 ⇒ I3b là ask thật, không phải dọn dẹp | 1 724 khối → 109 site B1 sẽ lộ ra; 0 `unverified` hôm nay | Nếu migrate xong mà B1 = 0 (vì tất cả đều là artifact của việc phân tích sai) → H4 sai | **đo được** (số site), **suy ra** (phải migrate trước khi siết) |
| **H5** | Thiếu mô hình thread ⇒ ask khoá và ask `this`-qua-C **không có đích** trong 0.7 | `std/` 0 `Mutex`/`Atomic`/`thread`; `selfhost`+`std` 0 `pthread` | Nếu có ≥1 thread thật trong `std/` hoặc compiler → H5 sai | **đo được** (0 chỗ dùng) |
| **H6** | Ba lỗ đã biết (`has_mutable` boolean, `check_store` bị bypass, `C1` tắt trong `unsafe`) là **lỗ an toàn thật**, phải sửa trước migration | Đọc `spec/ownership.md` §7.3–7.4; chạy fixture `for(i){unsafe{move(i)}}` | Nếu mỗi lỗ đều có guard khác bắt được trong thực tế → H6 hạ xuống mức tài liệu | **đo được** (mã nguồn + spec), **suy ra** (khai thác được), **chưa biết** (tần suất thật) |

### 5.1. Cách ghi "site delta dự phóng"

Không được viết "giảm 20%". Phải viết theo mẫu:

> *Nếu* thêm X, *thì* trên `a1fac03` số site A giảm *dự phóng* p±q, suy từ: n site có dạng Y (đếm được), m site
> không có dạng đó (đếm được). p là **cận trên** vì không phải site nào có dạng Y cũng viết lại được.

### 5.2. Phần "chưa đo được" (bắt buộc có trong mọi báo cáo)

- Có chạy đúng không: audit là phân tích tĩnh, không chứng minh hành vi runtime.
- Có khai thác được không: 109 ca B1 không phải 109 lỗi bảo mật.
- Có sửa được không: chưa có ai viết bản sửa, nên mọi "delta" là dự phóng.

### 5.3. Sản phẩm mỗi giả thuyết

1. Một mục trong `EXTENSION.md` §5 (giả thuyết + phản chứng).
2. Một fixture trong **Loki** `fixtures/borrow/` (không phải upstream) chứng minh luật tương ứng chạy.
3. Một dòng số **đo được** + một dòng số **dự phóng**, tách nhãn.
4. Một câu trả lời cho: "nếu giả thuyết sai thì bảng số nào sẽ đổi?"

### 5.4. Script đo

`research/measure_vyn.py` (mới) — **chỉ đọc** — in ra đúng các bảng ở §2.5, §2.6: số khối `unsafe`, mật độ
cú pháp, số file parse được. Nó không ghi gì ngoài stdout; đường dẫn upstream là tham số.

## 6. Gate CI (READ ONLY)

`.github/workflows/loki.yml`, ba job, chỉ job 3 chạm upstream:

```yaml
jobs:
  loki:      # trên chính repo Loki, không cần mạng
    steps:
      - run: python research/classify_cpp.py --fixtures fixtures/borrow   # 8/8
      - run: python research/heimdall_l1.py  --fixtures fixtures/borrow   # 8/8
      - run: python research/report_d.py | Select-String 'D = 13/17'      # D, F không đổi
  vyn-pinned:  # đọc upstream tại đúng SHA
    steps:
      - run: git clone --depth 1 https://github.com/vynlang/vyn.git $TMP/up
      - run: if ((git -C $TMP/up rev-parse HEAD) -ne $env:VYN_PIN) { exit 1 }
      - run: powershell -File selfhost/build.ps1 -TempRoot $TMP/build -Stage1File $TMP/stage1.txt
      - run: |  # ngưỡng số học của chính upstream
          $s = (cat $TMP/audit.txt | Select-String '^mode=').Line
          if ($s -notmatch 'diagnostics=2') { exit 1 }   # đúng 2 file không parse
      - run: if ((git -C $TMP/up status --porcelain) -ne '') { exit 1 }   # <-- cổng READ ONLY
      - run: python research/measure_vyn.py --up $TMP/up > measurement.json
  frontend:  # P0
    steps:
      - run: python research/measure_vyn.py --up $TMP/up --check   # parse 42/44, 0 lexer error
```

Ba điều bắt buộc của gate:

1. **Pin**: `VYN_PIN` là biến môi trường của workflow, không phải `main`. Chạy `main` là vô nghĩa với một bảng số.
2. **Cổng sạch**: `git status --porcelain` rỗng **sau** build và sau audit, không phải trước.
3. **Cổng ngưỡng**: `diagnostics=2` và `files=44` — nếu upstream sửa `alloc.vyn`/`start.vyn`, con số đó phải đổi
   **có chủ đích** trong một commit cập nhật pin, không đổi âm thầm.

## 7. Checklist trước khi mở issue/PR lên `vynlang/vyn`

- [ ] Mọi con số trong issue có kèm `commit SHA + SHA-256 driver + lệnh` (không có thì không gửi).
- [ ] Đã chạy lại ba audit tại pin, đã so với `I_NOTES.md` và **đã ghi rõ chỗ lệch** (§2.3).
- [ ] Issue nêu **một** vấn đề, có fixture tối thiểu, không kèm tuyên bố về XSS/security.
- [ ] Có câu "điều gì sẽ chứng minh chúng tôi sai".
- [ ] Không đính kèm code corpus C++ (Poco/Zane/pcg) — giấy phép.
- [ ] Không đề xuất sửa `selfhost/`; nếu đề xuất feature thì kèm **spec text** + fixture + site delta.
- [ ] Nếu là PR: chỉ chạm `spec/*.md` hoặc `docs/*.md`, không chạm `selfhost/`.
- [ ] Chạy lại `git -C up status --porcelain` lần cuối trước khi gửi ✅.

## 8. Ba tầng, không được trộn

| Tầng | Định nghĩa | Ví dụ trong tài liệu này |
|---|---|---|
| **Đo được** | chạy lại được, có lệnh, có pin | 5 608 site; 1 724 khối; 85 ca unknown-lifetime; 0 `Mutex` |
| **Suy ra** | từ số đo + một lập luận, có thể sai | "99,3% site A đi qua con trỏ ⇒ đòn bẩy là abstraction" |
| **Chưa biết** | không có phép đo nào trong phạm vi READ ONLY | "migrate xong thì B1 còn bao nhiêu", "có khai thác được không" |

Quy tắc viết: mỗi con số phải mang nhãn tầng. Một câu không nhãn thì mặc định là **chưa biết**.

## 9. Việc phải làm, theo thứ tự

**P0 — chặn mọi thứ khác**

| # | Việc | Xong khi |
|---|---|---|
| P0.1 ✅ | `research/measure_vyn.py` (chỉ đọc) in §2.5/§2.6 + `--check` | chạy trên pin, ra đúng số trong tài liệu này — **xong**: đã tìm ra và sửa một lỗi đếm của chính nó (§2.5) |
| P0.2 ✅ | Front-end đọc được Vyn (§3.2, 14 hạng mục + 8 cái phát sinh, §3.5) | 42/44 file parse, 0 lỗi lexer — **xong và vượt**: 44/44, 0 câu phục hồi |
| P0.3 | Đổi tên S/G/X + chiếu sang nhãn oracle | `agreement ≥ 95%` trên 5 787 site |
| P0.4 | Sửa số liệu ở `PROPOSAL.md`, `README.md`, `REPORT.md`, `METRICS.md` | không còn câu "≈49%" không nhãn; Poco 83,0%; 3/4 ca `Local` |
| P0.5 | `EXTENSION.md` §2 + `PROPOSAL.md` bản 5 ask | đọc độc lập, không cần hỏi thêm |

**P1 — giả thuyết**

| # | Việc | Xong khi |
|---|---|---|
| P1.1 | Bảng H1–H6 + phản chứng (§5) | mỗi H có fixture trong Loki + số đo + số dự phóng |
| P1.2 | Bản đồ `selfhost/`: file → hạng mục → site A/B1/C2 | bảng in được từ `measure_vyn.py`, 31 file |
| P1.3 | Fixture cho 3 lỗ H6 (has_mutable, check_store, C1 trong unsafe) | chạy trên **Loki**, mô tả đúng hành vi Vyn đọc từ spec |

**P2 — hợp đồng chỉ đọc có kiểm**

| # | Việc | Xong khi |
|---|---|---|
| P2.1 | Workflow `vyn-pinned` (§6) | xanh trên pin, đỏ khi HEAD lệch |
| P2.2 | `measurement.json` (một file, có pin + SHA driver) | tái lập 100% trên máy khác |
| P2.3 | Báo cáo lệch I_NOTES (§2.3) | mở issue upstream kèm số, không kèm chữ |

## 10. Không làm trong repo này

- Không merge Loki vào `vynlang/vyn`.
- Không port thêm module C++ sang subset: câu hỏi retrofit đã chuyển sang corpus đối chứng.
- Không sửa `selfhost/`, không thêm fixture upstream, không mở PR code.
