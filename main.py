"""Monetary Policy Simulator — terminal interface.

Run:
    python main.py

Goal: keep inflation near 2% and unemployment near 4.5%
by setting the central bank's policy interest rate each quarter.
"""
from __future__ import annotations

import sys
from typing import List, Optional, Union

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box
from rich.rule import Rule
from rich.prompt import Prompt

from economy import Economy, TARGET_INFLATION, NAIRU, NEUTRAL_RATE

console = Console()

# ── Visual helpers ─────────────────────────────────────────────────────────────

_BLOCKS = "▁▂▃▄▅▆▇█"


def sparkline(
    values: List[float],
    lo: Optional[float] = None,
    hi: Optional[float] = None,
    width: int = 16,
) -> str:
    vals = values[-width:]
    if len(vals) < 2:
        return "─" * max(1, len(vals))
    _lo = lo if lo is not None else min(vals)
    _hi = hi if hi is not None else max(vals)
    if _hi == _lo:
        return "▄" * len(vals)

    def blk(v: float) -> str:
        idx = int((v - _lo) / (_hi - _lo) * (len(_BLOCKS) - 1))
        return _BLOCKS[max(0, min(len(_BLOCKS) - 1, idx))]

    return "".join(blk(v) for v in vals)


def color_inf(v: float) -> str:
    d = abs(v - TARGET_INFLATION)
    return "green" if d < 0.5 else ("yellow" if d < 1.5 else "red")


def color_unemp(v: float) -> str:
    d = abs(v - NAIRU)
    return "green" if d < 0.5 else ("yellow" if d < 1.5 else "red")


def color_score(v: float) -> str:
    return "green" if v >= 80 else ("yellow" if v >= 55 else "red")


def grade(v: float) -> str:
    if v >= 93: return "A+"
    if v >= 83: return "A"
    if v >= 73: return "B"
    if v >= 60: return "C"
    if v >= 50: return "D"
    return "F"


# ── Display panels ─────────────────────────────────────────────────────────────

def show_welcome() -> None:
    console.print(Rule("[bold cyan]Monetary Policy Simulator[/]"))
    console.print(Panel(
        "[bold white]Dual Mandate[/]\n"
        "  • Keep [yellow]inflation near 2%[/]\n"
        "  • Keep [cyan]unemployment near 4.5%[/]  (NAIRU)\n\n"
        "[bold white]How it works[/]\n"
        "  Each quarter you set the [bold]policy interest rate[/].\n"
        "  Higher rates [red]cool inflation[/] but [red]raise unemployment[/].\n"
        "  Lower rates [green]boost employment[/] but [yellow]stoke inflation[/].\n"
        "  Policy works with a [italic]~4-quarter lag[/] — plan ahead!\n\n"
        "[bold white]Key concepts[/]\n"
        "  [bold cyan]Taylor Rule[/]   : data-driven rate benchmark  "
        "( r* + π* + 1.5·(π−π*) + 0.5·ỹ )\n"
        "  [bold]Output Gap[/]   : % deviation of GDP from potential\n"
        "  [bold]NAIRU[/]         : natural unemployment (4.5%)\n\n"
        "[dim]Commands: number → set rate  |  Enter → hold  "
        "|  h → history  |  q → quit[/]",
        title="[bold cyan]Welcome[/]",
        border_style="cyan",
        padding=(1, 2),
    ))
    console.print()


