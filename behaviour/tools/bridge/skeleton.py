#!/usr/bin/env python3
"""skeleton — the motion endpoint before the planner: world/endpoint.py's serve over a base, with a world that drives Nav2's global path
straight, so the carrier, the commands and the base can be run with no image and no semantic world (wc-motion step 1). Step 4 puts
world.motion.Motion in its place. `P tick=<n> <json>` goes on its own connection (the carrier's stream would die of it); perception
is this process's own input, so the line is for logs and replay and nothing depends on a listener.

    python tools/bridge/skeleton.py <my port> <peer port> <p port> <image> <plan> <lock> [ticks] [log] [--fake]"""
import json
import math
import pathlib
import socket
import sys
import threading

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "bridge"))
from metis.transport import SocketCarrier  # noqa: E402
from world import base as bases, endpoint  # noqa: E402

DESTS = {"d0": (-3.0, 0.0), "d1": (0.0, 0.0), "d2": (0.0, -3.0)}
PORTS = ["arrived", "moving", "blocked", "floor_stopped"]
ARRIVED = 0.3                          # m, the goal checker's tolerance and a little
SLOW = 0.3                             # m/s
FAST = 0.8                             # m/s
BLOCKED_AFTER = 4                      # ticks told to go and not moving
DT = 0.5                               # s
WAIT = DT                              # endpoint.serve's: Stuck after (budget + 1) x wait, so one whole tick missed. Its default 0.25 is DT itself: a live clock trips it


class Plines:
    """Perception's connection: a line to whoever is connected, dropped when nobody is."""

    def __init__(self, port):
        self.srv = socket.create_server(("127.0.0.1", port))
        self.conn = None
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        self.conn, _ = self.srv.accept()

    def send(self, tick, people):
        if self.conn:
            try:
                self.conn.sendall(("P tick=%d %s\n" % (tick, json.dumps(people, separators=(",", ":")))).encode())
            except OSError:
                self.conn = None


class Skeleton:
    def __init__(self, base, ticks, plines=None):
        self.base, self.ticks, self.plines = base, ticks, plines
        self.k, self.facts, self.log = 0, {}, []
        self.dest, self.path, self.speed, self.idle, self.halted, self.heading = None, None, FAST, 0, False, None

    def over(self):
        return self.k >= self.ticks

    def tick(self, commands):
        for port, arg in commands:
            if port == "reach" and arg in DESTS:
                self.dest, self.path = arg, self.base.global_path(DESTS[arg])
            elif port in ("wait", "hold", "stop"):
                self.dest, self.path, self.idle = None, None, 0
                self.base.hold()
            elif port == "slow":
                self.speed = SLOW
            elif port == "go":
                self.speed = FAST
        if self.dest and not self.path:        # a plan refused, as while TF fills at the start, is asked for again each tick
            self.path = self.base.global_path(DESTS[self.dest])
        if self.dest and self.path:
            self.base.follow(self.path, self.speed, self.speed * DT)
        self.log.append({"k": self.k, "commands": commands, "pose": self.base.pose(), "people": self.base.people(self.k), "facts": sorted(self.facts)})
        self.k += 1
        self.halted = False

    def halt(self):
        """The dead-man: endpoint.serve calls it while no tick arrives."""
        if not self.halted:
            self.base.hold()
            self.halted = True

    def read(self):
        p, facts = self.base.pose(), {}
        turning = self.heading is not None and p["heading"] is not None and abs(math.remainder(p["heading"] - self.heading, 2 * math.pi)) > 0.02
        self.heading = p["heading"]
        moving = abs(p["v"]) > 0.02 or turning     # a turn on the spot is not blocked
        if self.dest:
            x, y = DESTS[self.dest]
            if math.hypot(p["x"] - x, p["y"] - y) < ARRIVED:
                facts["arrived(%s)" % self.dest] = 1
                self.idle = 0
            elif moving:
                self.idle = 0
            else:
                self.idle += 1
            if self.idle >= BLOCKED_AFTER:
                facts["blocked(here)"] = 1
        if moving:
            facts["moving(here)"] = 1
        if self.base.floor_stopped():
            facts["floor_stopped"] = 1
        self.base.settle()
        self.facts = facts
        if self.plines:
            self.plines.send(self.k, self.base.people(self.k))


def main():
    a = sys.argv[1:]
    fake = "--fake" in a
    a = [x for x in a if x != "--fake"]
    mine, peer, pport, image, plan, lock = int(a[0]), int(a[1]), int(a[2]), a[3], a[4], a[5]
    ticks = int(a[6]) if len(a) > 6 else 40
    if fake:
        base = bases.FakeBase(0.0, 0.0, DT)
        base.bind(lambda k: [])
    else:
        from ros_base import RosBase
        base = RosBase()
    carrier = SocketCarrier("motion", ("127.0.0.1", mine), ("127.0.0.1", peer))
    carrier.hello(image, plan, lock)
    world = Skeleton(base, ticks, Plines(pport))
    print("skeleton: served", endpoint.serve(carrier, world, PORTS, wait=WAIT), "ticks", flush=True)
    base.hold()
    carrier.close()
    if len(a) > 7:
        pathlib.Path(a[7]).write_text("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in world.log))


if __name__ == "__main__":
    main()
