# Gói gửi Vyn — danh mục file và đường dẫn

- **Ngày lập**: 2026-12-25; **cập nhật bàn giao cuối**: 2026-12-26
- **Repo gửi**: `vynlang/Loki` — https://github.com/vynlang/Loki
- **Thư mục local**: `D:\project\vyn`
- **Revision hiện tại**: M0–M7 tại `bddb08a144e9e63dd969fe72ec2fa22c16ece5f9` (`bddb08a`); làm sạch 2026-12-25 tại `b48a27d` + `0297eb1`; bàn giao cuối 2026-12-26 tại `c2577d6` (`FINAL-REPORT.md`, `FREEZE.sha256`, cập nhật issue/HANDOFF/METRICS; commit kế tiếp chỉ cập nhật trạng thái Git — xem `METRICS.md` M23.4). Riêng `research/interactive/` chưa commit/push.
- **Baseline Vyn**: Vyn 0.7.0 / Olympia, `106d8d24d9d1cfd9f0d8a2a8f0bc89a8ea959801` (`106d8d2`, 2026-12-23)
- **Tính chất gói**: proposal/RFC, không phải patch đã được Vyn chấp nhận; 56 fixture đề xuất mới được syntax-check bằng front-end Loki, **chưa chạy trên Vyn 0.7.0/0.7.1 thật** (Vyn sẽ chạy trên `0.7.1` sau I4/I5).
- **Phản hồi Vyn (2026-12-25)**: issue 0001 đã sửa tại Vyn `c2914b2` (docs only; Loki kiểm lại không còn lệch); issue 0002 được xác nhận, chưa quyết; issue 0003/SPEC-DELTA/56 fixture được ghi nhận là proposal; Vyn yêu cầu làm sạch các mục ở mục 4 rồi gửi lại, sau đó sẽ chạy thử 56 fixture trên Vyn 0.7.0. Dự án Vyn đang pause, chưa đổi ngữ nghĩa/parser/HIR/MIR/golden.
- **Phản hồi Vyn (2026-12-26)**: Vyn mở nhánh `0.7.1` từ `c2914b2` (tag `0.7.0` = `3cb3c78` giữ nguyên, chỉ đọc); chốt issue 0002 theo phương án A — C1 chạy cả trong `unsafe` trên `0.7.1` (`493eac2`, `4f45937`, docs `14f7020`). Vyn đề nghị Loki chốt/đóng băng 56 fixture, xác nhận trạng thái cuối 0001/0002/0003, gửi báo cáo bàn giao cuối và tạm dừng đề xuất mới tới khi phát hành `0.7.1`. Bản này đã xử lý toàn bộ.

## 1. Gửi gì cho đội Vyn

### Gói chính — issue 0003

