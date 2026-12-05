# Tính năng chờ thiết kế

- **Trạng thái**: Draft — cần review
- **Ngày**: 2026-11-30

---

## 1. Tổng quan

Tài liệu này ghi những cấu trúc **chưa được thiết kế**. Nó khác `spec/dropped.md`:
ở đó là quyết định **loại bỏ** (có lý do, có thay thế, có one-way source compatibility);
ở đây là tính năng **chưa từng bị loại** — chỉ đơn giản là self-host không cần nên bị
bỏ qua khi làm 0.5–0.7, và chưa ai ngồi thiết kế.

Một mục nằm ở đây nghĩa là: parser chưa nhận, chưa có ngữ nghĩa, chưa có lịch. **Không**
được trích dẫn nó như thể Vyn hỗ trợ, và cũng **không** được trích dẫn như thể Vyn từ chối.

Vào danh sách khi: (1) self-host không cần; (2) không có quyết định loại bỏ; (3) muốn có
thì phải thiết kế trước khi viết code.

Ra khỏi danh sách bằng một trong hai đường: thiết kế xong → mở gói `I<n>` trong `PLAN.md`
§8; hoặc quyết định loại → chuyển sang `spec/dropped.md` kèm lý do và cách thay thế.

---

## 2. Danh sách

### 2.1. Lambda / closure

**Hiện trạng (đo 2026-11-30 bằng `selfhost/bootstrap/vyn-stage0.exe --hir`):**

```vyn
int32 main() {
    auto square = [](int32 n) -> int32 { return n * n; };
    return square(5);
}
```

```text
lambda.vyn:2:19: error: unexpected token in expression
lambda.vyn:2:20: error: expected ';' after declaration
```

Dạng không tên `fn (int32 n) -> int32 { ... }` cũng dừng ở đúng cột 19. Trong parser không
có nhánh lambda nào (`grep lambda|capture` trên `selfhost/parsing/parser.vyn`: 0 hit).
MIR thì **có** sẵn kind 18 `Lambda` với `func` / `closure` / capture list
(`selfhost/mir/mir.vyn:542-549`) — di sản từ oracle C++ — nhưng không có đường nào từ
parser/HIR sinh ra nó, nên nó là code chết cho tới khi có thiết kế.

**Vì sao chưa có:** self-host không cần. Toàn bộ compiler dùng hàm có tên và con trỏ dữ
liệu; không chỗ nào cần mang theo môi trường (environment) của một hàm.

**Câu hỏi phải trả lời trước khi implement:**

1. Capture theo giá trị hay theo tham chiếu, hay cả hai như C++ (`[=]` / `[&]` / `[x, &y]`)?
2. Capture có đi qua borrow checker không — một closure giữ `int32&` thì lifetime của nó
   được kiểm tra thế nào?
3. Closure object nằm ở đâu: stack, hay heap khi bị trả ra khỏi hàm?
4. Closure có phải `unsafe` không, và `unverified { }` áp lên thân closure hay lên chỗ gọi?
5. ABI khi truyền closure qua biên `extern "C"` — từ chối thẳng, hay hạ thành
   `(void* env, fn_ptr)`?

### 2.2. Function pointer

**Hiện trạng (cùng phép đo):**

```vyn
int32 add(int32 a, int32 b) { return a + b; }
int32 main() { int32 (*fp)(int32, int32) = add; return fp(1, 2); }
```

```text
fp.vyn:2:22: error: expected variable name
```

`parse_type` chỉ nhận `*` cho con trỏ dữ liệu; không có nhánh declarator con trỏ hàm. Trong
`selfhost/**/*.vyn` có **0** khai báo dạng `(*name)(...)`, tức là compiler tự host không dùng
tới nó.

**Vì sao chưa có:** cùng lý do 2.1 — self-host không cần. Dispatch trong compiler là
`if`/`switch` trên kind, không phải bảng con trỏ hàm.

**Câu hỏi phải trả lời trước khi implement:**

1. Calling convention ghi ở đâu (mặc định C ABI, hay cho phép chọn)?
2. Lifetime của hàm được trỏ tới — hàm top-level sống mãi, nhưng con trỏ hàm lấy từ
   method thì sao?
3. Gọi qua con trỏ hàm được kiểm tra gì? Nếu không kiểm tra được gì thì nó thuộc `unsafe`
   hay `unverified`?
4. Có `nullptr` cho con trỏ hàm không, và gọi nó có phải panic có kiểm soát?

---

## 3. Quan hệ với 0.7 và dòng 7.x

0.7.0 **không** làm hai mục trên. Chúng không nằm trong bảng 8 cấu trúc của `PLAN.md` `I1`
vì parser từ chối chúng bằng lỗi chung, không có thông điệp `not supported in the Vyn subset`
để pin. Hàng tương ứng ở `PLAN.md` §8 đánh dấu **chờ thiết kế**; mỗi mục khi được thiết kế
xong sẽ thành một gói `I<n>` riêng, không gộp vào bản đang chạy.
