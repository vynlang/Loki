# M4 - Contracts Tier 0: `requires`/`ensures`, `invariant`, Liskov, trap runtime

- **Ngày**: 2026-12-24
- **Baseline Vyn**: `D:\project\Ivy\ivyc` 0.7.0/Olympia `106d8d2` (chỉ đọc)
- **Loki**: `c729d7f` + working tree M2/M3/M4 (chưa commit)
- **Dụng cụ**:
  - `research/heimdall_l1.py` SHA-256
    `3924486dd2ad7ad1c71b0ed81ca26e306a3d9ff719717e8eee2675645b414977`
  - `research/run_fixtures.py` SHA-256
    `0bcc9791f8574eb9982d5b06c70a092fe0c5be85f8cd2c81c6ee5bf50d533aa6`
  - `research/contract_runtime.py` SHA-256
    `be3e8c462240248c2a179f1182431af66515aa3bcabd38137227a5d0a3bfa791`
  - `research/test_m4.py` SHA-256
    `698ee71acb7d1c8a5b0dd52ba5edfb18b2dc173a626a1c3992ff2d83a0cf851a`
  - `research/measure_contract.py` SHA-256
    `6f6816e1a2484b82715b04bd13e1e5a0f9c8b4b3872366246b7bd911032578d0`
- **Phạm vi**: chỉ thêm/sửa file trong repo Loki; không sửa Vyn hay Iris.
- **Trạng thái**: M4 đạt cổng ra — 22 fixture contract (8 accept, 14 reject),
  `D_contract = 19/19 = 1.00` trên tập bug contract phân loại được,
  `test_m4.py` 38 test OK, M1/M2/M3 không hồi quy (tổng 73/73 fixture,
  150 test M1–M4 OK). `verified` (Tier 1) **chưa làm** và không được tuyên bố.

## 1. Định nghĩa "xong" của M4 (PLAN §5)

> **Contracts Tier 0**: `requires`/`ensures`, `invariant` cho class, Liskov
> override (bước đầu **syntactic identity**), fragment pure/decidable: chứng
> tĩnh nếu được, còn lại runtime trap; không ignore/observe; giao borrow ở biên
> hàm.

Điều kiện ra: fixture contract dương/âm; contract vi phạm bị bắt **tĩnh** hoặc
**trap runtime xác định** (không UB); có bảng giao cắt contract × borrow;
`verified` chưa làm.

Fallback của PLAN: nếu fragment decidable không phân loại được phần lớn contract
OOP hợp lệ, hoặc overhead làm mất tính dễ hiểu, hạ xuống Tier 0 chỉ runtime và
ghi rõ. **Fallback không kích hoạt trên tập fixture M4**: các contract viết theo
fragment đều được phân loại; 8 fixture accept đều sạch, 4 ca runtime có trap xác
định, các ca tĩnh báo đúng mã/vị trí. Tuy vậy báo cáo vẫn ghi rõ **giới hạn
fragment** ở §6: các contract dùng const-method call, `length`/index, `old`,
lượng từ/đệ quy hay dispatch ảo nằm ngoài mô hình, không được coi là "đã kiểm".

## 2. Cú pháp lab và vị trí contract

Vyn 0.7.0 chưa có cú pháp contract/invariant gốc trong parser, nên M4 dùng cú
pháp **lab** trong `.loki`; đây không phải cú pháp Vyn đã parse được bằng
`vyn_front.py`. Bản nháp spec delta M4 ghi rõ ranh giới này để M7 chốt lại.

- Trước chữ ký hàm/method:
  - `requires(expr)` — tiền điều kiện; alias lab `pre(expr)` được chấp nhận.
  - `ensures(expr)` — hậu điều kiện; alias lab `post(expr)` được chấp nhận.
  - `ensures(r: expr)` — đặt tên kết quả là `r`; tên này chỉ có nghĩa trong
    chính clause `ensures` đó. `result` luôn là tên mặc định.
- Trong thân struct/class, như một member khai báo:
  - `invariant(expr)` — bất biến của kiểu; có thể lặp nhiều lần.