def show_dashboard(econ: Economy, shock: Optional[dict] = None) -> None:
    hist = econ.history

    # Shock banner
    if shock:
        console.print(Panel(
            f"[bold]⚡ ECONOMIC SHOCK[/]  [bold yellow]{shock['name']}[/]\n"
            f"  Inflation {shock['di']:+.1f} pp    "
            f"Unemployment {shock['du']:+.1f} pp    "
            f"Output gap {shock['dg']:+.1f} pp",
            border_style="bold red",
        ))

    console.print(Rule(f"[bold white]{econ.year} Q{econ.quarter}[/]"))

    # ── Indicators table ───────────────────────────────────────────────────────
    ind = Table(
        box=box.ROUNDED,
        show_header=True,
        header_style="bold magenta",
        expand=True,
        padding=(0, 1),
    )
    ind.add_column("Indicator",      style="bold",    min_width=22)
    ind.add_column("Value",          justify="right", min_width=10)
    ind.add_column("Benchmark",      justify="center", min_width=20)
    ind.add_column("Trend (8 qtrs)", justify="left",  min_width=18)

    r_hist  = [h.interest_rate for h in hist[-8:]]
    i_hist  = [h.inflation     for h in hist[-8:]]
    u_hist  = [h.unemployment  for h in hist[-8:]]
    g_hist  = [h.gdp_growth    for h in hist[-8:]]
    og_hist = [h.output_gap    for h in hist[-8:]]

    ic = color_inf(econ.inflation)
    uc = color_unemp(econ.unemployment)
    gc = "green" if econ.gdp_growth >= 0 else "red"
    oc = "green" if abs(econ.output_gap) < 1 else (
        "yellow" if abs(econ.output_gap) < 2.5 else "red"
    )

    ind.add_row(
        "Policy Rate",
        f"[bold white]{econ.interest_rate:.2f}%[/]",
        f"Taylor: [cyan]{econ.taylor_rate():.2f}%[/]",
        sparkline(r_hist, 0, 15),
    )
    ind.add_row(
        "Inflation (CPI)",
        f"[{ic}]{econ.inflation:.2f}%[/]",
        f"Target: [yellow]{TARGET_INFLATION:.1f}%[/]",
        sparkline(i_hist, 0, 10),
    )
    ind.add_row(
        "Unemployment",
        f"[{uc}]{econ.unemployment:.2f}%[/]",
        f"NAIRU: [cyan]{NAIRU:.1f}%[/]",
        sparkline(u_hist, 2, 12),
    )
    ind.add_row(
        "GDP Growth",
        f"[{gc}]{econ.gdp_growth:+.2f}%[/]",
        "Potential: 2.0%",
        sparkline(g_hist, -5, 5),
    )
    ind.add_row(
        "Output Gap",
        f"[{oc}]{econ.output_gap:+.2f}%[/]",
        "Neutral: 0.0%",
        sparkline(og_hist, -5, 5),
    )
    console.print(ind)

    # ── Score panel ────────────────────────────────────────────────────────────
    sc = econ.scores()
    stbl = Table(box=box.SIMPLE, show_header=False, expand=True, padding=(0, 1))
    stbl.add_column("", style="bold", min_width=20)
    stbl.add_column("", justify="right", min_width=8)
    stbl.add_column("", justify="left")

    for label, key in (
        ("Inflation Score",  "inflation"),
        ("Employment Score", "employment"),
        ("Stability Score",  "stability"),
    ):
        v = sc[key]
        c = color_score(v)
        n = int(v / 5)
        bar = f"[{c}]{'█' * n}[/][dim]{'░' * (20 - n)}[/]"
        stbl.add_row(label, f"[{c}]{v:5.1f}[/]", bar)

    ov = sc["overall"]
    oc2 = color_score(ov)
    stbl.add_row(
        "[bold]Overall[/]",
        f"[bold {oc2}]{ov:5.1f}  ({grade(ov)})[/]",
        "",
    )

    console.print(Panel(stbl, title="[bold]Performance[/]", border_style="blue"))
    show_tools_panel(econ)
    console.print()


def show_tools_panel(econ: Economy) -> None:
    """Render the current state of the three policy tools."""
    tbl = Table(box=box.SIMPLE, show_header=False, expand=True, padding=(0, 1))
    tbl.add_column("", style="bold", min_width=22)
    tbl.add_column("", justify="right", min_width=12)
    tbl.add_column("", justify="left")

    qe   = econ.qe_level
    eff  = econ.interest_rate - (qe / 100) * 3.0
    qe_n = int(qe / 5)
    qc   = "cyan" if qe > 0 else "dim"
    tbl.add_row(
        "Quantitative Easing",
        f"[{qc}]{qe:.0f}/100[/]",
        f"[{qc}]{'█' * qe_n}{'░' * (20 - qe_n)}[/]  [dim](eff. rate {eff:.2f}%)[/]",
    )

    g     = econ.guidance_quarters
    cred  = econ.credibility
    cc    = "green" if cred >= 0.7 else ("yellow" if cred >= 0.4 else "red")
    g_val = f"{g} qtr{'s' if g != 1 else ''} left" if g > 0 else "none"
    gc    = "cyan" if g > 0 else "dim"
    tbl.add_row(
        "Forward Guidance",
        f"[{gc}]{g_val}[/]",
        f"Credibility: [{cc}]{cred * 100:.0f}%[/]",
    )

    fci   = econ.fci
    dev   = fci - 50.0
    fc    = "red" if fci > 65 else ("green" if fci < 35 else ("yellow" if abs(dev) > 10 else "white"))
    f_lbl = f"{'tight' if dev > 0 else 'loose'} by {abs(dev):.0f} pts" if abs(dev) > 1 else "neutral"
    tbl.add_row(
        "Financial Conditions",
        f"[{fc}]{fci:.0f}/100[/]",
        f"[{fc}]{f_lbl}[/]  [dim](output gap {-dev * 0.025:+.2f}% / qtr)[/]",
    )

    console.print(Panel(tbl, title="[bold]Policy Tools[/]", border_style="magenta"))


