# Báo cáo v2 — Safe + OOP cho Vyn 0.7.0 (Loki M0–M7)

- **Ngày**: 2026-12-25
- **Trạng thái**: **báo cáo cuối v2** — tổng hợp bằng chứng M0–M7; không thay thế
  số liệu lịch sử v1 trong `METRICS.md`/`REPORT.md`.
- **Baseline thượng nguồn**: Vyn 0.7.0 / Olympia commit
  `106d8d24d9d1cfd9f0d8a2a8f0bc89a8ea959801` (`106d8d2`), ngày 2026-12-23;
  đối chiếu `D:\project\Ivy\ivyc\spec\ownership.md` cập nhật 2026-12-20.
- **Loki**: commit `bddb08a` (M0–M7; M2–M7 đã commit/push) + bản làm sạch
  tài liệu gửi lại Vyn ngày 2026-12-25; mọi số v2 của M2–M7 được ghi kèm hash
  dụng cụ để nhận diện đúng revision.
- **Phản hồi thượng nguồn (2026-12-25)**: issue 0001 đã được sửa tại Vyn
  `c2914b2` (chỉ tài liệu; Loki kiểm lại không còn lệch); issue 0002 được
  xác nhận, chưa quyết; issue 0003/SPEC-DELTA/56 fixture được ghi nhận là
  proposal, kèm yêu cầu làm sạch các mục trong `HANDOFF-VYN.md` (bản này đã
  xử lý).
- **Bàn giao cuối (2026-12-26)**: xem [`FINAL-REPORT.md`](../FINAL-REPORT.md)
  — 0001 resolved (`c2914b2`); 0002 resolved trên Vyn `0.7.1` (phương án A:
  `493eac2`, `4f45937`, `14f7020`); 0003 acknowledged và gói 56 fixture đã
  đóng băng (`fixtures/proposed-upstream/FREEZE.sha256`); không còn issue mở,
  không mở finding mới.
- **Ranh giới**: Loki chỉ đọc `D:\project\Ivy\ivyc` và
  `D:\project\vyn-iris`; không sửa compiler Vyn, không ghi vào
  `selfhost/corpus/`, không sửa golden. Các fixture đề xuất chưa được chạy
  trên Vyn 0.7.0 thật.
- **Giải thích tương tác**: [`research/interactive/index.html`](interactive/index.html)
  — code bên trái, cây sự sống của biến bên phải, 5 kịch bản M1–M5/M7
  (vòng đời, place-based borrow, NLL, contract runtime, lowering trap `L0190`).

## 0. Tóm tắt một trang

Loki trả lời câu hỏi Q6 bằng một gói có thể chuyển giao: **28 delta ID** trong
[`SPEC-DELTA.md`](../SPEC-DELTA.md), **56 fixture đề xuất** trong
[`fixtures/proposed-upstream/`](../fixtures/proposed-upstream/), **3 bản nháp
issue** trong [`issues/`](../issues/README.md), và báo cáo này. Trên tập lab:

| Kết quả | Số | Nguồn |
|---|---|---|
| Câu hỏi OOP đầu tiên `S` | **7/10 = 0.70** | M1d, `c729d7f`, `research/measure_s.py` |
| Bắt bug lifecycle phân loại được (M2) | **14/14 = 1.00** | `bddb08a` (M2), `research/measure_d.py` |
| Bắt bug borrow/lifetime phân loại được (M3) | **16/16 = 1.00** | `bddb08a` (M3), `research/measure_borrow.py` |
| Bắt bug contract phân loại được (M4) | **19/19 = 1.00** | `bddb08a` (M4), `research/measure_contract.py` |
| Mutation lowering bị bắt (M5) | **14/14 = 1.00** | `bddb08a` (M5), `research/measure_lowering.py` |
| False-positive lowering trên fixture dương (M5) | **0/29 = 0.00** | `bddb08a` (M5), `research/measure_lowering.py` |
| Fixture `.loki` qua runner | **73/73 PASS** | M2–M4, `research/run_fixtures.py` |
| Unit test M1–M7 | **190 OK** (16+15+8+31+42+38+23+7+10) | M1a–M7; M7: `research/test_m7.py` |
| Lean narrow spike (M6) | **491 dòng**, `dropElaboration_sound`, không `sorryAx` | `lean/M6DropElaboration.lean`, Lean 4.37.1 core |
| Cú pháp Vyn 0.7 đọc được (M7) | **39/51 clean** (27/37 selfhost + 12/14 std), 258 recovered | `research/vyn_front.py --up` trên `106d8d2` |

