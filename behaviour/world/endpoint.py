"""endpoint — the two ends of the one socket pair (wc-motion step 3; docs/MOTION.md §3; the carrier facts in the subject's
steps/step0-carrier-facts.md). `serve` is the motion process's loop over a Motion; Remote is what the behaviour side's Chair holds in its
place. The behaviour clocks: it sends tick n, the motion side applies it, reads, and answers with its tick n. Commands go in the sequence,
readings in the diff, and only the plan's ports cross. Perception never crosses: it is the motion process's own input.

The carrier is metispy's SocketCarrier, or anything with its hello, send, receive and closed; the motion process on the simulator host needs no image."""
from metis.transport import Stuck

WAIT = 0.25                            # s a tick's message may be late, for a replay's bench: budget 1 is Stuck after 0.5 s. On a live clock that
                                       # is the tick itself, so the caller gives its own: the tick, one whole tick missed (MOTION §7.6)


def wire(commands):
    """[(port, arg)] → the sequence's atoms."""
    return [("%s(%s)" % (p, a) if a else p, 1) for p, a in commands]


def unwire(lines):
    out = []
    for a, n in lines:
        if n > 0:
            p, _, rest = a.partition("(")
            out.append((p, rest[:-1] or None))
    return out


def serve(carrier, world, ports, wait=WAIT):
    """The motion side's loop until the run's end or the socket's. PORTS: the plan's list for this process. A tick that does not
    arrive is a hold until it does (the dead-man, MOTION §2); a lost socket stops the chair where it is."""
    ports, sent, n = set(ports), {}, 0
    while True:
        try:
            _, lines = carrier.receive(n, n, wait, lines=True)
        except Stuck:
            world.halt()
            if carrier.closed:
                return n
            continue
        if n:
            world.tick(unwire(lines))
        if world.over():
            return n
        world.read()
        now = {a: 1 for a in world.facts if a.split("(")[0] in ports}
        carrier.send(n, {a: now.get(a, 0) - sent.get(a, 0) for a in set(now) | set(sent)})
        sent, n = now, n + 1


class Remote:
    """The motion side from the behaviour side: Chair's `world` in a split run. Its readings are what crossed; its record lives on the
    motion side (Motion.log). A late tick is folded into blocked(here) (spec/17 amendment 6) and caught up in order, since messages
    are diffs."""

    def __init__(self, carrier, scene, wait=WAIT):
        self.carrier, self.scene, self.wait = carrier, scene, wait
        self.k = -1
        self.acked = -1                        # the last tick whose readings have arrived
        self.pending = []
        self.counts, self.facts = {}, {}
        self.h = self.m = None
        self.pose, self.route, self.r, self.zones, self.goal, self.exit, self.detours = {}, [], {}, {}, None, None, []

    def over(self):
        return self.k >= self.scene.header["ticks"] - 1

    def read(self):
        self.k += 1
        self.carrier.send(self.k, {}, wire(self.pending))
        self.pending = []
        self._take()

    def _take(self):
        try:
            while self.acked < self.k:
                diff = self.carrier.receive(self.acked + 1, self.k, self.wait)
                self.acked += 1
                for a, c in diff.items():
                    self.counts[a] = self.counts.get(a, 0) + c
            self.facts = {a: 1 for a, c in self.counts.items() if c > 0}
        except Stuck:
            self.facts = {a: 1 for a, c in self.counts.items() if c > 0 and not a.startswith("moving(")}
            self.facts["blocked(here)"] = 1

    def tick(self, commands):
        self.pending = list(commands)
        if self.over():
            self.carrier.send(self.k + 1, {}, wire(self.pending))
        return {"command": None, "by": None, "rule": None, "moved": False, "off_crossing": False}

    def refusal(self, d):
        return {"to": None, "zone": None, "reading": None}
