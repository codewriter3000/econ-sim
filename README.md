# Monetary Policy Simulator

A turn-based, terminal economy simulator built on a simplified New-Keynesian model. You play as the central bank chair, setting policy each quarter to keep inflation near 2 % and unemployment near 4.5 %.

## Quick start

```
pip install rich
python main.py
```

---

## Controls

Each quarter you are prompted for **four decisions** in order. Press **Enter** to hold any setting unchanged.

| Prompt | Input | Range |
|---|---|---|
| **Rate** | Policy interest rate (%) | 0.00 – 20.00 |
| **QE** | Quantitative easing intensity | 0 – 100 |
| **Guidance** | Quarters of forward guidance to commit | 0 – 8 |
| **FCI** | Financial conditions index | 0 – 100 |

Additional commands available at the **Rate** prompt:

| Key | Action |
|---|---|
| `h` | Show full history table |
| `q` | Quit and see final report |
| Enter | Hold current rate |

---

## Policy Tools

### 1. Policy Rate

The overnight lending rate set by the central bank. This is the primary tool.

**Effect:** Works through the IS curve with a **4-quarter lag**. Raising the rate tightens financial conditions, suppresses demand, widens the negative output gap, and eventually lowers inflation — but also raises unemployment. Cutting the rate does the reverse.

**Constraint:** Floor at 0 %. Once the rate hits zero you need QE to provide additional stimulus.

**Displayed benchmark — Taylor Rule:**

$$i^* = r^* + \pi^* + 1.5(\pi - \pi^*) + 0.5\tilde{y}$$

where:
- $r^* = 2.5\%$ — neutral (long-run equilibrium) real rate
- $\pi^* = 2\%$ — inflation target
- $\pi$ — current inflation
- $\tilde{y}$ — current output gap (%)

The Taylor Rate shown every quarter is the mechanically "correct" rate implied by current data. A rate above it is tight; below it is loose.

---

### 2. Quantitative Easing (QE) — scale 0–100

Asset purchases (government bonds, mortgage-backed securities) that inject reserves into the banking system, pushing down long-term interest rates beyond what the policy rate can achieve.

**Effective rate formula:**

$$i_{\text{eff}} = i - \frac{\text{QE}}{100} \times 3.0$$

So QE = 100 gives a maximum 3 pp reduction in the effective rate. QE = 50 gives −1.5 pp. The **effective rate** — not the nominal policy rate — is what feeds the IS-curve lag buffer. This means QE at the zero lower bound can push the effective rate negative, mimicking real-world negative real rate environments.

**When to use:** When the policy rate is at or near 0 % but the economy still needs stimulus. Historically used 2008–2015 and 2020–2022.

**Guidance on sizing:**

| QE level | Effective rate reduction | Real-world analogy |
|---|---|---|
| 0 | 0 pp | No QE |
| 30 | −0.9 pp | Moderate asset purchases |
| 60 | −1.8 pp | Large-scale QE programme |
| 100 | −3.0 pp | Maximum stimulus |

---

### 3. Forward Guidance — 0–8 quarters

A public commitment that the policy rate will not be raised for a set number of quarters. This anchors the private sector's inflation expectations toward the 2 % target, reducing current inflation even before the policy rate changes.

**Expectations anchor formula:**

$$a = \min\!\left(0.45 + 0.20 \times \frac{\min(G, 4)}{4} \times \kappa,\ 0.80\right)$$

$$\pi^e = (1 - a)\,\pi_{t-1} + a\,\pi^*$$

where:
- $G$ — guidance quarters remaining
- $\kappa$ — credibility (0–1)
- $a$ — anchor weight pulling expectations toward target
- $\pi^e$ — expected inflation used in the Phillips curve

At baseline (no guidance, full credibility): $a = 0.45$, so 45 % of expectations are anchored to target.
At 4+ quarters of guidance with full credibility: $a = 0.65$, so 65 % of expectations are anchored.
Maximum possible anchor: $a = 0.80$.

**Credibility penalty:** If you move the rate by more than 0.25 pp in a quarter when guidance is active, credibility drops by **30 pp** (e.g. 100 % → 70 %). Lower credibility reduces the effectiveness of all future guidance.

$$\kappa_{t} = \max(0,\ \kappa_{t-1} - 0.30) \quad \text{if } |i_t - i_{t-1}| > 0.25 \text{ while guidance active}$$

Credibility does **not** recover automatically — treat it as a permanent reputational cost.

**When to use:** When you need to lower inflation expectations quickly without moving the rate (e.g. to avoid overtightening during a recovery), or to reassure markets that rates will stay low during a crisis.

---

### 4. Financial Conditions Index (FCI) — 0–100

