# domains: the chair's image

The chair is one image of four members under the generated director (DESIGN §2, §12, §14).

| package | whose | what |
|---|---|---|
| `responder/`, `planner/` | road's rules, by name | A thin instance and a manifest here. The rules are `responder_domain.llp` and `planner_domain.llp`, found through `METIS_HOME` = metis-worlds `road/domains`. `tests/test_domains.py` holds each manifest's `shared` equal to road's. |
| `nav/`, `nav_domain.llp` | a copy, modified | The copy of alfworld's room-tree nav is its own commit; the next one changes it (§14.2). In S1–S6 it is linked and holds nothing: no plaza has a person near the chair. |
| `wc/`, `wc_domain.llp` | this repo | The wheelchair's own rules: §3, with §13's crossing entry and §14's blocked lane. |

`capacity.llp` is road's role vocabulary with the walker roles of §12.3 and wc's zone roles. Each member's
`chair_host.py` names its package to the shared host, `world/mixed_host.py`.

```
METIS_HOME=<metis-worlds>/road/domains METIS_CATALOG=<this repo> metisc build domains
```

The planner's period is 1, not road's 10, because a holder refreshes its command every tick it moves (MOTION §2). A beat
may fire several rules of a stage, so the clock's `beats` are above 1.
