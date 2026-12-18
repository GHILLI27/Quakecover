# QuakeCover

Peer-to-peer parametric earthquake cover on GenLayer. No shared pool, no admin, no AI judgement.

An **underwriter** locks a payout. An **insured** pays a premium. After the cover window, GenLayer validators ask the official **USGS earthquake catalogue** one yes/no question:

> Was there at least one earthquake of magnitude >= X within R km of the insured point during the window?

- YES -> insured receives the payout, underwriter keeps the premium.
- NO -> underwriter gets payout + premium back.
- Source unreadable -> nothing changes, retry. If the source stays unreadable for 30 days, both sides are refunded.

## Design rules (and why)

| Rule | Reason |
|---|---|
| The contract builds the USGS URL from numbers only. Nobody can supply a URL. | No SSRF / no fake source page. |
| Validators return only `YES`, `NO` or `UNREADABLE`, compared with `strict_eq`. | Tiny, deterministic consensus answer. No graded scores, no free text. |
| Code decides the payout from that answer. No LLM is used where code can decide. | Nothing for validators to disagree about. |
| Each policy holds its own money (`payout_wei`, `premium_wei`). | No shared pool, no cross-policy drain. |
| Status is changed and saved **before** any payment is emitted. | No double payout. |
| `get_policy` returns the whole policy in one call. | No two-read inconsistency. |
| Buying is blocked once the cover window starts (live mode). | Buyer cannot buy after the event. |
| Settling is allowed only 24 h after the window ends (live mode). | USGS magnitudes are reviewed for hours after an event. |
| Unreadable source returns `RETRY_UNREADABLE`, no state change, no penalty. | Outage is nobody's fault. |
| `refund_stale` after 30 days returns payout to underwriter and premium to insured. | Money can never be stuck. |
| Underwriter cannot buy own cover; exact premium required. | No self-dealing, no short payment. |
| Strict input limits (lat/lon, radius 10-1000 km, magnitude 4.0-9.0, window 1 h-90 days). | No giant or empty queries. |

## Methods

| Method | Who | What |
|---|---|---|
| `create_offer(lat_e4, lon_e4, radius_km, min_mag_x10, start_ts, end_ts, premium_wei)` payable | underwriter | Value sent = payout. Coordinates are degrees x 10000 (37.2260 -> 372260). Magnitude x 10 (7.0 -> 70). Times are Unix seconds (UTC). |
| `cancel_offer(policy_id)` | underwriter | Only while OFFERED. Payout returned. |
| `accept_offer(policy_id)` payable | insured | Value must equal the premium exactly. |
| `settle(policy_id)` | anyone | After end (+24 h live). Returns `PAID_OUT`, `EXPIRED_NO_QUAKE` or `RETRY_UNREADABLE`. |
| `refund_stale(policy_id)` | anyone | Only after the stale time. Returns `REFUNDED_STALE`. |
| `get_policy(policy_id)` view | anyone | Full policy as JSON, including `query_url`. |
| `get_config()` view | anyone | Mode, delays, policy count. |
| `preview_url(...)` view | anyone | The exact USGS URL that would be asked. |

## Two deployments from one file

The constructor has one argument, `demo_mode`.

- `demo_mode = true` (**DEMO**): past windows are allowed and there is no settle delay, so a real historic earthquake can be tested in minutes. Stale refund after 15 minutes.
- `demo_mode = false` (**LIVE**): the window must start at least 1 hour in the future, buying stops at the start, settle waits 24 hours, stale refund after 30 days.

Nothing else differs.

## Known limits (honest)

- The answer is only as good as the USGS catalogue. A magnitude revised across the threshold *after* settlement does not reopen a settled policy (hence the 24 h wait in live mode).
- Only earthquakes (`eventtype=earthquake`) count; explosions and other event types do not.
- Time is the transaction timestamp, not wall-clock time.
- USGS data is the only source. It is a public government service with no key.

## Evidence

See `STUDIO_RESULTS.md` for the results of every test in `TESTS.md`, and the `evidence/` screenshots listed there.