- Nhiều clause `requires`/`ensures` được phép, order được giữ trong plan và đi
  vào danh tính Liskov.
- Không có `ignore`/`observe`, không có cú pháp tắt contract, không có
  `verified` trong M4.

```vyn
requires(n > 0)
ensures(result <= n)
int32 identity(int32 n) { return n; }

struct Account {
    invariant(balance >= 0)
    int64 balance;
    requires(delta > 0)
    ensures(result >= 0)
    int64 add(int64 delta) { return this.count + delta; }
};
```

## 3. Fragment pure/decidable và `L0180`

Predicate contract phải là biểu thức thuần, quyết định được, không side effect:

| Được phép | Không được phép (báo `L0180`) |
|---|---|
| Hằng số nguyên/boolean, `true`, `false` | Chuỗi, literal không phải scalar |
| Tham số scalar của hàm/method | Tham số/field/result kiểu non-scalar, reference, handle |
| Field scalar của `this`: `this.field` hoặc bare `field` (trong method/invariant) | `this` trần; field của object khác (`b.v`) |
| `result` và tên kết quả chỉ trong `ensures` | `result`/tên kết quả trong `requires`/`invariant` |
| Toán tử số học `+ - * / %`, so sánh, logic `! && \|\|`, unary `-` | Gọi hàm/method/const method, `old(...)`, `alloc`, FFI |
| Chia lấy nguyên cho số nguyên; float nếu có | Indexing `a[i]`, deref `*p`, lấy địa chỉ `&x` |
| | Định danh không xác định (không được bỏ qua im lặng) |

- `SCALAR_TYPES` lab gồm `bool`, `char`, các kiểu `int*`/`uint*`, `size_t`,
  `usize`, `isize`, `float*`/`double`.
- Mọi vi phạm fragment báo **`L0180`** tại dòng/cột của clause, kèm lý do và
  biểu thức đã render. Kiểm tra fragment chạy trước kiểm tra tĩnh, nên clause
  không hợp lệ không đi vào `contract_plan` và không được runtime bỏ qua.
- Đây là fragment **cố ý hẹp** để contract dễ hiểu, dễ dịch và không kéo theo
  một interpreter hay proof engine lớn. Giới hạn này được đo riêng, không giấu
  vào `D_contract`.

## 4. Kiểm tra tĩnh và plan runtime

### 4.1. Chứng tĩnh (`L0181` / status `static`)

- **`requires` hằng**: evaluate với môi trường rỗng. Nếu hằng false (hoặc trap
  tĩnh như chia 0) → `L0181` tại clause; nếu hằng true → plan entry status
  `static`, runtime không kiểm lại.
- **`invariant` hằng**: cùng quy tắc với `requires`; hằng false/trap → `L0181`,
  hằng true → `static`.
- **`ensures` hằng / single-return constant**: nếu thân hàm là **một**
  `return <biểu thức thuần hằng>`, giá trị hằng được dùng làm `result` (và tên
  kết quả nếu có) để evaluate clause. Clause true → `static`; false/trap →
  `L0181` kèm note `body returns ...`.
- **Call-site `requires` với tham số hằng**: khi gọi hàm top-level hoặc method
  phân giải được kiểu receiver tĩnh, nếu **mọi** tham số là biểu thức hằng, các
  `requires` runtime của callee được evaluate với giá trị đó. Vi phạm/trap →
  `L0181` tại vị trí call. Tham số không hằng → obligation ở lại `runtime`.
- Không có chứng minh tĩnh tổng quát (interval, symbolic, SMT, flow-sensitive)
  trong M4. Method không được chứng `ensures` tĩnh từ thân; chỉ hàm top-level
  single-return constant được hỗ trợ.

### 4.2. Plan `contract_plan`

`analyze_source(src)` trả thêm `contract_plan` gồm:

- `functions[name]`: danh sách entry `requires`/`ensures` theo thứ tự khai báo;
- `methods[type][name]`: danh sách entry tương tự (gồm cả overload theo arity);
- `invariants[type]`: danh sách entry `invariant`;
- `bases[type]`: base trực tiếp (nếu có).

