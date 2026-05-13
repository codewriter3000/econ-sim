"""Simplified New-Keynesian macroeconomic model (quarterly steps).

Transmission channels
---------------------
IS curve         — effective rate gap → output gap (with LAG_QUARTERS lag)
Phillips         — output gap + anchored expectations → inflation
Okun's Law       — output gap + FCI → unemployment
Taylor Rule      — benchmark rate given inflation and output gap

Additional policy tools
-----------------------
QE               — asset-purchase stimulus; lowers effective rate by up to 3 pp
Forward Guidance — commits to rate path; anchors inflation expectations (0–8 qtrs)
FCI              — financial conditions index (0=loose, 50=neutral, 100=tight)
                   tight credit → negative IS drag + higher unemployment
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List, Optional

# ── Model constants ───────────────────────────────────────────────────────────
TARGET_INFLATION = 2.0   # % central-bank inflation target
NAIRU            = 4.5   # % non-accelerating inflation rate of unemployment
NEUTRAL_RATE     = 2.5   # % long-run neutral policy rate
POTENTIAL_GROWTH = 2.0   # % potential real GDP growth
LAG_QUARTERS     = 4     # quarters for monetary policy to fully transmit

# ── Shock catalogue ───────────────────────────────────────────────────────────
# Each entry: (label, Δinflation pp, Δunemployment pp, Δoutput_gap pp)
SHOCKS: List[tuple] = [
    ("Oil Price Surge",            +1.0, +0.3, -0.5),
    ("Oil Price Collapse",         -0.8, +0.1, +0.4),
    ("Tech Boom",                  -0.3, -0.7, +1.2),
    ("Financial Crisis",           -0.1, +2.0, -2.0),
    ("Supply Chain Disruption",    +1.2, +0.4, -0.6),
    ("Pandemic Shock",             +0.5, +2.5, -2.5),
    ("Strong Consumer Demand",     +0.6, -0.5, +0.8),
    ("Trade War Escalation",       +0.7, +0.5, -0.6),
    ("Housing Market Boom",        +0.4, -0.3, +0.5),
    ("Bank Failure Contagion",     -0.2, +1.0, -1.0),
    ("Commodity Price Drop",       -0.7, +0.1, +0.2),
    ("Wage Growth Surge",          +0.5, -0.4, +0.3),
]


# ── Data container ────────────────────────────────────────────────────────────
@dataclass
class Snapshot:
    """One quarter's worth of economic data."""
    year: int
    quarter: int
    interest_rate: float
    inflation: float
    unemployment: float
    gdp_growth: float
    output_gap: float
    qe_level: float = 0.0
    guidance_quarters: int = 0
    credibility: float = 1.0
    fci: float = 50.0
    event: Optional[str] = None


