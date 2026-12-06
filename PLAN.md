# Kế hoạch Vyn Loki Research

- **Trạng thái**: L0 — đang dựng khung, chưa có dòng code nào
- **Repo**: <https://github.com/vynlang/Loki>
- **Thượng nguồn**: <https://github.com/vynlang/vyn> — **chỉ đọc**, không sửa
- **Thiết kế kỹ thuật**: [DESIGN.md](DESIGN.md)
- **Luật hiện hành của Vyn**: [spec/ownership.md](spec/ownership.md)

---

## 1. Mục tiêu

Trả lời bốn câu hỏi bằng số liệu, không bằng cảm nhận:

| Mã | Câu hỏi | Trả lời bằng |
|---|---|---|
| **RQ1** | Pattern OOP nào borrow-check được mà không cần `unverified`? | `S` — tỉ lệ pattern sạch |
| **RQ2** | Luật temporary / TLE / `T&&` nào bắt đúng dangling mà không phá code C++ hợp lệ? | `D`, `F` |
| **RQ3** | Lifetime động của runtime ngoài (V8 `HandleScope`) có mô hình hoá được bằng lifetime tĩnh không? | fixture `F-GC-*` |
| **RQ4** | Luật nào port được về borrow checker hiện tại của Vyn (lexical, theo tên biến)? | §6 |

Kết quả cuối là **spec delta + fixture**, không phải một bản vá compiler.

## 2. Nguyên tắc

| # | Nguyên tắc | Nội dung |
|---|---|---|
| P1 | **Đo trước khi xây** | Mỗi luật phải có số liệu; không thêm luật vì "thấy hợp lý" |
| P2 | **Một luật, một fixture** | Luật không có fixture đỏ là một điều ước |
| P3 | **Không có escape hatch thứ ba** | Chỉ `unsafe` và `unverified` như Vyn |
| P4 | **Không sửa thượng nguồn** | `selfhost/`, `docs/`, `spec/` là chỉ đọc trong repo này |
| P5 | **Frontend tối giản** | Không viết compiler C++ đầy đủ; subset đủ để chứng minh luật |
| P6 | **Kết luận kèm chỗ đọc được** | Tên fixture + dòng, không "theo kinh nghiệm" |
| P7 | **Viết kill criteria trước** | Biết trước thế nào là thất bại, để không tự lừa mình |

## 3. Phạm vi

| Trong phạm vi | Ngoài phạm vi |
|---|---|
| Place-based borrow (field, index, deref) | Threads, `Send`/`Sync`, data race |
| `this`, reborrow, upcast, gọi ảo | Exceptions, `constexpr`, reflection |
| Temporary, TLE, `T&&` move effect | Codegen LLVM, tối ưu |
| Foreign handle, GC scope, FFI | Parser C++ đầy đủ, templates phức tạp |
| NLL-lite trên CFG | Borrow qua coroutine / async |

Templates: chỉ chấp nhận **sau monomorphize** (giống Vyn: instantiate ở HIR, check ở MIR).
Forwarding reference (`T&&` suy diễn) nằm ngoài phạm vi — xem DESIGN §9.

## 4. Lộ trình

| Phase | Tuần | Nội dung | Điều kiện ra |
|---|---|---|---|
| **L0** | 1 | Bảng delta ngữ nghĩa, 10 pattern OOP, định nghĩa metric | DESIGN §3–§6 được review; 10 pattern có phán quyết dự kiến |
| **L1** | 1–2 | Heimdall: lexer/parser subset, HIR place, CFG | 20 chương trình parse + dump CFG; lỗi có `line:col` |
| **L2** | 1–2 | Borrow core: place, field-disjoint, `mutable` | 20 fixture (10 âm + 10 dương) đúng kỳ vọng |
| **L3** | 1 | `this`, reborrow, upcast, two-phase call | Pattern *observer* và *polymorphic container* sạch |
| **L4** | 1–2 | Temporary, TLE, move effect của `T&&` | Fixture dangling bị bắt hết; 3 ca TLE hợp lệ được chấp nhận |
| **L5** | 1 | Foreign handle, scope token, FFI | Handle thoát scope bị từ chối; dùng hợp lệ được chấp nhận |
| **L6** | 1 | Emit C++17 + clang, mutation test, báo cáo, spec delta | Báo cáo số liệu + delta sẵn sàng cho Vyn |

