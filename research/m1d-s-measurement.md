# M1d — Đo `S` lần đầu trên 10 pattern OOP

- **Ngày**: 2026-12-24
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Loki**: `6d18c1c` + working tree M1a–M1d (chưa commit)
- **Dụng cụ**: `research/heimdall_l1.py` SHA-256 `80f3211509ab…`,
  `research/measure_s.py`, `research/classify_cpp.py`
- **Phạm vi**: chỉ thêm file trong repo Loki; không sửa Vyn hay Iris.

## 1. Định nghĩa `S` và tập 10 pattern

Theo `PLAN.md` §7:

> `S` = tỉ lệ pattern OOP (10 pattern DESIGN/L0) check sạch, không cần
> `unverified`. Ngưỡng: ≥ 0.70 tốt, < 0.50 kill.

Archive L0 (`archive/loki-l0-l6`) không có file liệt kê 10 pattern thành danh
sách riêng; nó có **bảng delta ngữ nghĩa DESIGN §3** (15 dòng) và các ví dụ
§4.3, cùng 8 fixture cũ. Tôi hiện thực hóa **10 pattern OOP** thành file trong
`research/m1d-patterns/`, lấy từ các dòng OOP của bảng delta (4–11), luật
R1–R9, và hai ca âm đi kèm:

| # | Pattern | Nguồn DESIGN/L0 | Kỳ vọng | Hộp |
|---|---|---|---|---|
| 1 | `p01_field_disjoint` | R1/R5, delta dòng 4 | safe | A |
| 2 | `p02_alias_field` | R1, ca âm của dòng 4 | reject `L0120` | A |
| 3 | `p03_upcast` | R4, delta dòng 5 | safe | A |
| 4 | `p04_method_reborrow` | R2/R3, delta dòng 6 | safe | A |
| 5 | `p05_callback_this` | R3, delta dòng 7 | safe | B |
| 6 | `p06_two_phase` | R6, delta dòng 11 | safe | A |
| 7 | `p07_interior_mutable` | R7, delta dòng 8 | `unverified` | A |
| 8 | `p08_copy_ctor_alias` | R8, delta dòng 9 | reject `L0170` | A |
| 9 | `p09_ownership_cycle` | R9, delta dòng 10 | `unverified` | A |
| 10 | `p10_this_alias_mut_method` | R1/R2/R3, ca `this` âm mới | reject `L0120` | A |

Quy tắc đếm của `research/measure_s.py`:

- `safe`: parse được và **không có chẩn đoán** → sạch.
- `reject`: parse được và có đúng mã chẩn đoán kỳ vọng → sạch.
- `unverified`: **không bao giờ** tính sạch (định nghĩa `S` là không cần
  `unverified`).

## 2. Kết quả

| Pattern | Kỳ vọng | Kết quả Heimdall | Sạch? |
|---|---|---|---|
| `p01_field_disjoint` | safe | none | ✅ |
| `p02_alias_field` | reject `L0120` | `L0120` | ✅ |
| `p03_upcast` | safe | none | ✅ |
| `p04_method_reborrow` | safe | none | ✅ |
| `p05_callback_this` | safe (box B) | none | ✅ |
| `p06_two_phase` | safe | none | ✅ |
| `p07_interior_mutable` | `unverified` | `PARSE` (`mutable` chưa hỗ trợ) | ❌ |
| `p08_copy_ctor_alias` | reject `L0170` | `PARSE` (chưa hỗ trợ copy-ctor) | ❌ |
| `p09_ownership_cycle` | `unverified` | none (chưa phân tích chu trình) | ❌ |
| `p10_this_alias_mut_method` | reject `L0120` | `L0120` | ✅ |

```text
clean=7/10  S=0.70  (good>=0.70, kill<0.50)
```

- **`S = 0.70`**, đúng mép dưới ngưỡng "tốt" (≥ 0.70) và trên ngưỡng kill
  (< 0.50).
- **Cổng M1 vẫn xanh**: `run_fixtures.py` 10/10 PASS; `test_m1a.py` 16 OK;
  `test_m1b.py` 15 OK; `test_m1c.py` 8 OK.
- **Không kích hoạt kill criteria**: `S ≥ 0.50`; M1 đạt điều kiện ra.

## 3. Đọc kèm: `S = 0.70` đang tựa vào đâu

Ba pattern sạch cần đọc kèm giới hạn M1, để không biến `S` thành tuyên bố quá mức:

- **p03 upcast**: được chấp nhận nhưng R4 (reborrow cùng loan khi
  `Derived& → Base&`) **chưa được mô hình thật**; checker chỉ không báo oan.
- **p06 two-phase**: xanh vì argument không tạo loan và receiver reborrow là
  tạm thời — đúng phạm vi M1 ("không tạo xung đột oan"), không phải chứng minh
  đầy đủ R6.
- **p05 callback**: box B; effect lưu `this` của con trỏ hàm vẫn là Q2 mở.
- Nếu chỉ tính các pattern mà luật đã được mô hình thực sự (p01, p02, p04,
  p10) thì con số là **4/10**; đây là tín hiệu cảnh báo về độ sâu, không phải
  định nghĩa `S` của PLAN.

Ba pattern không sạch là đúng dự kiến của M1:

- `p07` / `p09`: thiết kế L0 đã ghi cần `unverified` (interior mutability, chu
  trình sở hữu); M1 chưa có cú pháp/phân tích `mutable` và chu trình.
- `p08`: cần `L0170` và parser chưa hỗ trợ copy-ctor.

## 4. Kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/measure_s.py` | `clean=7/10 S=0.70` |
| `python research/run_fixtures.py` | `fixtures=10 passed=10 fails=0` |
| `python research/test_m1a.py` | 16 tests OK |
| `python research/test_m1b.py` | 15 tests OK |
| `python research/test_m1c.py` | 8 tests OK |

## 5. Kết luận M1 và bước tiếp

- **M1: đạt cổng ra**, không bị kill; `S` lần đầu = **0.70**, sát ngưỡng tốt.
- Hạn chế phải mang sang M2: upcast R4, two-phase R6 và effect callback chưa
  sâu; `mutable`/`L0170`/chu trình chưa hỗ trợ; L0101 vẫn theo root, NLL lexical.
- **Bước tiếp theo: M2** — owned place, move-state theo place, drop flag +
  drop elaboration, báo lỗi move/drop; giữ 10 fixture và 10 pattern M1d xanh.
- Không quên: mọi số v2 ghi kèm baseline Vyn `106d8d2` và revision dụng cụ;
  không trộn với M0–M13 v1.
