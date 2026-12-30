# domains: the chair's image

The chair is one image of four members under the generated director (DESIGN §2, §12, §14).

| package | whose | what |
|---|---|---|
| `responder/`, `planner/` | road's rules, by name | A thin instance and a manifest here. The rules are `responder_domain.llp` and `planner_domain.llp`, found through `METIS_HOME` = the road FAMILY, metis-catalog `domains/road` at `world/catalog.pin` (road-family, DESIGN amendment 8). The chair's planner includes `planner_domain.llp` alone: the lane change is the car's unit (`change.llp`) and never enters the chair's image. `tests/test_domains.py` holds each manifest's `shared` equal to road's, and [ROAD.md](../ROAD.md) lists every difference. |
| `nav/`, `nav_domain.llp` | this repo | The people member (DESIGN amendment 7): free-space motion among people. It decides that the chair slows, yields, waits at a group or asks for a detour, on the road's vocabulary. `slow` is a limit on what the planner does and takes no controls; for a yield or a wait it takes them. Its cases run nav alone. |
| `wc/`, `wc_domain.llp` | this repo | The chair's own: the person's start and stop, the curb's gate, and the end of the self-driven leg before a road (§18). It holds no controls and reads nothing about people. |

Each member's `shared` lists exactly what its rules read and emit (`tests/test_domains.py`). The mover's `arrived`, `moving` and
`gives_way` stay world ports that no member reads, as readings for the record and MOTION's cards.

The ticket between them (`tests/test_tickets.py`, the image's director over a script of readings): the responder preempts nav and
the planner. A preempt is a revoke, not a cancel: nav keeps its goal and its state with a new ticket and goes on when the controls
come back. A cancel comes only from the person's stop. wc asks for no ticket.

`capacity.llp` is road's role vocabulary with the walker roles of §12.3 and nav's zone roles. Each member's
`chair_host.py` names its package to the shared host, `world/mixed_host.py`.

```
METIS_HOME=<metis-catalog>/domains/road METIS_CATALOG=<this repository>/behaviour metisc build domains
```

The planner's period is 1, not road's 10, because a holder refreshes its command every tick it moves (MOTION §2). A beat
may fire several rules of a stage, so the clock's `beats` are above 1.