Tổng: **8–11 tuần** cho một người, **không** tính thời gian viết frontend C++ đầy đủ.
Mỗi phase là một commit/tag; phase sau không mở khi phase trước chưa đạt điều kiện ra.

### 4.1 Cổng đo lường G1–G3 (chèn trước L2)

| Phase | Việc | Điều kiện ra | Nếu trượt |
|---|---|---|---|
| **G1** ✅ | Oracle 40 unit: bốc ngẫu nhiên từ Zane `src` + Poco `Foundation/src`, đọc tay, tự cho hộp, so với `classify_cpp.py` | **0 false-A**; đồng thuận ≥ 85% trên lớp C | Sửa luật, chạy lại M1 **một lần** thành v4, công bố diff. **Kết quả (M5):** v3 sai 9/20 unit A → 30/40; sửa luật một lần (v4) → **39/40**, còn 1 false-A (API VxWorks). Đóng băng ở v4 |
| **G2** ✅ | Port module thứ hai (`Zane/libs/http/http_parser.cpp`, 275 dòng, không V8) + `SUBSET.md` | **≥ 60% unit trên đường dữ liệu nằm trong A**, L1 0 diagnostic. **Kết quả (M6):** 90.9% toàn module, 7/7 unit đường dữ liệu hộp A, L1 sạch, 1 `unsafe` (`strtoll`) | Luận điểm "thu hẹp vùng nguy hiểm" sai ⇒ dừng, viết báo cáo phủ định, không làm L2 |
| **G4** ✅ | Audit mù **không tầng** 2 × 100 unit trên khung 36 614 unit; nhãn tay không nhìn hộp; chấm bằng `audit.py` (Wilson 95%) | **Có được sai số toàn cục** — thứ M5 không đo được. **Kết quả (M7):** hai mẫu độc lập cùng **71.0%**, precision(A) ≈ 0.65 ⇒ công bố cặp (thô, hiệu chỉnh). Dụng cụ lên v6 rồi đóng băng (D18). **Nối tiếp (M8, G4b):** mẫu **tầng** 3 × 100 unit: Poco 83.0% (gộp hai mẫu 77.2%), Zane 92.0%, pcg 92.0%; precision 0.74/0.94/0.93 ⇒ `A%` hiệu chỉnh **≈49%** | Nếu false-A > 10%: **không** được trích `A%` như tỉ lệ an toàn, phải công bố cặp (thô, hiệu chỉnh). Điều này **đã xảy ra** — chính là D17 |
| **G5** ✅ | Đo `D`: 17 ca lỗi + 19 ca đúng, mỗi ca đúng một lần kiểm bị bỏ, chạy trên L1 đóng băng (`research/report_d.py`) | Phân bố `A%` không nói được dụng cụ có *bắt* lỗi không — đây là câu hỏi an toàn, và là lý do tồn tại duy nhất của Heimdall | **Kết quả (M9):** `D` = **13/17 = 76.5%**, `F` = **1/19**. 4 ca trượt: 2 do thiếu kiểu (alias `Local` không có `v8::`), 1 do reference buộc vào call, 1 do gán handle vào field |
| **G6** ✅ | Port thứ ba **chạm FFI**: `Poco::Thread` (`Thread_POSIX.cpp`, 608 dòng) viết lại theo tập con, đo hộp và `unsafe` | Hai port đầu đều né ranh giới, nên chưa có bằng chứng nào cho hộp B — và `pthread_create(..., this)` đúng là ca M8 đã chỉ mặt (`void*` mang `this`) | **Kết quả (M10):** 21 unit, A = 5 (23.8%); gộp 3 port 52.3% (trước 78.3%). 8 khối `unsafe` / 23 dòng (11.7%). Ngôn ngữ thiếu ba thứ: shared handle, guard RAII, đường hợp pháp cho `this` qua C |
| **G3** | L2: point-set region + `L0130` + 5 fixture | Chỉ mở khi một port tạo ra ca thật (loan sống qua field bị move) | Nếu không có ca thật, `L0130` là đồ trang trí — không làm |