Không có số nào ở bảng trên được dùng để tuyên bố toàn bộ mô hình an toàn
Loki/Vyn đã được chứng minh hoặc đã được thượng nguồn chấp nhận.

## 1. Câu hỏi

| Mã | Câu hỏi | Câu trả lời trong báo cáo |
|---|---|---|
| **Q1** | OOP viết theo kiểu Vyn (`this`, kế thừa, method, field, two-phase call) đi qua một luật place-based được bao nhiêu phần? | `S = 7/10 = 0.70` trên 10 pattern chọn tay; 3 pattern không sạch (`p07` mutable, `p08` copy-ctor `L0170`, `p09` chu trình) và 3 pattern sạch còn giới hạn mô hình (`p03` upcast, `p05` callback box B, `p06` two-phase) — chi tiết `METRICS.md` M14.3 |
| **Q2** | Vòng đời giá trị copy/move/drop hạng nhất cần luật gì mà không phá ngữ nghĩa copy? | M2: owned place, move-state theo place, drop flag/drop elaboration, `move()`/`drop()` lab, O3; `D = 14/14 = 1.00`, 13 fixture lifecycle |
| **Q3** | NLL-lite của Vyn phải mở rộng gì cho field-disjoint, reborrow, method và lifetime params? | M3: liveness ngược trên CFG câu lệnh, active loan, invalidating action, lifetime/outlives tối thiểu, B/A/U; `D = 16/16 = 1.00`, 28 fixture NLL |
| **Q4** | Contracts Tier 0 và bất biến OOP giao với borrow ở biên nào? | M4: `requires`/`ensures`/`invariant`, fragment pure/decidable, Liskov syntactic identity, runtime trap `L0183`; `D_contract = 19/19 = 1.00`, bảng giao cắt contract × borrow |
| **Q5** | Một lát cắt Lean hẹp chứng được gì với chi phí ≤ 2 000 dòng? | M6: một luật M2 (drop elaboration/drop flag), 491 dòng Lean core, `dropElaboration_sound`; phần còn lại ghi đầy đủ `not modeled` |
| **Q6** | Cái gì chuyển về Vyn dưới dạng spec delta + fixture, và cái gì phải viết lại? | M7: `SPEC-DELTA.md` (28 delta ID), 56 fixture Vyn 0.7 + thuộc tính đề xuất, issues 0001–0003; phần lab/C++17/Lean không chuyển nguyên trạng |

## 2. Phương pháp và baseline

### 2.1. Baseline và đối chứng

- Đọc mã Vyn 0.7.0 tại `106d8d2`: borrow theo tên (`BorrowState`
  `selfhost/mir/mir_builder.vyn:45`, `check_borrow:1368`), move-state theo tên
  (`hir_builder.vyn:3528`, `mir_builder.vyn:2244`), operand move chỉ bare
  identifier (`mir_builder.vyn:3140–3148`), C1 gate trong `unsafe`
  (`mir_builder.vyn:2822`, `:3148`), doc drift G9 (đã được thượng nguồn
  sửa tại `c2914b2` và Loki kiểm lại; xem `research/baseline-vyn.md` và
  issues 0001–0002).
- Không sửa `D:\project\Ivy\ivyc` hoặc `D:\project\vyn-iris`. `spec/ownership.md`
  trong Loki là snapshot 0.5 cũ, chỉ để đối chiếu lịch sử.
- `spec/ownership.md` thượng nguồn chỉ được đọc; bản tại `c2914b2`
  (2026-12-25, chỉ tài liệu) đã cập nhật tham chiếu dòng theo `106d8d2`; Loki
  kiểm lại các tham chiếu issue 0001 không còn lệch (xem issue 0001).

