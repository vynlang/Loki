# Báo cáo bàn giao cuối — Loki M0–M7 cho Vyn 0.7.0 / 0.7.1

- **Ngày chốt**: 2026-12-26
- **Trạng thái**: **FINAL / FROZEN** — báo cáo bàn giao cuối; không mở thêm
  finding/issue mới sau báo cáo này; mọi ý tưởng mới ghi ở §5 "Để sau".
- **Repo Loki**: `vynlang/Loki` — https://github.com/vynlang/Loki
- **Loki revision**: M0–M7 tại `bddb08a144e9e63dd969fe72ec2fa22c16ece5f9`
  (`bddb08a`); làm sạch 2026-12-25 tại `b48a27d`, `0297eb1`; bàn giao cuối
  2026-12-26 tại `c2577d6` (commit nội dung; commit kế tiếp chỉ cập nhật
  trạng thái Git trong file này/`HANDOFF-VYN.md`/`METRICS.md`).
- **Vyn upstream đã đối chiếu (chỉ đọc)**:
  - Vyn 0.7.0 / Olympia: tag `0.7.0` = `3cb3c78c0e90d89c038bcc2eadb7a0e02f19320a`
    (`3cb3c78`), baseline `106d8d2`, `main` tại `c2914b2`;
  - nhánh `0.7.1` mở từ `c2914b2`: `493eac2` + `4f45937` + docs
    `14f7020` (HEAD `14f7020` khi Loki kiểm tra). Tag `0.7.0` giữ nguyên,
    chỉ đọc.
- **Ranh giới**: Loki chỉ đọc `D:\project\Ivy\ivyc` và `D:\project\vyn-iris`;
  không sửa compiler Vyn, không ghi vào `selfhost/corpus/`, không sửa golden.
  56 fixture đề xuất đã syntax-check bằng front-end Loki, **chưa được Loki chạy
  trên Vyn 0.7.0/0.7.1**; Vyn sẽ chạy trên 0.7.1 sau I4/I5.

## 1. Trạng thái cuối của từng finding / issue

| Issue | Chủ đề | Trạng thái cuối | Bằng chứng / ghi chú |
|---|---|---|---|
| [0001](issues/0001-ownership-spec-line-refs.md) | `spec/ownership.md` lệch số dòng (G9) | **RESOLVED UPSTREAM** | Sửa tại Vyn `c2914b2` (docs only, 2026-12-25); Loki kiểm lại toàn bộ bảng tham chiếu + các ref Vyn bổ sung, không còn lệch. |
| [0002](issues/0002-unsafe-c1-move-guard.md) | `unsafe` bỏ qua MIR C1 move guard | **RESOLVED UPSTREAM (0.7.1, phương án A)** | Vyn chốt phương án A: C1 chạy cả trong `unsafe` trên `0.7.1`: `493eac2` (bỏ bypass `unsafe_depth_ == 0` / audit-only ở `ex_ident` và `ex_call`), `4f45937` (pin cả `unverified` lẫn `unsafe` trong `selfhost/corpus/mir/lifetime/o3_move_c1_rejected.vyn`, cập nhật golden), `14f7020` (docs/spec/changelog). Loki đối chiếu read-only ngày 2026-12-26: đúng như mô tả. |
| [0003](issues/0003-spec-delta-fixtures-proposal.md) | Spec delta 28 ID + 56 fixture đề xuất | **ACKNOWLEDGED / FROZEN HANDOFF** | Vyn ghi nhận là proposal; gói 56 fixture đã đóng băng để Vyn chạy trên 0.7.1 sau I4/I5. Đây là bàn giao, **không phải issue đang mở** chờ Loki. |

**Không còn issue nào đang mở từ phía Loki.** 0001 và 0002 đã resolved
upstream; 0003 đã acknowledged và đóng băng. Loki không mở finding/issue mới
sau báo cáo này; các ý tưởng tiếp theo chỉ nằm ở §5 "Để sau".