Represents the overall tightness of credit in the economy: bank lending standards, capital requirements, margin requirements, regulatory leverage limits, and stress-test stringency. This is the "macro-prudential" lever.

| FCI | Meaning | Real-world equivalent |
|---|---|---|
| 0–35 | Very loose | Post-crisis regulatory relaxation, high bank leverage |
| 35–50 | Loose | Below-average lending standards |
| **50** | **Neutral** | **Normal conditions** |
| 50–65 | Tight | Elevated capital requirements, tighter lending standards |
| 65–100 | Very tight | Crisis-level restrictions, credit crunch |

**IS-curve drag (output gap effect):**

$$\delta_{\text{FCI,ỹ}} = -(\text{FCI} - 50) \times 0.025$$

At FCI = 100 (maximum tight): −1.25 pp per quarter drag on the output gap.
At FCI = 0 (maximum loose): +1.25 pp per quarter boost to the output gap.

**Unemployment channel (credit-crunch Okun term):**

$$\delta_{\text{FCI,u}} = (\text{FCI} - 50) \times 0.015$$

At FCI = 100: +0.75 pp added to unemployment each quarter.
At FCI = 0: −0.75 pp subtracted from unemployment each quarter.

**When to use tight FCI:** To cool a credit-fuelled boom without raising the policy rate (reducing conflict with the employment mandate). When to use loose FCI: To stimulate lending during a recession when the rate is already low.

---

## Economic Model

All equations run once per quarter.

### Effective Rate

$$i_{\text{eff}} = i - \frac{\text{QE}}{100} \times 3.0$$

### IS Curve (Output Gap)

$$\tilde{y}_t = 0.70\,\tilde{y}_{t-1} - 0.35\,(i_{\text{eff},t-4} - r^*) + \delta_{\text{FCI}} + \varepsilon_{\tilde{y}}^{\text{shock}} + \eta_{\tilde{y}}$$

$$\eta_{\tilde{y}} \sim \mathcal{N}(0,\, 0.15^2), \qquad \tilde{y}_t \in [-7, 7]$$

The **4-quarter lag** ($i_{\text{eff},t-4}$) means policy set today does not fully appear in the output gap until four quarters later. The term $-0.35$ is the IS sensitivity: a rate 1 pp above neutral for a full year eventually reduces the output gap by ~1.4 pp.

The FCI drag $\delta_{\text{FCI}} = -({\text{FCI} - 50}) \times 0.025$ acts immediately (no lag), because tighter credit standards hit lending at once.

### Inflation Expectations

$$a = \min\!\left(0.45 + 0.20 \cdot \frac{\min(G, 4)}{4} \cdot \kappa,\ 0.80\right)$$

$$\pi^e_t = (1 - a)\,\pi_{t-1} + a\,\pi^*$$

### Phillips Curve (Inflation)

$$\pi_t = \pi^e_t + 0.40\,\tilde{y}_t - 0.10\,(i_{\text{eff},t} - r^*) + \varepsilon_{\pi}^{\text{shock}} + \eta_{\pi}$$

$$\eta_{\pi} \sim \mathcal{N}(0,\, 0.15^2), \qquad \pi_t \in [-2, 20]$$

- The **0.40** coefficient is the slope of the Phillips curve: a 1 pp positive output gap raises inflation by 0.4 pp.
- The **−0.10** term is a direct expectations channel: a rate above neutral slightly dampens inflation beyond the output-gap effect.

### Okun's Law (Unemployment)

$$u_t = 0.70\,u_{t-1} + 0.30\,\bigl(u^* - 0.50\,\tilde{y}_t\bigr) + \delta_{\text{FCI,u}} + \varepsilon_{u}^{\text{shock}} + \eta_u$$

$$\eta_u \sim \mathcal{N}(0,\, 0.10^2), \qquad u_t \in [1, 25]$$

The Okun coefficient **0.5** means a 1 pp negative output gap raises unemployment by 0.5 pp above NAIRU. The **0.70 persistence** term captures that unemployment is sticky — workers are not immediately rehired when growth rebounds.

### GDP Growth

$$g_t = g^* + 2.0\,(\tilde{y}_t - \tilde{y}_{t-1}) + \eta_g$$

$$\eta_g \sim \mathcal{N}(0,\, 0.20^2), \qquad g_t \in [-10, 10]$$

GDP growth is approximated from the change in the output gap around the 2 % potential growth rate.

---

## Scoring

At the end of the simulation (and displayed each quarter) your performance is graded across three dimensions.

### Inflation Score

$$S_\pi = \max\!\bigl(0,\ 100 - 25\,|\pi - \pi^*|\bigr)$$

