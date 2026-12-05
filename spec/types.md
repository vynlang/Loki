# Kiểu số trong Vyn

- **Trạng thái**: 0.5 draft — đã update sau E3 (bỏ `_t` suffix)
- **Ngày**: 2026-08-17
- **Cập nhật**: 2026-10-16 — E3: tên không suffix là chuẩn duy nhất

---

## 1. Mục tiêu

Vyn không dùng `int`, `float`, `double` làm kiểu mặc định (C++-style).
Thay vào đó, Vyn cung cấp **builtin type** có kích thước cố định
(E3: tên **không** suffix `_t`; biến thể `_t` báo lỗi trong `.vyn`):

- `int8`, `int16`, `int32`, `int64` — signed, bit chính xác
- `uint8`, `uint16`, `uint32`, `uint64` — unsigned
- `float16`, `float32`, `float64`, `float128` — IEEE 754
- `bfloat16` — brain float (LLVM `@llvm.bfloat`)
- `int128`, `uint128`, `iptr`, `uptr`, `size`
- `nullptr_t`, `max_align_t` (không có alias — giữ nguyên, chỉ dùng trong unsafe)
- `nullptr` (constant — chỉ trong unsafe), `offsetof` (macro — chỉ trong unsafe)

C++ compatibility type (`int`, `short`, `float`, `double`, `bool`, `char`...)
chỉ được dùng khi bật `#pragma vyn cnumber`.

---

## 2. Danh sách builtin

### 2.1. Vyn builtins (luôn có, không cần `#include`)

| Tên | Kích thước | LLVM type | Ghi chú |
|-----|-----------|-----------|---------|
| `int8` | 1 byte | `i8` | signed 8-bit |
| `int16` | 2 byte | `i16` | signed 16-bit |
| `int32` | 4 byte | `i32` | signed 32-bit |
| `int64` | 8 byte | `i64` | signed 64-bit |
| `uint8` | 1 byte | `i8` | unsigned |
| `uint16` | 2 byte | `i16` | |
| `uint32` | 4 byte | `i32` | |
| `uint64` | 8 byte | `i64` | |
| `int128` / `uint128` | 16 byte | `i128` | |
| `float16` | 2 byte | `half` | IEEE 754 half-precision |
| `float32` | 4 byte | `float` | IEEE 754 single |
| `float64` | 8 byte | `double` | IEEE 754 double |
| `float128` | 16 byte | `fp128` | IEEE 754 quad |
| `bfloat16` | 2 byte | `bfloat` | Brain float (Google) |
| `iptr` / `uptr` | platform | pointer-width int | thay `intptr_t` / `uintptr_t` |
| `size` | platform | `i64` (x64) / `i32` (x86) | `sizeof` result, thay `size_t` |
| `nullptr_t` | platform | `ptr` | `nullptr` type (không alias, unsafe only) |
| `max_align_t` | — | — | largest alignment (không alias, trong unsafe) |

Nội bộ compiler chuẩn hóa tên mới về dạng canonical `_t` cũ
(`int32` → `int32_t`) để HIR/MIR/codegen giữ nguyên identity.
Đây là chi tiết triển khai, không phải syntax (xem [vyn05.md](vyn05.md) §6.1).

### 2.2. C++ compatibility types (phải bật)

| Tên | Kích thước | Ánh xạ tới | Ghi chú |
|-----|-----------|-----------|---------|
| `int` | 4 byte | `int32` | default signed |
| `short` | 2 byte | `int16` | |
| `long` | 8 byte (x64) | `int64` | 4 byte (x86) |
| `long long` | 8 byte | `int64` | |
| `unsigned` | — | `uint32` | khi không có base |
| `float` | 4 byte | `float32` | |
| `double` | 8 byte | `float64` | |
| `bool` | 1 byte | `i1` | |
| `char` | 1 byte | `i8` | |

### 2.3. fast/exact types (từ `#include <cstdint>`)

| Tên | Kích thước | Ghi chú |
|-----|-----------|---------|
| `int_fast8_t` | ≥ 1 byte | |
| `int_fast16_t` | ≥ 2 byte | |
| `int_fast32_t` | ≥ 4 byte | |
| `int_fast64_t` | ≥ 8 byte | |
| `uint_fast8_t` | — | unsigned |
| `int_least8_t` | — | |
| ... | — | |