| Nội dung | Đường dẫn tương đối trong repo | Đường dẫn local | Trạng thái |
|---|---|---|---|
| Nội dung issue chính | `issues/0003-spec-delta-fixtures-proposal.md` | `D:\project\vyn\issues\0003-spec-delta-fixtures-proposal.md` | **Acknowledged upstream 2026-12-26; không còn là issue mở; gói fixture đã đóng băng** |
| Báo cáo bàn giao cuối | `FINAL-REPORT.md` | `D:\project\vyn\FINAL-REPORT.md` | **Bản chốt 2026-12-26**: trạng thái issue, checksum, số liệu, giới hạn, "để sau"; không mở finding mới |
| Spec delta (28 delta ID) | `SPEC-DELTA.md` | `D:\project\vyn\SPEC-DELTA.md` | Đã cập nhật tham chiếu revision sang `bddb08a` ngày 2026-12-25; đã commit/push trong `b48a27d` |
| Hướng dẫn đặt fixture | `fixtures/proposed-upstream/README.md` | `D:\project\vyn\fixtures\proposed-upstream\README.md` | Đã có trong `bddb08a` |
| Manifest 56 fixture | `fixtures/proposed-upstream/manifest.tsv` | `D:\project\vyn\fixtures\proposed-upstream\manifest.tsv` | **Đóng băng 2026-12-26**; không đổi byte từ `bddb08a`; SHA-256 `f273a148faf0772854cd3cd7fa0ed22fb42adb076edf36a7b1442103aef92ccb` |
| 56 fixture `.vyn` (28 cặp ok/bad) | `fixtures/proposed-upstream/*.vyn` | `D:\project\vyn\fixtures\proposed-upstream\` | **Đóng băng 2026-12-26**; aggregate SHA-256 `47719a94f969da9badf9c11122d237164e5714989c5034e90d6db5fc206f47d5` |
| Checksum gói fixture | `fixtures/proposed-upstream/FREEZE.sha256` | `D:\project\vyn\fixtures\proposed-upstream\FREEZE.sha256` | 58 dòng (manifest + README + 56 `.vyn`), kiểu `sha256sum -c`; SHA-256 `bfd442eacb33daf7cc6bc549847e83f6da2b2809a9f3c23810f72701f2aa7041` |
| Báo cáo nền M0–M7 | `research/safe-oop-report.md` | `D:\project\vyn\research\safe-oop-report.md` | Đã cập nhật revision, trạng thái 0001/0002 và bổ sung mục tương tác; đã commit/push trong `b48a27d` |
| Số liệu và hash dụng cụ | `METRICS.md` | `D:\project\vyn\METRICS.md` | Đã có trong `bddb08a`; bổ sung M22 cho bản làm sạch, giữ nguyên M14–M21 |

**Gói tối thiểu nếu chỉ gửi một issue**: `FINAL-REPORT.md` + `issues/0003-spec-delta-fixtures-proposal.md` + `SPEC-DELTA.md` + toàn bộ `fixtures/proposed-upstream/` (59 file: 56 `.vyn`, `manifest.tsv`, `README.md`, `FREEZE.sha256`). Manifest + 56 `.vyn` không đổi byte so với `bddb08a`.

### Gửi riêng, không gộp vào issue 0003

| Issue | Đường dẫn tương đối | Đường dẫn local | Ghi chú |
|---|---|---|---|
| 0001 — `spec/ownership.md` lệch số dòng | `issues/0001-ownership-spec-line-refs.md` | `D:\project\vyn\issues\0001-ownership-spec-line-refs.md` | **Đã xử lý thượng nguồn tại `c2914b2`; Loki kiểm lại 2026-12-25 — không còn lệch, không gửi lại như issue mở** |
| 0002 — `unsafe` bỏ qua guard C1 | `issues/0002-unsafe-c1-move-guard.md` | `D:\project\vyn\issues\0002-unsafe-c1-move-guard.md` | **Resolved upstream trên Vyn `0.7.1`, 2026-12-26 (phương án A: `493eac2`, `4f45937`, `14f7020`); Loki kiểm read-only — không còn mở** |
| Bảng mục lục issue | `issues/README.md` | `D:\project\vyn\issues\README.md` | Đã cập nhật trạng thái cuối: **không còn issue nào đang mở** |

### Tùy chọn — chỉ gửi kèm nếu đã push

| Nội dung | Đường dẫn tương đối | Đường dẫn local | Trạng thái |
|---|---|---|---|
| Bộ giải thích tương tác | `research/interactive/index.html` | `D:\project\vyn\research\interactive\index.html` | **Chưa commit/push — để lại theo yêu cầu người dùng** |
| CSS/JS dùng chung | `research/interactive/viz.css`, `research/interactive/viz.js` | `D:\project\vyn\research\interactive\` | **Chưa commit/push — để lại theo yêu cầu người dùng** |
| 5 trang kịch bản | `research/interactive/lifecycle.html`, `borrow.html`, `nll.html`, `contracts.html`, `lowering.html` | `D:\project\vyn\research\interactive\` | **Chưa commit/push — để lại theo yêu cầu người dùng** |

Phần này hiện **chưa commit/push** (để lại theo yêu cầu người dùng), nên không có link GitHub; bản gửi Vyn không cần liên kết tương tác. Nếu sau này muốn gửi link thì phải commit/push trước. Bản thân proposal không phụ thuộc bộ HTML này.

### Không dùng làm tài liệu gửi chính

| File | Lý do |
|---|---|
| `PROPOSAL.md` | Bản rev 2 cũ, đo trên `vynlang/vyn@a1fac03` (2026-12-04), không phải baseline 0.7.0/Olympia |
| `REPORT.md`, số liệu cũ trong `METRICS.md` | Số lịch sử; không thay thế số v2 M0–M7 |
| `EXTENSION.md` | Tài liệu nền lịch sử; đã thêm ghi chú 44/44 là số tại `a1fac03`, baseline `106d8d2` M7 là 39/51 clean/258 recovered |
| `README.md` | Đã đồng bộ dòng 67 và 95 theo cùng ghi chú lịch sử; không thay thế issue 0003/SPEC-DELTA |

## 2. Đường dẫn GitHub để gửi link

Base: `https://github.com/vynlang/Loki/blob/main/`