### 2.2. Hai front-end và các dụng cụ đo

- `.loki` subset + `research/heimdall_l1.py`: checker lab cho place, loan,
  lifecycle, NLL-lite, lifetime và contract Tier 0.
- `research/contract_runtime.py`: boundary evaluator M4, trap xác định `L0183`.
- `research/lowering.py`: reference lowering `.loki` → C++17, runtime trap
  `L0190` (bounds/body div-mod) và `L0183` (contract/invariant), harness tự
  động; biên dịch/chạy bằng `clang++` khi có toolchain.
- `research/vyn_front.py`: lexer/parser Vyn 0.7 **chỉ đọc**, dùng kiểm cú pháp
  spec delta/fixture đề xuất; không phải checker ngữ nghĩa Vyn.
- `lean/M6DropElaboration.lean`: Lean 4.37.1 core, không mathlib.
- Mỗi luật có fixture header máy kiểm (`run_fixtures.py` cho `.loki`); M7 sinh
  fixture đề xuất trực tiếp từ các fence ```vyn của `SPEC-DELTA.md`.

### 2.3. Hash dụng cụ chính (M2–M7)

| File | SHA-256 |
|---|---|
| `research/vyn_front.py` | `922fae5b028717872e4628ffb95928e58b85974765a5bfd4be00fd6e8ce12293` |
| `research/heimdall_l1.py` | `06508d02974b05037aad9d3612abea4984ae25f77546f0ffae8f4a1252cd6a80` |
| `research/lowering.py` | `d34af77976502840d20eeb1e8581162ab3b94940a8d3ec0599d56bf0baa747c4` |
| `research/contract_runtime.py` | `be3e8c462240248c2a179f1182431af66515aa3bcabd38137227a5d0a3bfa791` |
| `research/measure_s.py` | `e85d8ec9ea742a21d2036e0020b1bda522fc9b31492e03b1152620f02732625e` |
| `research/measure_d.py` | `cebae19ccb6eaf22cbbfed23e4302e8206ccd1f9da68506a21b6b15faeeda12a` |
| `research/measure_borrow.py` | `acf4688ad98c81d9588de924e9314a1d18a369ce02f59124de86d3b8f4ed7f61` |
| `research/measure_contract.py` | `6f6816e1a2484b82715b04bd13e1e5a0f9c8b4b3872366246b7bd911032578d0` |
| `research/measure_lowering.py` | `f81d8a54c4cc8ebc06fc7351d64292d078a81947ec2f50b07a144b0d344f8029` |
| `research/run_fixtures.py` | `0bcc9791f8574eb9982d5b06c70a092fe0c5be85f8cd2c81c6ee5bf50d533aa6` |
| `research/test_m2.py` | `0af204a15456d8723a918ca9ca510111e5b70c54a6ffd0454cc3ff3531862788` |
| `research/test_m3.py` | `6b2ce690cfc51530226c58afc339f9a253b79d95608eddb77b7d0b3186068311` |
| `research/test_m4.py` | `698ee71acb7d1c8a5b0dd52ba5edfb18b2dc173a626a1c3992ff2d83a0cf851a` |
| `research/test_m5.py` | `75e2a4723ca2347a42afb493bd1d0295ebbac42c688fabd0ffeaf0d451b38e66` |
| `research/test_m6.py` | `482a00891fe649b52c3dcd78a726c6a3dad02e1397b75d4479b2a94e21774096` |

## 3. Số liệu và bằng chứng

### 3.1. Số đo lab (mọi con số kèm commit/revision dụng cụ)

| Hạng mục | Kết quả | Commit / revision | Bằng chứng |
|---|---|---|---|
| `S` (10 pattern OOP) | 7/10 = 0.70 | Loki `c729d7f`; `measure_s.py` hash `e85d8ec9…` | `research/measure_s.py`; METRICS M14 v2 |
| `D` lifecycle (M2) | 14/14 = 1.00; unclassified 5 | Loki `bddb08a`; `measure_d.py` hash `cebae19c…` | 13 fixture lifecycle; 31 test M2; METRICS M15 v2 |
| `D` borrow/lifetime (M3) | 16/16 = 1.00; unclassified 5 | Loki `bddb08a`; `measure_borrow.py` hash `acf4688a…` | 28 fixture NLL; 42 test M3; METRICS M16 v2 |
| `D_contract` (M4) | 19/19 = 1.00 (static/borrow 15, runtime 4); unclassified 6 | Loki `bddb08a`; `measure_contract.py` hash `6f6816e1…` | 22 fixture contract; 38 test M4; METRICS M17 v2 |
| `D_m5` / `F_m5` (M5) | 14/14 = 1.00 / 0/29 = 0.00 | Loki `bddb08a`; `measure_lowering.py` hash `f81d8a54…` | 29/29 fixture dương compile+run, 44/44 âm bị chặn, 23 test M5; METRICS M19 v2 |
| Fixture `.loki` | 73/73 PASS (10 borrow + 13 lifecycle + 28 nll + 22 contracts) | Loki `bddb08a` (M2–M4); `run_fixtures.py` hash `0bcc9791…` | `python research/run_fixtures.py` |
| Unit test M1–M6 | 180 OK (16+15+8+31+42+38+23+7) | Loki `c729d7f` (M1) + `bddb08a` (M2–M6); hash từng `test_m*.py` | M14–M20 |
| Unit test M7 | **10 OK** | Loki `bddb08a`; `research/test_m7.py` | `python research/test_m7.py` |
| Lean M6 | 491 dòng; axiom chính `[propext, Classical.choice, Quot.sound]`; không `sorryAx` | Loki `bddb08a`; `lean/M6DropElaboration.lean` hash `b7d9ab96…` | `lean lean/M6DropElaboration.lean`; METRICS M20 v2 |
| Cú pháp Vyn 0.7 đọc được | **39/51 clean**, recovered 258 (27/37 selfhost, 12/14 std) | Vyn `106d8d2`; `vyn_front.py` hash `922fae5b…` | `python research/vyn_front.py --up D:\project\Ivy\ivyc` |
| Cú pháp Vyn trước sửa M7 | 35/51 clean, recovered 307 | Vyn `106d8d2`; baseline `vyn_front.py` trước M7 | M7 parser delta; không sửa upstream |
| Delta + fixture đề xuất | 28 delta ID; 56 fixture (28 ok/reject); 57 fence ```vyn parse 0 recovery | Loki `bddb08a`; `vyn_front.py` hash `922fae5b…` | `SPEC-DELTA.md`; `fixtures/proposed-upstream/manifest.tsv`; `test_m7.py` |

