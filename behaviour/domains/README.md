# domains: the chair's image

The chair is one image of four members under the generated director (DESIGN §2, §12, §14).

| package | whose | what |
|---|---|---|
| `responder/`, `planner/` | road's rules, by name | A thin instance and a manifest here. The rules are `responder_domain.llp` and `planner_domain.llp`, found through `METIS_HOME` = the road FAMILY, metis-catalog `domains/road` at `world/catalog.pin` (road-family, DESIGN amendment 8). The chair's planner includes `planner_domain.llp` alone: the lane change is the car's unit (`change.llp`) and never enters the chair's image. `tests/test_domains.py` holds each manifest's `shared` equal to road's. |
| `nav/`, `nav_domain.llp` | this repo | The people member (DESIGN amendment 7): free-space motion among people. It decides that the chair slows, yields, waits at a group or asks for a detour, on the road's vocabulary, and holds the controls while it does. Its cases run nav alone. |
| `wc/`, `wc_domain.llp` | this repo | The chair's own: the person's goal and stop, the curb's gate, the crossing (§13) and the committed action on it. It reads no free-space people atom but `way_free` and `way_held` for the approach and the commit, and `person_clear` / `slow_for` on the crossing. |

Each member's `shared` lists exactly what its rules read and emit (`tests/test_domains.py`). The mover's `arrived`, `moving` and
`gives_way` stay world ports that no member reads, as readings for the record and MOTION's cards.

The ticket between them (`tests/test_tickets.py`, the image's director over a script of readings): wc preempts nav. A preempt is a
revoke, not a cancel: nav keeps its goal and its state with a new ticket, says nothing while wc holds, and goes on when the controls
come back. A cancel comes only from the person's stop. The responder preempts both, through the closure of the priority list.

A want cannot be taken back. If nav asks while wc holds and its reason passes, its ticket still comes up when wc is done, and nav holds the
controls with nothing to do until the grant is old enough to release: 2 ticks with no command. It is documented, not fixed; a fix needs an
un-want in the protocol (`test_a_reason_that_passes_while_wc_holds_costs_nav_two_ticks_of_the_controls`).

`capacity.llp` is road's role vocabulary with the walker roles of §12.3 and wc's zone roles. Each member's
`chair_host.py` names its package to the shared host, `world/mixed_host.py`.

```
METIS_HOME=<metis-worlds>/road/domains METIS_CATALOG=<this repo> metisc build domains
```

The planner's period is 1, not road's 10, because a holder refreshes its command every tick it moves (MOTION §2). A beat
may fire several rules of a stage, so the clock's `beats` are above 1.
