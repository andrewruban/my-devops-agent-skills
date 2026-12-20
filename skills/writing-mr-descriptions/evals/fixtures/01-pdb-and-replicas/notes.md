notes for the MR, PROJ-1234 (service-a has to survive node drains)

- why: 2026-12-14, node pool upgrade. the drain of one node took both api pods of service-a in the same
  minute, they sat on the same node. 502 for 3 min 40 s. the SRE on-call raised it at the incident review.
  the charts repo is Platform's.
- what I did: a PDB for the api, minAvailable 2. chart 1.8.0 -> 1.9.0.
- replicas 2 -> 3 is NOT cosmetic. with 2 replicas and minAvailable 2 the PDB allows 0 disruptions, every
  eviction is refused and `kubectl drain` hangs until someone deletes the PDB. 3 replicas give 1 allowed
  disruption. if somebody "saves money" and puts it back to 2, drains break.
- the worker in the same chart gets no PDB, on purpose. it has one replica, a PDB there would block drains
  the same way. the `component: api` label in the selector keeps the PDB off it. the autoscaling block is
  not touched, it is disabled.
- checked on staging 2026-12-18: helm template renders the PDB. drained one node with 3 replicas, 2 pods
  stayed Ready the whole time. the probe loop sent 1,200 requests during the drain, 0 failed.
- NOT checked: prod. and I never watched a cluster-autoscaler scale-down with the PDB in place. the docs
  say it respects PDBs, I have not seen it.
- who gets it: staging follows main through Flux, so the merge deploys there in about 10 min. the prod
  HelmRelease is pinned to chart 1.8.0, nothing changes there.
- after the merge, on staging: kubectl get pdb service-a -n service-a -> ALLOWED DISRUPTIONS must be 1.
  if it is 0, the next drain hangs on service-a. rollback = revert the MR, Flux removes the PDB and goes
  back to 2 replicas.
- later, separately: bump the prod pin to 1.9.0 after a week on staging. not in this MR.
