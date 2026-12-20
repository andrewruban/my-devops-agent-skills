PROJ-1262 HighErrorRate pages for nothing

service-a's HighErrorRate paged 14 times in November. 13 of them were blips: error rate over 5% for less
than 10 minutes, gone before anyone opened a laptop. the on-call rotation asked to stop that. the alerts
repo is the Observability team's.

change: for: 2m -> for: 10m on that one alert. expr and the 5% threshold stay, severity stays page.
HighLatency right below keeps its 2m, it hasn't been noisy.

price: the one real incident in November (2026-11-21, 38 min of errors) would still have paged, but
8 minutes later.

2026-12-17: promtool check rules passes. replayed November from the recorded series: with 10m, 1 page
instead of 14.
couldn't try it live, staging has no traffic to speak of, so the alert never fires there.

rules sync to Prometheus from main, about 5 min after the merge. that's it, nothing for anyone to do once
it lands.