Mỗi entry có `kind`, `expr`, `expr_text`, `line`, `col`, `status`
(`static`/`static_false`/`runtime`), `params`, `arity`, `result_name`,
`result_const_known`. Chỉ entry `runtime` còn obligation tại runtime.

### 4.3. Liskov override — `L0182`

- Chính sách M4 là **ordered syntactic identity**: với method trong derived
  trùng tên + arity với method trong base chain, danh sách `requires` (theo thứ
  tự) và danh sách `ensures` (theo thứ tự) phải có `expr_key` giống hệt base.
- Khác biệt bất kỳ — pre mạnh hơn, post yếu hơn, bỏ contract, thêm contract,
  đảo thứ tự clause, khác tên kết quả (vì tên nằm trong `ident` key), hoặc
  base không có contract mà derived thêm — báo **`L0182`** tại dòng/cột khai báo
  method derived.
- Đây là bước đầu thay cho so sánh ngữ nghĩa (implies/strengthening). Chưa suy
  luận pre/post mạnh-yếu, chưa kiểm `virtual`/`final` đầy đủ, và matching hiện
  theo tên + arity (chưa theo kiểu overload).

## 5. Runtime trap xác định (`L0183`)

`research/contract_runtime.py` evaluate **plan runtime** tại biên hàm/method/
invariant; không phải interpreter thân hàm và không tạo UB.

- Không có full program interpreter: caller cung cấp giá trị cụ thể cho tham
  số, snapshot field của `this` trước/sau method, và `result` cho `ensures`.
- Mọi entry status `static` được bỏ qua (đã chứng tĩnh hoặc đã báo `L0181`).
- **Hàm**: kiểm `requires` trước; nếu đạt và có `result`, kiểm `ensures`.
- **Method**: kiểm invariant (gồm cả base chain) trên field trước → `requires`
  với field trước → `ensures` với field sau/`result` → invariant trên field
  sau. Dừng ở nhóm lỗi đầu tiên theo thứ tự biên.
- **Invariant**: `check_invariant(type, fields)` kiểm invariant của type và các
  base trong chuỗi kế thừa.
- **Trap xác định**: predicate false → `L0183` violation; thiếu giá trị tham
  số/field/result → `L0183` với `missing value for '...'`; chia/modulo cho 0
  hoặc operand sai kiểu → `L0183` trap. Không có `undefined behavior`, không
  "đoán" giá trị thiếu.
- Chọn overload theo arity khi dùng danh sách tham số; theo tập key khi dùng
  dict. Nếu không signature nào khớp → `L0183` deterministic.

## 6. Giao cắt contract × borrow (bảng bắt buộc)

Contract là **trục độc lập**: predicate thuần không tạo/tiêu loan, không cấp
quyền alias hay mutation, không thay đổi luật borrow/lifetime. Các luật giao
nhau đúng ở biên gọi:

