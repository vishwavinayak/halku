"""Lambda entry points. This is the only file that talks to AWS directly."""
import hashlib
import json
import os
import re
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from pala.connect import call_tester, record_digit
from pala.farmer import BadRequest, Farmers, TooSoon, farmer_id_for
from pala.night import Night
from pala.push import Push
from pala.store import Store
from pala.villages import VILLAGES


@lru_cache
def store():
    return Store(boto3.resource("dynamodb").Table(os.environ["TABLE"]))


@lru_cache
def push():
    kms, key = boto3.client("kms"), os.environ["PUSH_KEY"]
    # The last 65 bytes of the exported P-256 key are the uncompressed point browsers expect.
    public_key = kms.get_public_key(KeyId=key)["PublicKey"][-65:]

    def sign(message):
        return kms.sign(KeyId=key, Message=message, MessageType="RAW", SigningAlgorithm="ECDSA_SHA_256")["Signature"]
    return Push(sign, public_key, os.environ["APP_URL"])


@lru_cache
def s3():
    region = os.environ["AWS_REGION"]
    return boto3.client("s3", region_name=region, endpoint_url=f"https://s3.{region}.amazonaws.com",
                        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))


def audio_url(text, language_code):
    """A one-hour link to the spoken message. Polly only runs the first time a sentence is needed."""
    key = f"audio/{hashlib.sha256(text.encode()).hexdigest()[:32]}.mp3"
    place = {"Bucket": os.environ["AUDIO_BUCKET"], "Key": key}
    try:
        s3().head_object(**place)
    except ClientError as error:
        if error.response["Error"]["Code"] != "404":
            raise
        audio = boto3.client("polly").synthesize_speech(
            Text=text, VoiceId="Kajal", Engine="neural", LanguageCode=language_code, OutputFormat="mp3")
        s3().put_object(**place, Body=audio["AudioStream"].read(), ContentType="audio/mpeg")
    return s3().generate_presigned_url("get_object", Params=place, ExpiresIn=3600)


def publish(subject, message):
    boto3.client("sns").publish(TopicArn=os.environ["TOPIC"], Subject=subject, Message=message)


def phone_reply(event, _context):
    return record_digit(store(), os.environ, event)


def workflow(event, _context):
    """One function for every Step Functions task, chosen by `task`."""
    needs_push = event["task"] in ("send_alert", "remind")
    night = Night(store(), push() if needs_push else None, publish)
    steps = {"waiting": night.waiting, "prepare": night.prepare, "assess": night.assess, "list_recipients": night.list_recipients,
             "send_alert": night.send_alert, "find_pending": night.find_pending, "remind": night.remind,
             "summarise": night.summarise}
    result = steps[event["task"]](event["input"])
    if event["task"] == "remind" and os.environ.get("CONNECT_INSTANCE"):
        call_tester(boto3.client("connect"), os.environ, store(), event["input"])
    return result


def api(event, _context):
    try:
        return _json(200, _route(event))
    except BadRequest as error:
        return _json(400, {"error": str(error)})
    except TooSoon as error:
        return _json(429, {"error": str(error)})
    except PermissionError:
        return _json(401, {"error": "Please sign up again"})


def _route(event):
    route, farmers = event["routeKey"], Farmers(store(), push(), publish, audio_url)
    if route == "GET /config":
        return {"local": os.environ.get("HALKU_LOCAL") == "1", "push_key": push().public_key, "villages": VILLAGES}
    if route == "GET /nights/{run_id}":
        return _night(event["pathParameters"]["run_id"])

    body = {}
    if event.get("body"):
        try:
            body = json.loads(event["body"])
        except ValueError:
            pass
        if not isinstance(body, dict) or not body:
            raise BadRequest("Send a JSON object")
    if route == "POST /farmers":
        return farmers.join(body)

    key = event.get("headers", {}).get("authorization", "").removeprefix("Bearer ")
    farmer = store().get_farmer(farmer_id_for(key)) if key else None
    if not farmer:
        raise PermissionError
    return {
        "GET /me": lambda: farmers.home(farmer),
        "PUT /me": lambda: farmers.change(farmer, body),
        "DELETE /me": lambda: farmers.leave(farmer),
        "PUT /me/language": lambda: farmers.set_language(farmer, body),
        "PUT /me/notifications": lambda: farmers.subscribe(farmer, body),
        "POST /me/practice": lambda: farmers.practise(farmer),
        "POST /me/feedback": lambda: farmers.feedback(farmer, body),
        "POST /me/answer": lambda: farmers.answer(farmer, body),
        "POST /me/callback": lambda: farmers.call_me(farmer, body),
    }[route]()


def _night(run_id):
    """Public data for the KVK dashboard: counts only, never a farmer's id or phone number."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(-replay)?", run_id, re.ASCII):
        raise BadRequest("run_id must look like 2026-12-17 or 2024-12-14-replay")
    risks, alerts = {r["village_id"]: r for r in store().risks(run_id)}, store().alerts(run_id)
    villages = []
    for village_id, village in VILLAGES.items():
        found = {k: v for k, v in risks.get(village_id, {}).items() if k not in ("pk", "sk", "village_id")}
        statuses = [a["status"] for a in alerts if a["village_id"] == village_id]
        reports = [a for a in alerts if a["village_id"] == village_id and a.get("frost")]
        villages.append({"reports": {v: sum(a["frost"] == v for a in reports) for v in ("YES", "NO", "UNKNOWN")},
                         "damage": sum(a["damage"] != "NONE" for a in reports),
                         "reminded": sum(bool(a.get("reminded")) for a in alerts if a["village_id"] == village_id),
                         "id": village_id, **village, **found, "farmers": len(store().farmers_in(village_id)),
                         "alerts": {s: statuses.count(s) for s in ("QUEUED", "SENT", "YES", "HELP", "ACK", "UNDELIVERED")}})
    return {"workflow": store().workflow(run_id), "local": os.environ.get("HALKU_LOCAL") == "1",
            "run_id": run_id, "replay": run_id.endswith("-replay"), "villages": villages}


def _json(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json", "cache-control": "no-store"},
            "body": json.dumps(body, ensure_ascii=False)}