Các type này **không phải builtin** — Vyn chỉ nhận diện qua `#include <cstdint>` và
bỏ qua (giữ nguyên định nghĩa của thư viện C++).

---

## 3. Cách dùng

### 3.1. Vyn style (luôn dùng builtin)

```vyn
int32 x = 42;             // OK — kiểu Vyn
float64 d = 3.14;         // OK
```

### 3.2. C++ style (phải bật `#pragma vyn cnumber`)

```cpp
#pragma vyn cnumber
int main() {
    int a = 5;             // OK — int là int32
    float b = 3.0f;        // OK
    return 0;
}
```

Nếu không có `#pragma vyn cnumber`, `int` và `float` **báo lỗi**:
"C-style type 'int' requires #pragma vyn cnumber; use int32" (tương tự).

### 3.3. Trộn (Vyn style + C++ style)

```vyn
int32 x = 42;
#pragma vyn cnumber
int y = x + 5;             // int → int32
```

---

## 4. Parser

### 4.1. Danh sách type builtin

Parser nhận diện các từ khóa sau làm type:

```
int8      int16      int32      int64      int128
uint8     uint16     uint32     uint64     uint128
float16   float32    float64    float128
bfloat16
iptr      uptr       size
nullptr_t max_align_t   (không alias — giữ nguyên)
```

Biến thể `_t` (`int32_t`, `size_t`, `ptrdiff_t`, ...) báo lỗi trong `.vyn`
(E3) — gợi ý tên mới. `cpp::std::int32_t` vẫn hợp lệ qua `import cpp`.

C++ compatibility:

```
int   short   long   long long   unsigned   signed
float double   bool   char        wchar_t
```

### 4.2. Cấp bậc ưu tiên

1. Nếu token là `int32`... → type (Vyn builtin)
2. Nếu token là `int` / `short` / `long`... → type (C++ compat, phải có `#pragma vyn cnumber`)
3. Nếu token là `unsigned` / `signed`... → modifier trên type

---

## 5. Type promotion

- **Vyn type** (kích thước cố định): `int32` + `int64` → `int64`
- **C++ type** (khi có `cnumber`): `int` + `long` → `long`

Quy tắc:

| Vyn type | C++ type | Kết quả |
|---------|---------|---------|
| `int32` + `int64` | — | `int64` |
| `int32` + `int` | `int` | `int32` |
| `float32` + `float64` | — | `float64` |

---

## 6. Tương thích với kiểu C++ `_t` (E3/E4)

`#include` bị cấm trong `.vyn` (E4) nên xung đột `#include <cstdint>`
không còn tồn tại. Kiểu `_t` chỉ xuất hiện qua `import cpp`:

```vyn
import cpp <cstdint>;
// cpp::std::int32_t — kiểu C++, tương thích ABI với int32
// (cùng kích thước, cùng biểu diễn — không xung đột)
```

Trong `.vyn`, viết `int32_t` trực tiếp → lỗi, gợi ý dùng `int32`.

---

## 7. MIR

- `int32` (surface) → canonical `int32_t` nội bộ (giữ nguyên identity)
- MIR có `Type` gốc (không phân giải) → cho codegen biết

---

## 8. Codegen

- `int32` → `i32`
- `float16` → `half` (LLVM intrinsic: `@llvm.fpext`, `@llvm.fptrunc`)
- `bfloat16` → `bfloat` (LLVM: `@llvm.fpext` với bfloat)
- `float128` → `fp128` (LLVM: `@llvm.fpext`)

---

## 9. TODO

- [x] Thêm builtin types vào parser (A1)
- [x] `#pragma vyn cnumber` gate cho C-style types
- [x] Codegen map `float16` → `half`, `bfloat16` → `bfloat`
- [x] E3: `_t` variant báo lỗi trong `.vyn` (giữ `nullptr_t`/`max_align_t`)
- [x] E4: `#include` cấm trong `.vyn` — xung đột `<cstdint>` không còn tồn tại