Loses 25 points per 1 pp of inflation deviation. Score 100 requires $|\pi - 2\%| < 0.04$ pp; drops to 0 at 4 pp off target.

### Employment Score

$$S_u = \max\!\bigl(0,\ 100 - 20\,\max(0,\, u - u^*)\bigr)$$

Loses 20 points per 1 pp above NAIRU. Unemployment at or below NAIRU scores 100. No bonus for unemployment below NAIRU (over-heating risk).

### Stability Score

$$S_{\text{stab}} = \max\!\left(0,\ 100 - 20 \cdot \frac{1}{5}\sum_{k=0}^{4}|\pi_{t-k} - \pi^*|\right)$$

Average absolute inflation deviation over the last 5 quarters. Rewards consistent control rather than luck on a single quarter.

### Overall Score & Grade

$$S_{\text{overall}} = \frac{S_\pi + S_u + S_{\text{stab}}}{3}$$

| Grade | Score | Title |
|---|---|---|
| A+ | ≥ 93 | Central Banker of the Century |
| A | ≥ 83 | Exceptional Monetary Steward |
| B | ≥ 73 | Competent Policymaker |
| C | ≥ 60 | Mixed Track Record |
| D | ≥ 50 | Policy Missteps |
| F | < 50 | Economic Mismanagement |

---

## Random Shocks

Each quarter there is a **15 % probability** of a random exogenous shock. These are drawn uniformly from 12 catalogued events:

| Shock | Δπ (pp) | Δu (pp) | Δỹ (pp) |
|---|---|---|---|
| Oil Price Surge | +1.0 | +0.3 | −0.5 |
| Oil Price Collapse | −0.8 | +0.1 | +0.4 |
| Tech Boom | −0.3 | −0.7 | +1.2 |
| Financial Crisis | −0.1 | +2.0 | −2.0 |
| Supply Chain Disruption | +1.2 | +0.4 | −0.6 |
| Pandemic Shock | +0.5 | +2.5 | −2.5 |
| Strong Consumer Demand | +0.6 | −0.5 | +0.8 |
| Trade War Escalation | +0.7 | +0.5 | −0.6 |
| Housing Market Boom | +0.4 | −0.3 | +0.5 |
| Bank Failure Contagion | −0.2 | +1.0 | −1.0 |
| Commodity Price Drop | −0.7 | +0.1 | +0.2 |
| Wage Growth Surge | +0.5 | −0.4 | +0.3 |

Shocks apply directly to the current quarter's equations as additive impulses — they do not persist beyond the quarter in which they hit (though their effect on $\tilde{y}$ and $\pi$ feeds forward through the model's own persistence terms).

---

## Model Constants

| Constant | Symbol | Value | Meaning |
|---|---|---|---|
| Inflation target | $\pi^*$ | 2.0 % | Dual mandate price stability goal |
| NAIRU | $u^*$ | 4.5 % | Non-accelerating inflation rate of unemployment |
| Neutral rate | $r^*$ | 2.5 % | Long-run equilibrium policy rate |
| Potential growth | $g^*$ | 2.0 % | Trend real GDP growth |
| Policy lag | — | 4 quarters | Quarters until rate fully transmits to output |
| Max QE reduction | — | 3.0 pp | Effective rate floor shift at QE = 100 |
| IS sensitivity | — | 0.35 | Rate gap → output gap per quarter |
| Output gap persistence | — | 0.70 | Quarter-to-quarter autocorrelation of ỹ |
| Unemployment persistence | — | 0.70 | Quarter-to-quarter autocorrelation of u |
| Phillips slope | — | 0.40 | Output gap → inflation pass-through |
| Okun coefficient | — | 0.50 | Output gap → unemployment deviation |

---

## Strategy Tips

**Stagflation (high inflation + high unemployment):** Raise the rate modestly — not aggressively — because a large hike will worsen unemployment further. Use forward guidance to anchor expectations, which can lower inflation without sacrificing employment.

**Zero lower bound trap (rate at 0 %, still deflating):** Deploy QE. Set QE to 60–80 and use 4–8 quarters of guidance to prevent expectations from de-anchoring. Avoid raising the rate while guidance is active.

**Credit boom (FCI very loose, output gap positive):** Tighten FCI to 65–75 before raising the rate. This slows lending growth without the full employment cost of a rate hike, and reduces the risk of a hard landing.

**Shock response:** The first quarter after a large adverse shock (e.g. Pandemic −2.5 pp output gap) do not panic-cut. Remember the 4-quarter lag — cuts made now won't land for a year. Announce forward guidance immediately to stabilise expectations, then cut the rate steadily over 2–3 quarters.
