# Halku · 2 minutes 50 seconds

Use the full-video clock. Start speaking when the app appears at 0:33.5. Leave the Hindi warning clear. Keep your face centred for the bottom-right circular crop.

| Time | On screen | What to say |
|---|---|---|
| 0:00 | Opening | *Roger narrates the winter story. Wait for the chime and the app.* |
| 0:33.5 | Halku opens | That question is why I built Halku. I’m Rithvik. Let me show you one night in Alwar. |
| 0:42 | Raw forecast | It’s January 16th, 2023. The forecast says 5.7 degrees. At our five-degree cutoff, there’s no warning. |
| 0:49 | Local correction | Halku uses local weather records to adjust that forecast. It gets three degrees, so the farmer gets a warning. |
| 0:57 | Station low | The actual low? Minus half a degree. |
| 1:00 | Live on AWS | This is running live on AWS. Step Functions is replaying January 16th for two test farmers, in Alwar and Churu. |
| 1:06 | Alert opens | A real push notification arrives. I open it and listen in Hindi. |
| 1:10.5 | Pause | *Let the Hindi warning play. Stay on camera and look towards the phone.* |
| 1:20 | Alwar replies | *Keep quiet while the warning finishes.* |
| 1:27 | Reply counted | I tapped “I will water.” The dashboard on the right counts it. |
| 1:32 | Morning report | Next morning, I report frost and some crop damage for Alwar. |
| 1:36 | One reminder | The Churu farmer stayed silent, so Halku sent one reminder. Then SNS published the summary. |
| 1:46.5 | AWS workflow | Here’s how it works. Every evening at five, EventBridge starts our Step Functions workflow. |
| 1:53.5 | Forecast and push | Lambda adjusts the forecast for each town. Five degrees or below triggers a warning. |
| 1:59.5 | Tap to listen | A tap fetches the warning through API Gateway. Polly reads it in Hindi or English. S3 caches the clip. |
| 2:07 | Replay settings | In this AWS run each wait was thirty seconds. Normally, farmers get thirty minutes to reply. |
| 2:13 | Replies and follow-up | DynamoDB tracks replies. SNS emails the coordinator a summary. |
| 2:17.5 | Historical test | Did it help? I tested on a separate winter across thirteen stations. |
| 2:23.5 | Raw forecast | Of fifty-nine nights at two degrees or colder, the forecast caught forty-one. |
| 2:28.5 | Halku result | Halku caught fifty. That cut the misses from eighteen to nine. |
| 2:35.5 | Sunrise | I still need to test this with farmers and have the advice reviewed by local experts. |
| 2:42.5 | Closing line | But the idea is simple. Let Halku get some sleep. We’ll keep watch. |
| 2:49 | Hold | *Look at the camera and let the picture fade.* |
