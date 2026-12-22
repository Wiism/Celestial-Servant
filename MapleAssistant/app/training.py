"""Local, active time based session measurements."""

from collections import deque
import time
import sqlite3


def clock(seconds):
    m, s = divmod(max(0, int(seconds)), 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


class Session:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS sessions (
          id INTEGER PRIMARY KEY, start_utc TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_utc TEXT DEFAULT CURRENT_TIMESTAMP, seconds REAL, xp INTEGER,
          last_xp INTEGER, percent REAL, net_mesos INTEGER, meso_seconds REAL,
          boundary_count INTEGER, state TEXT)""")
        self.reset()

    def reset(self):
        self.id = None
        self.elapsed = 0.0
        self.start = None
        self.xp = 0
        self.last = None
        self.points = deque([(0.0, 0)])
        self.boundaries = 0
        self.balance = None
        self.balance_time = None
        self.net = 0
        self.span = 0
        self.latest_balance = None
        self.message = "Open inventory and record a balance"
        self.last_save = 0
        self.segment = getattr(self, "segment", 0) + 1

    def seconds(self, t):
        return self.elapsed + (t - self.start if self.start is not None else 0)

    def save(self, t, state):
        if self.id is None:
            return
        xp, pct = self.last or (None, None)
        with self.db:
            self.db.execute(
                """UPDATE sessions SET updated_utc=CURRENT_TIMESTAMP,
             seconds=?,xp=?,last_xp=?,percent=?,net_mesos=?,meso_seconds=?,
             boundary_count=?,state=? WHERE id=?""",
                (
                    self.seconds(t),
                    self.xp,
                    xp,
                    pct,
                    self.net if self.span else None,
                    self.span,
                    self.boundaries,
                    state,
                    self.id,
                ),
            )
        self.last_save = t

    def begin(self, t, reading):
        if self.start is not None or reading is None:
            return
        if self.id is None:
            self.id = self.db.execute("INSERT INTO sessions DEFAULT VALUES").lastrowid
        self.start = t
        self.last = reading
        self.segment += 1
        self.balance = None
        self.message = "Record an inventory balance"
        self.save(t, "running")

    def pause(self, t):
        if self.start is None:
            return
        self.elapsed = self.seconds(t)
        self.start = None
        self.segment += 1
        self.save(t, "paused")

    def finish(self, t):
        self.pause(t)
        self.save(t, "finished")
        self.reset()

    def record_balance(self, amount, t):
        if self.start is None:
            return
        if amount is None:
            self.message = "Balance unreadable. Open inventory and retry"
            return
        elapsed = self.seconds(t)
        if self.balance is not None:
            self.net += amount - self.balance
            self.span += elapsed - self.balance_time
        self.balance = amount
        self.balance_time = elapsed
        self.latest_balance = amount
        self.message = f"Balance {amount:,}   at {clock(elapsed)}"
        self.save(t, "running")

    def observe(self, t, reading):
        if self.start is None:
            return
        elapsed = self.seconds(t)
        if reading is not None and reading != self.last:
            old, op = self.last
            new, npct = reading
            # Don't invent an XP requirement from a rounded percentage.
            if old > new and op > 90 and npct < 10:
                self.boundaries += 1
                self.xp += new
            elif (
                old > 0
                and op > 0
                and abs(npct - new * op / old) > 0.05 + 0.015 * new / old
            ):
                return
            else:
                self.xp += new - old
            self.last = reading
        self.points.append((elapsed, self.xp))
        while len(self.points) > 1 and self.points[1][0] <= elapsed - 300:
            self.points.popleft()
        if t - self.last_save >= 10:
            self.save(t, "running")

    def stats(self, t):
        seconds = self.seconds(t)
        at, base = self.points[0]
        avg = self.xp * 3600 / seconds if seconds >= 10 else None
        recent = (
            (self.xp - base) * 3600 / (seconds - at) if seconds - at >= 10 else None
        )
        eta = None
        if recent and recent > 0 and self.last:
            amount, pct = self.last
            if pct > 0:
                eta = amount * (100 - pct) / pct * 3600 / recent
        return avg, recent, eta

    def close(self, t):
        self.finish(t)
        self.db.close()


def rate(x):
    return f"{x:,.0f}" if x is not None else "..."


def panel(session, reading, t, keys, notice):
    running = session.start is not None
    state = "Active" if running else "Paused" if session.id else "Ready"
    avg, recent, eta = session.stats(t)
    elapsed = session.seconds(t)
    current = (
        f"{reading[0]:,} XP   |   {reading[1]:.2f}%"
        if reading
        else "Waiting for the EXP counter"
    )
    meso = (
        f"{session.net:+,} net   |   {session.net*3600/session.span:,.0f} per hour"
        if session.span >= 10
        else "Two balance checks needed, 10s apart"
    )
    key = lambda k: keys[k].upper()
    lines = [
        f"TRAINING    {state}    {clock(elapsed)}",
        current,
        f"XP gained   {session.xp:+,}    |    ETA   {clock(eta) if eta is not None else '...'}",
        f"XP/hour   {rate(avg)}    |    Recent   {rate(recent)}",
        "Mesos   " + meso,
        notice or session.message,
        f"{key('session')} Start / Pause   {key('reset')} Save & reset   {key('balance')} Balance",
        f"{key('mode')} Market   {key('toggle_overlay')} Hide   {key('save_capture')} Capture   {key('exit')} Exit",
    ]
    if session.boundaries:
        lines.insert(3, "Level change detected. XP total is a lower bound.")
    return lines
