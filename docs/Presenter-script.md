# Halku · 2 minutes 50 seconds

Use the full-video clock. Start speaking when the app appears at 0:33.5. Leave the Hindi warning clear. Keep your face centred for the bottom-right circular crop.

| Time | On screen | What to say |
|---|---|---|
| 0:00 | Opening | *Roger narrates the winter story. Wait for the chime and the app.* |
| 0:33.5 | Halku opens | That question is why I built Halku. I’m Rithvik. Let me show you one night in Alwar. |
| 0:42 | Raw forecast | It’s January 16th, 2023. The forecast says 5.7 degrees. At our five-degree cutoff, there’s no warning. |
| 0:49 | Local correction | Halku uses local weather records to adjust that forecast. It gets three degrees, so the farmer gets a warning. |
| 0:57 | Station low | The actual low? Minus half a degree. |
| 1:00 | Town and crop | I’ll choose Alwar and mustard. That’s all I need to sign up. |
| 1:05.5 | Practice run | I’m simulating delivery here. On the phone, I can switch to Hindi and just listen. |
| 1:12.5 | Pause | *Let the Hindi warning play. Stay on camera and look towards the phone.* |
| 1:21.5 | Alwar replies | I’ll tap “I will water.” Watch the dashboard on the right. There’s my reply. |
| 1:28 | One reminder | The other farmer hasn’t answered, so Halku sends one reminder. |
| 1:32.5 | Churu asks for help | If they can’t irrigate, they can ask for a call. |
| 1:37 | Morning report | Next morning, I can report frost and crop damage. Now the local farm centre can see what happened in Alwar. |
| 1:46.5 | AWS workflow | Here’s how it works. Every evening at five, EventBridge starts our Step Functions workflow. |
| 1:53.5 | Forecast and push | Lambda adjusts the forecast for each town. Five degrees or below triggers a warning. |
| 1:59.5 | Tap to listen | A tap fetches the warning through API Gateway. Polly reads it in Hindi or English. S3 caches the clip. |
| 2:07 | Replay settings | I used fifteen seconds for this demo. Normally, farmers get thirty minutes to reply. |
| 2:13 | Replies and follow-up | DynamoDB tracks replies. SNS emails the coordinator a summary. |
| 2:17.5 | Historical test | Did it help? I tested on a separate winter across thirteen stations. |
| 2:23.5 | Raw forecast | Of fifty-nine nights at two degrees or colder, the forecast caught forty-one. |
| 2:28.5 | Halku result | Halku caught fifty. That cut the misses from eighteen to nine. |
| 2:35.5 | Sunrise | I still need to test this with farmers and have the advice reviewed by local experts. |
| 2:42.5 | Closing line | But the idea is simple. Let Halku get some sleep. We’ll keep watch. |
| 2:49 | Hold | *Look at the camera and let the picture fade.* |
