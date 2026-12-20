import base64
import io
import json
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
from datetime import datetime
import urllib.error
from datetime import date, timedelta

from fakes import FakePush, FakeTable, run_state_machine

import fit
from pala import connect, forecast, risk
from pala.farmer import BadRequest, Farmers, TooSoon, farmer_id_for
from pala.night import Night, today
from pala.push import Push, PushError, Undeliverable, is_push_endpoint
from pala.store import Store
from pala.villages import VILLAGES

ENDPOINT = "https://fcm.googleapis.com/fcm/send/"
RUN = "2023-01-16-replay"


def night_rows(air=10, ground=10, wind=3, cloud=5):
    return [{"time": f"h{i}", "temperature_2m": air, "soil_temperature_0cm": ground, "wind_speed_10m": wind,
             "cloud_cover": cloud, "dew_point_2m": 0} for i in range(15)]


class RiskTest(unittest.TestCase):
    def test_correction_is_applied_and_decides_the_alert(self):
        night = risk.score(night_rows(air=5.0, ground=2.5), "Churu")
        self.assertEqual((night["level"], night["forecast_low_c"], night["low_c"]), ("HIGH", 5.0, 4.0))
        self.assertEqual(min(night["hourly_c"]), night["low_c"])
        self.assertEqual(risk.score(night_rows(air=9, ground=8), "Churu")["level"], "LOW")

    def test_round_only_for_display(self):
        reading = risk.score(night_rows(air=6.9, ground=5), "Sikar")
        self.assertEqual((reading["low_c"], reading["level"]), (5.0, "LOW"))

    def test_alwar_replay_matches_archive(self):
        rows = forecast.fetch_night(27.5, 76.583, date(2023, 1, 16), replay=True)
        reading = risk.score(rows, "Alwar")
        story = json.loads((fit.HERE.parent / "web/alwar.json").read_text())
        self.assertEqual(reading["hourly_c"], [r["corrected_c"] for r in story["hours"]])
        self.assertEqual((reading["forecast_low_c"], reading["low_c"], reading["level"]), (5.7, 3, "HIGH"))
        row = next(r for r in fit.load() if r["station"] == "Alwar" and r["night"] == story["night"])
        self.assertEqual(story["station_low_c"], row["station_min_c"])

    def test_every_town_has_a_learned_correction(self):
        for village in VILLAGES.values():
            self.assertIn(village["station"], risk.CORRECTION["stations"])

    def test_published_results_match_the_recorded_nights(self):
        """Anyone can check the numbers in the README: they are recomputed here from the saved station data."""
        nights = [row for row in fit.load() if row["winter"] == fit.TEST_WINTER]
        ours = fit.measure(nights, lambda row: risk.triggers(risk.CORRECTION, row))
        self.assertEqual(ours, json.loads((fit.HERE / "results.json").read_text())["corrected"])


class ForecastTest(unittest.TestCase):
    def response(self, gap=False):
        times = [f"2024-12-{d}T{h:02}:00" for d in (14, 15) for h in range(24)]
        hourly = {"time": times, **{v: [float(i) for i in range(48)] for v in forecast.VARIABLES}}
        if gap:
            hourly["cloud_cover"][20] = None
        return {"hourly": hourly}

    def test_night_is_6pm_to_8am_and_replay_uses_the_archive(self):
        urls = []
        rows = forecast.fetch_night(1, 2, date(2024, 12, 14), replay=True,
                                    get_json=lambda u: urls.append(u) or self.response())
        self.assertEqual((rows[0]["time"], rows[-1]["time"]), ("2024-12-14T18:00", "2024-12-15T08:00"))
        self.assertTrue(urls[0].startswith(forecast.REPLAY))

    def test_malformed_forecast(self):
        for data in ([], {"hourly": {"time": []}}, {"hourly": {"time": [None]}}):
            with self.assertRaises(forecast.ForecastError):
                forecast.fetch_night(1, 2, date.today(), get_json=lambda _: data)

    def test_missing_data_is_an_error_not_a_safe_night(self):
        with self.assertRaises(forecast.ForecastError):
            forecast.fetch_night(1, 2, date(2024, 12, 14), get_json=lambda u: self.response(gap=True))


