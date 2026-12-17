# Pala Alert ❄️

Frost ("pala") can ruin a mustard or potato crop in one night. Pala Alert warns farmers that evening, out loud, in Hindi
or English, and follows up until someone answers.

Every day at 5 PM IST it checks the overnight forecast for each village. If frost is likely, each enrolled farmer's phone
gets a notification that opens a full-screen alert with a spoken message and two big buttons: "I will irrigate" and
"Talk to the KVK". Farmers who stay silent get a reminder. Staff at the local Krishi Vigyan Kendra (KVK) follow the
answers live.


## How it works

```
EventBridge Scheduler (5 PM IST)
  -> Step Functions
       check every village   Lambda + Open-Meteo -> DynamoDB
       alert farmers         Lambda, signed by KMS -> Web Push -> phone
       wait, then remind     anyone who has not answered
       tell the coordinator  SNS email

Farmer app and KVK dashboard (Amplify Hosting)
  -> API Gateway -> Lambda -> DynamoDB
                           -> Polly (voice, cached in S3)
```

- **Private by design:** notifications carry no content. They wake the app, which fetches the alert with the farmer's own
  key. Farmers give no name, and a phone number only if they ask for a call. The public dashboard shows counts only.
- **No Python dependencies** beyond what Lambda already provides, and no frontend build step.
- **Almost free when idle:** everything is pay-per-use except the KMS signing key, about $1 a month.

## Frost rule

Frost forms on cold, clear, still nights. For 6 PM to 8 AM:

| Level | Rule |
|---|---|
| HIGH | air at or below 2°C or ground at or below 0°C, with average wind under 8 km/h and cloud under 30% |
| MEDIUM | just as cold but windy or cloudy, or air at or below 4°C on a clear, calm night |
| UNKNOWN | the forecast could not be read; reported to the coordinator, never treated as safe |

This is a heuristic, not an official forecast. Weather models average over several kilometres and can miss local frost.
The farming advice in `src/pala/messages.py` needs review by a KVK before real use.

## Run it without AWS

```bash
python3.12 scripts/dev.py --replay             # the whole app at http://localhost:8080, with live weather
python3.12 scripts/replay.py 2024-12-14        # frost risk for a real past night
python3.12 -m unittest discover -s tests       # runs the real workflow file with in-memory services
```

Alerts from past nights are always marked as practice.

## Deploy

Needs Python 3.12, the AWS CLI and the SAM CLI.

```bash
aws login
scripts/deploy.sh
```

To replay a frost night for everyone enrolled, start the state machine with `{"date": "2024-12-14", "wait_seconds": 30}`.
