"""plot_s2 — S2's belief record plotted (wc-world step 3): the walker's `meets` per tick from the golden
scenes/S2/golden/S2.record.jsonl, on a log axis, with the quantisation's thresholds (the record header's `levels`)
and the three bands the record shows (mid while unseen behind the parked car, high once seen until it has crossed,
low after). The level per tick is the record's own, not recomputed here.

    python tools/plot_s2.py [OUT]       (default docs/S2-belief.png; needs matplotlib, not a CI dependency)"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FLOOR = 1e-3                      # log axis floor: a meets of 0 is drawn on it
INK, MUTED, SURFACE, SERIES = "#0b0b0b", "#52514e", "#fcfcfb", "#2a78d6"
BAND = {"mid": "#eef3fb", "high": "#dce8f8", "low": "#f6f6f4"}


def load():
    lines = (ROOT / "scenes" / "S2" / "golden" / "S2.record.jsonl").read_text().splitlines()
    head, ticks = json.loads(lines[0]), [json.loads(x) for x in lines[1:]]
    who = sorted({w for t in ticks for w in t["meets"]})
    if len(who) != 1:
        raise SystemExit("S2: one walker expected in meets, got %s" % who)
    w = who[0]
    return head, w, [(t["tick"], t["meets"].get(w), t["levels"].get(w), t["command"]) for t in ticks]


def bands(rows):
    """[(level, first tick, last tick)]: the runs of the record's level."""
    out = []
    for k, _, lv, _ in rows:
        if out and out[-1][0] == lv:
            out[-1][2] = k
        else:
            out.append([lv, k, k])
    return out


def plot(out):
    head, w, rows = load()
    lo, hi = head["levels"]
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for lv, a, b in bands(rows):
        ax.axvspan(a - 0.5, b + 0.5, color=BAND.get(lv, "#ffffff"), zorder=0, lw=0)
        ax.text((a + b) / 2, 1.6, "%s  %d–%d" % (lv, a, b), ha="center", va="bottom", color=INK, fontsize=9)
    for y, name in ((lo, "low | mid  %.2g" % lo), (hi, "mid | high  %.2g" % hi)):
        ax.axhline(y, color=MUTED, lw=0.8, ls=(0, (4, 3)), zorder=1)
        ax.text(rows[-1][0] + 0.6, y, name, va="center", ha="left", color=MUTED, fontsize=8)
    ks = [k for k, *_ in rows]
    ms = [max(m or 0.0, FLOOR) for _, m, _, _ in rows]
    ax.plot(ks, ms, color=SERIES, lw=2, zorder=3, solid_capstyle="round")
    ax.scatter(ks, ms, s=18, color=SERIES, zorder=4, edgecolors=SURFACE, linewidths=1.2)
    seen = next((k for k, _, lv, _ in rows if lv == "high"), None)
    go = next((k for k, _, _, c in rows if c == "go"), None)
    for k, label in ((seen, "first seen past the parked car"), (go, "the chair goes")):
        if k is not None:
            ax.annotate(label, xy=(k, FLOOR), xytext=(k + 0.4, 2.2 * FLOOR), color=MUTED, fontsize=8)
    ax.set_yscale("log")
    ax.set_ylim(FLOOR * 0.8, 3.0)
    ax.set_xlim(-0.5, rows[-1][0] + 0.5)
    ax.set_xlabel("tick (0.5 s)", color=MUTED, fontsize=9)
    ax.set_ylabel("meets (log; 0 drawn at %.0e)" % FLOOR, color=MUTED, fontsize=9)
    ax.set_title("S2: the walker's track %s, meets and level per tick (birth prior %s; %s)" % (
        w, head["header"].get("birth_prior"), head["adapter"]), color=INK, fontsize=10, loc="left")
    ax.grid(axis="y", color="#e4e3df", lw=0.6, which="major")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#c3c2b7")
    ax.tick_params(colors=MUTED, labelsize=8)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=SURFACE)
    return bands(rows)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "S2-belief.png"
    for lv, a, b in plot(out):
        print("%-5s %2d–%2d" % (lv, a, b))
    print("wrote %s" % out.relative_to(ROOT) if out.is_relative_to(ROOT) else out)