Phân bố fixture đề xuất: `native` 28, `proposed-attr` 16, `proposed-builtin`
2, `lowering` 10; theo tầng: `checker` 48, `runtime` 6, `lowering` 2.

### 3.2. Quyết định `L0190` (M7)

`L0190` được chốt là **mã trap runtime chính thức của code emit** cho bounds
(`loki::at`) và chia/modulo 0 trong thân hàm (`loki::div`/`loki::mod`), định
dạng `LOKI-TRAP <code> @ <line>:<col>: <message>` rồi `std::abort()`. `L0183`
giữ nghĩa trap tại biên contract/invariant (kể cả chia/modulo 0 trong
predicate contract). Không mã nào là chẩn đoán tĩnh của checker, và không mã
nào bị `unverified` suppress. Đây là quyết định của delta, không phải thay đổi
mã nguồn Vyn.

## 4. Cái chuyển được về Vyn

Chuyển được dưới dạng **proposal + fixture** (không phải patch):

1. **Place-based borrow** (D-M1-1..3): `overlaps` theo tiền tố root/field/index,
   field-disjoint, receiver reborrow, two-phase call, method `const`/shared
   borrow; thay cho model theo tên của `BorrowState`.
2. **Vòng đời hạng nhất** (D-M2-1..7): owned place, move theo place, partial
   move, drop flag/elaboration trên CFG, `move()`/`drop()` lab, giữ nguyên
   copy semantics, `unsafe` không tắt move/drop, `unverified` chỉ suppress B1.