| Tình huống tại biên | Contract | Borrow / lifetime | Kết quả | Bằng chứng |
|---|---|---|---|---|
| Predicate chỉ đọc tham số/field scalar | Không side effect, không tạo loan | Không thêm loan; `const T&` đang sống vẫn hợp lệ | Chấp nhận | `fixtures/contracts/contract_borrow_boundary_ok.loki`; `test_contract_predicate_does_not_create_loan` |
| Gọi method `const` có `requires` khi đang có shared borrow | Clause được kiểm trên giá trị biên | Method call là reborrow receiver (R3), không phải loan xung đột mới | Chấp nhận nếu contract đạt | `contract_borrow_boundary_ok.loki` |
| Gọi method mutable khi field đang được shared-borrow | Contract không được miễn trừ | `L0120` vẫn báo tại call/action | Reject `L0120`; contract không "thắng" borrow | `contract_borrow_mut_boundary.loki`; `test_contract_does_not_weaken_mutable_receiver_borrow_rule` |
| Ghi field trực tiếp khi shared borrow còn sống, dù method có `requires`/`ensures` | Contract của method không mở quyền ghi | `L0120` tại hành động ghi | Reject `L0120` | `test_ensure_and_mutation_still_checked_orthogonally` |
| Contract vi phạm (`L0180`/`L0181`/`L0183`) | Báo đúng mã contract | Không làm mất/che chẩn đoán borrow độc lập | Hai trục kiểm riêng; không có mã nào suppress mã kia | `test_m4.py` |
| `unverified { }` | `requires`/`ensures`/`invariant` vẫn được kiểm | Chỉ suppress B1 `L0120`; contract không bị suppress | Reject `L0181` nếu contract sai | `o3_unverified_contract_still_checked.loki` |
| `unsafe { }` | Vẫn kiểm contract | Vẫn kiểm borrow/lifecycle (O3) | Reject `L0181`; box C | `o3_unsafe_contract_still_checked.loki` |
| Predicate gọi hàm/`old`/index/const method | `L0180` — không vào fragment | Không có loan nào được tạo bởi clause bị reject | Reject `L0180` | `fixtures/contracts/*invalid*.loki` |
| `ensures` dùng field/result sau call | Runtime kiểm trên snapshot sau/result do caller cấp | Không kiểm lại loan bên trong thân; không kéo dài lifetime | Orthogonal; không cấp quyền mutation | `test_m4.py` runtime method tests |

Hệ quả thiết kế: **contract không phải escape hatch**. Một `requires(true)` hay
`ensures` đúng không biến code đang aliasing mutable thành hợp lệ, và một borrow
hợp lệ không làm contract được miễn kiểm. `unverified` chỉ giữ nghĩa hẹp B1 như
M2/M3.

## 7. Fixture contract (22 file trong `fixtures/contracts/`)

Tất cả có header máy kiểm (`expect`, `expect-error`, `expect-box`, `rules`).

### 7.1. Accept (8 fixture)

| Fixture | Box | Ý nghĩa |
|---|---|---|
| `requires_runtime_ok.loki` | A | `requires(n > 0)` với call hằng hợp lệ; plan runtime |
| `ensures_static_proven.loki` | A | `ensures(result == 1)` chứng tĩnh từ `return 1` |
| `ensures_runtime_post.loki` | A | `ensures(result <= n)` còn obligation runtime |
| `ensures_alias_result_ok.loki` | A | `ensures(r: r == 1)` chứng tĩnh với tên kết quả |
| `invariant_valid.loki` | A | invariant runtime `balance >= 0` |
| `liskov_override_ok.loki` | A | override lặp contract giống hệt base |
| `contract_borrow_boundary_ok.loki` | A | predicate không tạo loan; shared borrow + const method OK |
| `runtime_invariant_method.loki` | A | method có invariant + requires + ensures runtime |

### 7.2. Reject tĩnh / fragment / Liskov (11 fixture)

| Fixture | Box | Chẩn đoán | Ý nghĩa |
|---|---|---|---|
| `requires_static_false.loki` | A | `L0181 @ 5:1` | `requires(false)` |
| `call_requires_violation.loki` | A | `L0181 @ 10:15` | call-site hằng vi phạm `requires` |
| `ensures_static_false.loki` | A | `L0181 @ 5:1` | `ensures(result == 1)` nhưng thân trả 2 |
| `invariant_static_false.loki` | A | `L0181 @ 6:5` | `invariant(false)` |
| `requires_invalid_call.loki` | A | `L0180 @ 5:1` | gọi hàm trong predicate |
| `ensures_invalid_old.loki` | A | `L0180 @ 5:1` | `old(x)` ngoài fragment |
| `requires_invalid_index.loki` | A | `L0180 @ 5:1` | indexing ngoài fragment |
| `requires_result_invalid.loki` | A | `L0180 @ 5:1` | `result` trong `requires` |
| `requires_non_scalar.loki` | A | `L0180 @ 6:1` | tham số struct non-scalar |
| `invariant_invalid_call.loki` | A | `L0180 @ 6:5` | gọi method trong invariant |
| `liskov_override_mismatch.loki` | A | `L0182 @ 13:11` | override siết `requires` |

