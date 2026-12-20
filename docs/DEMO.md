# Halku · Winter Hacks

A farmer can hear a frost warning, ask for help and report what they saw the next morning. The KVK (farm science centre) sees aggregate replies while AWS handles the follow-up.

## Rehearse locally

Run `python3.12 scripts/dev.py --replay` and keep the process open. Open these tabs on the same computer.

1. [Historical comparison](http://localhost:8080/). Press **Replay 16 January 2023**. Alwar's archived forecast was 5.7°C. The corrected estimate was 3.0°C. Only the latter crosses the 5°C alert threshold. The observed low was −0.5°C. Choose Churu for a second example where both would have warned.
2. [Farmer](http://localhost:8080/app.html?lang=en). Select Alwar and mustard. Use a fresh browser context for each additional farmer. Switch to Hindi to hear the Hindi practice clip.
3. [KVK](http://localhost:8080/kvk.html?lang=en&night=2023-01-16-replay). Click **Run local rehearsal**. Keep the farmer window visible to receive the simulated alert. In a background tab, switch back to receive it. The rehearsal runs the same state-machine file with two possible 15-second waits. Leave one participant silent to see a reminder. The dashboard polls every 2.5 seconds.
4. Select **I will water** or **I cannot irrigate**. A help request replaces an earlier answer. Close the alert and submit the practice morning report. Reports are attached to the selected night. A new rehearsal resets that replay's answers. The separate **Send a practice alert** button exercises only one device and does not populate the shared dashboard.

The local server uses in-memory storage, simulated push and simulated email. Alwar and Churu mustard practice clips are bundled. Other local speech uses device voices when available. The archive for this replay works without network access. Live estimates, map tiles and web fonts need connectivity. Refreshing after a server restart may require enrolling again. Use test data only.

## Record the deployed version

Use a dedicated demo stack or a test-only enrollment list. Starting a shared replay sends practice notifications to enrolled devices. The public dashboard has no AWS execution controls.

1. Sign in with the AWS CLI, set a region with the required services, and run `scripts/deploy.sh` with SAM CLI installed. Set `COORDINATOR_EMAIL` to a consenting test inbox and confirm the SNS subscription if demonstrating email. Deployment creates billable resources. The scheduled 5 PM IST check is enabled by default.
2. Enroll on the deployed farmer page, allow push and open the deployed KVK replay tab. Use the Step Functions console for the **FrostNight** state machine and start one execution with `{"date":"2023-01-16","wait_seconds":30}`. Keep the execution graph open for the recording. Do not start overlapping replays.
3. Capture a real notification tap, listen to Polly, record a response and watch the counts change. Keep a second device silent to show one reminder. The dashboard reads checkpoints written by Lambda, not execution logs. “Summary published” means SNS accepted the message. A successful push submission does not prove delivery.
4. Crop out credentials, contact details, console identifiers and sensitive records. End with the results and limitations. In the bundled video, 1:00 to 1:46 is recorded on the deployed AWS stack (Step Functions replay, real Web Push). The intro narration is synthetic.

## Optional Amazon Connect test

Disabled by default. This is a single test handset integration for the January 2023 group replay. No number is collected at enrollment. It needs an existing Connect instance, permitted outbound route, claimed source number and a published contact flow in the stack region. Calling may incur charges. Use only a test number whose owner agreed to participate.

* Use an existing flow ID or publish a placeholder disconnect flow first. Set the environment variables `CONNECT_INSTANCE`, `CONNECT_FLOW` (IDs), `CONNECT_FROM`, `TEST_PHONE` (international format), and `TEST_FARMER` (the enrolled test profile's hashed farmer_id in DynamoDB). Pass them to the deploy script. Keep these values out of source control and recordings.
* Associate the stack's PhoneReplyArn Lambda with the instance. In the contact flow, set the voice, identify the call as a practice warning and read the town and low from the contact attributes town, townHi and low. Use a Get customer input block with DTMF 1 for acknowledgement or 2 for help. On each branch invoke PhoneReply with a function input parameter named digit set to the corresponding string. Preserve contact attributes village and sent. Confirm only if the function returns result equal to saved. Disconnect on error, timeout or invalid input. Publish the updated flow.
* Leave the enrolled test phone's push unanswered. The reminder task attempts the call only for that tester on that replay with status SENT. Acknowledgement is counted separately from an intention to water. A late keypad response cannot replace a web reply. This path has mock tests only. Confirm the integration before recording it.

See [StartOutboundVoiceContact](https://docs.aws.amazon.com/connect/latest/APIReference/API_StartOutboundVoiceContact.html) and [Connect Lambda integration](https://docs.aws.amazon.com/connect/latest/adminguide/connect-lambda-functions.html).

## Recording outline

| Time | Shot |
|---|---|
| 0–10 s | Introduce the farmer and the risk of one cold night |
| 10–30 s | Compare Alwar's two estimates and reveal the station low |
| 30–55 s | Choose the town and crop, then start the AWS replay |
| 55–85 s | Tap the notification, hear Hindi with English subtitles |
| 85–115 s | Respond on one device and show the KVK counts and reminder |
| 115–135 s | Request help, then show a practice morning report |
| 135–155 s | Show the Step Functions graph and explain Polly, DynamoDB and SNS |
| 155–175 s | Show 50 versus 41 severe nights detected out of 59 and explain the need for field validation |