- Báo cáo bàn giao cuối: https://github.com/vynlang/Loki/blob/main/FINAL-REPORT.md
- Issue chính (proposal): https://github.com/vynlang/Loki/blob/main/issues/0003-spec-delta-fixtures-proposal.md
- Spec delta: https://github.com/vynlang/Loki/blob/main/SPEC-DELTA.md
- Fixture pack (đóng băng): https://github.com/vynlang/Loki/tree/main/fixtures/proposed-upstream
- Manifest: https://github.com/vynlang/Loki/blob/main/fixtures/proposed-upstream/manifest.tsv
- Checksum gói fixture: https://github.com/vynlang/Loki/blob/main/fixtures/proposed-upstream/FREEZE.sha256
- Báo cáo nền: https://github.com/vynlang/Loki/blob/main/research/safe-oop-report.md
- Issue 0001 (resolved): https://github.com/vynlang/Loki/blob/main/issues/0001-ownership-spec-line-refs.md
- Issue 0002 (resolved 0.7.1): https://github.com/vynlang/Loki/blob/main/issues/0002-unsafe-c1-move-guard.md

Các link trên trỏ tới `main`; bàn giao cuối 2026-12-26 đã push (xem `METRICS.md` M23.4), riêng `research/interactive/` chưa commit/push nên không có link GitHub.

## 3. Danh sách 56 fixture đề xuất