3. **NLL-lite trên CFG + lifetime tối thiểu** (D-M3-1..5): liveness ngược,
   active loan, invalidating action, outlives bắc cầu, receiver elision, chẩn
   đoán B/A/U, `L0140` lab.
4. **Contracts Tier 0 + invariant + Liskov** (D-M4-1..7): thuộc tính
   `[[vyn::requires/ensures/invariant]]` đề xuất, fragment pure/decidable, tĩnh
   hoặc trap `L0183`, giao cắt contract × borrow, O3 boundary.
5. **Reference lowering có kiểm soát** (D-M5-1..5): checker gate trước lowering,
   ánh xạ C++17, trap `L0190`/`L0183`, không `unsafe` ngầm, khai báo tường minh
   `UnsupportedFeature` và harness/tên fixture-only.
6. **Fixtures + spec delta + issue drafts**: 56 fixture Vyn 0.7/đề xuất, manifest
   TSV, hướng dẫn đặt vào hai thư mục corpus mới, issues 0001 (G9), 0002 (C1),
   0003 (proposal này).

## 5. Sai số, độ tin cậy và giới hạn diễn giải

- **Không có thanh sai số thống kê cho các số chính** theo nghĩa mẫu ngẫu nhiên:
  `S`, `D`, `D_contract`, `D_m5`, `F_m5` là **đếm xác định trên tập fixture chọn
  tay** (convenience sample) để kiểm luật, không phải mẫu ngẫu nhiên từ code
  thật. Vì vậy không được suy rộng 1.00 thành tỉ lệ bắt bug ngoài đời.
- Nếu minh hoạ độ bất định thống kê khi ép mô hình nhị thức (chỉ để thấy `n`
  nhỏ): khoảng Wilson 95% cho 7/10 là **0.397–0.892**; 14/14 là
  **0.785–1.000**; 16/16 là **0.806–1.000**; 19/19 là **0.832–1.000**;
  0/29 là **0.000–0.117**; 0/44 là **0.000–0.080**. Đây không phải khoảng tin
  cậy của hiệu năng tổng quát, chỉ là cảnh báo cỡ mẫu.
- **S = 0.70** nằm đúng mép dưới ngưỡng "tốt" và trên kill `< 0.50`; 3/10
  pattern không sạch vì feature ngoài M1 (`mutable`, `L0170`, chu trình), nên
  `S` là số của lát cắt M1, không phải của toàn bộ ngôn ngữ.
- **`D = 1.00`** có nghĩa "bắt đủ trên tập phân loại được", không có nghĩa bắt
  mọi bug bộ nhớ: mỗi M2/M3/M4/M5 đều có danh sách ca ngoài mô hình riêng.
- **Kiểm cú pháp M7** dùng `vyn_front.py` của Loki, không phải compiler Vyn
  dựng từ `106d8d2`; `39/51` là con số của front-end đọc, không phải tỉ lệ
  compile của Vyn. Các fixture đề xuất **chưa được chạy** trên Vyn thật.
- **M6** chỉ chứng minh một luật hẹp (drop elaboration/drop flag) với một scope
  từ vựng; không phải chứng minh toàn bộ mô hình an toàn Loki/Vyn hay lowering
  M5.

## 6. Chưa đo được / not modeled (bắt buộc)

### 6.1. Ca ngoài mô hình của từng phép đo

| Nguồn | Ca chưa đo / ngoài mô hình |
|---|---|
| M2 `measure_d.py` (5) | `dangling_return_ref` (`L0140` chưa hiện thực ở thời điểm M2; M3 xử lý tối thiểu), `raw_pointer_use_after_free` (box C), `copy_ctor_alias` (`L0170`), `interior_mutability` (R7 cần `unverified`), `ownership_cycle` (R9 cần `unverified`) |
| M3 `measure_borrow.py` (5) | `raw_pointer_use_after_free`, `copy_ctor_alias` (`L0170`), `interior_mutability`, `ownership_cycle`, `variance_nested_ref` (variance/nested-reference region solver chưa model) |
| M4 `measure_contract.py` (6) | const-method call trong predicate; `length`/index của array/slice; `old`-state/trạng thái trước-sau; lượng từ và predicate đệ quy/inductive; lan truyền contract qua call lồng tùy ý hoặc virtual dispatch; Tier 1 `verified` |
| M5 `measure_lowering.py` (5) | runtime moved-state trap; dynamic dispatch propagation/overload/template/operator overloading; contract clause ngoài fragment M4; runtime borrow/alias check; ABI-compatible layout/MIR/LLVM codegen |
| M6 `lean/README.md` | loops/CFG, tái khởi tạo sau move, partial move field/index, borrow/NLL/lifetime, scope lồng nhau/thứ tự drop, destructor/ABI/trap, `unsafe`/`unverified`, pin/relocation/`T&&`, contracts, OOP/generic/call, parser/HIR/CFG Vyn, lowering M5, toàn bộ mô hình an toàn Loki/Vyn |

