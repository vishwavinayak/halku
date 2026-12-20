"""Single-table DynamoDB access.

VILLAGE#<id>  FARMER#<id>           a farmer, listed by village
ID#<id>       PROFILE               the same farmer, with their notification address
NIGHT#<run>   RISK#<village>        risk result for one village and night
NIGHT#<run>   ALERT#<village>#<id>  one alert and the farmer's answer
"""
import json
from datetime import datetime, timezone
from decimal import Decimal


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _to_dynamo(item):
    return json.loads(json.dumps(item), parse_float=Decimal)


def _from_dynamo(value):
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


class Store:
    def __init__(self, table):
        self.table = table

    def _query(self, pk, prefix):
        items, extra = [], {}
        while True:
            page = self.table.query(
                KeyConditionExpression="pk = :pk AND begins_with(sk, :prefix)",
                ExpressionAttributeValues={":pk": pk, ":prefix": prefix}, **extra)
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                return [_from_dynamo(item) for item in items]
            extra = {"ExclusiveStartKey": page["LastEvaluatedKey"]}

    def _put(self, item):
        self.table.put_item(Item=_to_dynamo(item))

    # Farmers
    def get_farmer(self, farmer_id):
        item = self.table.get_item(ConsistentRead=True, Key={"pk": f"ID#{farmer_id}", "sk": "PROFILE"}).get("Item")
        return _from_dynamo(item) if item else None

    def save_farmer(self, farmer_id, village_id, crop):
        """Create a farmer, or change their village or crop without losing their notifications."""
        old = self.get_farmer(farmer_id) or {"joined_at": now()}
        if old.get("village_id") not in (None, village_id):
            self._delete(f"VILLAGE#{old['village_id']}", f"FARMER#{farmer_id}")
        ids = {"farmer_id": farmer_id, "village_id": village_id, "crop": crop}
        self._put({"pk": f"VILLAGE#{village_id}", "sk": f"FARMER#{farmer_id}", **ids})
        self._put({**old, "pk": f"ID#{farmer_id}", "sk": "PROFILE", **ids})

    def set_on_farmer(self, farmer_id, field, value):
        """Update one profile field. Does nothing if the farmer has left."""
        self._update(f"ID#{farmer_id}", "PROFILE", {field: value})

    def remove_farmer(self, farmer_id):
        farmer = self.get_farmer(farmer_id)
        if farmer:
            self._delete(f"VILLAGE#{farmer['village_id']}", f"FARMER#{farmer_id}")
            self._delete(f"ID#{farmer_id}", "PROFILE")

    def farmers_in(self, village_id):
        return self._query(f"VILLAGE#{village_id}", "FARMER#")

    # Nights
    def save_risk(self, run_id, village_id, risk):
        self._put({"pk": f"NIGHT#{run_id}", "sk": f"RISK#{village_id}", "village_id": village_id,
                   "checked_at": now(), **risk})

    def risks(self, run_id):
        return self._query(f"NIGHT#{run_id}", "RISK#")

    def risk(self, run_id, village_id):
        item = self.table.get_item(ConsistentRead=True, Key={"pk": f"NIGHT#{run_id}", "sk": f"RISK#{village_id}"}).get("Item")
        return _from_dynamo(item) if item else None

    def progress(self, run_id, stage, **details):
        self._put({"pk": f"NIGHT#{run_id}", "sk": "WORKFLOW", "stage": stage, "at": now(), **details})

    def workflow(self, run_id):
        record = self.table.get_item(ConsistentRead=True, Key={"pk": f"NIGHT#{run_id}", "sk": "WORKFLOW"}).get("Item", {})
        return {k: v for k, v in _from_dynamo(record).items() if k not in ("pk", "sk")}

    def save_alert(self, run_id, village_id, farmer_id, crop, status):
        item = {"pk": f"NIGHT#{run_id}", "sk": f"ALERT#{village_id}#{farmer_id}", "village_id": village_id,
                "farmer_id": farmer_id, "crop": crop, "status": status, "sent_at": now()}
        try:
            options = {} if run_id.endswith("-practice") else {"ConditionExpression": "attribute_not_exists(pk)"}
            self.table.put_item(Item=item, **options)
            return True
        except Exception as error:
            if getattr(error, "response", {}).get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise
            return False

    def alert(self, run_id, village_id, farmer_id):
        item = self.table.get_item(
            ConsistentRead=True, Key={"pk": f"NIGHT#{run_id}", "sk": f"ALERT#{village_id}#{farmer_id}"}).get("Item")
        return _from_dynamo(item) if item else None

    def alerts(self, run_id):
        return self._query(f"NIGHT#{run_id}", "ALERT#")

    def clear_alerts(self, run_id):
        for alert in self.alerts(run_id):
            self._delete(alert["pk"], alert["sk"])

    def update_alert(self, run_id, village_id, farmer_id, only_if=None, **fields):
        """Returns False if this alert does not exist, or is no longer in the `only_if` status."""
        return self._update(f"NIGHT#{run_id}", f"ALERT#{village_id}#{farmer_id}",
                            {**fields, "updated_at": now()}, only_if)

    # Shared
    def _delete(self, pk, sk):
        self.table.delete_item(Key={"pk": pk, "sk": sk})

    def _update(self, pk, sk, fields, only_if=None):
        names = {f"#{i}": name for i, name in enumerate(fields)}
        values = _to_dynamo({f":{i}": value for i, value in enumerate(fields.values())})
        condition = "attribute_exists(pk)"
        if only_if:
            condition, names["#old"], values[":old"] = "#old = :old", "status", only_if
        try:
            self.table.update_item(
                Key={"pk": pk, "sk": sk}, ConditionExpression=condition,
                UpdateExpression="SET " + ", ".join(f"#{i} = :{i}" for i in range(len(fields))),
                ExpressionAttributeNames=names, ExpressionAttributeValues=values)
            return True
        except Exception as error:
            code = getattr(error, "response", {}).get("Error", {}).get("Code")
            if code == "ConditionalCheckFailedException":
                return False
            raise