class PushTest(unittest.TestCase):
    def test_only_real_push_services_are_contacted(self):
        for good in (ENDPOINT + "x", "https://web.push.apple.com/x", "https://updates.push.services.mozilla.com/x"):
            self.assertTrue(is_push_endpoint(good), good)
        for bad in ("http://fcm.googleapis.com/x", "https://fcm.googleapis.com.evil.com/", "https://169.254.169.254/",
                    "https://a@fcm.googleapis.com/", "https://fcm.googleapis.com:8443/", "https://[", None, 5):
            self.assertFalse(is_push_endpoint(bad), bad)

    def test_signature_is_valid_and_reused(self):
        """Signs with a real P-256 key through openssl, as KMS does, then checks the header with openssl."""
        with tempfile.TemporaryDirectory() as folder:
            def openssl(*args, data=b""):
                return subprocess.run(["openssl", *args], input=data, capture_output=True, check=True, cwd=folder).stdout
            openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "k.pem")
            public = openssl("ec", "-in", "k.pem", "-pubout", "-outform", "DER")[-65:]
            openssl("ec", "-in", "k.pem", "-pubout", "-out", "p.pem")
            signed, requests = [], []

            def sign(message):
                signed.append(message)
                return openssl("dgst", "-sha256", "-sign", "k.pem", data=message)

            def opener(request, timeout):
                requests.append(request)
                return io.BytesIO()
            push = Push(sign, public, "https://example.org", opener)
            push.wake(ENDPOINT + "one")
            push.wake(ENDPOINT + "two")
            self.assertEqual(len(signed), 1)

            token = requests[0].get_header("Authorization").split("t=")[1].split(",")[0]
            unsigned, signature = token.rsplit(".", 1)
            raw = base64.urlsafe_b64decode(signature + "==")
            self.assertEqual(len(raw), 64)

            def number(part):
                part = part.lstrip(b"\0")
                part = (b"\0" if part[0] & 128 else b"") + part
                return b"\x02" + bytes([len(part)]) + part
            body = number(raw[:32]) + number(raw[32:])
            with open(f"{folder}/sig", "wb") as file:
                file.write(b"\x30" + bytes([len(body)]) + body)
            checked = openssl("dgst", "-sha256", "-verify", "p.pem", "-signature", "sig", data=unsigned.encode())
            self.assertIn(b"OK", checked)
            claims = json.loads(base64.urlsafe_b64decode(unsigned.split(".")[1] + "=="))
            self.assertEqual(claims["aud"], "https://fcm.googleapis.com")

    def test_expired_address_is_not_retried_but_server_errors_are(self):
        def answering(code):
            def opener(request, timeout):
                raise urllib.error.HTTPError(request.full_url, code, "x", {}, io.BytesIO())
            return Push(lambda m: b"\x30\x06\x02\x01\x01\x02\x01\x01", b"k" * 65, "https://example.org", opener)
        with self.assertRaises(Undeliverable):
            answering(410).wake(ENDPOINT)
        with self.assertRaises(PushError):
            answering(500).wake(ENDPOINT)


