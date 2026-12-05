# `D` — raw run

| case | kind | first diagnostic | verdict |
|---|---|---|---|
| `alias_field` | bug | `L0120` @ 9:5 | caught |
| `callback_this` | ok | — | ok |
| `field_disjoint` | ok | — | ok |
| `foreign_escape` | bug | `L0150` @ 7:5 | caught |
| `method_reborrow` | ok | — | ok |
| `move_then_use` | bug | `L0101` @ 12:10 | caught |
| `reborrow_after_move` | ok | — | ok |
| `receiver_two_phase` | ok | — | ok |
| `b01_bug` | bug | `L0120` @ 5:5 | caught |
| `b01_ok` | ok | `L0120` @ 4:5 | **FALSE ALARM** |
| `b02_bug` | bug | `L0120` @ 6:5 | caught |
| `b02_ok` | ok | — | ok |
| `b03_bug` | bug | `L0101` @ 10:10 | caught |
| `b03_ok` | ok | — | ok |
| `b04_bug` | bug | `L0101` @ 10:17 | caught |
| `b04_ok` | ok | — | ok |
| `b05_bug` | bug | `L0101` @ 10:14 | caught |
| `b05_ok` | ok | — | ok |
| `b06_bug` | bug | — | MISS |
| `b06_ok` | ok | — | ok |
| `b07_bug` | bug | — | MISS |
| `b07_ok` | ok | — | ok |
| `b08_bug` | bug | `L0120` @ 5:5 | caught |
| `b08_ok` | ok | — | ok |
| `b09_bug` | bug | — | MISS |
| `b09_ok` | ok | — | ok |
| `b10_bug` | bug | — | MISS |
| `b10_ok` | ok | — | ok |
| `b11_bug` | bug | `L0120` @ 6:5 | caught |
| `b11_ok` | ok | — | ok |
| `b12_bug` | bug | `L0120` @ 6:5 | caught |
| `b12_ok` | ok | — | ok |
| `b13_bug` | bug | `L0150` @ 6:5 | caught |
| `b13_ok` | ok | — | ok |
| `b14_bug` | bug | `L0150` @ 6:5 | caught |
| `b14_ok` | ok | — | ok |

`D` = 13/17 = 76.5% (95% 52.7-90.4)
`F` = 1/19
