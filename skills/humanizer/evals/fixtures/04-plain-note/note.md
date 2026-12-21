Deploy of service-a failed twice on Tuesday.

The first attempt, at 10:40, stopped in the migration step: the new index on orders took longer than the 5-minute job limit. We raised the limit to 20 minutes and ran it again at 11:15. That run passed the migration and failed the smoke test, because the test still called /v1/health and 2.4.0 serves /healthz.

We fixed the test and deployed at 13:05. Nothing reached customers. The job limit goes back to 5 minutes once the index exists in every region. The platform on-call builds it in eu-west tomorrow.