def show_history(econ: Economy) -> None:
    tbl = Table(
        title="[bold]History — last 24 quarters[/]",
        box=box.SIMPLE_HEAVY,
        show_header=True,
        header_style="bold",
    )
    tbl.add_column("Period",     justify="center", min_width=9)
    tbl.add_column("Rate",       justify="right",  min_width=7)
    tbl.add_column("Inflation",  justify="right",  min_width=10)
    tbl.add_column("Unemploy.",  justify="right",  min_width=10)
    tbl.add_column("GDP Gr.",    justify="right",  min_width=8)
    tbl.add_column("QE",         justify="right",  min_width=5)
    tbl.add_column("FCI",        justify="right",  min_width=5)
    tbl.add_column("Cred.",      justify="right",  min_width=6)
    tbl.add_column("Event",      justify="left",   style="yellow")

    for h in econ.history[-24:]:
        ic = color_inf(h.inflation)
        uc = color_unemp(h.unemployment)
        gc = "green" if h.gdp_growth >= 0 else "red"
        qh = "cyan" if h.qe_level > 0 else "dim"
        fh = "red" if h.fci > 65 else ("green" if h.fci < 35 else "white")
        ch = "green" if h.credibility >= 0.7 else ("yellow" if h.credibility >= 0.4 else "red")
        tbl.add_row(
            f"{h.year} Q{h.quarter}",
            f"{h.interest_rate:.2f}%",
            f"[{ic}]{h.inflation:.2f}%[/]",
            f"[{uc}]{h.unemployment:.2f}%[/]",
            f"[{gc}]{h.gdp_growth:+.2f}%[/]",
            f"[{qh}]{h.qe_level:.0f}[/]",
            f"[{fh}]{h.fci:.0f}[/]",
            f"[{ch}]{h.credibility * 100:.0f}%[/]",
            h.event or "—",
        )
    console.print(tbl)
    console.print()


def show_final_report(econ: Economy) -> None:
    console.print(Rule("[bold cyan]Final Report[/]"))
    show_history(econ)

    sc = econ.scores()
    ov = sc["overall"]
    oc = color_score(ov)
    g  = grade(ov)
    titles = {
        "A+": "Central Banker of the Century",
        "A":  "Exceptional Monetary Steward",
        "B":  "Competent Policymaker",
        "C":  "Mixed Track Record",
        "D":  "Policy Missteps",
        "F":  "Economic Mismanagement",
    }
    console.print(Panel(
        f"[bold {oc}]Overall Score: {ov:.1f}  |  Grade: {g}[/]\n"
        f"[italic dim]{titles.get(g, '')}[/]\n\n"
        f"  Inflation    : {econ.inflation:.2f}%   (target {TARGET_INFLATION:.1f}%)\n"
        f"  Unemployment : {econ.unemployment:.2f}%   (NAIRU  {NAIRU:.1f}%)\n"
        f"  GDP Growth   : {econ.gdp_growth:+.2f}%\n"
        f"  Quarters run : {len(econ.history) - 1}",
        title="[bold cyan]Game Over[/]",
        border_style=oc,
        padding=(1, 2),
    ))


# ── Input helper ───────────────────────────────────────────────────────────────

def ask_rate(
    current: float, taylor: float
) -> Union[float, str, None]:
    """
    Prompt the user for a rate decision.

    Returns
    -------
    float   — new rate to set
    None    — keep current rate
    "quit"  — exit the simulation
    "hist"  — display history, then ask again
    """
    console.print(
        f"  Current rate: [bold white]{current:.2f}%[/]"
        f"   Taylor Rule: [bold cyan]{taylor:.2f}%[/]"
    )
    while True:
        raw = Prompt.ask(
            "  [bold]Rate[/]",
            default="",
            show_default=False,
        ).strip().lower()

        if raw in ("q", "quit"):
            return "quit"
        if raw in ("h", "hist", "history"):
            return "hist"
        if raw == "":
            return None
        try:
            val = float(raw)
            if 0.0 <= val <= 20.0:
                return round(val, 2)
            console.print("  [red]Rate must be between 0.0 and 20.0.[/]")
        except ValueError:
            console.print(
                "  [red]Enter a number, [Enter] to hold, h for history, q to quit.[/]"
            )


# ── Main loop ──────────────────────────────────────────────────────────────────

def main() -> None:
    console.clear()
    show_welcome()

    try:
        n_raw = Prompt.ask(
            "  How many [bold]quarters[/] to simulate",
            default="20",
        )
        n_quarters = max(4, min(200, int(n_raw)))
    except (ValueError, EOFError):
        n_quarters = 20

    econ = Economy(start_year=2024)
    console.print()
    show_dashboard(econ)

    for q in range(n_quarters):
        console.print(f"  [dim]─── Quarter {q + 1} of {n_quarters} ───[/]")

        while True:
            action = ask_rate(econ.interest_rate, econ.taylor_rate())
            if action == "quit":
                show_final_report(econ)
                sys.exit(0)
            if action == "hist":
                show_history(econ)
                continue
            if action is None:
                break
            econ.set_rate(action)
            break

        result = ask_tools(econ)
        if result == "quit":
            show_final_report(econ)
            sys.exit(0)

        shock = econ.step()
        console.print()
        show_dashboard(econ, shock=shock)

    show_final_report(econ)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[dim]Simulation ended.[/]")