G1 và G2 đều **có thể phủ định** kết luận đã công bố. Đó là lý do chúng đứng trước L2: L2 hiện không có chỗ chạy
(call site bị miễn theo R3/R6), còn G1/G2 kiểm chính dụng cụ và chính luận điểm di cư.


## 5. Số liệu và tiêu chí

| Ký hiệu | Định nghĩa | Ngưỡng |
|---|---|---|
| **A%** | Tỉ lệ hàm trong corpus C++ thật rơi vào hộp A, **đo theo lớp code** (DESIGN §9, METRICS M2). Luôn ghi **hai vế**: thô (dấu hiệu cú pháp) và hiệu chỉnh bằng precision đo được **của từng corpus** — Poco 0.74, Zane 0.94, pcg 0.93 (M8, D17); gộp ⇒ ≈49% | ≥ 0.75 tốt; < 0.50 = kill — nhưng phải nêu lớp, và phải nói vế nào |
| **S** | Tỉ lệ pattern OOP check sạch, không cần `unverified` | ≥ 0.70 |
| **U** | Số site `unverified` trên 1000 dòng, **tách theo feature** | không trần cứng; đọc phân bố |
| **D** | Tỉ lệ bug tiêm vào (dangling, double-move, dangle-sau-move) bị bắt | = 1.00 trên tập bug phân loại được |
| **F(A)**, **F(B)** | False positive trên code hợp lệ, đo riêng từng hộp | ngân sách theo lớp (D9), **không `= 0`** |

**Kill criteria** (dừng và thiết kế lại, không merge): `A% < 0.50`, hoặc `S < 0.50`,
hoặc `F(A) > 0.05`, hoặc `D < 1.00` ở L4. Ngân sách `F` là khởi điểm, hiệu chỉnh
sau lần đo corpus thật đầu tiên. Một thiết kế sai được phát hiện sớm là kết quả tốt.

**Cách đo**: chạy Heimdall trên `fixtures/` + 10 pattern, đếm bằng script, ghi số vào
`METRICS.md` kèm commit hash. Không đo bằng trí nhớ.

**Cách kiểm dụng cụ**: audit mù, **tầng theo corpus**, tối thiểu 100 unit mỗi corpus, nhãn tay không nhìn
hộp, chấm bằng `research/audit.py` (Wilson + cluster bootstrap theo file). Một mẫu không tầng chỉ đo được
corpus chiếm đa số — đừng suy ra cho corpus khác (D19).

## 6. Đường hợp nhất về Vyn

1. **Spec delta** — mỗi luật thành một mục trong `spec/ownership.md` (hoặc file mới
   `spec/ownership_nll.md`), kèm ví dụ đúng/sai.
2. **Fixture** — port sang `selfhost/corpus/` đúng khuôn `corpus/hir|mir/...`.
3. **Khoảng cách model** — Vyn hôm nay là lexical theo tên biến; lab là place-based
   NLL-lite. Chênh lệch này phải viết thành các mục `I11+` trong `PLAN.md` của Vyn,
   không giả vờ là port 1:1.
4. **Không** sửa `selfhost/` từ repo này.

## 7. Rủi ro

| Rủi ro | Xác suất | Tác động | Giảm thiểu |
|---|---|---|---|
| Scope creep ở frontend | cao | chết dự án | subset L1 cố định; không template trước L4 |
| Over-reject làm mất giá trị | trung bình | S thấp | pattern OOP thật ở L0, đo sớm ở L2 |
| NLL-lite quá phức tạp | trung bình | trễ L2 | bắt đầu bằng liveness trên CFG, không tối ưu |
| `T&&` effect không đóng được | trung bình | sai âm | mặc định bảo thủ (move tại call site) |
| Không có V8 để test | cao | RQ3 yếu | fixture giả lập `HandleScope` bằng token |
| Sức ép sửa Vyn sớm | trung bình | vỡ golden | P4: repo này chỉ đọc thượng nguồn |