## 2. Gói bàn giao đã đóng băng và checksum

Manifest và 56 fixture **không đổi byte** so với `bddb08a`; gói được đóng băng
ngày 2026-12-26. Từ nay không sửa manifest/fixture cho tới khi Vyn chạy xong
trên 0.7.1 và có quyết định tiếp theo.

| Artifact | Revision / checksum |
|---|---|
| `fixtures/proposed-upstream/manifest.tsv` | 6 cột, **56 dòng**, 28 delta ID; 4424 byte; SHA-256 `f273a148faf0772854cd3cd7fa0ed22fb42adb076edf36a7b1442103aef92ccb` |
| 56 fixture `.vyn` | 28 `ok` / 28 `reject`; aggregate SHA-256 `47719a94f969da9badf9c11122d237164e5714989c5034e90d6db5fc206f47d5` (method: sort theo tên file, hash lần lượt `tên` + NUL + `nội dung file` + NUL) |
| `fixtures/proposed-upstream/README.md` | SHA-256 `c3344dfc4206c6867ca80de2e39400fe080ab2c2464a8888c57d39314ca3b621` |
| `fixtures/proposed-upstream/FREEZE.sha256` | 58 dòng checksum (manifest + README + 56 `.vyn`), kiểu `sha256sum -c`; SHA-256 `bfd442eacb33daf7cc6bc549847e83f6da2b2809a9f3c23810f72701f2aa7041` |
| Loki M0–M7 | `bddb08a144e9e63dd969fe72ec2fa22c16ece5f9` |
| Vyn 0.7.0 / Olympia | tag `0.7.0` = `3cb3c78`; baseline `106d8d2`; `main` `c2914b2` |
| Vyn 0.7.1 (đối chiếu) | nhánh `0.7.1` tại `14f7020` (gồm `493eac2`, `4f45937`) |

Kiểm tra checksum từ thư mục `fixtures/proposed-upstream/`:

```text
sha256sum -c FREEZE.sha256
```

(Hoặc kiểm bằng Python nếu không có `sha256sum`; Loki đã kiểm 58/58 khớp.)

Phân bố gói fixture (không đổi):

- `syntax_status`: 28 `native`, 16 `proposed-attr`, 2 `proposed-builtin`
  (`drop(p)`), 10 `lowering`.
- `destination`: 38 file vào `selfhost/corpus/mir/ownership_delta/`; 18 file
  vào `selfhost/corpus/parser/ownership_delta/`.
- `expect`: 28 `ok`, 28 `reject`.
- `stage`: 48 `checker` (24 ok / 24 reject), 6 `runtime` (3 ok / 3 reject),
  2 `lowering` (1 ok / 1 reject). Có **4 reject rows** runtime/lowering:
  3 `runtime` (`D-M4-4_bad.vyn` → `L0183`, `D-M5-2_bad.vyn` → `L0190`,
  `D-M5-3_bad.vyn` → `L0190`) và 1 `lowering` (`D-M5-5_bad.vyn` →
  `UnsupportedFeature`).

## 3. Số liệu đo được (trạng thái cuối)

