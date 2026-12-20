"""Optional Amazon Connect path for one preconfigured, consenting replay tester."""
from .villages import VILLAGES

RUN = "2023-01-16-replay"


def call_tester(client, settings, store, event):
    recipient = event["recipient"]
    farmer_id = recipient["farmer_id"]
    if event["run_id"] != RUN or farmer_id != settings.get("TEST_FARMER"):
        return
    village = recipient["village_id"]
    key = RUN, village, farmer_id
    alert = store.alert(*key)
    if not alert or alert["status"] != "SENT" or alert.get("called") or not alert.get("reminded"):
        return
    risk = store.risk(RUN, village)
    attributes = {"town": VILLAGES[village]["name"], "townHi": VILLAGES[village]["name_hi"],
                  "low": str(risk["low_c"]), "village": village, "sent": alert["sent_at"]}
    client.start_outbound_voice_contact(
        InstanceId=settings["CONNECT_INSTANCE"], ContactFlowId=settings["CONNECT_FLOW"],
        SourcePhoneNumber=settings["CONNECT_FROM"], DestinationPhoneNumber=settings["TEST_PHONE"],
        Attributes=attributes, ClientToken=f"halku-{farmer_id}-{alert['sent_at']}")
    store.update_alert(*key, called=True)


def record_digit(store, settings, event):
    details = event["Details"]
    attrs = details["ContactData"]["Attributes"]
    digit = details["Parameters"].get("digit")
    key = RUN, attrs["village"], settings["TEST_FARMER"]
    alert = store.alert(*key)
    if digit not in ("1", "2") or not alert or alert["sent_at"] != attrs["sent"]:
        return {"result": "expired"}
    saved = store.update_alert(*key, only_if="SENT", status="ACK" if digit == "1" else "HELP")
    return {"result": "saved" if saved else "closed"}