## 8. Nhật ký quyết định

| Mã | Quyết định | Trạng thái |
|---|---|---|
| D18 | **Đóng băng bộ đo ở v6.** v6 sửa bốn lỗi cú pháp (`new`/`delete` chưa từng được đếm; con trỏ trong chữ ký trả về/con trỏ không tên; `::write`/`pthread_*`; `return *this;` bị đọc là khai báo con trỏ). Nhưng 21/23 ca false-A còn lại là mức **kiểu** — member deref mà kiểu khai báo ở file khác, typedef `Ptr`/`AutoPtr`, `make_shared` — nên không luật regex nào với tới. Từ đây **không thêm luật**; muốn vượt phải resolve tên (frontend), ngoài phạm vi lab | ✅ chọn |
| D19 | **Mẫu phải tầng, và CI phải bootstrap theo file.** Mẫu “không tầng” trên ba corpus thực chất là mẫu Poco (96.8% khung), nên nó không nói được gì về Zane/pcg — M7 đã báo sai số cho cả ba bằng một hệ số chung. M8 sửa: 100 unit mỗi corpus, và vì unit trong cùng một file tương quan mạnh (`SQLExecutor.cpp` cho hàng chục `_pSession->`), khoảng tin cậy dùng **cluster bootstrap theo file** (hiệu dụng ≈2.7: nửa rộng 5.8 điểm thay vì 3.5). Thiết kế mẫu là một phần của phép đo | ✅ chọn |
| D20 | **`D` đo trên ca viết tay, và một ca đúng bị báo nhầm là chuyện phải sửa, không phải để ước lượng.** 17 ca lỗi dựa trên 10 pattern + fixture hiện có, người viết dụng cụ tự chọn hình dạng ⇒ `D`=76.5% là cận trên lạc quan, và `F`=1/19 là kết quả *đúng* cần báo cáo (một chỗ L1 từ chối `T& a = b;`, cách viết phổ biến nhất trong hộp A). Hai phép đo độc lập — audit kiểu + `D` — cùng chỉ một điểm yếu: **dụng cụ không biết kiểu**, nên mọi hướng phát triển tiếp theo (L2, xử lý alias) phải bắt đầu từ bảng kiểu, không phải thêm regex | ✅ chọn |
| D21 | **Hộp B không thể là một alias; nó phải là một kiểu ngôn ngữ định nghĩa, và tập con cần guard trước khi port module đồng bộ.** Port thứ ba cho thấy `ThreadImpl` cần state dùng chung với C — không có kiểu đó thì lựa chọn duy nhất là con trỏ thô, tức hộp C. Đồng thời bỏ `ScopedLock` làm port *kém an toàn hơn bản gốc* ở khoá (7 khoá / 8 điểm thoát, compiler không giúp). Nên: mọi port tiếp theo phải chạm ranh giới, và ba tính năng — shared handle, guard, `this`-qua-C — vào danh sách thiết kế cho Vyn, **không** vào subset | ✅ chọn |
| D22 | **Hai lỗi dụng cụ v6 phát hiện ở M10 thì ghi, không sửa.** `B_RULES` không khớp `SharedPtr` (lần thứ ba dụng cụ mù chữ viết kiểu, sau M8 và M9), và ngoặc không cân làm `scan_region` dừng im lặng (11/1 756 file Poco bị quét dưới 50%, ~587 unit thiếu ≈2%). Sửa chúng là v7 — tức mở lại mọi con số đã công bố — nên để nguyên và ghi rõ: mọi so sánh port-vs-gốc mà bản gốc bị quét cắt **không được dùng làm bằng chứng** | ✅ chọn |
| D17 | **`A%` thô không phải `A%` thật.** Audit mù (M7: 2 × 100; M8: tầng 3 × 100) cho precision(A) 0.74 (Poco), 0.94 (Zane), 0.93 (pcg); trên Poco một phần tư số unit dụng cụ gọi A thật ra chạm ranh giới. Hệ quả: gộp 66.0% thô ⇒ **49–59%** thật (M11: 54.3% trọng số corpus, 59.1% precision gộp, 49.1% chỉ với precision gộp Poco cũ), Poco ∈ [44.6, 54.9]% — ngưỡng kill 0.50 rơi *trong* dải, không thể tuyên bố “qua” hay “trượt”. Đọc ngưỡng đó là "không thể khai báo an toàn C++ viết như hiện tại", **không** phải "dừng dự án": đường đi là viết lại (G2 90.9%), không phải chú thích thêm | ✅ chọn |
| D1 | Frontend: subset tự viết trước, `clang -ast-dump=json` sau để kiểm chứng trên C++ thật | ✅ chọn |
| D2 | Model: place-based + NLL-lite, không dùng lexical counting | ✅ chọn |
| D3 | `T&&`: move effect tường minh trên chữ ký; mặc định bảo thủ | ✅ chọn |
| D4 | Foreign: handle + scope token, không borrow vào bộ nhớ GC | ✅ chọn |
| D5 | `mutable` field: bắt buộc `unverified` | ✅ chọn |
| D6 | Emit C++17 thay vì codegen LLVM | ✅ chọn |
| D7 | Frontend: **Vyn-subset tự viết**. clang `-ast-dump=json` chỉ là **oracle offline** để đo tần suất trên C++ thật — không nằm trong đường biên dịch | ✅ chọn |
| D8 | **Không có `T&&` trong ngôn ngữ.** Move là `move()` tại call site; trục thật là **relocation**: moved-from = *uninitialized*, kiểu chia `relocatable` / `pinned`. `T&` được **định nghĩa lại** thành view có exclusivity (hộp A); `T&`/`T&&` ngữ nghĩa C++ chỉ tồn tại ở hộp C | ✅ chọn |
| D9 | Bác `F = 0`. Thay bằng **phân lớp A/B/C** + ngân sách false positive theo lớp; con số quyết định là `A%` trên corpus C++ thật | ✅ chọn |
| D15 | **Thứ tự G1 → G2 → G3.** Đo đúng dụng cụ trước (G1, xong: M5), rồi kiểm luận điểm di cư (G2), rồi mới làm region (G3). L2 không mở khi chưa có ca thật cần nó | ✅ chọn |
| D14 | **Dụng cụ v3**: quét cả chữ ký; `thread_sync`/`gc_scope` là hộp C. Hệ quả: `A%` giảm 5–7 điểm, và ngưỡng kill `A% < 0.50` chỉ áp **theo lớp đã khai báo trước khi đo** (Zane: `.` 88.4%, `http` 48.7%, `module` 6.4% sau v5) | ✅ chọn |
| D13 | **Port một module thật trước khi làm L2.** Kết quả M4: luật borrow không chặn phần dữ liệu; nút thắt là *khai báo ranh giới* (mutex, GC scope) — thứ checker không kiểm và `A%` không thấy. Ưu tiên: công cụ đo đúng (v3), rồi mới tới region | ✅ chọn |
| D11 | **Công bố số đo kèm revision của bộ đo.** Sáu lần số đã đổi (docs 79.5→78.4, pcg 91.6→86.3→87.7→90.8, Zane 56.0→50.5→46.9→34.5→35.3, Poco 83.9→78.3→75.7→77.2, gộp 83.2→83.0→77.4→74.6→76.1) vì dụng cụ được hiệu chuẩn *sau* khi đo. Hai lần gần nhất không ra từ trực giác: v4 từ **oracle** (M5, 40 unit đọc tay), v5 từ **port** (M6, một class 11 method bị lan C). Đời **v6** (pcg 88.5, Zane 34.5, Poco 66.8, gộp 66.0) ra từ **audit mù** (M7) — lần đầu con số đổi vì *phép đo dụng cụ*, không vì một port hay một oracle nhỏ. Từ nay: fixture phải xanh trước, số mới được ghi; số cũ bị thay, không được trích lại; và `A%` phải công bố **hai vế** (thô / hiệu chỉnh, D17) | ✅ chọn |
| D16 | **Port là bài kiểm tra dụng cụ, không chỉ là minh hoạ.** Cả hai lần số đo bị sửa có bằng chứng (v4, v5) đều lộ ra khi *viết* code bằng ngôn ngữ đích. Hệ quả: mỗi port mới phải chạy lại bộ đo trên chính port đó và so với bản gốc | ✅ chọn |
| D12 | **Heimdall là oracle cho fixture, không phải checker corpus.** Đo M3: sau khi xoá tiền xử lý, bộ parse nhận 16/619 file C++ thật (2.6%). Mở rộng parser là một dự án riêng; không hứa "quét được Zane/Poco" | ✅ chọn |
| D10 | Biên ngoại lai là **kiểu**, không là quy ước: F7 = handle gắn thread sở hữu, chuyển thread chỉ qua `dispatch` có cap. Hệ quả: `A%` áp **theo lớp** (Zane: `src/` 87.1%, `module/node` 37.9%, `server` 31.5%) — không áp theo repo | ✅ chọn |

