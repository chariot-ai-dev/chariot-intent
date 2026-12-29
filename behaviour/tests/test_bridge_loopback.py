"""The endpoint skeleton on loopback (wc-motion step 1): H first both ways, commands in the sequence, readings in the diff, a refused handshake,
and the dead-man on a lost socket. No ROS: FakeBase under the skeleton."""
import pathlib
import socket
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "bridge"))
transport = pytest.importorskip("metis.transport")
from skeleton import PORTS, Skeleton  # noqa: E402
from world import base, endpoint  # noqa: E402

H = ("i" * 12, "p" * 12, "l" * 12)


def _pair():
    socks = [socket.socket() for _ in range(2)]
    for s in socks:
        s.bind(("127.0.0.1", 0))
    a, b = (("127.0.0.1", s.getsockname()[1]) for s in socks)
    for s in socks:
        s.close()
    return transport.SocketCarrier("runtime", a, b), transport.SocketCarrier("motion", b, a)


class Base(base.FakeBase):
    def __init__(self):
        super().__init__(0.0, 0.0, 0.5)
        self.holds = 0

    def global_path(self, goal):
        return [(0.0, 0.0), goal]

    def people(self, k):
        return []

    def hold(self):
        self.holds += 1
        super().hold()


def _serve(mot, world, out, wait=5.0):
    def run():
        mot.hello(*H)
        out["ticks"] = endpoint.serve(mot, world, PORTS, wait=wait)
    t = threading.Thread(target=run)
    t.start()
    return t


def test_commands_and_readings_cross_and_only_the_plans_ports():
    run, mot = _pair()
    world, out = Skeleton(Base(), 12), {}
    t = _serve(mot, world, out)
    assert run.hello(*H)["process"] == "motion"
    held = {}
    for k in range(12):
        run.send(k, {}, [("reach(d0)", 1), ("go", 1)] if k == 1 else [])
        for a, c in run.receive(k, k, 5.0).items():
            held[a] = held.get(a, 0) + c
    run.send(12, {})                   # the run's last tick is applied and has no answer
    t.join(timeout=10)
    run.close(); mot.close()
    assert out["ticks"] == 12
    assert world.log[0]["commands"] == [("reach", "d0"), ("go", None)]
    assert held.get("arrived(d0)") == 1
    assert world.base.x == pytest.approx(-3.0, abs=0.3)


def test_a_different_plan_is_refused():
    run, mot = _pair()
    box = {}

    def motion_side():
        try:
            mot.hello("i" * 12, "x" * 12, "l" * 12)
        except transport.HandshakeRefused as e:
            box["refused"] = str(e)
    t = threading.Thread(target=motion_side)
    t.start()
    with pytest.raises(transport.HandshakeRefused):
        run.hello(*H)
    t.join(timeout=10)
    run.close(); mot.close()
    assert "refused" in box


def test_a_lost_socket_holds():
    run, mot = _pair()
    world, out = Skeleton(Base(), 1000), {}
    t = _serve(mot, world, out, wait=0.05)
    run.hello(*H)
    for k in range(3):
        run.send(k, {}, [("reach(d0)", 1), ("go", 1)] if k == 1 else [])
        run.receive(k, k, 5.0)
    run.close()
    t.join(timeout=10)
    mot.close()
    assert not t.is_alive() and world.base.holds >= 1
