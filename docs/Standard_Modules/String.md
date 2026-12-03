# vyn::string

Kiểu chuỗi ký tự owned, UTF-8, an toàn bộ nhớ — thay thế `char*` và `std::string`.

```vyn
import vyn.string;
```

---

### 1. Tạo string

```vyn
import vyn.string;

vyn::string s1 = "Hello, Vyn!";      // Từ string literal
vyn::string s2;                       // Empty string (len == 0)
vyn::string s3 = s1;                  // Copy
vyn::string s4 = move(s1);           // Move (s1 giờ moved-out)
```

---

### 2. Properties

| Property | Kiểu | Mô tả |
|----------|------|-------|
| `len()` | `size` | Số byte (UTF-8) trong chuỗi |
| `empty()` | `bool` | `true` nếu `len() == 0` |

```vyn
vyn::string name = "Vyn";
io::println(name.len());    // 3
io::println(name.empty());  // false
```

---

### 3. Methods

#### Truy cập

```vyn
vyn::string s = "Hello";

char c = s[0];          // 'H' — bounds-checked, panic nếu out-of-range
char last = s[s.len() - 1]; // 'o'

// Slice — trả vyn::string_view (borrow, không copy)
auto sub = s.substr(0, 3); // "Hel"
```

#### Nối chuỗi

```vyn
vyn::string a = "Hello";
vyn::string b = " World";

a.append(b);              // a = "Hello World" (in-place)
vyn::string c = a + b;    // Operator + tạo string mới

a.append('!');             // Append single char
```

#### Tìm kiếm

```vyn
vyn::string path = "/home/user/file.txt";

bool found = path.contains("user");       // true
vyn::optional<size> pos = path.find("file"); // optional{11}
bool starts = path.startsWith("/home");    // true
bool ends = path.endsWith(".txt");         // true
```

#### So sánh

```vyn
vyn::string a = "abc";
vyn::string b = "abc";

bool eq = (a == b);  // true
bool ne = (a != b);  // false
bool lt = (a < b);   // false — lexicographic comparison
```

---

### 4. Tất cả methods

| Method | Signature | Mô tả |
|--------|-----------|-------|
| `len()` | `size len() const` | Số byte UTF-8 |
| `empty()` | `bool empty() const` | `true` nếu rỗng |
| `operator[]` | `char operator[](size index) const` | Truy cập byte (bounds-checked) |
| `substr(pos, count)` | `vyn::string substr(size pos, size count) const` | Chuỗi con (copy) |
| `append(s)` | `void append(const vyn::string& s)` | Nối chuỗi in-place |
| `append(c)` | `void append(char c)` | Nối ký tự in-place |
| `operator+` | `vyn::string operator+(const vyn::string& rhs) const` | Tạo chuỗi mới |
| `contains(s)` | `bool contains(const vyn::string& s) const` | Có chứa chuỗi con? |
| `find(s)` | `vyn::optional<size> find(const vyn::string& s) const` | Vị trí đầu tiên, hoặc `nullopt` |
| `startsWith(s)` | `bool startsWith(const vyn::string& s) const` | Bắt đầu bằng? |
| `endsWith(s)` | `bool endsWith(const vyn::string& s) const` | Kết thúc bằng? |
| `trim()` | `vyn::string trim() const` | Bỏ whitespace đầu/cuối (tạo string mới) |
| `toLower()` | `vyn::string toLower() const` | Chuyển thường (ASCII) |
| `toUpper()` | `vyn::string toUpper() const` | Chuyển hoa (ASCII) |
| `split(delim)` | `vyn::vector<vyn::string> split(char delim) const` | Tách theo ký tự |

---

### 5. Ownership & RAII

`vyn::string` là **owned type** — tự quản lý bộ nhớ:

```vyn
void example() {
    vyn::string s = "Hello";
    // s sở hữu buffer heap chứa "Hello"

    vyn::string t = s;     // Copy — t có buffer riêng
    vyn::string u = move(s); // Move — u lấy buffer của s, s moved-out

    // u ra scope → ~string() tự free buffer
    // t ra scope → ~string() tự free buffer
}
```

- **Copy**: Deep copy (allocate buffer mới, memcpy nội dung)
- **Move**: Transfer ownership (lấy pointer, zero-out source)
- **RAII**: Destructor `~string()` tự free buffer khi ra scope

---

### 6. String literals & encoding

```vyn
vyn::string utf8 = "Xin chào 🌍";  // UTF-8 encoded
size byteLen = utf8.len();           // Byte count (không phải character count)

// Raw string (không xử lý escape sequences)
vyn::string raw = R"(C:\Users\path\to\file)";
```

> **Lưu ý**: `len()` trả về byte count, không phải character/codepoint count.
> UTF-8 string có thể có byte count > character count.

---

### 7. So sánh với các ngôn ngữ khác

| Vyn | Rust | C++ | Go |
|-----|------|-----|----|
| `vyn::string` | `String` | `std::string` | `string` |
| `vyn::string_view` (planned) | `&str` | `std::string_view` | `string` (immutable) |
| `len()` | `.len()` | `.size()` | `len(s)` |
| `find()` → `optional<size>` | `.find()` → `Option<usize>` | `.find()` → `npos` | `strings.Index()` → `-1` |
