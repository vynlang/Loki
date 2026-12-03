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

## 5. Số liệu và tiêu chí

| Ký hiệu | Định nghĩa | Ngưỡng |
|---|---|---|
| **S** | Tỉ lệ pattern OOP check sạch, không cần `unverified` | ≥ 0.70 |
| **U** | Số site `unverified` trên 1000 dòng code lab | ≤ 15 |
| **D** | Tỉ lệ bug tiêm vào (dangling, double-move, aliasing) bị bắt | = 1.00 |
| **F** | False positive trên corpus code hợp lệ | = 0 |

**Kill criteria** (dừng và thiết kế lại, không merge): `S < 0.50`, hoặc `F > 0`,
hoặc `D < 1.00` ở L4. Một thiết kế sai được phát hiện sớm là kết quả tốt.

**Cách đo**: chạy Heimdall trên `fixtures/` + 10 pattern, đếm bằng script, ghi số vào
`METRICS.md` kèm commit hash. Không đo bằng trí nhớ.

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
| D1 | Frontend: subset tự viết trước, `clang -ast-dump=json` sau để kiểm chứng trên C++ thật | ✅ chọn |
| D2 | Model: place-based + NLL-lite, không dùng lexical counting | ✅ chọn |
| D3 | `T&&`: move effect tường minh trên chữ ký; mặc định bảo thủ | ✅ chọn |
| D4 | Foreign: handle + scope token, không borrow vào bộ nhớ GC | ✅ chọn |
| D5 | `mutable` field: bắt buộc `unverified` | ✅ chọn |
| D6 | Emit C++17 thay vì codegen LLVM | ✅ chọn |

## 9. TODO

- [ ] L0: bảng delta §3 của DESIGN.md, 10 pattern
- [ ] L0: `METRICS.md` + script đo
- [ ] L1: lexer/parser subset, HIR place, CFG dump
- [ ] L2: borrow core + 20 fixture
- [ ] L3: reborrow/upcast/two-phase + 2 pattern
- [ ] L4: temporary/TLE/`T&&` effect
- [ ] L5: foreign/GC scope token
- [ ] L6: emit C++17, mutation suite, báo cáo, spec delta