(Ghi chú đếm: bảng trên gồm 4 ca `L0181` tĩnh, 6 ca fragment `L0180` và 1 ca
Liskov `L0182`; tổng reject là 14 khi cộng 2 ca O3 và 1 ca biên borrow dưới.)

### 7.3. Reject O3 / biên borrow (3 fixture)

| Fixture | Box | Chẩn đoán | Ý nghĩa |
|---|---|---|---|
| `contract_borrow_mut_boundary.loki` | A | `L0120 @ 13:7` | mutable method khi field đang shared-borrow; contract không miễn trừ |
| `o3_unsafe_contract_still_checked.loki` | C | `L0181 @ 11:19` | `unsafe` không tắt contract |
| `o3_unverified_contract_still_checked.loki` | A | `L0181 @ 11:19` | `unverified` không suppress contract |

Tổng fixture: **8 accept + 14 reject = 22**.

## 8. Unit test M4

`research/test_m4.py` — **38 tests OK**, nhóm:

- `ContractFixtureTests`: hiện diện fixture, accept sạch, reject đúng mã/vị trí,
  O3 không suppress, contract không che `L0120`.
- `ContractParserTests`: `requires`/`ensures`, alias `pre`/`post`, named result,
  method + invariant plan.
- `PredicateFragmentTests`: reject call/`old`/`alloc`/method call/index/string/
  deref/unknown/`result` trong requires/`this` trần/non-scalar; chấp nhận biểu
  thức thuần hợp lệ.
- `StaticProofTests`: hằng `requires`/`invariant`, `ensures` constant và
  single-return proof, call-site function/method, runtime clause không bị đánh
  dấu static.
- `LiskovTests`: identity pass, pre mạnh hơn, post yếu hơn, bỏ/thêm contract,
  order clause là một phần danh tính.
- `RuntimeTrapTests`: requires/ensures/invariant trap, method pre/post/invariant
  theo thứ tự, missing arg/field/result, division by zero, base invariant kế
  thừa, static entry không kiểm lại.
- `ContractBorrowBoundaryTests`: predicate không tạo loan, mutable receiver
  vẫn `L0120`, mutation sau `const` method vẫn `L0120`.

## 9. Đo `D_contract` trên bug contract phân loại được

`research/measure_contract.py`: mỗi ca có chương trình **safe** (phải sạch và
không trap runtime nếu có invocation) và **mutant**; mutant tĩnh được tính bắt
khi có đúng mã trên dòng `// BUG`; mutant runtime được tính bắt khi plan tạo
trap `L0183` với giá trị cung cấp.

| Lớp | Ca | Bắt |
|---|---|---|
| `requires-static` | 2 | 2 |
| `requires-call-site` | 2 | 2 |
| `ensures-static` | 1 | 1 |
| `liskov` | 3 | 3 |
| `fragment` | 3 | 3 |
| `o3-boundary` | 2 | 2 |
| `borrow-boundary` | 1 | 1 |
| `ensures-runtime` | 2 | 2 |
| `requires-runtime` | 1 | 1 |
| `invariant-static` | 1 | 1 |
| `invariant-runtime` | 1 | 1 |
| **Tổng** | **19** | **19** |

```text
D_contract = 19/19 = 1.00 (static/borrow=15, runtime=4)
unclassified: 6 (documented separately)
```

### Ca ngoài mô hình (liệt kê riêng, không giấu vào `D_contract`)

1. const-method calls trong predicate (ví dụ `requires(bounds.contains(i))`);
2. `length`/index của array/slice (`requires(i < a.length)`);
3. `old`-state / cặp trạng thái trước-sau;
4. lượng từ và predicate đệ quy/inductive;
5. lan truyền contract qua call lồng tùy ý hoặc virtual dispatch;
6. nhánh Tier 1 `verified` (chứng minh end-to-end không cần runtime trap).

## 10. Hạn chế đã biết (ghi rõ, không giấu)

