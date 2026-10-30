# wc

The wheelchair's own member (DESIGN §3, §13, §14). It reads the mixed host's readings over the zone roles `here` and
`ahead`, and holds road's `controls` only while it acts: at a crossing, slowing, yielding, waiting at a group. Otherwise
road's planner decides. Its cases are in `cases/`.

The levels' thresholds stay the host's parameter (`world/host.py` LEVELS), not this manifest's `levels: at:`. A level port
needs a belief port in the wire (spec/16 §4), and the rules read only `walker_top(L)`, the host's fold over the bound
roles, because a rule cannot say "no walker at mid or high" without it.