# ── Economy ───────────────────────────────────────────────────────────────────
class Economy:
    """Simulate a national economy over discrete quarters."""

    def __init__(self, start_year: int = 2024) -> None:
        # Initial conditions — mildly above-target inflation gives the player
        # something to manage right away.
        self.interest_rate: float = 5.0
        self.inflation:     float = 4.0
        self.unemployment:  float = 5.0
        self.gdp_growth:    float = 2.0
        self.output_gap:    float = 0.0
        self.year:          int   = start_year
        self.quarter:       int   = 1

        # ── Policy tools ───────────────────────────────────────────────────
        self.qe_level:                  float = 0.0   # 0–100, QE asset-purchase intensity
        self.guidance_quarters:         int   = 0     # quarters of forward guidance committed
        self.credibility:               float = 1.0   # 0–1, central bank credibility
        self.fci:                       float = 50.0  # 0–100, financial conditions (50=neutral)
        self._prev_rate:                float = self.interest_rate
        self._guidance_active_last_qtr: bool  = False

        # FIFO buffer: stores effective rate (policy rate minus QE equivalent).
        self._rate_buf: List[float] = [self._effective_rate()] * LAG_QUARTERS

        self.history: List[Snapshot] = []
        self._record(None)

    # ── Public API ─────────────────────────────────────────────────────────────

    def set_rate(self, rate: float) -> None:
        """Set the policy rate, clamped to [0, 20]."""
        self.interest_rate = round(max(0.0, min(20.0, rate)), 2)

    def set_qe(self, level: float) -> None:
        """Set QE intensity (0 = none, 100 = maximum). Each 10 pts ≈ –0.3 pp effective rate."""
        self.qe_level = round(max(0.0, min(100.0, level)), 1)

    def set_guidance(self, quarters: int) -> None:
        """Commit to forward guidance for 0–8 quarters ahead."""
        self.guidance_quarters = max(0, min(8, int(quarters)))

    def set_fci(self, level: float) -> None:
        """Set financial conditions index (0=maximum ease, 50=neutral, 100=maximum tightness)."""
        self.fci = round(max(0.0, min(100.0, level)), 1)

    def step(self) -> Optional[dict]:
        """Advance one quarter. Returns the shock dict if one occurred."""
        shock = self._draw_shock()
        self._update(shock)
        self._tick()
        self._record(shock["name"] if shock else None)
        return shock

    def taylor_rate(self) -> float:
        """
        Classic Taylor (1993) rule:
            i = r* + π* + 1.5(π − π*) + 0.5·ỹ

        A rate above this suggests tight policy; below it suggests loose.
        """
        return round(
            NEUTRAL_RATE + TARGET_INFLATION
            + 1.5 * (self.inflation - TARGET_INFLATION)
            + 0.5 * self.output_gap,
            2,
        )

    def scores(self) -> dict:
        """Return performance scores in [0, 100] for each dimension."""
        inf_dev   = abs(self.inflation - TARGET_INFLATION)
        unemp_dev = max(0.0, self.unemployment - NAIRU)

        s_inf  = max(0.0, 100 - 25 * inf_dev)
        s_emp  = max(0.0, 100 - 20 * unemp_dev)

        if len(self.history) >= 5:
            avg_dev = sum(
                abs(h.inflation - TARGET_INFLATION)
                for h in self.history[-5:]
            ) / 5
            s_stab = max(0.0, 100 - 20 * avg_dev)
        else:
            s_stab = 50.0

        overall = (s_inf + s_emp + s_stab) / 3
        return {
            "inflation":  round(s_inf, 1),
            "employment": round(s_emp, 1),
            "stability":  round(s_stab, 1),
            "overall":    round(overall, 1),
        }

    # ── Internal mechanics ─────────────────────────────────────────────────────

    def _effective_rate(self) -> float:
        """Policy rate adjusted for QE (full QE at 100 reduces effective rate by 3 pp)."""
        return self.interest_rate - (self.qe_level / 100) * 3.0

    @staticmethod
    def _draw_shock(p: float = 0.15) -> Optional[dict]:
        """15 % chance of a random economic shock each quarter."""
        if random.random() < p:
            name, di, du, dg = random.choice(SHOCKS)
            return {"name": name, "di": di, "du": du, "dg": dg}
        return None

    def _update(self, shock: Optional[dict]) -> None:
        # ── Credibility: penalise breaking forward guidance ───────────────────
        rate_change = abs(self.interest_rate - self._prev_rate)
        if self._guidance_active_last_qtr and rate_change > 0.25:
            self.credibility = round(max(0.0, self.credibility - 0.30), 2)
        self._prev_rate = self.interest_rate

        # Push today's effective rate in, pull lagged effective rate out.
        self._rate_buf.append(self._effective_rate())
        lagged_eff  = self._rate_buf.pop(0)
        current_eff = self._effective_rate()

        lagged_gap  = lagged_eff  - NEUTRAL_RATE   # positive = tight (lagged)
        current_gap = current_eff - NEUTRAL_RATE   # current expectations channel

        s = shock or {}

        # ── FCI drag on output (tight credit → negative IS shock) ─────────────
        fci_drag = -(self.fci - 50.0) * 0.025      # range: –1.25 to +1.25 pp / qtr

        # ── Output gap (IS curve with persistence) ────────────────────────────
        og = (
            0.70 * self.output_gap
            - 0.35 * lagged_gap
            + fci_drag
            + s.get("dg", 0.0)
            + random.gauss(0, 0.15)
        )
        og = max(-7.0, min(7.0, og))

        # ── Inflation expectations (Phillips + guidance anchoring) ─────────────
        # Forward guidance + credibility pulls expectations more strongly to target.
        anchor = 0.45 + 0.20 * min(self.guidance_quarters, 4) / 4.0 * self.credibility
        anchor = min(anchor, 0.80)
        expected = (1.0 - anchor) * self.inflation + anchor * TARGET_INFLATION

        # ── Inflation (hybrid Phillips) ────────────────────────────────────────
        inf = (
            expected
            + 0.40 * og            # demand-pull
            - 0.10 * current_gap   # direct expectations channel
            + s.get("di", 0.0)
            + random.gauss(0, 0.15)
        )
        inf = max(-2.0, min(20.0, inf))

        # ── Unemployment (Okun's Law + FCI credit-crunch channel) ─────────────
        fci_unemp = (self.fci - 50.0) * 0.015      # tight FCI raises unemployment
        u = (
            0.70 * self.unemployment
            + 0.30 * (NAIRU - 0.5 * og)
            + fci_unemp
            + s.get("du", 0.0)
            + random.gauss(0, 0.10)
        )
        u = max(1.0, min(25.0, u))

        # ── GDP growth (change in output gap approximation) ───────────────────
        g = (
            POTENTIAL_GROWTH
            + 2.0 * (og - self.output_gap)
            + random.gauss(0, 0.20)
        )
        g = max(-10.0, min(10.0, g))

        self.output_gap   = round(og, 2)
        self.inflation    = round(inf, 2)
        self.unemployment = round(u, 2)
        self.gdp_growth   = round(g, 2)

    def _tick(self) -> None:
        self._guidance_active_last_qtr = self.guidance_quarters > 0
        if self.guidance_quarters > 0:
            self.guidance_quarters -= 1
        self.quarter += 1
        if self.quarter > 4:
            self.quarter = 1
            self.year   += 1

    def _record(self, event: Optional[str]) -> None:
        self.history.append(Snapshot(
            year=self.year,
            quarter=self.quarter,
            interest_rate=self.interest_rate,
            inflation=self.inflation,
            unemployment=self.unemployment,
            gdp_growth=self.gdp_growth,
            output_gap=self.output_gap,
            qe_level=self.qe_level,
            guidance_quarters=self.guidance_quarters,
            credibility=self.credibility,
            fci=self.fci,
            event=event,
        ))
