PROJ-1240, log volume of orders-worker

"heartbeat ok" is 41% of what orders-worker logs: about 3.1 GB of 7.6 GB a day, counted over the last week
in the log store. I moved that one line from info to debug. prod runs at INFO, so the line disappears there.

the "heartbeat late" warning stays as it is, the lag alert is built on it.

the on-call asked for it because of the log bill. the repo belongs to the Backend team.

nobody reads the ok line: I grepped the dashboards repo and the alerts repo for "heartbeat ok", 0 matches in
both. did that and the unit tests on 2026-12-19, 212 passed.

the merge deploys nothing, the release is cut by hand on Thursdays. nothing to do after the merge and no
follow-up.
