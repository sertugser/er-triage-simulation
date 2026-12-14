# ER Triage Simulation

SENG-331 term project, Project 1: *Emergency Room with Triage and Limited Beds*.

Group: Belis Özçelik (230201013), Burçak Meşelikaş (220201010), Sertuğ Ser (220205059).

A discrete-event simulation of a hospital emergency room built with SimPy. Patients arrive at
random, are assessed by a single triage nurse (FCFS), and then wait for one of a limited number
of treatment rooms, each with one physician. The model is analysed with replications, confidence
intervals and a 2 x 2 experiment on the number of rooms and the arrival rate, and replayed in 3D
with Unity.

**Main result.** With arrivals every 3 minutes the single triage nurse receives 20 patients per
hour and can serve 15. The triage queue grows all day (about 120 patients waiting at the end) and
more than 90% of patients wait over 30 minutes, whatever the number of rooms. Going from 4 to 8
rooms removes the room queue but not the triage delay: the nurse, not the rooms, is the bottleneck.

## The deliverable

[`notebooks/er_simulation.ipynb`](notebooks/er_simulation.ipynb) is the final report. It is
self-contained (all model and analysis code is in its cells) and saved with its outputs:

problem and assumptions, capacity analysis, event graph, SimPy model, validation against queueing
theory, performance measures, B(t) and Q(t) plots, replications and confidence intervals with the
required number of replications, the experiments, interpretation, the 3D replay and conclusions.

Run it with *Kernel > Restart & Run All*; it takes under a minute.

## Running the code

```bash
pip install -r requirements.txt
jupyter notebook notebooks/er_simulation.ipynb
```

The same model is in `src/` as modules, with tests. From the repository root:

```bash
python -m unittest discover -s tests -v   # model and event log tests
python src/export_event_logs.py           # data/events_rooms{R}_ia{IA}.csv for all scenarios
python src/occupancy_plots.py             # B(t) and Q(t) plots for all scenarios
python src/event_graph.py                 # figures/event_graph.dot + .png (needs Graphviz)
```

```python
import sys; sys.path.insert(0, "src")
from er_model import run_simulation, write_event_log

result = run_simulation(n_rooms=6, mean_interarrival=3.0, run_length=1440.0, seed=1)
write_event_log(result, "data/events_rooms6_ia3.csv")
```

The other notebooks were used while building the analysis and import from `src/`:
`m1_model_validation.ipynb` (validation), `queue_delay_confidence_intervals.ipynb`
(confidence intervals and n*) and `scenario_comparison.ipynb` (experiments). The final notebook
contains all three.

## 3D replay

`unity/ERSim` is a Unity 6 LTS project that plays back the event logs in `data/`: patients enter,
wait in the hall, are triaged, wait for a room, are treated and leave. The counters on screen are
the state columns of the log, so the replay shows exactly the numbers analysed in the notebook.
See [`unity/README.md`](unity/README.md) for opening, building and the controls.

![Scenario D in the replay: 56 patients waiting for triage while two of eight rooms are empty](figures/replay_scenario_D.png)

## Repository layout

- `notebooks/er_simulation.ipynb` final report
- `src/` simulation model and analysis code
- `tests/` model and event log tests
- `data/` event logs and result tables
- `figures/` event graph, B(t) and Q(t) plots, scenario comparison, replay screenshots
- `docs/` event log format, model output and modelling assumptions
- `unity/` 3D replay project
- `presentation/` slides for the class presentation
