# data

Outputs of the simulation model. Everything here can be regenerated.

- `events_rooms{R}_ia{IA}.csv`: one event log per scenario of
  [`docs/assumptions.md`](../docs/assumptions.md), replication seed 1, run length 1440 min, in the
  format of [`docs/event_log_format.md`](../docs/event_log_format.md). Written by
  `python src/export_event_logs.py` or by Section 5.6 of `notebooks/er_simulation.ipynb`.
  The Unity editor copies these files into `unity/ERSim/Assets/StreamingAssets` when it opens and
  before every build; the copies are ignored by Git.
- `queue_delay_confidence_intervals.csv`: average delay in each queue with 95% confidence
  intervals, first from the initial 10 replications and then from each scenario's `n*`
  replications, with the required number of replications per queue.
- `scenario_comparison.csv`: all performance measures for every scenario, averaged over its `n*`
  replications.

Both tables are written by Sections 9 and 10 of `notebooks/er_simulation.ipynb`.

Sample logs for testing the Unity replay without the model can be written with
`python unity/tools/make_sample_event_logs.py`; they go to `data/samples/` and are not results of
the model.