### Nguồn cho D7–D9

- [P3390R0 — Safe C++](https://safecpp.org/draft.html) (Baxter, Mazakas): borrow checking trên MIR + **relocation object model**.
- [Memory Safety without Lifetime Parameters](https://safecpp.org/draft-lifetimes.html): chính tác giả kết luận `T&`/`T&&` legacy **không thể** làm an toàn — exclusivity là invariant toàn chương trình.
- [P1179R1 — Lifetime safety](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2019/p1179r1.pdf) và [P3465R0](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2024/p3465r0.pdf): profile lifetime hứa 2015, đến 2024 vẫn phải xin thành TS.
- [P3081R2 — Core safety profiles for C++26](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2025/p3081r2.pdf).
- Zane `b8c54cc` + trantor: `src/module/builtin/main_thread_dispatch.hpp`, `server.hpp:64-73`, `request.cpp:121-134` (METRICS M2).
- [Why Safety Profiles Failed](https://www.circle-lang.org/draft-profiles.html): profile không suy được aliasing/lifetime/safeness từ khai báo C++.
- [Thực nghiệm 5 mẫu lỗi, Clang 23.1 / GCC 16.2 / MSVC 19.51](https://wrocpp.github.io/toolset/lifetime-safety-2026/): không tool nào bắt mẫu *field view trỏ vào object bị move*.

## 9. TODO

- [x] L0: bảng delta §3 của DESIGN.md, 10 pattern
- [x] L0: `METRICS.md` + script đo (M0–M3)
- [x] L1: lexer/parser subset, place, loan, `L0101`/`L0120`/`L0150`
- [ ] L1: CFG dump + region theo point
- [x] v3 bộ phân hộp: chữ ký + marker đồng bộ/GC scope, chạy lại 3 corpus (M1 v3)
- [x] G1: oracle 40 unit → M5, sinh ra bộ đo v4
- [x] G2: port `http_parser.cpp` (11 unit, 90.9% A) + `SUBSET.md` → M6, sinh ra bộ đo v5
- [x] G4: audit mù 2 × 100 (M7) rồi tầng 3 × 100 (M8) → bộ đo v6 đóng băng; `A%` hiệu chỉnh 49–59% (M11)
- [x] M11: kiểm chứng độc lập tại `vyn@a1fac03` (chỉ đọc) → `EXTENSION.md` + `PROPOSAL.md` bản 5 ask
- [x] `REPORT.md`: báo cáo tổng hợp tự chứa (câu hỏi → phương pháp → số → cái chuyển được → sai số)
- [x] G5: đo `D` trên 36 ca (17 dương / 19 âm) → **76.5%**, `F` = 1/19 (M9). 4 ca trượt đều do *thiếu kiểu* hoặc *thiếu place*
- [ ] L2: borrow core + 20 fixture
- [ ] L3: reborrow/upcast/two-phase + 2 pattern
- [ ] L4: temporary/TLE/`T&&` effect
- [ ] L5: foreign/GC scope token
- [ ] L6: emit C++17, mutation suite, báo cáo, spec delta