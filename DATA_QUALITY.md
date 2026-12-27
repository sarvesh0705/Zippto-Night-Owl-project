# Data quality log
| Issue | Rows | Fix |
|---|---|---|
| City spellings (non-canonical) | 102359 | Mapped to 4 cities |
| UTC timestamps | 102224 | +5:30 to IST, before dedup and hour bands |
| Test orders | 917 | Removed |
| Duplicate rows (order_id + status) | 3685 | Kept one |
| Refund rows (negative) | 10005 | Netted to the original order by order_id |

Counts: raw 340249 -> without test 339332 -> deduplicated 335647 -> delivered 316981.

```
   status      n
 REFUNDED  10005
DELIVERED 316981
CANCELLED   8661
```
Check: duplicate copies that still disagree on time, city or GMV after fixes: 0
Refunds with no delivered order: 0
