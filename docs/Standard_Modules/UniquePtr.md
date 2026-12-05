# vyn::unique_ptr\<T\>

Con trỏ thông minh sở hữu duy nhất (single-owner smart pointer) — RAII, move-only, an toàn bộ nhớ.

```vyn
import vyn.unique_ptr;
```

---

### 1. Tại sao cần `unique_ptr`?

Khi cần **heap allocation** mà vẫn đảm bảo tự động free:

```vyn
// ❌ Raw pointer — unsafe, dễ leak/double-free
unsafe {
    int32* p = alloc(sizeof(int32));
    *p = 42;
    free(p); // Quên free → memory leak
}

// ✅ unique_ptr — RAII, tự free khi ra scope
vyn::unique_ptr<int32> p = vyn::make_unique<int32>(42);
// p ra scope → tự free, không cần gọi free()
```

---

### 2. Tạo unique_ptr

```vyn
import vyn.unique_ptr;

// make_unique — cách tạo chính (an toàn)
vyn::unique_ptr<int32> a = vyn::make_unique<int32>(42);
vyn::unique_ptr<Point> b = vyn::make_unique<Point>(10, 20);

// Default — null unique_ptr (empty)
vyn::unique_ptr<int32> c;  // Không sở hữu gì
```

> `vyn::make_unique<T>(args...)` allocate trên heap + construct `T` với `args`.

---

### 3. Truy cập giá trị

```vyn
vyn::unique_ptr<int32> p = vyn::make_unique<int32>(42);

// Deref — đọc giá trị bên trong
int32 val = p.get();    // 42 (safe accessor)

// Deref qua operator* (chỉ trong unsafe hoặc khi compiler chứng minh non-null)
unsafe {
    int32 val2 = *p;    // 42
}

// Member access cho struct/class
vyn::unique_ptr<Point> pt = vyn::make_unique<Point>(3, 4);
int32 x = pt.get().x;  // 3
```

---

### 4. Move semantics (không copy)

`unique_ptr` là **move-only** — chỉ có duy nhất một owner:

```vyn
vyn::unique_ptr<int32> a = vyn::make_unique<int32>(42);

// ❌ Copy bị cấm — chỉ có 1 owner
// vyn::unique_ptr<int32> b = a; // Compile error!

// ✅ Move — transfer ownership
vyn::unique_ptr<int32> b = move(a);
// a giờ moved-out — truy cập a → compile error
// b sở hữu giá trị 42
```

---

### 5. Kiểm tra null

```vyn
vyn::unique_ptr<int32> p;  // Empty (null)

if (p.hasValue) {
    io::println(p.get());
} else {
    io::println("null unique_ptr");
}

// Sau khi gán
p = vyn::make_unique<int32>(99);
// p.hasValue == true
```

---

### 6. Methods

| Method | Signature | Mô tả |
|--------|-----------|-------|
| `get()` | `T& get()` | Truy cập giá trị (panic nếu null) |
| `get() const` | `const T& get() const` | Truy cập read-only |
| `hasValue` | `bool hasValue` | `true` nếu sở hữu giá trị |
| `reset()` | `void reset()` | Free giá trị, đặt về null |
| `release()` | `T* release()` | **Unsafe** — trả raw pointer, từ bỏ ownership |

---

### 7. RAII & scope

```vyn
void example() {
    vyn::unique_ptr<FileHandle> f = vyn::make_unique<FileHandle>(openFile("data.txt"));

    if (error) {
        return; // ~unique_ptr() → ~FileHandle() → tự đóng file
    }

    processFile(f.get());
} // ~unique_ptr() → ~FileHandle() — tự cleanup
```

Destructor `~unique_ptr()`:
1. Nếu `hasValue`: gọi `~T()` (destructor của T), rồi free heap memory
2. Nếu `!hasValue`: không làm gì

---

### 8. Truyền vào hàm

```vyn
// Transfer ownership — nhận unique_ptr by value (move)
void takeOwnership(vyn::unique_ptr<int32> p) {
    io::println(p.get()); // 42
} // p ra scope → free

// Borrow — nhận reference
void borrowValue(const int32& val) {
    io::println(val);
}

vyn::unique_ptr<int32> p = vyn::make_unique<int32>(42);
borrowValue(p.get());      // ✅ Borrow — p vẫn sống
takeOwnership(move(p));    // ✅ Move — p moved-out
```

---

### 9. So sánh với các ngôn ngữ khác

| Vyn | Rust | C++ | Swift |
|-----|------|-----|-------|
| `vyn::unique_ptr<T>` | `Box<T>` | `std::unique_ptr<T>` | — (ARC thay thế) |
| `vyn::make_unique<T>(args)` | `Box::new(val)` | `std::make_unique<T>(args)` | — |
| Move-only | Move-only | Move-only | — |
| `get()` | `*b` (deref) | `*p` / `p->` | — |
