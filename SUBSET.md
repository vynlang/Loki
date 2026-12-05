# SUBSET — tập con đủ để port `http_parser.cpp`

> Kết quả của cổng **G2** (PLAN §4.1). Câu hỏi: một module C++ thật, **không có FFI**, có viết lại được
> trong Vyn sao cho gần như toàn bộ nằm trong hộp A không? Nếu có thì cái giá là gì?

Tài liệu này là **đặc tả ngôn ngữ đích giả định**, không phải mô tả Vyn hôm nay. Chỗ nào Vyn hiện tại khác,
ghi rõ ở §5.

## 1. Số đo

| | Unit | A | B | C | A% |
|---|---|---|---|---|---|
| `Zane/libs/http/http_parser.{cpp,hpp}` (gốc) | 20 | 6 | 0 | 14 | 30.0% |
| `research/port/http_parser.loki` (port) | 11 | 10 | 0 | 1 | **90.9%** |

Đường dữ liệu — `execute`, `parse_method`,
`parse_url`, `parse_header_line`, `find_byte`, `is_token`, `eq` — **7/7 unit hộp A**.
Chỉ `read_content_length` là C, vì nó gọi `strtoll`.

Kiểm tra L1: `diagnostics=0`. Điều kiện ra của G2 (≥ 60% đường dữ liệu trong A) **đạt**.

Số unit giảm 20 → 11 vì bản gốc khai báo method ở `.hpp` và định nghĩa ở `.cpp` — dụng cụ đếm hai lần.

## 2. Ánh xạ

| C++ (gốc) | Vyn (port) | Vì sao |
|---|---|---|
| `const char* p`, `p_end` | `Span<u8> input` + `int32 pos` | con trỏ đi tuần tự = chỉ số trên một view; đây là thay đổi **lan khắp file** |
| `std::memchr(p, c, n)` | vòng `while` + `input[i]` | memchr là tối ưu; bỏ nó không đổi ngữ nghĩa, chỉ đổi tốc độ |
| `std::memcmp(p, "GET", 3)` | `input.to_str(at, n).eq(lit)` | so sánh theo giá trị, không theo địa chỉ |
| `memcpy` vào `m_body` | `body.push(input.to_str(pos, n))` | copy có kiểm biên |
| `std::string` | `str` | giá trị, sở hữu, không alias |
| `std::map<std::string,std::string>` | `Map<str, str>` | giá trị |
| `std::strtoll` + `errno` | `unsafe { parse_i64(cl, n) }` | **ranh giới duy nhất còn lại** |
| `enum class ParseState` | `int32` + hằng số ghi chú | subset chưa có `enum` (§4) |
| `static constexpr` | số viết thẳng trong code | subset chưa có `const` toàn cục (§4) |

Ba thứ đáng chú ý:

1. **Không có `new`, không có `delete`, không có con trỏ sở hữu.** `Parser` là một giá trị; `execute`
   nhận view và trả `int32`. Toàn bộ đời sống dữ liệu nằm ở người gọi.
2. **Không còn `reinterpret_cast`, `static_cast` nào.** Bản gốc dùng chúng để đổi `void*` của `memchr`.
3. **`unsafe` chỉ còn một chỗ**, và chỗ đó là *đọc số từ chuỗi* — một việc mà mọi ngôn ngữ hệ thống đều
   phải làm bằng thư viện chuẩn. Nếu `str` có `to_i64()` trả `Option<i64>` thì port này có **0** `unsafe`.

## 3. Thư viện chuẩn giả định

Port gọi những thứ này; chúng **không** thuộc subset, và Heimdall không kiểm chúng:

| Ký hiệu | Dùng cho | Nếu thiếu |
|---|---|---|
| `Span<u8>`: `.len`, `[i]`, `.to_str(at, n)` | thay con trỏ + `memchr`/`memcpy` | phải quay lại `u8*` ⇒ cả module thành C |
| `str`: `.len`, `.back()`, `.pop()`, `.push(str)`, `.eq(str)`, `.find(str)`, `.slice(a, b)`, `.lower()` | thay `std::string` | `std::string` không có tương đương ⇒ phải tự viết buffer ⇒ unsafe |
| `Map<str, str>`: `.clear()`, `.has()`, `.get()`, `.set()`, `.append()`, `.append_last()`, `.size()` | thay `std::map` | phải dùng mảng + tìm tuyến tính ⇒ đúng nhưng chậm |
| `parse_i64(str, int64&) -> bool` | thay `strtoll` + `errno` | phải `unsafe` ở mọi chỗ đọc số |

Đây là **yêu cầu thật** đặt lên Vyn, không phải chi tiết phụ: không có `Span` thì không có đường dữ liệu
nào ở hộp A; không có `str` giá trị thì mọi chuỗi thành view và cả module rơi vào B.

## 4. Cái subset chưa có, và giá phải trả

| Thiếu | Port lách bằng | Giá |
|---|---|---|
| `enum` | `int32` + comment | mất kiểm tra trạng thái; một `state = 7` gõ nhầm vẫn biên dịch |
| `const` / `constexpr` toàn cục | số viết thẳng (`100`, `8192`, `67108864`) | ba chỗ lặp hằng số; sửa một chỗ là sửa ba chỗ |
| `[]u8` (slice) | `Span<u8>` | cần một kiểu view trong stdlib, không phải cú pháp |
| `Option`/`Result` | `int32` trả về + `bool ok` out-param | lỗi bị mã hoá thành số; compiler không ép xử lý |
| closure / lambda | không dùng | bản gốc cũng không dùng |
| iterator, range-for | vòng `while` + chỉ số | dài hơn, nhưng kiểm được biên |
| method trả `T&` | `Map::append_last(value)` thay `rbegin()->second` | **đây là chỗ đáng giá nhất**: bản gốc lấy tham chiếu tới phần tử cuối của map rồi sửa nó; port đẩy thao tác vào trong map để không có view nào thoát ra |

