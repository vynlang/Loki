# vyn::expected\<T, E\>

Kiểu dữ liệu đại diện cho kết quả **thành công (T) hoặc lỗi (E)** — thay thế an toàn cho `try/catch/throw` trong safe zone.

```vyn
import vyn.expected;
```

---

### 1. Tại sao cần `expected`?

Vyn **cấm** `try/catch/throw` trong safe zone vì:
- Ẩn control flow (exception có thể bay qua nhiều tầng call stack)
- Chi phí phân bổ bộ nhớ cho exception object
- Khó reason về error path

Thay vào đó, dùng `vyn::expected<T, E>` — error là **giá trị**, không phải **exception**:

```vyn
// ❌ KHÔNG được phép trong safe zone
int32 readFile(string path) {
    throw FileError::NotFound; // Compile error!
}

// ✅ Cách đúng — trả expected
vyn::expected<int32, FileError> readFile(vyn::string path) {
    if (path.empty()) {
        return FileError::NotFound;
    }
    return 1024; // Trả giá trị thành công
}
```

---

### 2. Định nghĩa Error type

Error type `E` thường là `enum class`:

```vyn
enum class FileError {
    NotFound,
    PermissionDenied,
    IoError
};

enum class ParseError {
    InvalidFormat,
    Overflow,
    EmptyInput
};
```

---

### 3. Tạo giá trị

```vyn
import vyn.expected;

// Thành công — trả giá trị T
vyn::expected<int32, FileError> ok = 1024;

// Thất bại — trả lỗi E
vyn::expected<int32, FileError> err = FileError::NotFound;
```

---

### 4. Kiểm tra & truy cập

```vyn
vyn::expected<int32, FileError> result = readFile("data.txt");

if (result.hasValue) {
    io::println(result.value);  // Truy cập giá trị thành công
} else {
    // Xử lý lỗi
    if (result.error == FileError::NotFound) {
        io::println("File not found");
    } else if (result.error == FileError::PermissionDenied) {
        io::println("Permission denied");
    }
}
```

| Thành viên | Kiểu | Mô tả |
|-----------|------|-------|
| `hasValue` | `bool` | `true` nếu chứa giá trị `T`, `false` nếu chứa lỗi `E` |
| `value` | `T` | Giá trị thành công. **Undefined behavior nếu `hasValue == false`** |
| `error` | `E` | Giá trị lỗi. **Undefined behavior nếu `hasValue == true`** |

---

### 5. Methods

```vyn
vyn::expected<int32, FileError> result = readFile("data.txt");

// valueOr — giá trị mặc định khi lỗi
int32 size = result.valueOr(0);

// transform — biến đổi giá trị thành công (giữ error type)
// LƯU Ý: cần function value để truyền phép biến đổi. Vyn 0.7 chưa có lambda lẫn
// con trỏ hàm (xem spec/deferred.md §2.1), nên `transform` chỉ là API dự kiến;
// muốn dùng ngay thì viết hàm có tên rồi tự rẽ nhánh:
if (result.hasValue) {
    int32 n = result.value;
    // xử lý n
} else {
    FileError e = result.error;
}
```

> **Trạng thái**: `std/expected.vyn` (23 dòng) hiện chỉ có `struct expected` với ba field
> `hasValue` / `value` / `error`. Toàn bộ method dưới đây là **API dự kiến**, chưa implement;
> `transform` còn cần function value (chờ thiết kế — `spec/deferred.md` §2.1).

| Method | Signature | Mô tả |
|--------|-----------|-------|
| `valueOr(T defaultVal)` | `T valueOr(T defaultVal) const` | Trả `value` nếu thành công, `defaultVal` nếu lỗi |
| `transform(Fn f)` | `expected<U, E> transform(Fn f) const` | Áp dụng `f(value)` nếu thành công, pass-through error nếu lỗi |

---

### 6. Chuỗi nhiều thao tác (chaining)

Pattern phổ biến: chuỗi nhiều hàm trả `expected`, dừng tại lỗi đầu tiên:

```vyn
vyn::expected<vyn::string, ParseError> readConfig(vyn::string path) {
    auto fileResult = readFile(path);
    if (!fileResult.hasValue) {
        return ParseError::InvalidFormat; // Convert error type
    }

    auto parseResult = parseJson(fileResult.value);
    if (!parseResult.hasValue) {
        return parseResult.error;
    }

    return parseResult.value;
}
```

---

### 7. Ownership & Move semantics

`expected<T, E>` tuân thủ ownership model:

```vyn
vyn::expected<vyn::string, FileError> result = readFile("data.txt");

if (result.hasValue) {
    // Move giá trị ra
    vyn::string content = move(result.value);
    // result.value giờ là moved-out
}
```

- Copy: copyable nếu cả `T` và `E` copyable
- Move: movable nếu cả `T` và `E` movable
- RAII: Destructor gọi `~T()` hoặc `~E()` tùy theo `hasValue`

---

### 8. Layout (nội bộ)

```
┌──────────────────────────────────────┐
│  expected<T, E>                      │
│  ┌────────┐  ┌────────────────────┐  │
│  │hasValue│  │  value (T)         │  │
│  │ (bool) │  │    — or —          │  │
│  │        │  │  error (E)         │  │
│  └────────┘  └────────────────────┘  │
└──────────────────────────────────────┘
Size = sizeof(bool) + padding + max(sizeof(T), sizeof(E))
Internally uses tagged union
```

---

### 9. So sánh với các ngôn ngữ khác

| Vyn | Rust | C++ | Go | Swift |
|-----|------|-----|----|-------|
| `vyn::expected<T, E>` | `Result<T, E>` | `std::expected<T, E>` (C++23) | `(T, error)` | `throws` / `Result<T, E>` |
| `result.hasValue` | `.is_ok()` | `.has_value()` | `err != nil` | — |
| `result.value` | `.unwrap()` | `.value()` | `val` | `try` |
| `result.error` | `.unwrap_err()` | `.error()` | `err` | `catch` |
| `return Error` | `Err(e)` | `std::unexpected(e)` | `return err` | `throw` |

---

### 10. Quy tắc thiết kế

1. **Mọi hàm có thể thất bại** nên trả `expected<T, E>` thay vì dùng error code hoặc exception
2. **Error type nên là `enum class`** — phong phú, type-safe, exhaustive
3. **Luôn kiểm tra `hasValue`** trước khi truy cập `value` — compiler cảnh báo nếu không check
4. **Không lồng `expected`** quá sâu — nếu cần chuỗi nhiều bước, tách thành helper functions
