# v0.2.16
# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *

import json
from datetime import datetime, timezone

# QuakeCover - peer-to-peer earthquake cover (no shared pool).
#
# One underwriter locks a payout. One insured pays a premium. After the cover
# window ends, validators ask the official USGS earthquake catalogue ONE yes/no
# question: "was there at least one earthquake of magnitude >= X inside R km of
# the insured point during the window?". The URL is built by the contract from
# numbers only - nobody can supply a URL. Code (not an AI) decides.
#
# Every policy keeps its own money. Nothing is shared between policies.

USGS_COUNT = "https://earthquake.usgs.gov/fdsnws/event/1/count"

HOUR = 3600
DAY = 86400
MAX_WINDOW = 90 * DAY
MIN_WINDOW = 1 * HOUR
YEAR_2000 = 946684800

LIVE_SETTLE_DELAY = 1 * DAY       # USGS reviews magnitudes for a few hours/days
LIVE_STALE_AFTER = 30 * DAY       # if USGS is unreadable for 30 days -> refund both
DEMO_SETTLE_DELAY = 0
DEMO_STALE_AFTER = 900            # 15 minutes (so the refund test is quick)


@gl.evm.contract_interface
class _Wallet:
    class View:
        pass

    class Write:
        pass


def _send(addr_hex: str, amount: int):
    # pay GEN to a wallet. Three styles, tried in order (see project notes).
    if amount <= 0:
        return
    to = Address(addr_hex)
    try:
        _Wallet(to).emit_transfer(value=u256(amount))
        return
    except Exception:
        pass
    try:
        gl.get_contract_at(to).emit_transfer(value=u256(amount))
        return
    except Exception:
        pass
    gl.ContractAt(to).emit_transfer(value=u256(amount))


