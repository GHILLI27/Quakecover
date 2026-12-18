# QuakeCover - Studio test results (DEMO contract, constructor `true`)

Accounts used (same roles in every test unless noted):
- **A** = underwriter = `0x2db8d357E9576CC4dDB20E9136963F1d18d30102`
- **B** = insured = `0xaeD00d6312a143c0871D9c1fbeF1550C8Ff14813`

1 GEN = 1000000000000000000 wei.

## Summary

| Test | What was checked | Result | Policy | Evidence |
|---|---|---|---|---|
| A | Quake found -> `PAID_OUT` | PASS (`PAID_OUT`, `QUAKE_FOUND`) | 1 | `A1_settle_PAID_OUT.png`, `A2_policy1_final.png` |
| B | No quake -> `EXPIRED_NO_QUAKE` | PASS (`EXPIRED_NO_QUAKE`, `NO_QUAKE`) | 2 | `B1_settle_EXPIRED_NO_QUAKE.png`, `B2_policy2_final.png` |
| C | Cancel an untaken offer | PASS | 3 | `C1_cancel_by_non_underwriter_FAIL.png`, `C2_cancel_by_underwriter_CANCELLED.png`, `C3_policy3_final.png` |
| D1 | Underwriter buys own cover | PASS (`UNDERWRITER_CANNOT_BUY_OWN_COVER`) | 4 | `D1_accept_own_offer_FAIL.png` |
| D2 | Wrong premium (5 GEN vs 1 GEN) | PASS (`SEND_EXACT_PREMIUM`) | 7 | `D2_wrong_premium_FAIL.png` |
| D3 | `settle` on an OFFERED policy | PASS (`NOT_ACTIVE`) | 7 | `D3_settle_offered_FAIL.png` |
| D4 | `settle` again (no double payout) | PASS (`NOT_ACTIVE`) | 1 | `D4_settle_again_FAIL.png` |
| D5 | Radius 5 | PASS (`RADIUS_10_TO_1000`) | n/a | `D5_radius_5_FAIL.png` |
| E | Stale refund after 15 min | PASS | 8 | `E1_refund_too_early_FAIL.png`, `E2_refund_stale_REFUNDED.png`, `E3_policy8_final.png` |

## Details

### Test A - quake found (policy 1)
`create_offer` -> `CREATED:1`; `accept_offer(1)` -> `ACTIVE`; `settle(1)` -> `PAID_OUT`.
`get_policy(1)`: status `PAID_OUT`, result `QUAKE_FOUND`, `query_url` for 2023-02-05 to 2023-02-08, 37.2260 / 37.0140, 200 km, magnitude 7.0.

### Test B - no quake (policy 2)
Window 2022-01-01 to 2022-01-08. `CREATED:2`, `ACTIVE`, `settle(2)` -> `EXPIRED_NO_QUAKE`.
`get_policy(2)`: status `EXPIRED_NO_QUAKE`, result `NO_QUAKE`.

### Test C - cancel (policy 3)
Policy 3 was created from account B (`0xaeD0...4813`), so in this test B is the underwriter.
- `cancel_offer(3)` from A (not the underwriter of policy 3) -> FAIL `ONLY_UNDERWRITER`.
- `cancel_offer(3)` from B (underwriter of policy 3) -> `CANCELLED`.
- `get_policy(3)`: status `CANCELLED`, result `OFFER_CANCELLED`.

### Test D - rules enforced
- D1: A calls `accept_offer(4)` on its own offer -> `UNDERWRITER_CANNOT_BUY_OWN_COVER`.
- D2: B calls `accept_offer(7)` with Value 5 GEN (premium is 1 GEN) -> `SEND_EXACT_PREMIUM`.
- D3: `settle(7)` while policy 7 is OFFERED -> `NOT_ACTIVE`.
- D4: `settle(1)` on an already paid-out policy -> `NOT_ACTIVE`.
- D5: `create_offer` with radius 5 -> `RADIUS_10_TO_1000`.

### Test E - stale refund (policy 8)
- `accept_offer(8)` -> `ACTIVE` (`accepted_ts` 1797625611).
- `refund_stale(8)` straight away -> FAIL `NOT_STALE_YET`.
- After more than 15 minutes, `refund_stale(8)` -> `REFUNDED_STALE` (`settled_ts` 1797626542, 931 s after accept; the limit is 900 s).
- `get_policy(8)`: status `REFUNDED_STALE`, result `SOURCE_UNREADABLE_REFUND`.

## Notes (honest)

- The contract logic matched `TESTS.md` in every check.
- Two D2 attempts (policies 5 and 6) returned `ACTIVE` instead of failing. Cause: the Value field held 1 GEN when the call was executed (and once the wrong wallet was selected when the offer was created). It was a test-operation mistake, not a contract fault. D2 was repeated correctly on policy 7.
- Policies 4, 5 and 6 are left in status `ACTIVE` from those mistakes. They are not part of the evidence.
- Policy ids do not follow the original `TESTS.md` numbering (A=1, B=2, C=3, E=4) because of the repeated attempts above. The ids used are listed in the summary table.
- The earlier D5 attempt returned `CREATED:8` because the radius field still held 200. It was repeated with radius 5 and failed as expected.
