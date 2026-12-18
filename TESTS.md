# QuakeCover - Studio test plan (DEMO contract, constructor `true`)

Accounts: **A** = underwriter (owner account), **B** = insured (second Studio account).
1 GEN = 1000000000000000000 wei.

## Check 0 - the source answers (browser, no gas)
Run `preview_url(372260, 370140, 200, 70, 1675555200, 1675814400)` and open the URL it returns in a browser tab.
Expected: `{"count":N,"maxAllowed":20000}` with N >= 1.

## Test A - quake found -> PAID_OUT
1. A: `create_offer(372260, 370140, 200, 70, 1675555200, 1675814400, 1000000000000000000)` with Value = 2 GEN. Expect `CREATED:1`.
2. B: `accept_offer(1)` with Value = 1 GEN. Expect `ACTIVE`.
3. Anyone: `settle(1)`. Expect `PAID_OUT`.
4. `get_policy(1)` -> status `PAID_OUT`, result `QUAKE_FOUND`. B receives 2 GEN, A receives 1 GEN.

## Test B - no quake -> EXPIRED_NO_QUAKE
1. A: `create_offer(372260, 370140, 200, 70, 1640995200, 1641600000, 1000000000000000000)` Value = 2 GEN. Expect `CREATED:2`.
2. B: `accept_offer(2)` Value = 1 GEN.
3. `settle(2)`. Expect `EXPIRED_NO_QUAKE`. A receives 3 GEN back.

## Test C - cancel an untaken offer
1. A: `create_offer(...)` as in A, Value = 2 GEN -> `CREATED:3`.
2. B: `cancel_offer(3)` -> must FAIL (`ONLY_UNDERWRITER`).
3. A: `cancel_offer(3)` -> `CANCELLED`, 2 GEN returned.

## Test D - rules are enforced (each must FAIL)
- A: `accept_offer` on own offer -> `UNDERWRITER_CANNOT_BUY_OWN_COVER`.
- B: `accept_offer` with Value = 5 GEN when premium is 1 GEN -> `SEND_EXACT_PREMIUM`.
- `settle` on an OFFERED policy -> `NOT_ACTIVE`.
- `settle` again on policy 1 -> `NOT_ACTIVE` (no double payout).
- A: `create_offer` with radius 5 -> `RADIUS_10_TO_1000`.

## Test E - stale refund (needs 15 minutes of waiting)
1. A: create (Value 2 GEN) -> `CREATED:4`, B: accept (Value 1 GEN).
2. Immediately `refund_stale(4)` -> must FAIL (`NOT_STALE_YET`).
3. After 15 minutes: `refund_stale(4)` -> `REFUNDED_STALE`. A gets 2 GEN, B gets 1 GEN.
