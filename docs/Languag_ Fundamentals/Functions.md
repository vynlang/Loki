
# ⚡ Functions

Functions in Vyn are self-contained blocks of code that perform specific tasks. Vyn uses the traditional C/C++ declaration form: the return type comes first, then the name and parameter list. Vyn also accepts a trailing return type (`fn`), and it has no lambda/closure syntax.

---

### Function Prototype (Declaration)

```vyn
[return_type] [function_name]([parameter_list]);
```

**Example:**
```vyn
int32 add(int32 a, int32 b);
void greet(string message);
```

---

### Function Definition

```vyn
[return_type] [function_name]([parameter_list]) {
    // Function body
    return [return_value];
}
```

**Example:**
```vyn
import vyn.io

int32 add(int32 a, int32 b) {
    return a + b;
}

void printHello() {
    io::print("Hello!");
}
```

---

### Alternative: Trailing Return Type (`fn`)

The **standard** form in Vyn is the traditional C/C++ declaration: return type first,
then the name and parameter list. All examples in this documentation use that form.

```vyn
[return_type] [function_name]([parameter_list]) {
    // Function body
}
```

Vyn additionally accepts a trailing return type introduced by the `fn` keyword. It is an
**alternative spelling**, not the default: `fn multiply(int32 x, int32 y) -> int32` and
`int32 multiply(int32 x, int32 y)` declare the same function.

```vyn
fn multiply(int32 x, int32 y) -> int32 {
    return x * y;
}
```

Use the traditional form unless a trailing type genuinely reads better. The documentation in
this repository always writes the traditional form, so examples copy cleanly into C++ code.
(C++'s `auto f(...) -> T` spelling is **not** the Vyn way of writing this — `auto` is for
variable deduction, `fn` is the trailing-return form.)


---

### Anonymous Functions (Lambdas) — Pending Design

Vyn has no lambda or closure syntax yet. This is **not a rejected feature**: self-hosting
never needed one, so it was left out of the 0.5–0.7 subset without a design. The parser stops
at the `[` (`unexpected token in expression`), and there is no capture list, no closure
object, and no function-value type.

Use a named function and pass the data it needs instead:

```vyn
int32 square(int32 n) {
    return n * n;
}

int32 result = square(5);
```

Function pointers (`int32 (*fp)(int32)`) are in the same state: no design, no self-host need.
The open questions for both are tracked in
[spec/deferred.md](file:///d:/project/Vyn/ivyc/spec/deferred.md).

---

### External C Functions (`extern "C"`)

Vyn supports declaring external functions with C linkage using `extern "C"`. This disables name mangling and enforces the standard C ABI for foreign function calls (FFI) and standard C library interoperability.

> **C Data Types & `#pragma vyn cnumber`:**  
> In Vyn, primitive types like `int32` are fixed-width types and are **not** type aliases for C's `int`. When declaring external C functions that expect native C types (`int`, `char`, `long`, `float`, `double`), you must enable `#pragma vyn cnumber` in that scope.

#### 1. Calling C Functions from Vyn (`unsafe` Required)
C functions lack compile-time lifetime and safety guarantees. Therefore, **calling an `extern "C"` function from Vyn must be wrapped inside an `unsafe { ... }` block**:

```vyn
#pragma vyn cnumber

extern "C" int puts(const char* s);
extern "C" int printf(const char* format, ...);
extern "C" void* malloc(size size);
extern "C" void free(void* ptr);

void printMessage() {
    unsafe {
        puts("Hello from C FFI!");
    }
}
```

#### 2. Exporting Vyn Functions to C (Safe)
Defining an `extern "C"` Vyn function to be called from C/C++ does **not** require an `unsafe` block:

```vyn
#pragma vyn cnumber

// Exported with standard C ABI and unmangled name
extern "C" int vyn_add(int a, int b) {
    return a + b;
}
```