Tất cả nằm trong `fixtures/proposed-upstream/` (local: `D:\project\vyn\fixtures\proposed-upstream\`). Chi tiết `expect`, `error_code`, `syntax_status`, `destination` nằm trong `manifest.tsv`; mỗi file cũng có header `//@ delta`, `//@ expect`, `//@ syntax`, `//@ stage`.

| Delta | File `_ok.vyn` | File `_bad.vyn` |
|---|---|---|
| `D-M1-1` | `D-M1-1_ok.vyn` | `D-M1-1_bad.vyn` |
| `D-M1-2` | `D-M1-2_ok.vyn` | `D-M1-2_bad.vyn` |
| `D-M1-3` | `D-M1-3_ok.vyn` | `D-M1-3_bad.vyn` |
| `D-M1-4` | `D-M1-4_ok.vyn` | `D-M1-4_bad.vyn` |
| `D-M2-1` | `D-M2-1_ok.vyn` | `D-M2-1_bad.vyn` |
| `D-M2-2` | `D-M2-2_ok.vyn` | `D-M2-2_bad.vyn` |
| `D-M2-3` | `D-M2-3_ok.vyn` | `D-M2-3_bad.vyn` |
| `D-M2-4` | `D-M2-4_ok.vyn` | `D-M2-4_bad.vyn` |
| `D-M2-5` | `D-M2-5_ok.vyn` | `D-M2-5_bad.vyn` |
| `D-M2-6` | `D-M2-6_ok.vyn` | `D-M2-6_bad.vyn` |
| `D-M2-7` | `D-M2-7_ok.vyn` | `D-M2-7_bad.vyn` |
| `D-M3-1` | `D-M3-1_ok.vyn` | `D-M3-1_bad.vyn` |
| `D-M3-2` | `D-M3-2_ok.vyn` | `D-M3-2_bad.vyn` |
| `D-M3-3` | `D-M3-3_ok.vyn` | `D-M3-3_bad.vyn` |
| `D-M3-4` | `D-M3-4_ok.vyn` | `D-M3-4_bad.vyn` |
| `D-M3-5` | `D-M3-5_ok.vyn` | `D-M3-5_bad.vyn` |
| `D-M4-1` | `D-M4-1_ok.vyn` | `D-M4-1_bad.vyn` |
| `D-M4-2` | `D-M4-2_ok.vyn` | `D-M4-2_bad.vyn` |
| `D-M4-3` | `D-M4-3_ok.vyn` | `D-M4-3_bad.vyn` |
| `D-M4-4` | `D-M4-4_ok.vyn` | `D-M4-4_bad.vyn` |
| `D-M4-5` | `D-M4-5_ok.vyn` | `D-M4-5_bad.vyn` |
| `D-M4-6` | `D-M4-6_ok.vyn` | `D-M4-6_bad.vyn` |
| `D-M4-7` | `D-M4-7_ok.vyn` | `D-M4-7_bad.vyn` |
| `D-M5-1` | `D-M5-1_ok.vyn` | `D-M5-1_bad.vyn` |
| `D-M5-2` | `D-M5-2_ok.vyn` | `D-M5-2_bad.vyn` |
| `D-M5-3` | `D-M5-3_ok.vyn` | `D-M5-3_bad.vyn` |
| `D-M5-4` | `D-M5-4_ok.vyn` | `D-M5-4_bad.vyn` |
| `D-M5-5` | `D-M5-5_ok.vyn` | `D-M5-5_bad.vyn` |

Phân loại theo manifest:

- `syntax_status`: 28 `native`, 16 `proposed-attr`, 2 `proposed-builtin` (`drop(p)`), 10 `lowering`.
- `destination`: 38 file vào `selfhost/corpus/mir/ownership_delta/`; 18 file vào `selfhost/corpus/parser/ownership_delta/`.
- `expect`: 28 `ok`, 28 `reject`.
- Theo `//@ stage` trong fixture: 48 `checker` (24 ok, 24 reject), 6 `runtime` (3 ok, 3 reject), 2 `lowering` (1 ok, 1 reject).

**Đóng băng 2026-12-26**: manifest (56 dòng) SHA-256 `f273a148faf0772854cd3cd7fa0ed22fb42adb076edf36a7b1442103aef92ccb`; aggregate 56 `.vyn` SHA-256 `47719a94f969da9badf9c11122d237164e5714989c5034e90d6db5fc206f47d5`; `FREEZE.sha256` SHA-256 `bfd442eacb33daf7cc6bc549847e83f6da2b2809a9f3c23810f72701f2aa7041`. Chi tiết `FINAL-REPORT.md` §2.

## 4. Đã xử lý trước khi gửi lại (2026-12-25)

- [x] **Issue 0003 — số liệu runtime/lowering**: đã sửa tiêu đề thành “The `runtime`/`lowering` rows…”, sửa bước 3 thành **4 reject rows (3 `runtime`, 1 `lowering`)** và cập nhật bước 5 (0001 đã xử lý thượng nguồn, chỉ giữ 0002).
- [x] **Tham chiếu Loki revision**: `SPEC-DELTA.md` và `research/safe-oop-report.md` đã chuyển từ `c729d7f + WT M2–M7` sang `bddb08a` (M1 lịch sử vẫn giữ `c729d7f`); hash bản sạch ghi ở `METRICS.md` M22, không sửa M14–M21.
- [x] **README/EXTENSION/PLAN**: đã ghi rõ 44/44 là số lịch sử tại `a1fac03` (2026-12-04); baseline `106d8d2` M7 là **39/51 clean, 258 recovered** (27/37 `selfhost/`, 12/14 `std/`).
- [x] **Issue 0001**: đã kiểm lại bản sửa thượng nguồn `c2914b2`; không còn tham chiếu lệch trong các phạm vi đã kiểm. Ghi kết quả vào `issues/0001-ownership-spec-line-refs.md`.
- [x] **Issue 0002**: ghi nhận thượng nguồn xác nhận tại `c2914b2`; sau đó resolved trên Vyn `0.7.1` ngày 2026-12-26 (phương án A: `493eac2`, `4f45937`, docs `14f7020`), Loki kiểm read-only.
- [ ] **Phần tương tác**: `research/interactive/` **chưa commit/push** theo yêu cầu người dùng; các chỉnh sửa tài liệu còn lại đã commit/push (`b48a27d`, `0297eb1`, và đợt bàn giao cuối 2026-12-26).

### Bàn giao cuối (2026-12-26)

- [x] **Đóng băng 56 fixture + manifest**: không đổi byte từ `bddb08a`; tạo `FREEZE.sha256` (58 checksum, kiểm 58/58 khớp); ghi revision/checksum vào `FINAL-REPORT.md` và `METRICS.md` M23.
- [x] **Trạng thái cuối**: 0001 resolved (`c2914b2`); 0002 resolved trên `0.7.1` (phương án A); 0003 acknowledged/đóng băng, không phải issue mở. **Không còn issue nào đang mở.**
- [x] **Báo cáo bàn giao cuối**: `FINAL-REPORT.md` — số liệu, giới hạn đã biết, mục "Để sau".
- [x] **Đóng băng đề xuất**: không mở finding/issue mới sau báo cáo này; tạm dừng đề xuất mới tới khi Vyn phát hành `0.7.1`.

## 5. Kiểm chứng hiện có (để ghi kèm khi cần)

| Kiểm tra | Kết quả | Ghi chú |
|---|---|---|
| `python research/test_m7.py` | 10/10 OK | Chạy lại 2026-12-26 |
| `python research/run_fixtures.py` | 73/73 PASS | Fixture lab M1–M4 |
| `python research/vyn_front.py --up D:\project\Ivy\ivyc` trên Vyn `0.7.1` (`14f7020`) | 39/51 clean, 258 recovered (27/37 `selfhost/`, 12/14 `std/`) | Front-end Loki chỉ đọc, không phải build Vyn; không đổi so với baseline `106d8d2` |
| 56 fixture đề xuất | Parse 0 recovered; `FREEZE.sha256` 58/58 khớp | Chỉ syntax-check, **chưa chạy trên Vyn 0.7.0/0.7.1**; Vyn sẽ chạy trên `0.7.1` sau I4/I5 |
| 57 fence ```vyn trong `SPEC-DELTA.md` | Parse 0 recovered | Gồm 56 cặp + 1 ví dụ hợp lệ thứ hai của `D-M4-1` |
| Vyn checkout hiện tại | `14f7020` (nhánh `0.7.1`) | Base `c2914b2`; tag `0.7.0` = `3cb3c78` giữ nguyên, chỉ đọc; gồm `493eac2`, `4f45937`, docs `14f7020` |
| Kiểm lại issue 0001 trên `c2914b2` | Không còn tham chiếu lệch | Đối chiếu toàn bộ bảng issue 0001 + các ref Vyn bổ sung (entry gate, `for` increment, pool stride, `parsing/parser.vyn`) |
| Kiểm issue 0002 trên `0.7.1` (`14f7020`) | Resolved (phương án A) | `493eac2` bỏ bypass `unsafe_depth_ == 0` ở `ex_ident`/`ex_call`; `4f45937` pin cả `unverified` lẫn `unsafe` trong `o3_move_c1_rejected.vyn` + golden |

## 6. Trạng thái Git

- M0–M7: `bddb08a` trên `origin/main`.
- Bản làm sạch 2026-12-25: `b48a27d` + `0297eb1` trên `origin/main`.
- Bàn giao cuối 2026-12-26: `c2577d6` trên `origin/main` (commit nội dung; commit kế tiếp chỉ cập nhật trạng thái Git + hash tài liệu trong `HANDOFF-VYN.md`/`FINAL-REPORT.md`/`METRICS.md`).
- `research/interactive/`: **chưa commit/push**, để lại theo yêu cầu người dùng.
- 56 fixture đề xuất + `manifest.tsv` trong `fixtures/proposed-upstream/`: **đóng băng**, không đổi byte so với `bddb08a`; thêm `FREEZE.sha256`.
