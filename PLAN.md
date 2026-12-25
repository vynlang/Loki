# Kế hoạch — Loki: OOP an toàn cho Vyn

- **Ngày**: 2026-12-23
- **Trạng thái**: kế hoạch v2 — bắt đầu lại từ mã nguồn Vyn 0.7.0 (Olympia, `106d8d2`); **M0 đã xong (2026-12-24)**, **M1a đã xong (2026-12-24 — [research/m1a-type-place.md](research/m1a-type-place.md))**, **M1b đã xong (2026-12-24 — [research/m1b-receiver-reborrow.md](research/m1b-receiver-reborrow.md))**, **M1c đã xong (2026-12-24 — [research/m1c-fixtures-mutation.md](research/m1c-fixtures-mutation.md))**, **M1d đã xong (2026-12-24 — `S = 7/10 = 0.70`, [research/m1d-s-measurement.md](research/m1d-s-measurement.md), [METRICS.md](METRICS.md) M14 v2); M1 đạt cổng ra**; **M2 đã xong (2026-12-24 — `D = 14/14 = 1.00`, 13 fixture lifecycle, [research/m2-lifecycle.md](research/m2-lifecycle.md), [research/m2-lifecycle-spec-delta.md](research/m2-lifecycle-spec-delta.md), [METRICS.md](METRICS.md) M15 v2)**; **M3 đã xong (2026-12-24 — `D = 16/16 = 1.00`, 28 fixture NLL, tổng 51/51 fixture, [research/m3-nll.md](research/m3-nll.md), [research/m3-nll-spec-delta.md](research/m3-nll-spec-delta.md), [METRICS.md](METRICS.md) M16 v2)**; **M4 đã xong (2026-12-24 — `D_contract = 19/19 = 1.00`, 22 fixture contract, tổng 73/73 fixture, [research/m4-contracts.md](research/m4-contracts.md), [research/m4-contracts-spec-delta.md](research/m4-contracts-spec-delta.md), [METRICS.md](METRICS.md) M17 v2)**; **M5 đã xong (2026-12-24 — `D_m5 = 14/14 = 1.00`, `F_m5 = 0/29`, 29/29 fixture dương compile/run, 23 test, [research/m5-lowering.md](research/m5-lowering.md), [research/m5-lowering-spec-delta.md](research/m5-lowering-spec-delta.md), [METRICS.md](METRICS.md) M19 v2)**; **M6 đã xong (2026-12-24 — Lean 4.37.1 narrow spike drop elaboration/drop flags, 491 dòng Lean, `dropElaboration_sound`, 7 test, [lean/README.md](lean/README.md), [research/m6-lean-spike.md](research/m6-lean-spike.md), [METRICS.md](METRICS.md) M20 v2)**; **M7 đã xong (2026-12-25 — 28 delta ID, 56 fixture đề xuất, 57 fence ```vyn parse 0 recovery, 10 test M7, [SPEC-DELTA.md](SPEC-DELTA.md), [fixtures/proposed-upstream/](fixtures/proposed-upstream/README.md), [issues/0003-spec-delta-fixtures-proposal.md](issues/0003-spec-delta-fixtures-proposal.md), [research/safe-oop-report.md](research/safe-oop-report.md), [METRICS.md](METRICS.md) M21 v2)** — chương trình M0–M7 đạt cổng ra — xem [research/baseline-vyn.md](research/baseline-vyn.md), [issues/](issues/README.md), `research/run_fixtures.py`, `research/test_m1a.py`, `research/test_m1b.py`, `research/test_m1c.py`, `research/test_m2.py`, `research/test_m3.py`, `research/test_m4.py`, `research/test_m5.py`, `research/test_m6.py`, `research/test_m7.py`, `research/measure_s.py`, `research/measure_d.py`, `research/measure_borrow.py`, `research/measure_contract.py`, `research/measure_lowering.py`
- **Repo**: Loki — thí nghiệm đọc, không sửa thượng nguồn
- **Thượng nguồn**: Vyn `D:\project\Ivy\ivyc` (chỉ đọc). Iris `D:\project\vyn-iris` chỉ dùng làm oracle ABI, không sửa.
- **Ranh giới quyền hạn**: Loki **không có quyền sửa mã nguồn Vyn**. Loki chỉ được viết trong repo Loki:
  tài liệu nghiên cứu, báo cáo, `SPEC-DELTA.md`, fixture, runner/checker và **bản nháp issue** (`issues/`).
  Không tạo commit/PR vào `D:\project\Ivy\ivyc` hoặc `D:\project\vyn-iris`; bản sao `spec/`, `docs/` trong Loki giữ verbatim.
- **Kế hoạch cũ (L0–L6, G1–G6)**: đã lưu ở nhánh `archive/loki-l0-l6` (`0e5d395`).
  Số liệu cũ giữ nguyên trong [REPORT.md](REPORT.md), [METRICS.md](METRICS.md),
  [PROPOSAL.md](PROPOSAL.md), [EXTENSION.md](EXTENSION.md).
- **Tài liệu nền**:
  - [DESIGN.md](DESIGN.md) — thiết kế Heimdall (place, R1–R9, M1–M8, F1–F7, L01xx)
  - [research/safe-c.md](research/safe-c.md) — Safe C/C++ (fork Clang), vì sao Vyn **không** là tập con an toàn của C++
  - [research/safe-cpp-draft.md](research/safe-cpp-draft.md) — Safe C++ D3390: 7 pass MIR, relocation, owned place, drop elaboration
  - [research/contracts.md](research/contracts.md) — contracts 3 tầng (Tier 0 runtime, Tier 1 `verified` + Lean, Tier 2 Rattle)
  - `D:\project\Ivy\ivyc\spec\ownership.md` (Vyn 0.7.0/O3, cập nhật 2026-12-20; chuẩn đối chiếu hành vi)
  - `spec/ownership.md` trong Loki là **snapshot 0.5 cũ** (2026-11-30, chưa có O3) — chỉ để đối chiếu lịch sử, không phải chuẩn v2

---

## 0. Tóm tắt một trang

Loki nghiên cứu **một mô hình "Safe + OOP" thống nhất cho Vyn**: làm sao để
OOP viết theo kiểu Vyn (class, `this`, kế thừa, field, method, temporary,
vòng đời giá trị) nằm trong vùng an toàn **mặc định**, với đúng hai biên
`unsafe` và `unverified` — không thêm escape hatch nào khác.

Đây **không** phải đường "C++ siêu tập có tập con an toàn" (đường đã bị bác
trong `research/safe-c.md` §0). Cũng **không** phải chép lại D3390: D3390 là
đề xuất giữ tương thích C++ (opt-in từng file, mô hình uninit-by-default, `rel`/`cpy`
bắt buộc); Vyn là ngôn ngữ độc lập, an toàn mặc định, nên chỉ **vay ý tưởng**
và phải ghi rõ phần nào vay, phần nào từ chối.

**Việc đầu tiên phải làm (M1)** là nâng Heimdall từ "theo tên biến" lên
**bảng kiểu + place** cho một lát cắt chạy được: `r.w` và `r.h` khác nhau,
`this.side` là một place, gọi method là reborrow trên receiver, caller
two-phase không bị chặn oan. Sau đó mới tới vòng đời giá trị (M2), NLL/region
(M3), contracts (M4), lowering C++ (M5), Lean spike (M6).

Lý do chọn M1 trước: mã nguồn Vyn cho thấy borrow checker hiện tại vẫn
**theo tên biến** (`BorrowState` chỉ có `name`, `shared_count`,
`mutable_depth`), không có place; NLL-lite O5 là last-use trong một
statement-list chứ không phải điểm trên CFG; move-state chỉ biết biến trần,
không biết field; và chưa có copy/move/drop hạng nhất. Mọi thứ khác (lifetime
params, contracts, Lean) đều đứng trên place — nên place là nút thắt đầu tiên.

---

## 1. Mục tiêu và câu hỏi

| Mã | Câu hỏi | Trả lời bằng |
|---|---|---|
| **Q1** | OOP viết theo kiểu Vyn (this, kế thừa, method, field, two-phase call) nằm trong một luật place-based duy nhất được bao nhiêu phần trăm mà không cần `unverified`? | `S` trên 10 pattern OOP + fixture |
| **Q2** | Vòng đời giá trị (copy/move/drop) ở OOP cần luật gì để bắt double-move/use-after-move/drop-sai mà không phá ngữ nghĩa copy của Vyn? | `D`, `F`, fixture lifecycle |
| **Q3** | NLL-lite của Vyn (O5) phải mở rộng thành gì để sống với field-disjoint, reborrow, method và lifetime params? | fixture + spec delta |
| **Q4** | Contracts (Tier 0) và bất biến OOP (invariant, Liskov override) giao với borrow ở biên nào? | bảng giao cắt + fixture |
| **Q5** | Một lát cắt Lean hẹp có chứng được luật nào (và không chứng được luật nào) với chi phí ≤ 2 000 dòng? | model + danh sách "not modeled" |
| **Q6** | Cái gì chuyển được về Vyn dưới dạng **spec delta + fixture**, và cái gì phải viết lại? | `SPEC-DELTA` + fixture đối chiếu `vyn_front.py` |

Kết quả cuối là **spec delta + fixture + báo cáo + bản nháp issue**, không phải bản vá
`selfhost/` hay bất kỳ file nào trong thượng nguồn Vyn.

---

## 2. Nguyên tắc

| # | Nguyên tắc | Nội dung |
|---|---|---|
| P1 | **Đo trước khi xây** | Mỗi luật phải có số hoặc fixture đỏ; không thêm luật vì "thấy hợp lý" |
| P2 | **Một luật, một fixture** | Luật không có fixture đỏ là một điều ước |
| P3 | **Không có escape hatch thứ ba** | Chỉ `unsafe` và `unverified` như Vyn O3; không thêm `@trusted`, `assume`, cờ tắt check |
| P4 | **Không sửa thượng nguồn** | `D:\project\Ivy\ivyc` (mã Vyn, `spec/`, `docs/`, `selfhost/`, `std/`, `bin/`) và Iris `D:\project\vyn-iris` là chỉ đọc tuyệt đối. Loki chỉ ghi tài liệu, báo cáo, spec delta, fixture, checker và **bản nháp issue** trong repo Loki; không sửa bản sao `spec/`/`docs/` để "vá" tài liệu Vyn |
| P5 | **Một luật, một nơi định nghĩa** | Cùng một định nghĩa place/luật cho cả checked lab và spec delta; không hai bộ luật lệch nhau |
| P6 | **Kết luận kèm chỗ đọc được** | Tên fixture + dòng + commit; không "theo kinh nghiệm" |
| P7 | **Viết kill criteria trước** | Biết trước thế nào là thất bại, để không tự lừa mình |
| P8 | **Không kết luận quá** | D3390 chưa qua ISO, chưa có Lean; Vyn 0.7 chưa có value lifecycle; mọi thứ chưa model phải ghi `not modeled` |
| P9 | **Vyn là ngôn ngữ độc lập** | Không vay opt-in theo file, không vay mô hình uninit mặc định, không nói "quay về sửa C++" |

---

## 3. Điểm xuất phát: mã nguồn Vyn 0.7.0 đối chiếu tài liệu

Đọc tại `D:\project\Ivy\ivyc` nhánh `main` commit `106d8d2` (Release 0.7.0).
Đây là **baseline v2**; mọi thay đổi sau này phải ghi lại commit mới.

### 3.1. Cái Vyn đã có (thật, trong mã)

| Vùng | Bằng chứng trong mã | Ý nghĩa cho Loki |
|---|---|---|
| Borrow theo tên | `mir_builder.vyn`: `BorrowState` (`:45`, chỉ `name`/`shared_count`/`mutable_depth`), `check_borrow` (`:1368`), `check_assign_borrow` (`:1473`), `register_borrower` (`:1537`), `release_borrows_in_scope` (`:1572`) | Place-based là bước nâng cấp thật, không phải trang trí |
| O3 `unsafe` vs `unverified` | `in_unverified()` (`:1358`, `unverified_depth_ > 0`); `unsafe_depth_` (`:91`), `unverified_depth_` (`:93`); `st_unsafe` (`:3818`), `st_unverified` (`:3831`) | Giữ đúng bảng §7.1 `spec/ownership.md`: `unsafe` = A + C2, **không** tắt B1/B2; `unverified` chỉ suppress thông điệp B1 |
| NLL-lite O5 | `lu_at_` (`:237`), `release_early` (`:1774`), `reborrow_into_l` (`:1826`), `release_active_ref` (`:1592`) | Last-use **bảo thủ trong một statement-list**, không phải point-set trên CFG; member receiver/unary/cast không được đệ quy (coi là không dùng → borrow sống lâu hơn) |
| Lifetime A5/B2 | `check_return` (`:2301`, gọi `:3718`), `check_ref_binding` (`:2427`, gọi `:3643`) | Kiểm local: trả reference tới local bị từ chối; chưa có outlives `where`, free-region, SCC canonicalization |
| Move-state | HIR: `mark_moved_out` (`hir_builder.vyn:3528`, gọi `:7102`), chẩn đoán "already moved-out" (`:971–976`); MIR: `mark_moved_out` (`mir_builder.vyn:2244`), `is_moved_out` (`:2261`), guard dùng ở `:2822` và `:3148` (`:2827`, `:3153` là nhánh audit trong `unsafe`); operand move chỉ nhận **bare identifier** (chú thích `:3140`) | Mới là cờ `Initialized`/`MovedOut` theo tên; không có place move (`a.x`), không drop flag, không drop elaboration |
| Const overload | O5: `this` là `const S&` trong method `const`; overload receiver được xếp hạng; accessor `T&`/`const T&` (`std/`) | Có nền cho luật method `const`/mutable, nhưng chưa có place cho receiver |
| Giới hạn move trong `unsafe` | Guard C1 chỉ chạy khi `unsafe_depth_ == 0` (hoặc audit), xem guard `:2822`, `:3148` và `check_store` trả sớm khi `unsafe_depth_ > 0` (`:2477`) | **Lỗ hổng có tên**: trong `unsafe` move guard bị tắt. Ghi vào spec delta + issue draft, không tự vá |
| Front-end đọc Vyn | `research/vyn_front.py`: lexer/parser Vyn 0.7; lịch sử `a1fac03`: 44/44 file `selfhost/`+`std/`, token khớp driver 282 042/282 042; baseline `106d8d2` (M7): 39/51 clean, 258 recovered | Cửa đọc Vyn để đối chiếu cú pháp; không phải checker |

### 3.2. Cái còn thiếu so với tài liệu nghiên cứu

| # | Thiếu | Đối chiếu | Hệ quả |
|---|---|---|---|
| G1 | **Place path** (`p.x` khác `p.y`, `this` là place) | `DESIGN.md` §1, §4; `safe-cpp-draft.md` §4.2–4.3 | Không thể phân biệt `field_disjoint` với `alias_field` bằng luật thật; `check_borrow(name)` gộp mọi field vào biến |
| G2 | **`this`/receiver là place và method call là reborrow** | `DESIGN.md` R2–R6; `safe-cpp-draft.md` §5 (self^) | OOP thực tế (`method_reborrow`, `receiver_two_phase`) chưa có luật trong Vyn; O5 mới có reborrow cho tham số reference |
| G3 | **Point-set liveness trên CFG, loan/region/constraint** | `DESIGN.md` §4; `safe-cpp-draft.md` §4.4–4.7 (7 pass MIR) | NLL-lite theo statement-list bỏ sót nhánh `if`/`for`; không có diagnostics B/A/U |
| G4 | **Lifetime params + outlives + free-region + variance** | `spec/ownership.md` A5/B2; `safe-cpp-draft.md` §4.5, §4.7 | Chưa đủ để đi qua biên hàm; variance chưa có → phải ghi "not modeled" |
| G5 | **Vòng đời giá trị copy/move/drop hạng nhất** | `research/safe-cpp-draft.md` §6 (owned place, drop elaboration, pin); `spec/ownership.md` vẫn để mở | Không có drop flag, không có relocation constructor/pin, move không phải place; đây là trục lớn thứ hai sau place |
| G6 | **Contracts Tier 0 + OOP invariant/Liskov** | `research/contracts.md` §3–§5 | Chưa có; là trục độc lập, giao borrow ở biên hàm |
| G7 | **Heimdall thiếu bảng kiểu** | D20 cũ (`REPORT.md`): mọi lỗi `D`/`F` trượt đều do thiếu kiểu hoặc thiếu place | M1 phải làm bảng kiểu trước, không thêm regex |
| G8 | **Hai front-end rời nhau** | `heimdall_l1.py` đọc `.loki` C++-shaped; `vyn_front.py` đọc Vyn 0.7 | Chấp nhận: `.loki` để phản chứng ngữ nghĩa, `vyn_front.py` để kiểm cú pháp spec delta; không hợp nhất trong kế hoạch này (D29) |
| G9 | **Tài liệu Vyn lệch dòng so với mã** | `D:\project\Ivy\ivyc\spec\ownership.md` §7.1 ghi `check_borrow:1295`… nhưng mã hiện tại `check_borrow:1368`, `register_borrower:1537` | Ghi nhận "doc drift"; code là nguồn chuẩn; đề xuất sửa tài liệu thượng nguồn bằng **issue draft**, không tự sửa |

### 3.3. Điểm Heimdall hiện có

`research/heimdall_l1.py` (567 dòng) mới có:

- parser subset C++-shaped + lexer (file `.loki` dưới `fixtures/borrow/`);
- `L0101` use-after-move, `L0120` hai borrow chồng lấn có ít nhất một mutable, `L0150` foreign handle thoát scope token;
- **call site được miễn** (không tạo loan xung đột, theo R3/R6); region là lexical, không phải point-set; không kiểm move/drop/template;
- 8 fixture đang chạy: `field_disjoint`, `alias_field`, `method_reborrow`, `callback_this`, `receiver_two_phase`, `move_then_use`, `reborrow_after_move`, `foreign_escape`.

Nghĩa là **cả hai** phía (Vyn MIR và Heimdall) đều chưa có place-based model hoàn chỉnh;
M1 là nơi cả hai gặp nhau bằng fixture và một định nghĩa place duy nhất.

---

## 4. Cách tiếp cận: một mô hình "Safe + OOP"

Không làm hai checker (không tách "OOP checker" và "lifecycle checker"). Một
pipeline duy nhất, lấy cảm hứng từ 7 pass MIR của D3390 nhưng thích nghi với
Vyn (an toàn mặc định, copy semantics, không opt-in):

```text
.loki front-end (heimdall)
  → HIR có bảng kiểu + place path
  → CFG
  → 1. init/move-state analysis (owned place, moved-from)
  → 2. liveness (reverse dataflow, point-set)
  → 3. borrow/loan check (place overlap, exclusivity)
  → 4. (sau này) variance + type relation + constraint solve
  → 5. drop elaboration (drop flag, drop partial)
  → diagnostics (B/A/U cho borrow; move/drop; contract)
```

| Thành phần | Trách nhiệm | Làm ở |
|---|---|---|
| **Place** | `root` + chuỗi field/index; `this` là root; quan hệ chồng lấn (prefix, cùng field) | M1 |
| **Bảng kiểu** | field, base class, method, `const`, reference/owner, kiểu của expression | M1 |
| **Borrow rule** | loan trên place; exclusivity; field-disjoint; reborrow | M1 + M3 |
| **Lifecycle** | owned place, move/copy/drop, drop flag, drop elaboration, pin/relocation | M2 |
| **NLL-lite+** | liveness trên CFG, release theo điểm dùng, loan sống qua nhánh | M3 |
| **Contracts** | Tier 0 (pure/decidable → tĩnh hoặc trap), invariant, Liskov override | M4 |
| **Lowering C++17** | hạ fixture xuống C++ để chạy thật, kiểm runtime trap, mutation test | M5 |
| **Lean spike** | model hẹp một luật, kèm "not modeled" | M6 |
| **Spec delta** | viết bằng cú pháp Vyn, đối chiếu `vyn_front.py`, fixture sang `corpus/` | M7 |

### 4.1. Những gì vay từ D3390 và những gì từ chối

| Ý tưởng D3390 | Vay? | Ghi chú cho Vyn |
|---|---|---|
| Place-based borrow, loan/region/constraint | **Vay** (M1, M3) | Đây chính là DESIGN R1–R6 |
| 7 pass MIR (init → live → variance → relation → solve → borrow → drop elaboration) | **Vay khung** | M2/M3 làm 1–5, 7; variance/solver để sau, ghi rõ `not modeled` |
| Báo lỗi B/A/U | **Vay** (M3) | Diagnostic borrow của Vyn nên chỉ loan, hành động, chỗ dùng |
| Owned place; drop flag + drop elaboration | **Vay** (M2) | Cần cho move/drop có control flow; Vyn chưa có |
| `rel`/`cpy` bắt buộc, uninit-by-default | **Từ chối** | Vyn giữ copy semantics `T x = y` và khởi tạo mặc định; chỉ `move()` tường minh |
| `T&&` move effect trên chữ ký | **Từ chối ở M1–M2** | Giữ `move()` tại call site như Vyn 0.7; relocation để mở (Q) |
| `operator rel` + pin (`= delete`) | **Tham khảo** | Ghi vào open question cho kiểu nhạy địa chỉ; chưa làm |
| Drop-only (`may_dangle`) + phantom data | **Tham khảo** | Bài học cho container giữ borrow; chưa làm |
| Opt-in `#feature on safety` | **Từ chối** | Vyn an toàn mặc định |
| `unsafe` type qualifier lan qua template | **Chưa vay** | Vyn đã có `unsafe`/(A+C2) và `unverified`; chỉ cân nhắc điểm dùng hẹp nếu có ca thật |
| Contracts | **Không có trong D3390** | Vyn tự thêm theo `research/contracts.md`, Tier 0 trước |

---

## 5. Lộ trình M0–M7

Ước lượng cho một người, không tính thời gian viết compiler C++ đầy đủ.
Mỗi milestone là một commit/tag; milestone sau không mở khi milestone trước
chưa đạt điều kiện ra.

| M | Ước lượng | Nội dung | Điều kiện ra | Nếu trượt |
|---|---|---|---|---|
| **M0 ✅** *(xong 2026-12-24)* | 2–3 ngày | Chốt baseline v2: ghi mục §3 + sửa DESIGN §1/§4 cho khớp mã; thêm runner `research/run_fixtures.py` chạy toàn bộ `fixtures/borrow` (expect/expect-error/expect-box); viết bản nháp issue G9 trong `issues/` | Runner đỏ khi một fixture lệch; baseline có commit hash + dòng; doc drift G9 được ghi + có issue draft gửi thượng nguồn | Nếu fixture header không kiểm được tự động → sửa runner trước, không viết luật mới |
| **M1 ✅** *(xong 2026-12-24 — `S = 7/10 = 0.70`)* | 1–2 tuần | **Lát cắt dùng được đầu tiên**: bảng kiểu + place path + `this`; nâng `L0120`/`L0101` bằng overlap thật; method call = reborrow receiver; two-phase call; giữ `L0150` | 8 fixture cũ + ≥ 2 fixture mới (1 dương, 1 âm cho `this`/field) xanh; `field_disjoint` chấp nhận và `alias_field` từ chối **bởi overlap**, không bởi so tên; đổi tên biến/field vẫn cùng kết quả (mutation test); `S` trên 10 pattern OOP đo lần đầu | Nếu bảng kiểu + place không tách được 2 fixture mà không hardcode, hoặc `S < 0.50`: dừng, thiết kế lại place (không thêm regex) |
| **M2 ✅** *(xong 2026-12-24 — `D = 14/14 = 1.00`)* | 1–2 tuần | **Vòng đời giá trị hạng nhất**: owned place; move-state theo place (`a.x` khác `a.y`); drop flag + drop elaboration trên CFG; `move()` tường minh; `unsafe`/`unverified` theo bảng O3; báo lỗi move/drop; giữ `move_then_use`/`reborrow_after_move` | Fixture lifecycle (double-move, move field rồi dùng field khác, move rồi dùng, drop sau move, drop nhánh `if`) đúng kỳ vọng; `D = 1.00` trên tập bug lifecycle phân loại được; spec delta lifecycle viết nháp — **đã đạt**: 13 fixture PASS, `D = 1.00`, [research/m2-lifecycle.md](research/m2-lifecycle.md), [research/m2-lifecycle-spec-delta.md](research/m2-lifecycle-spec-delta.md), METRICS M15 v2 | Nếu drop elaboration đòi đổi ABI/ngữ nghĩa khởi tạo mặc định của Vyn hoặc phá oracle Iris: ghi báo cáo phủ định, **không** ép port |
| **M3 ✅** *(xong 2026-12-24 — `D = 16/16 = 1.00`)* | 1–2 tuần | **NLL-lite trên CFG + loan/region**: liveness reverse trên CFG; loan theo place; invalidating action; reborrow; lifetime params/outlives/free-region mức tối thiểu; diagnostics B/A/U; variance ghi rõ `not modeled` | Fixture nhánh `if`/`for` bắt use-after-move/borrow conflict đúng; `D = 1.00` trên tập borrow phân loại được; 3 ca NLL hợp lệ được chấp nhận; không hồi quy M1/M2 — **đã đạt**: 28 fixture NLL PASS (tổng 51/51), `D = 16/16 = 1.00`, 8 ca NLL hợp lệ được chấp nhận, 42 test M3 OK, M1/M2 giữ nguyên (`S = 0.70`, `measure_d.py` 1.00); [research/m3-nll.md](research/m3-nll.md), [research/m3-nll-spec-delta.md](research/m3-nll-spec-delta.md), METRICS M16 v2. Variance/SCC/constraint solver ghi rõ **not modeled** | Nếu point-set vượt ngân sách hoặc `D < 1.00`: giữ bảo thủ lexical, ghi giới hạn vào spec delta, không tuyên bố "đã NLL" |
| **M4 ✅** *(xong 2026-12-24 — `D_contract = 19/19 = 1.00`)* | 1–2 tuần | **Contracts Tier 0**: `requires`/`ensures`, `invariant` cho class, Liskov override (bước đầu **syntactic identity**: không pre mạnh hơn, không post yếu hơn), fragment pure/decidable: chứng tĩnh nếu được, còn lại runtime trap; không ignore/observe; giao borrow ở biên hàm | Fixture contract dương/âm; contract vi phạm bị bắt tĩnh hoặc trap runtime xác định (không UB); bảng giao cắt contract × borrow; `verified` chưa làm — **đã đạt**: 22 fixture contract PASS (8 accept, 14 reject; tổng 73/73), `D_contract = 19/19 = 1.00` (static/borrow=15, runtime=4; 6 ca ngoài mô hình liệt kê riêng), 38 test M4 OK, M1–M3 giữ nguyên (`run_fixtures.py` 73/73, `test_m1a/b/c` 16/15/8, `test_m2.py` 31, `test_m3.py` 42, `measure_s.py` 0.70, `measure_d.py` 1.00, `measure_borrow.py` 1.00); bảng giao cắt contract × borrow; [research/m4-contracts.md](research/m4-contracts.md), [research/m4-contracts-spec-delta.md](research/m4-contracts-spec-delta.md), METRICS M17 v2. Fragment hẹp (không call const/index/`old`/lượng từ), `verified` chưa làm, invariant chưa gắn vòng đời/dropck | Nếu fragment decidable không phân loại được phần lớn contract OOP hợp lệ, hoặc overhead làm mất tính dễ hiểu: hạ xuống Tier 0 chỉ runtime + ghi rõ — **không kích hoạt** trên tập M4; giới hạn fragment được ghi rõ |
| **M5** | 1 tuần | **Python→C++ reference lowering**: hạ `.loki` / fixture sang C++17 (DESIGN D6), chèn runtime check (bounds, trap), biên dịch/chạy nếu toolchain có; mutation test (tiêm bug: dangling, double-move, use-after-move, sai field) | Mỗi fixture dương chạy đúng; mỗi bug tiêm bị checker bắt hoặc trap runtime; `D`/`F` đo lại trên cùng tập; ghi rõ phần không chạy được nếu thiếu toolchain | Nếu lowering không biểu diễn được một luật mà không thêm `unsafe` ngầm: luật đó chưa chín, quay lại M2/M3 |
| **M6** | 1–2 tuần | **Lean narrow spike**: chọn **một** luật hẹp (ưu tiên: drop elaboration/drop flag, hoặc place overlap + field-disjoint), model trong Lean, ghi danh sách "not modeled" như `safe-c-lean`; chỉ làm sau khi M2/M3 có fixture | Chứng minh được định lý bảo toàn của luật hẹp; toàn bộ phần ngoài luật ghi `not modeled`; mã Lean ≤ ~2 000 dòng hoặc trong timebox | Vượt ~2 000 dòng / timebox, hoặc phải model cả ngôn ngữ mới chứng được: dừng, công bố "not modeled", không dùng Lean để tuyên bố cả mô hình an toàn |
| **M7 ✅** *(xong 2026-12-25 — 28 delta ID, 56 fixture đề xuất, 57 fence ```vyn parse 0 recovery, TEST M7 10 OK)* | 1 tuần | **Spec delta + fixture + báo cáo + issue**: viết delta bằng cú pháp Vyn; kiểm cú pháp bằng `vyn_front.py`; đóng gói fixture đề xuất trong Loki (`fixtures/proposed-upstream/`) kèm hướng dẫn đặt vào `selfhost/corpus/` — **không ghi vào cây Vyn**; hoàn thiện `issues/`; báo cáo `research/safe-oop-report.md` | Delta + fixture + báo cáo + issue sẵn sàng gửi Vyn; mọi con số có commit; danh sách "chưa đo được" bắt buộc — **đã đạt**: `SPEC-DELTA.md` (28 delta ID, 57 fence parse sạch), 56 fixture (28 cặp ok/bad) + `manifest.tsv` + hướng dẫn đặt, `issues/0001`–`0003`, báo cáo v2; kiểm cú pháp `vyn_front.py` 39/51 file thượng nguồn sạch (trước sửa 35/51); không chạy trên Vyn thật | Nếu spec delta không parse được bằng Vyn 0.7 hoặc không có fixture tương ứng: chưa xong M7 |

Thứ tự thực tế: **M0 → M1 → M2 → M3 → M5 (chạy song song được sau M2) → M4 → M6 → M7**.
Tổng ~10–13 tuần cho một người. M6 và M4 **không** được phép chặn M1–M3.

### 5.1. M1 — định nghĩa "xong" cụ thể (việc cần làm ngay)

1. **Bảng kiểu** (`research/heimdall`): từ khai báo `struct`/`class`/field/base/method/`const`, dựng kiểu cho biến, tham số, `this`, field access, method return; biết kiểu tham số reference/const.
2. **Place resolver**: biểu diễn `root` + chuỗi `field`/`index`; chuẩn hoá `const int32& w = r.w` → loan gắn place `r.w`; `this.x` → place `this.x`; method call trên `r` → borrow/reborrow trên place `r`.
3. **Quan hệ overlap**: prefix là chồng lấn; `r.w` và `r.h` rời; `r` và `r.w` chồng lấn; `this` và `this.side` chồng lấn.
4. **Luật trong M1**:
   - L0120 (chồng lấn, ít nhất một mutable) theo place: `alias_field` từ chối tại `r.w` × `r.w`; `field_disjoint` chấp nhận `r.w` × `r.h`;
   - R2/R3 reborrow: method call không phải hang mới; `method_reborrow`, `callback_this` chấp nhận vì là reborrow/observer; `receiver_two_phase` chấp nhận (hai-phase call — receiver và tham số không tạo xung đột oan nhưng vẫn không cho aliasing mutable hai đường);
   - L0101 (use-after-move) giữ với biến trần; chưa mở rộng field move (đó là M2).
5. **Fixture mới bắt buộc**:
   - âm: hai borrow chồng lấn qua `this` (ví dụ method đang giữ tham số `Field&` của `this` rồi gọi method mutable trên `this` — bị từ chối);
   - dương: method `const` trên receiver đang có shared borrow, hoặc hai field rời qua `this` — được chấp nhận.
   Mỗi fixture có header `//@ expect`, `//@ expect-error` (nếu âm), `//@ expect-box`, `//@ rules`.
6. **Mutation test của dụng cụ**: đổi tên biến/field trong fixture mà kết quả không đổi → chứng minh không còn phụ thuộc tên.
7. **Đo lần đầu**: chạy 10 pattern OOP của DESIGN/L0 trên checker mới, ghi `S` vào `METRICS.md` mục mới (M12+, đánh dấu v2, không trộn với M0–M11 cũ).

Không làm trong M1: trait/template, `T&&`, drop, contract, Lean, C++ lowering.

### 5.2. M2 — định nghĩa "xong" cụ thể

1. **Owned place**: local giá trị, không phải `this`/reference/pointer/handle; chuỗi field không ref/handle. Chỉ owned place được `move()`/`drop()`.
2. **Move-state theo place** (`LifecycleState`): `any` (chưa khởi tạo trên ít nhất một đường đi) và `all` (trên mọi đường đi); `move(p.a)` không làm mất `p.b`; đọc whole `p` sau partial move bị từ chối; gán `p = v` khởi tạo lại; copy `T x = y` vẫn là copy.
3. **CFG**: `if`/`else` gộp may/must; `if` không `else` gộp với trạng thái trước; `loop` gộp bảo thủ; block lồng elaborate drop khi kết thúc.
4. **Drop flag + drop elaboration**: mỗi local owned một drop point theo thứ tự khai báo ngược, flag `always`/`maybe`/`none` (và entry `explicit` cho `drop()` lab).
5. **O3**: `unsafe` vẫn check đầy đủ (không tái tạo lỗ hổng C1 thượng nguồn); `unverified` chỉ suppress B1 `L0120`, giữ `L0101`/`L0150`.
6. **Chẩn đoán**: `L0101` cho moved-out/partial/non-owned/double-drop; `L0120` cho move/drop khi borrowed.
7. **Bằng chứng**: `fixtures/lifecycle/` 13 file; `research/test_m2.py` 31 tests; `research/measure_d.py` `D = 14/14 = 1.00` (5 ca ngoài mô hình liệt kê riêng); giữ 10 fixture borrow và 10 pattern M1d (`S = 0.70`).

Không làm trong M2: NLL point-set (M3), `L0140`/`L0170`/dropck-lite, pin/relocation/`T&&`, gán khi borrowed (chưa kiểm conflict), split ancestor khi reinit field sau whole move, ABI/C++ lowering (M5).

---

## 6. Sản phẩm và nơi ghi

| Sản phẩm | Nội dung | Khi nào |
|---|---|---|
| **`research/baseline-vyn.md`** (hoặc §3 này được trích) | Bảng đối chiếu mã Vyn 0.7.0 ↔ tài liệu, kèm commit/dòng, doc drift | M0 |
| **`research/heimdall.py` / nâng cấp `heimdall_l1.py`** | Bảng kiểu + place + luật; mỗi luật một hàm kiểm | M1→M3 |
| **Fixture dưới `fixtures/borrow/`** | Một file một luật; dương/âm; metadata máy kiểm | M1→M4 |
| **`research/run_fixtures.py`** | Runner chấm fixture theo `//@ expect*`; trả mã khác 0 khi lệch | M0 |
| **`research/lowering.py`** | Hạ fixture sang C++17 + runtime check; chạy nếu có toolchain | M5 |
| **`lean/` (spike)** | Một file model hẹp + `README` ghi "not modeled" | M6 |
| **`SPEC-DELTA.md`** | Delta bằng cú pháp Vyn cho `spec/ownership.md` / file mới; mỗi mục có ví dụ đúng/sai + mã lỗi | M7 |
| **`issues/`** (bản nháp issue) | Issue text gửi `vynlang/vyn`: doc drift G9 (M0), move guard C1 trong `unsafe` (D30), đề xuất spec delta/fixture; mỗi issue có commit/dòng, fixture, mức ảnh hưởng; Loki chỉ viết bản nháp, **không** tự mở/sửa upstream | M0, cập nhật ở M7 |
| **`fixtures/proposed-upstream/`** | Fixture đề xuất kèm hướng dẫn đặt vào `selfhost/corpus/` của Vyn; không ghi trực tiếp vào cây thượng nguồn | M7 |
| **`research/safe-oop-report.md`** | Báo cáo v2: câu hỏi → phương pháp → số → cái chuyển được → sai số → chưa đo được | M7 |
| **`METRICS.md` mục v2** | M12 trở đi: `S`, `D`, `F`, `U`, số lifecycle; luôn ghi commit + revision dụng cụ | sau mỗi M |

Không ghi đè số liệu cũ trong `METRICS.md`/`REPORT.md`; chỉ **thêm** mục v2,
và trích dẫn cũ kèm nhãn "v1 (L0–G6)".

---

## 7. Số liệu, ngân sách và kill criteria

| Ký hiệu | Định nghĩa | Ngưỡng / ngân sách |
|---|---|---|
| **`S`** | Tỉ lệ pattern OOP (10 pattern DESIGN/L0) check sạch, không cần `unverified` | ≥ 0.70 tốt, < 0.50 kill |
| **`D`** | Tỉ lệ bug tiêm vào (dangling, double-move, use-after-move, drop-sai, sai field sau move) bị bắt | = 1.00 trên tập phân loại được (M2/M3) |
| **`F(A)`, `F(B)`** | False positive trên code hợp lệ, đo riêng từng hộp | ngân sách theo lớp (D9 cũ, hiệu chỉnh sau lần đo v2 đầu) |
| **`U`** | Site `unverified` trên 1 000 dòng, tách theo feature | không trần cứng; đọc phân bố |
| **A% (v1)** | Tỉ lệ code C++ thật trong hộp A — **chỉ tham chiếu**, không đo lại trong v2 | thô 66.0% / hiệu chỉnh 49–59% (M7, M8, M11); audit mù 89% tầng / 83% Poco; gộp 3 port 52.3%, port FFI 24% |
| **D (v1)** | Bug catch rate trên 17 lỗi + 19 đúng của v1 | 76.5%, `F = 1/19` — baseline lịch sử, không dùng làm kết quả v2 |
| **Lean size** | Số dòng Lean của spike M6 | ≤ ~2 000 dòng hoặc trong timebox |
| **Thời gian** | Mỗi milestone | vượt ước lượng gấp đôi → họp lại, cắt phạm vi hoặc kill |

Kill criteria chung (dừng, viết báo cáo phủ định, không merge):

1. `S < 0.50` trên 10 pattern OOP sau M1, **hoặc** phải hardcode tên/field để qua fixture.
2. `D < 1.00` trên tập bug phân loại được ở M2/M3 sau một lần sửa luật; sửa luật lần hai vẫn trượt → dừng, ghi ca trượt.
3. `F(A) > 0.05` trên fixture/code mẫu hợp lệ (sau khi đã có bảng kiểu và place).
4. M2 không model được drop/move mà không đổi ngữ nghĩa copy/khởi tạo mặc định của Vyn hoặc phá ABI oracle Iris.
5. M3 phải model variance/SCC/constraint solver mới giữ `D = 1.00` — khi đó **không** giả vờ đã làm; tách thành milestone riêng hoặc ghi giới hạn.
6. M6 vượt ~2 000 dòng Lean hoặc timebox mà chưa chứng được định lý của **một** luật hẹp.
7. M7 không viết được spec delta parse được bằng `vyn_front.py`.

Cách đo: fixture + runner; mọi số ghi `METRICS.md` kèm commit hash và revision
dụng cụ. Không đo bằng trí nhớ. Không trích số v1 thay cho số v2.

---

## 8. Tài liệu nghiên cứu dùng ở đâu

| Tài liệu | Dùng cho | Không dùng để |
|---|---|---|
| `research/safe-c.md` | Bài học luật (annotation, `must_use`, lý do không đi đường subset C++); lập luận "Vyn độc lập" | Đề xuất Vyn thành tập con C++ hay vá C++ |
| `research/safe-cpp-draft.md` | Khung 7 pass MIR; place/loan/region; B/A/U; owned place; drop flag/drop elaboration; drop check; pin; explicit mutation | Chép nguyên `rel`/`cpy`, uninit-by-default, opt-in `#feature on safety`, `unsafe` type qualifier khi chưa có ca thật |
| `research/contracts.md` | Tier 0 (pure/decidable, tĩnh hoặc trap), Tier 1 `verified` + Lean, Tier 2 Rattle; Liskov; invariant; giao với borrow | Lấy contracts làm thay borrow; bật `verified` toàn ngôn ngữ sớm |
| `DESIGN.md` | R1–R9, M1–M8, F1–F7, mã lỗi, hộp A/B/C | Giữ nguyên nếu §1/§4 lệch mã Vyn — phải sửa ở M0 |
| `REPORT.md`, `PROPOSAL.md`, `EXTENSION.md`, `METRICS.md` | Baseline lịch sử v1; 5 ask của Loki cũ vẫn là ngữ cảnh | Trộn số v1 vào kết quả v2 |

---

## 9. Rủi ro

| Rủi ro | Xác suất | Tác động | Giảm thiểu |
|---|---|---|---|
| Scope creep front-end (viết compiler C++/Vyn đầy đủ) | cao | chết dự án | `.loki` subset cố định; chỉ thêm cú pháp khi có fixture cần; `vyn_front.py` chỉ đọc |
| Hai front-end lệch nhau | trung bình | spec delta không chạy được trên Vyn | D29: `.loki` cho ngữ nghĩa, `vyn_front.py` kiểm cú pháp delta; không hợp nhất |
| Bảng kiểu phình to (type table mờ như D20) | trung bình | trễ M1 | chỉ hỗ trợ struct/class/field/method/const/reference/call trong fixture; không template/typedef phức tạp |
| Chép D3390 quá mức (7 pass nguyên xi) | trung bình | chậm, phức tạp khó hiểu | bảng §4.1: chỉ vay tối thiểu; variance/solver để sau, ghi `not modeled` |
| Drop/move/relocation chạm ABI | trung bình | vỡ oracle Iris / golden Vyn | không sửa Vyn; M2 kiểm bằng C++17 lowering; Iris chỉ đọc; nếu phải đổi ABI → báo cáo phủ định |
| `unsafe` vẫn tắt move guard C1 | đã có (thực tế) | lỗ an toàn trong vùng unsafe | ghi vào spec delta (D30); không tự vá; fixture minh hoạ hệ quả nếu cần |
| Contracts và borrow đá nhau ở biên hàm | trung bình | luật mâu thuẫn | Tier 0 trước; contract là predicate thuần, không cấp quyền thô; giao tại M4 |
| Lean spike hút thời gian | trung bình | không có kết quả ứng dụng | M6 chỉ sau M1–M3; timebox + ≤ 2 000 dòng; "not modeled" bắt buộc |
| Số đo bị trộn v1/v2 | thấp | mất tin cậy | mục METRICS v2 riêng, ghi commit + revision dụng cụ |

---

## 10. Nhật ký quyết định (tiếp nối D1–D22 ở bản lưu `archive/loki-l0-l6`)

| Mã | Quyết định | Trạng thái |
|---|---|---|
| D23 | **Đối tượng nghiên cứu là OOP an toàn của Vyn**, một mô hình "Safe + OOP" thống nhất. Không phải subset C++ và không phải tái tạo D3390; vay ý tưởng có chọn lọc (§4.1). | ✅ chọn |
| D24 | **Bắt đầu bằng bảng kiểu + place** trong Heimdall (tiếp D20), trước CFG/region/vòng đời/Lean. Lý do: mã Vyn 0.7 vẫn borrow theo tên (`BorrowState` :45, `check_borrow` :1368), move chỉ bare identifier (`:3140`). | ✅ chọn |
| D25 | **Vòng đời giá trị (copy/move/drop) là hạng nhất**, không phải phụ lục của borrow. Thứ tự: M1 place → M2 lifecycle → M3 regions. | ✅ chọn |
| D26 | **Giữ ngữ nghĩa copy của Vyn** (`T x = y` là copy; move bằng `move()` tường minh). Không vay uninit-by-default, `rel`/`cpy` bắt buộc, opt-in `#feature on safety` của D3390; chỉ vay owned place, drop flag, drop elaboration, pin/relocation như lựa chọn mở. | ✅ chọn |
| D27 | **Contracts là trục độc lập**, Tier 0 trước; Liskov bước đầu syntactic identity; `verified` (Tier 1) chỉ sau Lean spike; giao borrow ở biên hàm. | ✅ chọn |
| D28 | **Lean chỉ là spike hẹp một luật**, có timebox/≤ 2 000 dòng và danh sách `not modeled`; không tuyên bố cả mô hình đã chứng minh. | ✅ chọn |
| D29 | **Hai front-end cùng tồn tại**: `.loki` cho phản chứng ngữ nghĩa; `vyn_front.py` cho cú pháp Vyn 0.7 và spec delta. Không hợp nhất trong kế hoạch v2. | ✅ chọn |
| D30 | **Giữ đúng bảng O3**: `unsafe` = A + C2, không tắt B1/B2; `unverified` chỉ suppress thông điệp B1. Không thêm escape hatch. Move guard C1 trong `unsafe` là lỗ hổng phải ghi vào spec delta, không tự vá. | ✅ chọn |
| D31 | **Số liệu v2 tách khỏi v1**: thêm mục METRICS M12+ và `research/safe-oop-report.md`; số v1 chỉ trích kèm nhãn lịch sử; mọi số ghi commit + revision dụng cụ. | ✅ chọn |

---

## 11. Việc làm ngay (tuần đầu)

1. **M0**: tạo `research/run_fixtures.py`; chạy baseline 8 fixture; ghi phiên bản
   `106d8d2`; ghi doc drift G9 vào `research/baseline-vyn.md` và viết bản nháp issue
   trong `issues/`; sửa DESIGN §1/§4 (tài liệu của Loki) cho khớp mã hoặc thêm ghi
   chú v2, không xoá lịch sử. Không sửa bất kỳ file nào trong `D:\project\Ivy\ivyc`.
   Ghi chú: `spec/ownership.md` trong Loki là snapshot 0.5 cũ — không dùng làm chuẩn,
   cũng không sửa nó; đối chiếu `D:\project\Ivy\ivyc\spec\ownership.md` (0.7.0/O3).
2. **M1a** *(đã xong 2026-12-24 — [research/m1a-type-place.md](research/m1a-type-place.md))*:
   thêm bảng kiểu tối thiểu vào Heimdall (struct/field/base/method/`const`/
   reference); biểu diễn place `root.field`; viết hàm `overlaps(place, place)`.
   Kiểm chứng: `python research/test_m1a.py` (16 tests OK) và
   `python research/run_fixtures.py` (8/8 PASS).
3. **M1b** *(đã xong 2026-12-24 — [research/m1b-receiver-reborrow.md](research/m1b-receiver-reborrow.md))*:
   sửa L0120 dùng `overlaps`; thêm reborrow cho method receiver (`this`);
   chạy `field_disjoint` và `alias_field` trước - phải xanh với lý do mới.
   Kiểm chứng: `python research/test_m1b.py` (15 tests OK), `test_m1a.py`
   (16 tests OK), `run_fixtures.py` (8/8 PASS).
4. **M1c** *(đã xong 2026-12-24 — [research/m1c-fixtures-mutation.md](research/m1c-fixtures-mutation.md))*:
   chạy `method_reborrow`, `callback_this`, `receiver_two_phase`; thêm
   fixture âm/dương cho `this` (`this_alias_mut_method.loki`,
   `this_const_disjoint.loki`); viết test đổi tên biến/field.
   Kiểm chứng: `python research/test_m1c.py` (8 tests OK),
   `python research/run_fixtures.py` (10/10 PASS).
5. **M1d** *(đã xong 2026-12-24 — [research/m1d-s-measurement.md](research/m1d-s-measurement.md), METRICS M14 v2)*:
   đo `S` lần đầu trên 10 pattern OOP (`research/m1d-patterns/`).
   Kết quả: **7/10 = 0.70** (≥ 0.70 mép dưới "tốt"; không kích hoạt kill < 0.50);
   3 pattern không sạch (`p07` mutable, `p08` copy-ctor `L0170`, `p09` chu trình)
   và 3 pattern sạch còn giới hạn mô hình (`p03` upcast, `p05` callback box B,
   `p06` two-phase) — xem METRICS M14.3. Kiểm chứng: `python research/measure_s.py`
   (`clean=7/10 S=0.70`), `run_fixtures.py` (10/10 PASS), unit tests 16/15/8 OK.
   **M1 đạt cổng ra → mở M2** (owned place + drop elaboration), mang theo cảnh báo
   độ sâu của `S`.

6. **M2** *(đã xong 2026-12-24 — [research/m2-lifecycle.md](research/m2-lifecycle.md), [research/m2-lifecycle-spec-delta.md](research/m2-lifecycle-spec-delta.md), METRICS M15 v2)*:
   owned place, move-state theo place, drop flag + drop elaboration, `move()`/`drop()`
   (drop là cú pháp lab), O3 (`unsafe` vẫn check; `unverified` chỉ suppress B1),
   `L0101` mở rộng. Kết quả: 13 fixture lifecycle PASS, `D = 14/14 = 1.00` trên
   14 ca phân loại được (5 ca ngoài mô hình liệt kê riêng), `test_m2.py` 31 OK,
   10 fixture borrow + `S = 0.70` không hồi quy. Kiểm chứng:
   `python research/run_fixtures.py` (23/23 PASS), `python research/measure_d.py`
   (`D = 14/14 = 1.00`), `python research/test_m2.py` (31 OK).
   **M2 đạt cổng ra → mở M3** (NLL-lite trên CFG + loan/region; M5 có thể song song).

7. **M3** *(đã xong 2026-12-24 — [research/m3-nll.md](research/m3-nll.md), [research/m3-nll-spec-delta.md](research/m3-nll-spec-delta.md), METRICS M16 v2)*:
   CFG câu lệnh + liveness ngược fixed point cho reference local; loan hoạt động
   theo `live_in`; invalidating action (đọc/ghi/move/drop/reborrow); carry-state
   vòng lặp bắt use-after-move; lifetime params/`where` outlives/receiver elision
   với `L0140` tối thiểu; ghi chú chẩn đoán B/A/U. Fallback bảo thủ giữ loan tới
   scope exit cho reference không dùng để không hồi quy M1/M2. Kết quả:
   **28 fixture NLL PASS** (tổng **51/51**), `D = 16/16 = 1.00` trên 16 ca
   borrow/lifetime phân loại được (5 ca ngoài mô hình liệt kê riêng), 8 ca NLL
   hợp lệ được chấp nhận (yêu cầu ≥ 3), `test_m3.py` **42 OK**; M1/M2 không hồi
   quy (`test_m1a/b/c` 16/15/8, `test_m2.py` 31, `measure_d.py` `D = 1.00`,
   `measure_s.py` `S = 0.70`). Variance/SCC/constraint solver, free-region
   inference, tóm tắt call và `for` header ghi rõ **not modeled**. Kiểm chứng:
   `python research/run_fixtures.py` (51/51 PASS), `python research/test_m3.py`
   (42 OK), `python research/measure_borrow.py` (`D = 16/16 = 1.00`).
   **M3 đạt cổng ra → mở M4** (contracts Tier 0; M5 có thể song song).

8. **M4** *(đã xong 2026-12-24 — [research/m4-contracts.md](research/m4-contracts.md), [research/m4-contracts-spec-delta.md](research/m4-contracts-spec-delta.md), METRICS M17 v2)*:
   cú pháp lab `requires`/`ensures` (alias `pre`/`post`, named result),
   `invariant` struct/class; fragment pure/decidable reject `L0180`; chứng tĩnh
   hằng/single-return/call-site hằng `L0181`; Liskov ordered syntactic identity
   `L0182`; runtime boundary evaluator `contract_runtime.py` với trap xác định
   `L0183`; contract trực giao borrow, không bị `unsafe`/`unverified` suppress.
   Kết quả: **22 fixture contract PASS** (8 accept, 14 reject; tổng **73/73**),
   `D_contract = 19/19 = 1.00` trên 19 ca phân loại được (static/borrow=15,
   runtime=4; 6 ca ngoài mô hình liệt kê riêng), `test_m4.py` **38 OK**; M1–M3
   không hồi quy (`test_m1a/b/c` 16/15/8, `test_m2.py` 31, `test_m3.py` 42,
   `measure_s.py` 0.70, `measure_d.py` 1.00, `measure_borrow.py` 1.00). Fragment
   hẹp (không call/index/`old`/lượng từ), `verified` chưa làm, invariant chưa
   gắn constructor/destructor/dropck. Kiểm chứng:
   `python research/run_fixtures.py` (73/73 PASS),
   `python research/test_m4.py` (38 OK),
   `python research/measure_contract.py` (`D_contract = 19/19 = 1.00`).
   **M4 đạt cổng ra → M5/M6/M7** (C++17 lowering, Lean narrow spike, spec delta
   cuối + fixture đề xuất).

Không làm trong M4: `verified`, const-method call/index/`old`/lượng từ trong
predicate, chứng minh thân method, virtual dispatch propagation; không sửa
`selfhost/` hay `D:\project\vyn-iris`, không port ABI/`T&&`/template/trait.

9. **M5** *(đã xong 2026-12-24 — [research/m5-lowering.md](research/m5-lowering.md), [research/m5-lowering-spec-delta.md](research/m5-lowering-spec-delta.md), METRICS M19 v2)*:
   `research/lowering.py` là reference lowering Python→C++17 cho subset đã qua
   checker M1–M4 (không phải LLVM/backend sản xuất). Lowering từ chối input còn
   diagnostic; cấu trúc ngoài subset raise lỗi tường minh; type mapping giữ
   `const`/`&`/`*`, xoá lifetime sau kiểm, `move`→`std::move`,
   `drop`→`loki::drop`, `make()`→value-init, index→`loki::at`, `/`/`%`→
   `loki::div`/`loki::mod`, contract/invariant→`loki::check`; không emit ngầm
   `unsafe`. Trap runtime xác định `L0190` (bounds/chia-modulo 0 trong thân hàm)
   và `L0183` (contract/invariant, kể cả chia/modulo 0 trong predicate — khớp
   `contract_runtime.py`) in `LOKI-TRAP <code> @ line:col`. Harness sinh `main`
   gọi hàm/method không abstract với đối số mặc định, stub extern, khởi tạo
   funcptr field bằng stub no-op cùng chữ ký, và placeholder kiểu fixture-only
   tường minh. Parser giữ tham số funcptr, token header `for`, và không bỏ
   `const` ở kiểu trả về top-level (không đổi 73 fixture/150 test M1–M4).
   Kết quả: **29/29 fixture dương biên dịch + chạy OK** với `clang++ -std=c++17`,
   **44/44 fixture âm bị chặn trước lowering**, **`D_m5 = 14/14 = 1.00`**
   (checker=7, runtime=7; gồm dangling, double-move, use-after-move, wrong-field,
   drop-after-move, bounds, chia/modulo 0, predicate chia 0, requires/ensures/
   invariant), **`F_m5 = 0/29 = 0.00`**, `test_m5.py` **23 OK**, tổng **173 test
   M1–M5**. Không có runtime moved-state trap vì checker đã quyết định move-state
   (`nll_for_move_ref_before_loop` cố ý move trong loop và được chấp nhận); không
   dynamic dispatch/template/operator overloading, không ABI/MIR/LLVM. Không luật
   nào cần `unsafe` ngầm → fallback quay lại M2/M3 không kích hoạt. Kiểm chứng:
   `python research/run_fixtures.py` (73/73 PASS),
   `python research/test_m5.py` (23 OK),
   `python research/measure_lowering.py` (`D_m5 = 14/14 = 1.00`, `F_m5 = 0/29`).
   **M5 đạt cổng ra → M6/M7** (Lean narrow spike, spec delta cuối + fixture đề
   xuất + kiểm cú pháp Vyn).

10. **M6** *(đã xong 2026-12-24 — [lean/M6DropElaboration.lean](lean/M6DropElaboration.lean), [lean/README.md](lean/README.md), [research/m6-lean-spike.md](research/m6-lean-spike.md), METRICS M20 v2)*:
    Chọn **một** luật hẹp: **drop elaboration / drop flags**. Model trong Lean 4
    core (4.37.1, không mathlib, **491 dòng** ≤ ~2.000): place sở hữu độc lập
    trong một scope, `skip`/`move`/`drop`/`seq`/`ite`, trạng thái `knownInit`/
    `maybeInit`/`knownUninit`, merge nhánh pointwise, drop plan
    `always`/`maybe`/`none`, runtime `avail` + bộ đếm `moved`/`dropped`,
    epilogue drop flag. Định lý bảo toàn chính `dropElaboration_sound`: mọi
    statement được `execStatic` chấp nhận và mọi đường chạy từ trạng thái khởi
    đầu giữ abstract-sound, epilogue xoá hết `avail`, drop có điều kiện chỉ bắn
    khi còn `avail` (`dropPlan_matches_avail`, `epilogue_drop_safe`), và mỗi
    place ban đầu được move hoặc drop đúng một lần (`run_balanced`,
    `epilogue_balanced`, `epilogue_accounts_exactly_once`). Không `sorry`,
    không `sorryAx`; chỉ axiom nền Lean (`propext`, `Classical.choice`,
    `Quot.sound`). `lean/README.md` liệt kê **explicitly not modeled**:
    loop/CFG, tái khởi tạo sau move, partial field/index move, borrow/NLL/
    lifetime, scope lồng nhau, destructor/ABI/trap, `unsafe`/`unverified`,
    contracts, OOP/generic/call, Vyn parser/HIR/CFG, lowering M5, và mọi tuyên
    bố về toàn bộ mô hình an toàn. Kết quả: `lean lean/M6DropElaboration.lean`
    exit 0 (491 dòng, không `sorryAx`), `python research/test_m6.py` **7 OK**
    (line budget, theorem names, not-modeled list, no `sorry`/`axiom`, compile +
    axioms). **M6 đạt cổng ra → M7** (spec delta cuối + fixture đề xuất + kiểm
    cú pháp Vyn).

11. **M7** *(đã xong 2026-12-25 — [SPEC-DELTA.md](SPEC-DELTA.md), [fixtures/proposed-upstream/](fixtures/proposed-upstream/README.md), [issues/0003-spec-delta-fixtures-proposal.md](issues/0003-spec-delta-fixtures-proposal.md), [research/safe-oop-report.md](research/safe-oop-report.md), METRICS M21 v2)*:
    Chốt delta bằng cú pháp Vyn 0.7 + thuộc tính đề xuất `[[vyn::...]]`:
    **28 delta ID** (M1 4, M2 7, M3 5, M4 7, M5 5; M6 chỉ là bằng chứng, không
    thêm delta ID); **57 fence ```vyn** (56 cặp ví dụ + ví dụ hợp lệ thứ hai
    của D-M4-1) parse bằng `research/vyn_front.py` với **0 recovered**; cổng
    cú pháp thượng nguồn `--up D:\project\Ivy\ivyc` còn **39/51 file sạch**
    (27/37 `selfhost/`, 12/14 `std/`), 258 recovered (trước sửa M7: 35/51, 307).
    **56 fixture đề xuất** `D-Mx-y_ok/bad.vyn` + `manifest.tsv` (đúng 6 cột
    `delta_id`, `fixture`, `expect`, `error_code`, `syntax_status`,
    `destination`) + `README.md` hướng dẫn đặt vào hai thư mục corpus mới
    `selfhost/corpus/mir/ownership_delta/` và
    `selfhost/corpus/parser/ownership_delta/` (không chạm
    `negative/manifest.txt` hay golden). Phân bố: `native` 28,
    `proposed-attr` 16, `proposed-builtin` 2, `lowering` 10; theo tầng:
    `checker` 48, `runtime` 6, `lowering` 2. `L0190` được chốt là **mã trap
    runtime chính thức của code emit** (bounds/body div-mod 0), khác `L0183`
    (contract/invariant boundary, kể cả div-mod 0 trong predicate); cả hai
    không phải chẩn đoán checker và không bị `unverified` suppress.
    `issues/` hoàn thiện 0001 (G9), 0002 (C1), 0003 (delta + fixture + `L0190`
    split); báo cáo v2 có câu hỏi → phương pháp → số → chuyển được → sai số
    → danh sách "chưa đo được". Kết quả: `python research/test_m7.py`
    **10 OK**, tổng **190 test M1–M7**, 73/73 fixture `.loki` PASS, các phép
    đo `S`/`D`/`D_contract`/`D_m5`/`F_m5` không hồi quy. **Không** build/chạy
    Vyn 0.7.0 và **không** chạy 56 fixture đề xuất trên Vyn thật; không sửa
    `D:\project\Ivy\ivyc` hay `D:\project\vyn-iris`; không sửa golden. **M7 đạt
    cổng ra → chương trình M0–M7 hoàn tất**.