### 6.2. Chưa đo được ở mức dự án (không giấu)

- **Chưa build/chạy Vyn 0.7.0** trong M7 và **chưa chạy 56 fixture đề xuất trên
  Vyn thật**; chỉ kiểm cú pháp bằng `vyn_front.py` và đọc nguồn/spec. Golden
  upstream, parser whitelist, diagnostics thật và ABI/Iris chưa được đo lại.
- **Chưa có số `F(A)`/`F(B)` v2 và `U` v2** trên code thật; `A%` chỉ là số v1
  lịch sử, không đo lại trong v2.
- **Chưa có variance/SCC/constraint solver, free-region inference, liveness bên
  trong biểu thức/point-set đầy đủ, `for` header, path-sensitive NLL đầy đủ,
  dropck-lite, `L0141` temporary, `L0130` đầy đủ, `L0160` mutable, `L0170`
  copy-ctor, pin/relocation/`T&&`.**
- **Contracts**: chưa chứng minh bảo toàn invariant qua thân method, chưa gắn
  constructor/destructor/dropck, chưa so sánh ngữ nghĩa mạnh/yếu (Liskov hiện
  là syntactic identity), chưa có overload/virtual dispatch đầy đủ, chưa có
  SMT/interval/flow-sensitive proof, chưa có Tier 1 `verified`.
- **Lowering M5**: chỉ là reference lowering subset lab sang C++17, không phải
  backend sản xuất, không dynamic dispatch/template/operator overload, không
  ABI/MIR/LLVM; fixture runtime/lowering đề xuất còn cần harness thượng nguồn.
- **M6**: không chứng minh loop/CFG, place path, nhiều biến/thứ tự drop, ABI
  destructor, contracts hay toàn bộ hệ thống.
- **M2–M7 đã commit** trong `bddb08a` (M0–M1d ở `c729d7f`; M2–M7 ở
  `bddb08a`); các số M2–M7 gắn với commit này và hash dụng cụ. Bản làm sạch
  gửi lại Vyn ngày 2026-12-25 (sửa issue 0003, tham chiếu revision, số liệu
  README/EXTENSION, bổ sung `research/interactive/`) được ghi ở `METRICS.md`
  M22.

## 7. Kết luận M7 và cổng ra

- **Cổng ra PLAN §5**: có `SPEC-DELTA.md` cuối; có **56 fixture** tương ứng
  cho **28 delta ID**; có manifest + hướng dẫn đặt vào `selfhost/corpus/` mà
  không ghi vào cây Vyn; có báo cáo và 3 issue nháp; mọi fence ```vyn và mọi
  fixture parse sạch bằng `vyn_front.py`; có danh sách "chưa đo được" bắt buộc.
- **Cổng kiểm chứng**: `python research/test_m7.py` kiểm fence, fixture,
  manifest, header, quyết định `L0190`/`L0183`, cross-link issue/README; chạy
  lại toàn bộ M1–M7 và các phép đo lab trước khi chốt.
- **Bước tiếp theo cho thượng nguồn**: xem `issues/0003-spec-delta-fixtures-proposal.md`
  — quyết định cú pháp thuộc tính `[[vyn::...]]`, `outlives`, `drop(p)`, phân
  bố `L0190`/`L0183`, và cách đưa các fixture vào corpus/golden theo quy trình
  của Vyn. Loki không tự mở issue hay sửa cây Vyn.