| Hạng mục | Kết quả | Revision / bằng chứng |
|---|---|---|
| `S` (10 pattern OOP) | **7/10 = 0.70**; 3 pattern ngoài lát cắt M1 (`p07` mutable, `p08` copy-ctor `L0170`, `p09` chu trình); 3 pattern sạch còn giới hạn mô hình (`p03`, `p05`, `p06`) | Loki `c729d7f`; `research/measure_s.py`; `METRICS.md` M14 |
| `D` lifecycle (M2) | **14/14 = 1.00**; 5 ca ngoài mô hình | Loki `bddb08a`; `research/measure_d.py`; M15 |
| `D` borrow/lifetime (M3) | **16/16 = 1.00**; 5 ca ngoài mô hình | Loki `bddb08a`; `research/measure_borrow.py`; M16 |
| `D_contract` (M4) | **19/19 = 1.00** (static/borrow 15, runtime 4); 6 ca ngoài mô hình | Loki `bddb08a`; `research/measure_contract.py`; M17 |
| `D_m5` / `F_m5` (M5) | **14/14 = 1.00** / **0/29 = 0.00**; 29/29 fixture dương compile+run, 44/44 âm bị chặn trước lowering | Loki `bddb08a`; `research/measure_lowering.py`; M19 |
| Fixture `.loki` lab | **73/73 PASS** (10 borrow + 13 lifecycle + 28 nll + 22 contracts) | `python research/run_fixtures.py` |
| Unit test M1–M6 | **180 OK** (16+15+8+31+42+38+23+7) | `METRICS.md` M14–M20 |
| Unit test M7 | **10/10 OK** | `python research/test_m7.py`; chạy lại 2026-12-26 |
| Lean M6 | 491 dòng; `dropElaboration_sound`; axiom chính `[propext, Classical.choice, Quot.sound]`; không `sorryAx` | `lean/M6DropElaboration.lean`; M20 |
| Front-end Loki đọc Vyn (lịch sử) | 44/44 file `selfhost/`+`std/`, 0 recovered | `vynlang/vyn@a1fac03` (2026-12-04); không phải baseline 0.7.0 |
| Front-end Loki đọc Vyn 0.7 (M7) | **39/51 clean, 258 recovered** (27/37 `selfhost/`, 12/14 `std/`) | Vyn `106d8d2`; `python research/vyn_front.py --up D:\project\Ivy\ivyc` |
| Front-end Loki đọc Vyn 0.7.1 | **39/51 clean, 258 recovered** (27/37 `selfhost/`, 12/14 `std/`); không đổi so với baseline | Vyn `14f7020` (nhánh `0.7.1`), chạy lại 2026-12-26; đây là front-end Loki, không phải build Vyn |
| Fixture đề xuất (56 `.vyn`) | Parse **0 recovered**; 16 fixture `proposed-attr` có thuộc tính `[[vyn::...]]`; 57 fence ```vyn trong `SPEC-DELTA.md` parse 0 recovered | `research/vyn_front.py`; `research/test_m7.py` |
| Chạy 56 fixture trên Vyn thật | **Chưa chạy** — Vyn sẽ chạy trên `0.7.1` sau I4/I5 và báo lại | Không tuyên bố đây là acceptance evidence |

## 4. Giới hạn đã biết (không giấu)

- **Cỡ mẫu chọn tay**: `S`, `D`, `D_contract`, `D_m5`, `F_m5` là đếm xác
  định trên tập convenience sample; không suy rộng thành tỉ lệ bắt bug ngoài
  đời. `D = 1.00` chỉ nghĩa "bắt đủ trên tập phân loại được"; mỗi phép đo có
  danh sách ca ngoài mô hình riêng (M2/M3 5 ca, M4 6 ca, M5 5 ca).
- **`S = 0.70`** là lát cắt M1, không phải toàn bộ ngôn ngữ; 3 pattern không
  sạch vì feature ngoài M1.
- **Front-end M7** là parser đọc của Loki, không phải compiler Vyn dựng từ
  `106d8d2`; `39/51` là số đọc file, không phải tỉ lệ compile. 56 fixture mới
  được syntax-check, **chưa chạy trên Vyn 0.7.0/0.7.1**.
- **Contracts (M4)**: fragment hẹp (không const-method call, index/`length`,
  `old`-state, lượng từ/predicate đệ quy, virtual dispatch đầy đủ); Liskov hiện
  là syntactic identity; chưa có SMT/interval proof hay Tier 1 `verified`.
- **Lowering (M5)**: chỉ là reference lowering subset lab sang C++17, không
  phải backend sản xuất, không dynamic dispatch/template/operator overload,
  không ABI/MIR/LLVM; runtime/lowering fixture đề xuất cần harness thượng nguồn.
- **M6 Lean**: chứng minh luật hẹp drop elaboration/drop flag với một scope từ
  vựng; không chứng minh loop/CFG, place path, destructor/ABI, borrow/NLL,
  contracts hay toàn bộ mô hình an toàn.
- **Chưa đo được**: `F(A)`/`F(B)` v2 và `U` v2 trên code thật; variance/SCC/
  constraint solver, free-region inference, liveness point-set đầy đủ, dropck,
  `L0141` temporary, `L0130` đầy đủ, `L0160` mutable, `L0170` copy-ctor,
  pin/relocation/`T&&`.
- **Cú pháp đề xuất chưa được Vyn chốt**: `[[vyn::...]]` attributes,
  `outlives`, `drop(p)`, `L0190`/`L0183`; 4 reject rows runtime/lowering
  cần driver/harness hỗ trợ.
- **Tương tác**: `research/interactive/` là tài liệu giải thích tùy chọn, không
  nằm trong gói bàn giao (chưa commit/push theo yêu cầu người dùng).

Chi tiết đầy đủ ở `research/safe-oop-report.md` §5–§6 và `SPEC-DELTA.md` §8–§9.

## 5. "Để sau" (không mở finding/issue mới trong đợt này)

1. **Chạy 56 fixture đã đóng băng trên Vyn 0.7.1** sau I4/I5; đối chiếu kết quả
   thật, điều chỉnh kỳ vọng/golden theo quy trình của Vyn (Loki không tự sửa
   fixture trong đợt này).
2. **Hoàn thiện ngữ nghĩa ownership/borrow**: variance/SCC/constraint solver,
   free-region inference, path-sensitive NLL, dropck-lite, xử lý `for` header
   đầy đủ, `L0141`/`L0130`/`L0160`/`L0170`, pin/relocation/`T&&`.
3. **Contracts**: bảo toàn invariant qua thân method, gắn constructor/
   destructor/dropck, Liskov ngữ nghĩa, overload/virtual dispatch, SMT/interval/
   flow-sensitive proof, Tier 1 `verified`.
4. **Lowering/backend**: backend sản xuất hoặc LLVM/MIR codegen thay reference
   lowering C++17; dynamic dispatch, template, operator overloading, runtime
   borrow/alias check, ABI-compatible layout.
5. **M6 Lean**: mở rộng sang loop/CFG, place path, nhiều biến/thứ tự drop,
   destructor/ABI, `unsafe`/`unverified`, contracts, parser/HIR/CFG Vyn.
6. **Cải thiện `S` và mô hình OOP**: xử lý `p03` upcast, `p05` callback box B,
   `p06` two-phase, `p07` mutable, `p08` copy-ctor, `p09` chu trình.
7. **Harness thượng nguồn** cho các row runtime/lowering (3 runtime reject +
   1 lowering reject; và các ca runtime/lowering còn lại) để chứng minh trap
   `L0183`/`L0190`/`UnsupportedFeature` thật trên Vyn.
8. **Đo lại trên code thật**: `F(A)`/`F(B)` v2, `U` v2, và đối chiếu
   ABI/Iris ở phạm vi ngoài Loki.
9. **Tùy chọn**: đưa `research/interactive/` vào repo sau nếu cần giải thích
   trực quan; hiện không bắt buộc và không nằm trong gói.

## 6. Cam kết đóng băng

- Không mở finding/issue mới sau báo cáo này; mọi ý tưởng mới vào §5.
- Tạm dừng mở đề xuất mới cho tới khi Vyn phát hành `0.7.1`.
- Không sửa `manifest.tsv` hay 56 fixture đã đóng băng; mọi thay đổi sau này
  (nếu có) phải là đợt bàn giao mới với checksum mới.
- Mọi thay đổi phía Vyn tiếp theo làm trên `0.7.1`; `0.7.0` chỉ đọc.
