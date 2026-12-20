# Halku ❄️

**A voice before the frost.** Spoken Hindi and English frost warnings for farmers in Rajasthan and Haryana.

[Watch the 2½-minute local walkthrough](docs/Halku-walkthrough.mp4) · [Rehearsal and AWS recording guide](docs/DEMO.md)

![Alwar on 16 January 2023. Raw forecast 5.7°C, Halku 3.0°C, recorded low −0.5°C](docs/alwar.jpg)

In Premchand's story *Poos Ki Raat* ("A Winter Night"), a poor farmer named Halku guards his field alone on a freezing
night. This app keeps watch instead.

Frost ("pala") can ruin a mustard or potato crop in one night. Halku warns farmers that evening, out loud, in Hindi
or English, and reminds farmers once if they have not replied.

Every day at 5 PM IST it checks the overnight forecast for each town and corrects it with
real weather station records. If frost is possible, each enrolled farmer's phone
can receive a notification. Farmers tap to hear the warning, confirm plans to irrigate or ask for help. Farmers who stay silent get a reminder. Staff at the local Krishi Vigyan Kendra (KVK) follow the
answers live. Morning reports track self-reported frost and damage separately from station data.

![Three phone screens: tonight's risk, the frost alert in Hindi, and a saved answer in English](docs/phones.jpg)

![The KVK dashboard in a local rehearsal of 16 January 2023](web/dashboard.jpg)

You can try the whole app on your own computer, free and without an AWS account: see
[Run it without AWS](#run-it-without-aws).

## How it works

![Halku on AWS: EventBridge Scheduler starts a Step Functions workflow every evening; Lambda checks each town and sends pushes signed by KMS; API Gateway, Lambda, Polly and S3 serve the app](docs/architecture-excalidraw.png)

Edit the [Excalidraw source](docs/architecture.excalidraw) or view the [scalable diagram](docs/Halku-AWS.svg).

```
EventBridge Scheduler (5 PM IST)
  -> Step Functions
       check every town      Lambda + Open-Meteo -> DynamoDB
       alert farmers         Lambda, signed by KMS -> Web Push -> phone
       wait, then remind     anyone who has not answered
       tell the coordinator  SNS email

Farmer app and KVK dashboard (Amplify Hosting)
  -> API Gateway -> Lambda -> DynamoDB
                           -> Polly (voice, cached in S3)
```

- **Private by design:** notifications carry no content. They wake the app, which fetches the alert with the farmer's own
  key. Farmers give no name, and a phone number only if they ask for a call. The dashboard shows aggregate responses. Callback numbers go to SNS and are no longer written to new alert records.
- **No Python dependencies** beyond what Lambda already provides, and no frontend build step.
- **Costs:** deploying creates billable AWS resources. Optional test calling is disabled by default.

## Does it work? We checked against real weather stations

In Alwar on 16 January 2023 the archived forecast was 5.7°C. Halku estimated 3.0°C, crossing the 5°C alert threshold. The station recorded −0.5°C.
Forecast models can miss badly on exactly the nights that matter, so Halku corrects them for each town with station records.

We learned the correction from two winters, then tested it on **2022-23, the winter of the January 2023 frost, held out from model fitting** (882 nights, 13 stations):

| | Severe nights caught (2°C or colder) | Alerts sent | Of those, 4°C or colder |
|---|---|---|---|
| Our first rule | 6 of 59 | 12 | 12 |
| Forecast, uncorrected, same cut-off | 41 of 59 | 124 | 80 |
| **Halku** | **50 of 59** | 131 | 94 |

Frost can form on leaves once the air is at about 4°C. The data, method and limits are in [calibration](calibration/README.md),
and a test recomputes these numbers.

An alert goes out when the corrected low is 5°C or colder. If a forecast cannot be read, the town is reported to the
coordinator as "could not be checked", never as safe.

## What it cannot do yet

- No farmer has used it. The advice in `src/pala/messages.py` needs a KVK expert's approval before real use.
- It advises light watering of dry soil before dark. Smoke is left out on purpose: the
  [FAO frost manual](https://www.fao.org/4/y7223e/y7223e0d.htm) does not recommend it.
- A weather station is not a field. Low ground can be colder.

## Run it without AWS

```bash
python3.12 scripts/dev.py --replay             # the whole app at http://localhost:8080, with live weather
python3.12 scripts/replay.py 2023-01-16        # frost risk for a real past night
python3.12 -m unittest discover -s tests       # runs the real workflow file with in-memory services
```

Alerts from past nights are always marked as practice.

## Deploy

Needs Python 3.12, AWS CLI v2 with an authenticated profile and region, and SAM CLI. See the [demo guide](docs/DEMO.md) for optional Connect settings and recording instructions.

```bash
aws login
scripts/deploy.sh
```

To replay a frost night for everyone enrolled, start the state machine with `{"date": "2023-01-16", "wait_seconds": 30}`.

## Data and libraries

Halku is built on other people's work:

- **Weather forecasts:** [Open-Meteo](https://open-meteo.com), live and historical forecast APIs, licensed
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Weather station records:** NOAA National Centers for Environmental Information,
  [Integrated Surface Database](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database)
  (global-hourly).
- **Map:** [Leaflet](https://leafletjs.com) (BSD 2-Clause), with map data © [OpenStreetMap](https://www.openstreetmap.org/copyright)
  contributors (ODbL).
- **Font:** [Anek Devanagari](https://fonts.google.com/specimen/Anek+Devanagari) by Ek Type, via Google Fonts
  (SIL Open Font License 1.1).
- **AWS SDK for Python:** [boto3](https://github.com/boto/boto3) (Apache 2.0).
- **Architecture diagram:** drawn with [Excalidraw](https://excalidraw.com) (MIT), with the official [AWS Architecture Icons](https://aws.amazon.com/architecture/icons/).
- **Sources quoted:** [The Tribune, 20 January 2023](https://www.tribuneindia.com/news/haryana/frost-damages-90-mustard-in-mahendragarh-471990/amp)
  on the Mahendragarh frost, and the [FAO frost protection manual](https://www.fao.org/4/y7223e/y7223e0d.htm) for the
  watering advice.
