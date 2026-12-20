"""What a farmer's phone can ask for. A random key made at sign-up is the only credential."""
import hashlib
import re
import secrets
from datetime import date, datetime, timedelta, timezone

from . import forecast, messages, risk
from .night import IST, Night, active_alert, is_practice, today
from .push import PushError, is_push_endpoint
from .villages import VILLAGES

PRACTICE_NIGHT = date(2023, 1, 16)  # In the real frost that ruined mustard fields in January 2023.
FORECAST_MAX_AGE = timedelta(hours=3)


class BadRequest(Exception):
    pass


class TooSoon(Exception):
    pass


def farmer_id_for(key):
    """Only this hash is stored, so the database alone cannot be used to act as a farmer."""
    return hashlib.sha256(key.encode()).hexdigest()[:32]


class Farmers:
    def __init__(self, store, push, publish, audio_url, fetch=forecast.fetch_night):
        self.store, self.push, self.publish, self.audio_url, self.fetch = store, push, publish, audio_url, fetch

    def join(self, body):
        village_id, crop = self._choices(body)
        self._lang(body, "hi")
        key = secrets.token_urlsafe(32)
        self.store.save_farmer(farmer_id_for(key), village_id, crop)
        self.store.set_on_farmer(farmer_id_for(key), "lang", self._lang(body, "hi"))
        return {"key": key}

    def change(self, farmer, body):
        self.store.save_farmer(farmer["farmer_id"], *self._choices(body))
        return {}

    def _choices(self, body):
        village_id, crop = body.get("village_id"), body.get("crop")
        if village_id not in VILLAGES or crop not in messages.CROPS:
            raise BadRequest("Choose a village and a crop from the list")
        return village_id, crop

    def _lang(self, body, default=None):
        lang = body.get("lang", default)
        if lang not in messages.LANGUAGES:
            raise BadRequest("Choose hi or en")
        return lang

    def set_language(self, farmer, body):
        self.store.set_on_farmer(farmer["farmer_id"], "lang", self._lang(body))
        return {}

    def leave(self, farmer):
        self.store.remove_farmer(farmer["farmer_id"])
        return {}

    def subscribe(self, farmer, body):
        if not is_push_endpoint(body.get("endpoint")):
            raise BadRequest("This browser's notification service is not supported")
        self.store.set_on_farmer(farmer["farmer_id"], "push_endpoint", body["endpoint"])
        return {}

    def home(self, farmer):
        village = VILLAGES.get(farmer["village_id"])
        if not village:
            return {"village": None}  # The town is no longer covered, so the app asks for another.
        return {"village_id": farmer["village_id"], "village": village, "crop": farmer["crop"],
                "feedback": self._feedback_due(farmer),
                "notifications": bool(farmer.get("push_endpoint")),
                "tonight": self._tonight(farmer["village_id"]), "alert": self._latest_alert(farmer)}

    def _tonight(self, village_id):
        """The 5 PM result if there is one, otherwise the current forecast, reused for three hours."""
        official = self.store.risk(str(today()), village_id)
        if official and official["level"] != risk.UNKNOWN:
            return self._public(official) | {"final": True}
        early_id = f"{today()}-early"
        early = self.store.risk(early_id, village_id)
        if not early or datetime.now(timezone.utc) - datetime.fromisoformat(early["checked_at"]) > FORECAST_MAX_AGE:
            try:
                village = VILLAGES[village_id]
                rows = self.fetch(village["lat"], village["lon"], today())
                self.store.save_risk(early_id, village_id, risk.score(rows, village["station"]))
            except (forecast.ForecastError, OSError, ValueError) as error:
                print(f"No forecast for {village_id}: {error}")
                return {"level": risk.UNKNOWN}
            early = self.store.risk(early_id, village_id)
        return self._public(early) | {"final": False}

    def _public(self, item):
        return {k: v for k, v in item.items() if k not in ("pk", "sk", "village_id")}

    def _active(self, farmer):
        return active_alert(farmer, datetime.now(IST))

    def _latest_alert(self, farmer):
        latest = self._active(farmer)
        if not latest or latest["village_id"] not in VILLAGES:
            return None
        run_id, village_id = latest["run_id"], latest["village_id"]
        alert = self.store.alert(run_id, village_id, farmer["farmer_id"])
        night = self.store.risk(run_id, village_id)
        if not alert or not night or night["level"] == risk.UNKNOWN:
            return None
        village, practice = VILLAGES[village_id], is_practice(run_id)
        lang = farmer.get("lang", "hi")
        speech = messages.alert_speech(lang, village, alert["crop"], night["low_c"], practice)
        return {"run_id": run_id, "lang": lang, "village": village, "crop": alert["crop"], "status": alert["status"],
                "speech": speech, "sent_at": alert["sent_at"], "practice": practice, "reminder": latest["reminder"],
                "risk": self._public(night), "audio_url": self.audio_url(speech, messages.LANGUAGES[lang])}

    def answer(self, farmer, body):
        latest, answer = self._active(farmer), body.get("answer")
        if answer not in ("YES", "HELP") or not latest or body.get("run_id") != latest["run_id"]:
            raise BadRequest("There is no such alert to answer")
        key = (latest["run_id"], latest["village_id"], farmer["farmer_id"])
        if not self.store.update_alert(*key, status=answer):
            raise BadRequest("Alert has expired")
        return {}

    def call_me(self, farmer, body):
        latest, phone = self._active(farmer), re.sub(r"[\s-]", "", str(body.get("phone", "")))
        if not re.fullmatch(r"(\+91|0)?[6-9]\d{9}", phone, re.ASCII):
            raise BadRequest("Enter a 10-digit mobile number")
        if not latest or body.get("run_id", latest["run_id"]) != latest["run_id"]:
            raise BadRequest("There is no alert to ask about")
        village, practice = VILLAGES[latest["village_id"]]["name"], is_practice(latest["run_id"])
        if not self.store.update_alert(latest["run_id"], latest["village_id"], farmer["farmer_id"],
                                       status="HELP", callback_requested=True):
            raise BadRequest("Missing alert")
        self.publish("Halku: please call a farmer",
                     f"{'PRACTICE. ' if practice else ''}A {farmer['crop']} farmer in {village} asked for a call "
                     f"about frost: {phone[-10:]}")
        return {}

    def _feedback_due(self, farmer):
        now = datetime.now(IST)
        previous = str(now.date() - timedelta(days=1))
        for field in ("latest_alert", "demo_alert"):
            latest = farmer.get(field)
            if not latest or latest["village_id"] != farmer["village_id"]:
                continue
            run = latest["run_id"]
            if not is_practice(run) and (run != previous or now.hour < 8):
                continue
            alert = self.store.alert(run, latest["village_id"], farmer["farmer_id"])
            if alert and not alert.get("frost") and (not is_practice(run) or alert["status"] in ("YES", "HELP", "ACK")):
                return run

    def feedback(self, farmer, body):
        run = self._feedback_due(farmer)
        if (not run or body.get("run_id") != run or body.get("frost") not in ("YES", "NO", "UNKNOWN")
                or body.get("damage") not in ("NONE", "SOME", "SEVERE")):
            raise BadRequest("Choose a frost observation and damage level for the previous night")
        if not self.store.update_alert(run, farmer["village_id"], farmer["farmer_id"],
                                       frost=body["frost"], damage=body["damage"]):
            raise BadRequest("Missing alert")
        return {}

    def practise(self, farmer):
        """Sends this one farmer an alert for a real past frost night, clearly marked as practice."""
        village_id = farmer["village_id"]
        if village_id not in VILLAGES:
            raise BadRequest("Choose a town first")
        latest, run_id = self._active(farmer), f"{PRACTICE_NIGHT}-practice"
        if latest and not is_practice(latest["run_id"]):
            raise BadRequest("Finish tonight's real alert first")
        if latest:
            last = self.store.alert(latest["run_id"], latest["village_id"], farmer["farmer_id"])
            if last and datetime.now(timezone.utc) - datetime.fromisoformat(last["sent_at"]) < timedelta(seconds=15):
                raise TooSoon("Wait a few seconds and try again")
        night = Night(self.store, self.push, fetch=self.fetch)
        if not self.store.risk(run_id, village_id):
            night.assess({"run_id": run_id, "village_id": village_id, "night": str(PRACTICE_NIGHT), "replay": True})
        try:
            return night.send_alert({"run_id": run_id, "recipient": {
                "farmer_id": farmer["farmer_id"], "village_id": village_id, "crop": farmer["crop"]}})
        except PushError as error:
            print(error)
            return {"notified": False}  # The app still opens the alert on screen.