class FlowTest(unittest.TestCase):
    """Runs the real state machine file against in-memory AWS services."""

    def setUp(self):
        self.store, self.push, self.emails, self.spoken = Store(FakeTable()), FakePush(), [], []
        self.cold, self.broken, self.fetches = {"sikar"}, set(), []

        def publish(subject, body):
            self.emails.append(body)

        def audio_url(text, language_code):
            self.spoken.append(text)
            return "https://audio"
        self.night = Night(self.store, self.push, publish, self.fetch)
        self.app = Farmers(self.store, self.push, publish, audio_url, self.fetch)

    def fetch(self, lat, lon, night, replay=False):
        village = next(k for k, v in VILLAGES.items() if (v["lat"], v["lon"]) == (lat, lon))
        self.fetches.append(village)
        if village in self.broken:
            raise forecast.ForecastError("no data")
        return night_rows(air=-1, ground=-1) if village in self.cold else night_rows()

    def join(self, name, village="sikar", notifications=True):
        farmer_id = farmer_id_for(self.app.join({"village_id": village, "crop": "mustard"})["key"])
        if notifications:
            self.app.subscribe(self.store.get_farmer(farmer_id), {"endpoint": ENDPOINT + name})
        return lambda: self.store.get_farmer(farmer_id)

    def run_night(self, on_wait=lambda name: None, date="2023-01-16"):
        return run_state_machine(lambda p: getattr(self.night, p["task"])(p["input"]),
                                 {"date": date, "wait_seconds": 1}, on_wait)

    def test_real_alert_precedes_demo_and_survives_retry(self):
        farmer = self.join("only")
        self.run_night(date=str(today()))
        self.assertEqual(self.run_night()["alerts"], 0)
        self.assertEqual(self.app.home(farmer())["alert"]["run_id"], str(today()))
        with self.assertRaises(BadRequest):
            self.app.practise(farmer())
        self.app.answer(farmer(), {"run_id": str(today()), "answer": "YES"})
        count = len(self.push.woken)
        event = {"recipient": farmer(), "run_id": str(today())}
        self.night.send_alert(event)
        self.night.remind(event)
        self.assertEqual(self.app.home(farmer())["alert"]["status"], "YES")
        self.assertEqual(len(self.push.woken), count)

    def test_expiry_and_feedback(self):
        farmer = self.join("morning")
        day = today() - timedelta(days=1)
        key = (str(day), "sikar", farmer()["farmer_id"])
        self.night.send_alert({"run_id": str(day), "recipient": farmer()})
        with patch("pala.farmer.datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime.combine(today(), datetime.min.time()).replace(hour=8)
            self.assertIsNone(self.app._active(farmer()))
            body = {"run_id": str(day), "frost": "YES", "damage": "SOME"}
            with self.assertRaises(BadRequest):
                self.app.answer(farmer(), dict(body, answer="YES"))
            self.app.feedback(farmer(), body)
            self.assertEqual(self.store.alert(*key)["damage"], "SOME")
            with self.assertRaises(BadRequest):
                self.app.feedback(farmer(), body)

    def test_workflow_progress(self):
        self.join("quiet")
        seen = []
        self.run_night(lambda _: seen.append(self.store.workflow(RUN)["stage"]))
        self.assertEqual(seen, ["WAIT", "FOLLOWUP"])
        self.assertEqual(self.store.workflow(RUN)["stage"], "DONE")

    def test_opt_in_phone_replay(self):
        farmer = self.join("tester")
        self.run_night()
        client = Mock()
        settings = dict(TEST_FARMER=farmer()["farmer_id"], CONNECT_INSTANCE="instance", CONNECT_FLOW="flow",
                        CONNECT_FROM="source", TEST_PHONE="destination")
        event = {"recipient": farmer(), "run_id": RUN}
        connect.call_tester(client, settings, self.store, dict(event, run_id=str(today())))
        client.start_outbound_voice_contact.assert_not_called()
        for _ in range(2):
            connect.call_tester(client, settings, self.store, event)
        client.start_outbound_voice_contact.assert_called_once()
        attrs = client.start_outbound_voice_contact.call_args.kwargs["Attributes"]
        inbound = {"Details": {"ContactData": {"Attributes": attrs}, "Parameters": {"digit": "2"}}}
        self.assertEqual(connect.record_digit(self.store, settings, inbound)["result"], "saved")
        self.assertEqual(self.app.home(farmer())["alert"]["status"], "HELP")
        self.assertEqual(connect.record_digit(self.store, settings, inbound)["result"], "closed")

    def test_full_night(self):
        yes, help_, silent = self.join("yes"), self.join("help"), self.join("silent")
        elsewhere, off = self.join("elsewhere", "hisar"), self.join("off", notifications=False)

        def reply(wait):
            if wait == "WaitForReplies":
                self.app.answer(yes(), {"run_id": RUN, "answer": "YES"})
                self.app.answer(help_(), {"run_id": RUN, "answer": "HELP"})
        summary = self.run_night(reply)
        self.assertEqual(summary, {"alerts": 4, "will_irrigate": 1, "need_help": 1, "no_reply": 1, "not_notified": 1})
        self.assertEqual([self.push.woken.count(ENDPOINT + n) for n in ("yes", "help", "silent", "elsewhere")],
                         [1, 1, 2, 0])
        self.assertIsNone(self.app.home(elsewhere())["alert"])
        self.assertTrue(self.app.home(silent())["alert"]["reminder"])
        self.assertEqual(self.app.home(off())["alert"]["run_id"], RUN)  # still visible inside the app
        self.assertIn("अभ्यास", self.spoken[0])
        self.assertIn("शून्य से 1 डिग्री नीचे", self.spoken[0])
        self.assertIn("REPLAY", self.emails[-1])
        self.assertIn("follow up in: Sikar", self.emails[-1])

    def test_village_without_forecast_is_reported_not_hidden(self):
        self.broken = {"churu"}
        self.run_night()
        self.assertIn("Could not be checked: Churu", self.emails[-1])

    def test_failed_notification_does_not_stop_others_and_is_counted(self):
        self.join("bad"), self.join("good")
        self.push.fail[ENDPOINT + "bad"] = PushError("down")
        summary = self.run_night()
        self.assertEqual((summary["alerts"], summary["not_notified"]), (2, 1))

    def test_voice_follows_the_chosen_language(self):
        farmer = self.join("a")
        self.run_night()
        self.app.set_language(farmer(), {"lang": "en"})
        self.assertEqual(self.app.home(farmer())["alert"]["lang"], "en")
        self.assertIn("practice message. Frost is possible in Sikar tonight. The air may fall to 1 degree below "
                      "zero, and leaves get colder than the air. Your mustard", self.spoken[-1])
        with self.assertRaises(BadRequest):
            self.app.set_language(farmer(), {"lang": "fr"})

    def test_a_second_replay_starts_fresh(self):
        farmer = self.join("a")
        self.run_night(lambda wait: self.app.answer(farmer(), {"run_id": RUN, "answer": "YES"}))
        self.app.leave(farmer())
        self.assertEqual(self.run_night()["alerts"], 0)

    def test_moving_village_keeps_notifications_and_leaving_removes_everything(self):
        farmer = self.join("a")
        self.app.change(farmer(), {"village_id": "hisar", "crop": "potato"})
        self.assertEqual(self.store.farmers_in("sikar"), [])
        self.assertEqual(farmer()["push_endpoint"], ENDPOINT + "a")
        self.app.leave(farmer())
        self.assertEqual((farmer(), self.store.farmers_in("hisar"), self.store.table.items), (None, [], {}))

    def test_practice_is_marked_and_limited(self):
        farmer = self.join("a")
        self.assertTrue(self.app.practise(farmer())["notified"])
        self.assertTrue(self.app.home(farmer())["alert"]["practice"])
        with self.assertRaises(TooSoon):
            self.app.practise(farmer())

    def test_farmer_in_a_dropped_town_is_asked_to_choose_again(self):
        farmer = self.join("a")
        self.run_night()
        self.store.save_farmer(farmer()["farmer_id"], "fatehpur", "mustard")
        self.assertEqual(self.app.home(farmer()), {"village": None})
        with self.assertRaises(BadRequest):
            self.app.practise(farmer())
        self.app.change(farmer(), {"village_id": "churu", "crop": "mustard"})
        self.assertEqual(self.app.home(farmer())["village"]["name"], "Churu")

    def test_old_real_alert_is_never_shown_as_current(self):
        farmer, old = self.join("a"), str(today() - timedelta(days=2))
        self.store.save_risk(old, "sikar", risk.score(night_rows(air=-1, ground=-1), "Sikar"))
        self.night.send_alert({"run_id": old, "recipient": {
            "farmer_id": farmer()["farmer_id"], "village_id": "sikar", "crop": "mustard"}})
        self.assertIsNone(self.app.home(farmer())["alert"])

    def test_home_forecast_is_reused_and_failure_is_not_low_risk(self):
        farmer, broken = self.join("a"), self.join("b", "churu")
        self.app.home(farmer()), self.app.home(farmer())
        self.assertEqual(self.fetches.count("sikar"), 1)
        self.broken = {"churu"}
        self.assertEqual(self.app.home(broken())["tonight"], {"level": "UNKNOWN"})

    def test_callback_number_is_checked_and_passed_on(self):
        farmer = self.join("a")
        self.run_night()
        for bad in ("12345", "5876543210", "98765432101234", None):
            with self.assertRaises(BadRequest):
                self.app.call_me(farmer(), {"phone": bad})
        self.app.call_me(farmer(), {"phone": "+91 98765-43210"})
        self.assertIn("9876543210", self.emails[-1])
        self.assertIn("PRACTICE", self.emails[-1])

    def test_answers_must_match_the_farmers_own_alert(self):
        farmer = self.join("a")
        with self.assertRaises(BadRequest):
            self.app.answer(farmer(), {"run_id": RUN, "answer": "YES"})


if __name__ == "__main__":
    unittest.main()