- **Cú pháp là lab, chưa phải Vyn 0.7.0**: `requires`/`ensures`/`invariant`
  chưa có trong parser Vyn; `vyn_front.py` không nhận cú pháp lab (chỉ phục hồi
  lỗi parse) nên chưa thể kiểm cú pháp các fixture M4. M7 phải viết lại delta
  theo cú pháp Vyn được chấp nhận.
- **Fragment rất hẹp**: không call (kể cả const method), không index/length,
  không `old`, không quantifier/đệ quy, không string/address/deref, không
  non-scalar; không có `ignore`/`observe`.
- **Chứng tĩnh tối thiểu**: chỉ hằng, single constant return cho hàm top-level,
  call-site hằng cho `requires`; không SMT/symbolic/interval/flow-sensitive,
  không chứng minh thân method hay invariant preservation.
- **Runtime là boundary evaluator, không phải interpreter**: caller phải cung
  cấp args/result/snapshot field trung thực; thiếu giá trị hoặc chia 0 bị trap
  xác định, nhưng module không tự chạy thân hàm để suy ra post-state.
- **Liskov syntactic identity**: chưa so sánh ngữ nghĩa mạnh/yếu; matching theo
  tên + arity; chưa xử lý đầy đủ overload/virtual dispatch/`final`.
- **Invariant chưa gắn vòng đời đối tượng**: runtime chỉ kiểm tại biên method/
  `check_invariant`; chưa kiểm constructor/destructor/dropck, chưa kiểm invariant
  được bảo toàn bởi mọi đường đi trong thân method.
- **Không có Tier 1 `verified`**: mọi clause không chứng tĩnh được đều để
  `runtime`; không tuyên bố proof end-to-end.
- **Không thay đổi borrow/lifetime**: contract không tạo loan, không cấp quyền
  mutation, không suppress `L0120`/`L0101`/`L0140`; `unsafe` vẫn check,
  `unverified` chỉ suppress B1 `L0120` như M2/M3.

## 11. Kiểm chứng

| Lệnh | Kết quả |
|---|---|
| `python research/run_fixtures.py` | **73/73 PASS** (10 borrow + 13 lifecycle + 28 nll + 22 contracts) |
| `python research/run_fixtures.py --fixtures fixtures/contracts` | 22/22 PASS |
| `python research/test_m4.py` | **38 tests OK** |
| `python research/test_m3.py` | 42 tests OK |
| `python research/test_m2.py` | 31 tests OK |
| `python research/test_m1a.py` / `test_m1b.py` / `test_m1c.py` | 16 / 15 / 8 tests OK |
| `python research/measure_contract.py` | `D_contract = 19/19 = 1.00` |
| `python research/measure_borrow.py` | `D = 16/16 = 1.00` (M3 không hồi quy) |
| `python research/measure_d.py` | `D = 14/14 = 1.00` (lịch sử M2, không đổi) |
| `python research/measure_s.py` | `clean=7/10 S=0.70` (không hồi quy M1d) |

Không có file nào ngoài repo Loki bị thay đổi; `D:\project\Ivy\ivyc` (`106d8d2`)
và `D:\project\vyn-iris` giữ `git status` sạch.

## 12. Kết luận M4 và bước tiếp

- M4 **đạt cổng ra**: 22 fixture contract; contract sai bị bắt tĩnh đúng mã/vị
  trí hoặc trap runtime xác định; bảng giao cắt contract × borrow đã có bằng
  chứng; Liskov syntactic identity `L0182`; `verified` không bị tuyên bố.
- Không kích hoạt fallback M4 trên tập phân loại, nhưng các giới hạn fragment
  và runtime được ghi rõ trong báo cáo/spec-delta thay vì tuyên bố phủ OOP
  contract rộng.
- **Bước tiếp theo**: M5 (Python→C++17 reference lowering) có thể làm song
  song; M6 (Lean narrow spike) sau M1–M3; M7 chốt spec delta/fixture đề xuất và
  kiểm cú pháp Vyn.
