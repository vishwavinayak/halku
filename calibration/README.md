# How the forecast correction was made and tested

```bash
python3.12 calibration/collect.py   # downloads the data again (a few minutes)
python3.12 calibration/fit.py       # learns the correction and writes results.json
```

**Data.** `nights.csv` has 2,533 real winter nights (1 December to 10 February, 2022-23 to 2024-25) from 14 stations in
Rajasthan, Haryana, Punjab and Uttar Pradesh. Each row pairs the archived forecast for 6 PM to 8 AM with the overnight
low the station reported at 8:30 AM. Nights with a missing reading are left out, never filled in.

**Method.** Least squares: `station low = base + a x forecast air low + b x forecast ground low + town offset`. It learns
from 2023-24 and 2024-25 (1,651 nights). The alert cut-off is the strictest one that still catches 60% of frost nights
inside those two winters. 2022-23 is used only for the test.

**Result.** The typical error fell from 1.72°C to 1.20°C. Severe nights caught: 50 of 59, against 6 for our first rule
and 41 for the uncorrected forecast at the same cut-off. Results for each station are in `results.json`.

**Limits**

- The archive joins the first hours of many forecast runs. A live 5 PM forecast looks further ahead and may be worse.
- We explored cut-offs on an earlier version of this data, with all three winters in view, before fixing the method.
- 37 of 131 alerts came on nights that stayed above 4°C, and 9 of the 59 coldest nights got no alert.
- Sri Ganganagar had no night at 2°C or colder in the test winter, so severe nights there are untested.
- No station readings after February 2025 were used.