Chỗ cuối là ví dụ của cả dự án: cùng một việc, nhưng bản gốc *mượn* một chỗ trong container, port *yêu cầu
container làm hộ*. Không có luật borrow nào phải chạy, vì không có mượn nào tồn tại.

## 5. Cái SUBSET không nói

1. **Đây không phải Vyn hôm nay.** `Span`, `Map`, `str::lower` là giả định. Nếu Vyn thiếu chúng, kết luận
   G2 đổi từ "port được" thành "port được sau khi bổ sung stdlib" — và đó là việc của Vyn, không của Heimdall.
2. **Không chứng minh an toàn.** 90.9% nói module không chạm ranh giới, không nói nó đúng. Parser vẫn có
   thể sai logic (ranh giới request smuggling ở bản gốc vẫn còn nguyên trong port).
3. **Không đo tốc độ.** Bỏ `memchr` có thể chậm hơn; port chưa chạy, chưa benchmark.
4. **Không đo công sức.** File này viết trong một lượt, nhưng mỗi vòng lặp con trỏ phải viết lại bằng tay;
   một module 5 000 dòng sẽ không viết một lượt được. Con số 90.9% **không** nói gì về chi phí chuyển.
5. **Không có ca kiểm thử.** Port chưa chạy nên chưa chứng minh tương đương hành vi với bản gốc.

## 6. Việc tiếp

- Chạy port (khi có compiler) trên bộ test HTTP của Zane để so hành vi — điều kiện để tin con số này.
- ✔ Port một module *có* FFI — xem §7 (`Poco::Thread`): chỗ nào buộc phải có `unsafe`, và giá thật.

## 7. Port thứ ba: module chạm C (`Poco::Thread`)

> Cổng **G6**. §6 dặn: *nếu phải port một module có FFI, dùng lại bảng §2 nhưng thêm cột `unsafe`*. Đây là kết quả,
> trên `Thread_POSIX.cpp` (608 dòng) + `Thread.cpp` — 21 unit, A = 5 (23.8%), `unsafe` 8 khối / 23 dòng.

| Cần | Poco có | Tập con có | Port lách bằng | Giá |
|---|---|---|---|---|
| State dùng chung với C | `AutoPtr<ThreadData>`, `void*` trong trampoline | **không** | `SharedPtr<ThreadState>` — kiểu không có trong `docs/` | thêm một kiểu vào ngôn ngữ, hoặc nhận box B là vĩnh viễn |
| Khoá tự nhả | `ScopedLock<FastMutex>` ×6 | **không** (không destructor) | `lock()`/`unlock()` tay, 7 khoá / 8 điểm thoát | **mất an toàn so với bản gốc** |
| Báo lỗi | `throw SystemException` ×8 | **không** (không exception) | 5 mã lỗi + `last_error`, caller kiểm | lỗi thành số; không ai ép kiểm |
| `this` qua C | `void*` | chỉ trong `unsafe` | `void*` + `cast_thread`, 1 hàm | một điểm cast duy nhất, phải giữ nguyên |
| Handle OS | `pthread_t` | **không** | `uint64` opaque, mọi thao tác trong `unsafe` | chấp nhận được: handle không bao giờ deref |

### Ba điều rút ra cho tập con

1. **Thiếu kiểu shared là thiếu tính năng, không phải thiếu luật.** `ThreadImpl` cần một khối state sống lâu hơn
   object và nhìn thấy được từ C. Không có `SharedPtr` (hoặc tương đương) thì lựa chọn duy nhất là con trỏ thô —
   tức hộp C. Đây là lý do hộp B phải tồn tại như *một hộp*, chứ không phải chỗ giấu đồ.
2. **Mất RAII là mất an toàn thật, và nó do tập con gây ra.** Bản C++ không thể quên nhả khoá; bản port có thể.
   Một `return` đặt giữa `lock()` và `unlock()` là treo chương trình, và L1 không có luật nào bắt được (nó không
   theo dõi tài nguyên). Muốn port *họ* module này thì ngôn ngữ cần guard (RAII), không chỉ cần borrow.
3. **Port làm ranh giới hiện rõ, không làm nó biến mất.** 8 khối / 23 dòng là chỗ độc giả phải đọc bằng mắt —
   ít hơn nhiều so với 608 dòng phải đọc ở bản gốc, nhưng **không bằng 0**. Câu đúng là: port thu nhỏ bề mặt
   cần tin, không xoá nó.

### Điều §7 không nói

- Port **chưa chạy**; chưa có compiler. Tỉ lệ 23.8% là độ phủ hộp, không phải đúng đắn.
- Một module không đại diện cho mọi module có FFI: `Thread` có ít trạng thái nhưng nhiều điểm chạm C; module
  nhiều trạng thái (session, parser có state machine) sẽ khác.
- Con số `B = 0` do dụng cụ báo là **điểm mù**: `B_RULES` không khớp `SharedPtr`. Đếm tay: **3 unit** có handle
  (`ThreadState`, `Thread`, `start`).
- Chạy port để so hành vi khi có compiler (vẫn treo, như hai port trước).