def _now() -> int:
    raw = str(gl.message_raw["datetime"]).replace("Z", "+00:00")
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _deg(v: int) -> str:
    sign = "-" if v < 0 else ""
    a = abs(v)
    return sign + str(a // 10000) + "." + str(a % 10000).zfill(4)


def _mag(v: int) -> str:
    return str(v // 10) + "." + str(v % 10)


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def _build_url(lat_e4: int, lon_e4: int, radius_km: int, min_mag_x10: int,
               start_ts: int, end_ts: int) -> str:
    return (
        USGS_COUNT
        + "?format=geojson&eventtype=earthquake"
        + "&starttime=" + _iso(start_ts)
        + "&endtime=" + _iso(end_ts)
        + "&latitude=" + _deg(lat_e4)
        + "&longitude=" + _deg(lon_e4)
        + "&maxradiuskm=" + str(radius_km)
        + "&minmagnitude=" + _mag(min_mag_x10)
    )


class QuakeCover(gl.Contract):
    demo: bool
    next_id: u256
    policies: TreeMap[str, str]

    def __init__(self, demo_mode: bool):
        self.demo = demo_mode
        self.next_id = u256(1)

    # ---------- helpers ----------

    def _load(self, policy_id: int) -> dict:
        key = str(policy_id)
        if key in self.policies:
            return json.loads(self.policies[key])
        raise Exception("NO_SUCH_POLICY")

    def _save(self, p: dict):
        self.policies[str(p["id"])] = json.dumps(p, sort_keys=True)

    def _settle_delay(self) -> int:
        return DEMO_SETTLE_DELAY if self.demo else LIVE_SETTLE_DELAY

    def _stale_after(self) -> int:
        return DEMO_STALE_AFTER if self.demo else LIVE_STALE_AFTER

    # ---------- views (each one returns the whole truth in ONE call) ----------

    @gl.public.view
    def get_policy(self, policy_id: int) -> str:
        return json.dumps(self._load(policy_id), sort_keys=True)

    @gl.public.view
    def get_config(self) -> str:
        return json.dumps(
            {
                "demo_mode": bool(self.demo),
                "settle_delay_seconds": self._settle_delay(),
                "stale_after_seconds": self._stale_after(),
                "policy_count": int(self.next_id) - 1,
                "source": USGS_COUNT,
            },
            sort_keys=True,
        )

    @gl.public.view
    def preview_url(self, lat_e4: int, lon_e4: int, radius_km: int,
                    min_mag_x10: int, start_ts: int, end_ts: int) -> str:
        return _build_url(lat_e4, lon_e4, radius_km, min_mag_x10, start_ts, end_ts)

    # ---------- underwriter makes an offer ----------

    @gl.public.write.payable
    def create_offer(self, lat_e4: int, lon_e4: int, radius_km: int,
                     min_mag_x10: int, start_ts: int, end_ts: int,
                     premium_wei: int) -> str:
        payout = int(gl.message.value)
        if payout <= 0:
            raise Exception("SEND_PAYOUT_AS_VALUE")
        if premium_wei <= 0 or premium_wei > payout:
            raise Exception("PREMIUM_MUST_BE_1_TO_PAYOUT")
        if lat_e4 < -900000 or lat_e4 > 900000:
            raise Exception("BAD_LATITUDE")
        if lon_e4 < -1800000 or lon_e4 > 1800000:
            raise Exception("BAD_LONGITUDE")
        if radius_km < 10 or radius_km > 1000:
            raise Exception("RADIUS_10_TO_1000")
        if min_mag_x10 < 40 or min_mag_x10 > 90:
            raise Exception("MAGNITUDE_4.0_TO_9.0")
        if end_ts <= start_ts:
            raise Exception("END_BEFORE_START")
        span = end_ts - start_ts
        if span < MIN_WINDOW or span > MAX_WINDOW:
            raise Exception("WINDOW_1_HOUR_TO_90_DAYS")
        now = _now()
        if self.demo:
            if start_ts < YEAR_2000:
                raise Exception("START_TOO_OLD")
        else:
            if start_ts < now + HOUR:
                raise Exception("START_MUST_BE_1_HOUR_AHEAD")
            if start_ts > now + 365 * DAY:
                raise Exception("START_TOO_FAR")

        pid = int(self.next_id)
        self.next_id = u256(pid + 1)
        p = {
            "id": pid,
            "status": "OFFERED",
            "underwriter": gl.message.sender_address.as_hex,
            "insured": "",
            "lat_e4": lat_e4,
            "lon_e4": lon_e4,
            "radius_km": radius_km,
            "min_mag_x10": min_mag_x10,
            "start_ts": start_ts,
            "end_ts": end_ts,
            "payout_wei": str(payout),
            "premium_wei": str(premium_wei),
            "created_ts": now,
            "accepted_ts": 0,
            "settled_ts": 0,
            "demo": bool(self.demo),
            "query_url": _build_url(lat_e4, lon_e4, radius_km, min_mag_x10, start_ts, end_ts),
            "result": "",
        }
        self._save(p)
        return "CREATED:" + str(pid)

    # ---------- underwriter withdraws an offer nobody took ----------

    @gl.public.write
    def cancel_offer(self, policy_id: int) -> str:
        p = self._load(policy_id)
        if p["status"] != "OFFERED":
            raise Exception("NOT_OFFERED")
        if gl.message.sender_address.as_hex.lower() != p["underwriter"].lower():
            raise Exception("ONLY_UNDERWRITER")
        p["status"] = "CANCELLED"
        p["settled_ts"] = _now()
        p["result"] = "OFFER_CANCELLED"
        self._save(p)
        _send(p["underwriter"], int(p["payout_wei"]))
        return "CANCELLED"

    # ---------- insured buys the cover ----------

    @gl.public.write.payable
    def accept_offer(self, policy_id: int) -> str:
        p = self._load(policy_id)
        if p["status"] != "OFFERED":
            raise Exception("NOT_OFFERED")
        sender = gl.message.sender_address.as_hex
        if sender.lower() == p["underwriter"].lower():
            raise Exception("UNDERWRITER_CANNOT_BUY_OWN_COVER")
        if int(gl.message.value) != int(p["premium_wei"]):
            raise Exception("SEND_EXACT_PREMIUM")
        now = _now()
        if not p["demo"]:
            if now >= p["start_ts"]:
                raise Exception("COVER_ALREADY_STARTED")
        p["status"] = "ACTIVE"
        p["insured"] = sender
        p["accepted_ts"] = now
        self._save(p)
        return "ACTIVE"

    # ---------- anyone settles after the window (+ delay) ----------

    @gl.public.write
    def settle(self, policy_id: int) -> str:
        p = self._load(policy_id)
        if p["status"] != "ACTIVE":
            raise Exception("NOT_ACTIVE")
        now = _now()
        if now < p["end_ts"] + self._settle_delay():
            raise Exception("TOO_EARLY_TO_SETTLE")

        url = p["query_url"]

        def ask_usgs() -> str:
            try:
                resp = gl.nondet.web.get(url)
            except Exception:
                return "UNREADABLE"
            try:
                code = getattr(resp, "status", None)
                if code is None:
                    code = getattr(resp, "status_code", None)
                if code != 200:
                    return "UNREADABLE"
                body = resp.body
                if isinstance(body, (bytes, bytearray)):
                    body = bytes(body).decode("utf-8")
                data = json.loads(body)
                c = data["count"]
            except Exception:
                return "UNREADABLE"
            if isinstance(c, bool) or not isinstance(c, int) or c < 0:
                return "UNREADABLE"
            if c > 0:
                return "YES"
            return "NO"

        verdict = gl.eq_principle.strict_eq(ask_usgs)

        if verdict == "UNREADABLE":
            # nothing is changed, nobody is penalised - just try again later
            return "RETRY_UNREADABLE"

        payout = int(p["payout_wei"])
        premium = int(p["premium_wei"])
        p["settled_ts"] = now
        if verdict == "YES":
            p["status"] = "PAID_OUT"
            p["result"] = "QUAKE_FOUND"
            self._save(p)
            _send(p["insured"], payout)
            _send(p["underwriter"], premium)
            return "PAID_OUT"
        p["status"] = "EXPIRED_NO_QUAKE"
        p["result"] = "NO_QUAKE"
        self._save(p)
        _send(p["underwriter"], payout + premium)
        return "EXPIRED_NO_QUAKE"

    # ---------- nobody's money is ever stuck ----------

    @gl.public.write
    def refund_stale(self, policy_id: int) -> str:
        p = self._load(policy_id)
        if p["status"] != "ACTIVE":
            raise Exception("NOT_ACTIVE")
        now = _now()
        ref = max(int(p["end_ts"]), int(p["accepted_ts"]))
        if now < ref + self._stale_after():
            raise Exception("NOT_STALE_YET")
        p["status"] = "REFUNDED_STALE"
        p["settled_ts"] = now
        p["result"] = "SOURCE_UNREADABLE_REFUND"
        self._save(p)
        _send(p["underwriter"], int(p["payout_wei"]))
        _send(p["insured"], int(p["premium_wei"]))
        return "REFUNDED_STALE"
