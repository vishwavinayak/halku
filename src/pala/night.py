"""The nightly workflow. Each public method is one Step Functions task."""
from datetime import datetime, timedelta, timezone

from . import forecast, risk
from .push import Undeliverable
from .villages import VILLAGES

IST = timezone(timedelta(hours=5, minutes=30))


def today():
    return datetime.now(IST).date()


def is_practice(run_id):
    """True for anything based on a past night, so it can never be mistaken for tonight's alert."""
    return run_id.endswith(("-replay", "-practice"))


def active_alert(farmer, now):
    """A live warning has priority through 8 AM IST, even during a rehearsal."""
    for field in ("latest_alert", "demo_alert"):
        latest = farmer.get(field)
        if not latest or latest["village_id"] != farmer["village_id"]:
            continue
        if is_practice(latest["run_id"]):
            return latest
        day = forecast.parse_night(latest["run_id"])
        if day == now.date() or (day == now.date() - timedelta(days=1) and now.hour < 8):
            return latest


class Night:
    def __init__(self, store, push=None, publish=None, fetch=forecast.fetch_night):
        self.store, self.push, self.publish, self.fetch = store, push, publish, fetch

    def prepare(self, event):
        """Input is empty for tonight, or {"date": "2023-01-16"} to replay a past night."""
        night = forecast.parse_night(event["date"]) if event.get("date") else today()
        if night > today():
            raise ValueError("Only tonight or a past night can be run")
        replay = night < today()
        run_id = f"{night}-replay" if replay else str(night)
        if replay:
            self.store.clear_alerts(run_id)  # Each replay starts fresh. Real nights are never cleared.
        self.store.progress(run_id, "CHECK")
        return {"run_id": run_id, "night": str(night),
                "replay": replay, "wait_seconds": int(event.get("wait_seconds", 1800)),
                "villages": list(VILLAGES)}

    def assess(self, event):
        village = VILLAGES[event["village_id"]]
        try:
            rows = self.fetch(village["lat"], village["lon"], forecast.parse_night(event["night"]),
                              replay=event["replay"])
            result = risk.score(rows, village["station"])
        except (forecast.ForecastError, OSError, ValueError) as error:
            if not event.get("final_attempt"):
                raise
            print(f"Could not assess {event['village_id']}: {error}")
            result = {"level": risk.UNKNOWN}
        self.store.save_risk(event["run_id"], event["village_id"], result)
        return {"village_id": event["village_id"], "level": result["level"]}

    def list_recipients(self, event):
        recipients = [
            {"farmer_id": f["farmer_id"], "crop": f["crop"], "village_id": r["village_id"]}
            for r in event["results"] if r["level"] == risk.HIGH
            for f in self.store.farmers_in(r["village_id"])
        ]
        self.store.progress(event["run_id"], "SEND", expected=len(recipients))
        return {"recipients": recipients, "count": len(recipients)}

    def send_alert(self, event):
        to, run_id = event["recipient"], event["run_id"]
        key = (run_id, to["village_id"], to["farmer_id"])
        if is_practice(run_id):
            current = active_alert(self.store.get_farmer(key[2]) or {}, datetime.now(IST))
            if current and not is_practice(current["run_id"]):
                return {"notified": False}
        # Saved first, so the app can show the alert even if the notification never arrives.
        if not self.store.save_alert(*key, to["crop"], "QUEUED"):
            existing = self.store.alert(*key)
            if not existing or existing["status"] != "QUEUED":
                return {"notified": bool(existing and existing["status"] != "UNDELIVERED")}
        self._point_to(key, reminder=False)
        if not self._wake(key):
            return {"notified": False}
        self.store.update_alert(*key, only_if="QUEUED", status="SENT")
        return {"notified": True}

    def waiting(self, event):
        self.store.progress(event["run_id"], event["stage"], seconds=event["seconds"])
        return {}

    def find_pending(self, event):
        self.store.progress(event["run_id"], "REMIND")
        pending = [{"farmer_id": a["farmer_id"], "village_id": a["village_id"]}
                   for a in self.store.alerts(event["run_id"]) if a["status"] == "SENT"]
        return {"pending": pending, "count": len(pending)}

    def remind(self, event):
        key = (event["run_id"], event["recipient"]["village_id"], event["recipient"]["farmer_id"])
        alert = self.store.alert(*key)
        if not alert or alert["status"] != "SENT" or alert.get("reminded"):
            return {}
        current = active_alert(self.store.get_farmer(key[2]) or {}, datetime.now(IST))
        if not current or current["run_id"] != key[0]:
            return {}
        self._point_to(key, reminder=True)
        if self._wake(key, reminder=True):
            self.store.update_alert(*key, reminded=True)
        return {}

    def _point_to(self, key, reminder):
        run_id, village_id, farmer_id = key
        field = "demo_alert" if is_practice(run_id) else "latest_alert"
        self.store.set_on_farmer(farmer_id, field,
                                 {"run_id": run_id, "village_id": village_id, "reminder": reminder})

    def _wake(self, key, reminder=False):
        farmer = self.store.get_farmer(key[2])
        try:
            self.push.wake((farmer or {}).get("push_endpoint"))
            return True
        except Undeliverable as reason:
            print(f"Not notified: {reason}")
            self.store.update_alert(*key, only_if="SENT" if reminder else "QUEUED", status="UNDELIVERED")
            return False

    def summarise(self, event):
        alerts, risks = self.store.alerts(event["run_id"]), self.store.risks(event["run_id"])

        def count(*statuses):
            return sum(a["status"] in statuses for a in alerts)

        def villages(ids):
            return ", ".join(VILLAGES[i]["name"] for i in VILLAGES if i in ids) or "none"

        def at(level):
            return villages({r["village_id"] for r in risks if r["level"] == level})

        silent = {a["village_id"] for a in alerts if a["status"] in ("SENT", "QUEUED", "UNDELIVERED")}
        summary = {"alerts": len(alerts), "will_irrigate": count("YES"), "need_help": count("HELP"),
                   "no_reply": count("SENT"), "not_notified": count("UNDELIVERED", "QUEUED")}
        self.publish("Halku: tonight's summary", "\n".join([
            f"Halku for the night of {event['night']}" + (" (REPLAY of past data)" if event["replay"] else ""),
            f"High frost risk: {at(risk.HIGH)}",
            f"Could not be checked: {at(risk.UNKNOWN)}", "",
            f"Farmers alerted: {summary['alerts']}",
            f"Acknowledged by phone: {count('ACK')}",
            f"Will irrigate: {summary['will_irrigate']}",
            f"Asked for help: {summary['need_help']}",
            f"No reply after a reminder: {summary['no_reply']}",
            f"Phone could not be notified: {summary['not_notified']}",
            f"Please follow up in: {villages(silent)}"]))
        self.store.progress(event["run_id"], "DONE")
        return summary
