"""In-memory stand-ins for DynamoDB and push notifications, plus a tiny Step Functions runner."""
import copy
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "calibration")]


class ConditionFailed(Exception):
    response = {"Error": {"Code": "ConditionalCheckFailedException"}}


class FakeTable:
    def __init__(self):
        self.items = {}

    def put_item(self, Item, ConditionExpression=None):
        if ConditionExpression and (Item["pk"], Item["sk"]) in self.items:
            raise ConditionFailed
        self.items[Item["pk"], Item["sk"]] = copy.deepcopy(Item)

    def get_item(self, Key, ConsistentRead=False):
        item = self.items.get((Key["pk"], Key["sk"]))
        return {"Item": copy.deepcopy(item)} if item else {}

    def delete_item(self, Key):
        self.items.pop((Key["pk"], Key["sk"]), None)

    def query(self, KeyConditionExpression, ExpressionAttributeValues, ExclusiveStartKey=0):
        """Pages of two, so pagination is always exercised."""
        pk, prefix = ExpressionAttributeValues[":pk"], ExpressionAttributeValues[":prefix"]
        found = [copy.deepcopy(v) for (p, s), v in sorted(self.items.items()) if p == pk and s.startswith(prefix)]
        page = {"Items": found[ExclusiveStartKey:ExclusiveStartKey + 2]}
        if len(found) > ExclusiveStartKey + 2:
            page["LastEvaluatedKey"] = ExclusiveStartKey + 2
        return page

    def update_item(self, Key, UpdateExpression, ConditionExpression, ExpressionAttributeNames,
                    ExpressionAttributeValues):
        item, values = self.items.get((Key["pk"], Key["sk"])), ExpressionAttributeValues
        if not item or (":old" in values and item["status"] != values[":old"]):
            raise ConditionFailed
        for assignment in UpdateExpression.removeprefix("SET ").split(", "):
            name, value = assignment.split(" = ")
            item[ExpressionAttributeNames[name]] = copy.deepcopy(values[value])


class FakePush:
    public_key = "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFgDzkrxZJjSgSnfckjBJuBkr3qBUYIHBQFLXYp5Nksh8U"

    def __init__(self):
        self.woken, self.fail = [], {}

    def wake(self, endpoint):
        from pala.push import Undeliverable
        if endpoint in self.fail:
            raise self.fail[endpoint]
        if not endpoint:
            raise Undeliverable("notifications are off")
        self.woken.append(endpoint)


def _path(path, data, context):
    if path.startswith("$$.Map.Item.Value"):
        return context["item"]
    for part in path.split(".")[1:]:
        data = data[part]
    return data


def _fill(template, data, context):
    if not isinstance(template, dict):
        return template
    return {k[:-2] if k.endswith(".$") else k:
            _path(v, data, context) if k.endswith(".$") else _fill(v, data, context) for k, v in template.items()}


def run_state_machine(invoke, data, on_wait=lambda name: None):
    """Runs the real ASL file. Supports just the features that file uses."""
    definition = json.loads((ROOT / "statemachine/frost_night.asl.json").read_text())
    return _run(definition, data, {}, invoke, on_wait)


def _run(machine, data, context, invoke, on_wait):
    name = machine["StartAt"]
    while True:
        state, kind = machine["States"][name], machine["States"][name]["Type"]
        if kind == "Choice":
            rule = state["Choices"][0]
            name = rule["Next"] if _path(rule["Variable"], data, context) > rule["NumericGreaterThan"] \
                else state["Default"]
            continue
        if kind == "Wait":
            assert isinstance(_path(state["SecondsPath"], data, context), int)
            on_wait(name)
        elif kind == "Map":
            result = []
            for item in _path(state["ItemsPath"], data, context):
                inner = {"item": item}
                result.append(_run(state["ItemProcessor"], _fill(state["ItemSelector"], data, inner), inner,
                                   invoke, on_wait))
            data = _merge(state, data, result)
        elif kind == "Task":
            payload = json.loads(json.dumps(_fill(state["Parameters"]["Payload"], data, context)))
            try:
                result = {"Payload": json.loads(json.dumps(invoke(payload)))}
            except Exception as error:
                if "Catch" not in state:
                    raise
                catch = state["Catch"][0]
                data = _merge(catch, data, {"Error": str(error)})
                name = catch["Next"]
                continue
            if "ResultSelector" in state:
                result = _fill(state["ResultSelector"], result, context)
            data = _merge(state, data, result)
            data = _path(state.get("OutputPath", "$"), data, context)
        if state.get("End"):
            return data
        name = state["Next"]


def _merge(state, data, result):
    path = state.get("ResultPath", "$")
    if path is None:
        return data
    return result if path == "$" else {**data, path[2:]: result}
