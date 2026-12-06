"""Rapor panosu: kâğıt portföylerin ve backtest portföyünün değer grafikleri (PNG).

Grafikler GitHub'da RAPOR.md içinde görünür. Renkler sabit sırayla atanır (portföy kimliği
renk değişmez); XU100 ve nakit gri, kesik/noktalı çizgidir.
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def _style(ax, title: str, ylabel: str):
    ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=10)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _end_label(ax, s: pd.Series, text: str, color: str):
    s = s.dropna()
    if len(s):
        ax.annotate(text, (s.index[-1], s.iloc[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8, color=TEXT,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=color, lw=1))


def _index(s: pd.Series) -> pd.Series:
    s = s.dropna()
    return s / s.iloc[0] * 100 if len(s) else s


def _cash_index(dates, ctx) -> pd.Series | None:
    from bist import rates
    if ctx.cash_rate is None or not len(dates):
        return None
    g = rates.cash_growth(pd.DatetimeIndex(dates), ctx.cash_rate, ctx.settings.cash_yield_factor)
    return pd.Series(np.cumprod(g) * 100, index=dates)


def paper_chart(ctx, papers: list, path: str) -> str | None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    curves = [(r.label, _index(r.equity)) for r in papers if r.equity is not None and len(r.equity.dropna()) >= 2]
    if not curves:
        return None
    start = min(c.index[0] for _, c in curves)
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=110)
    for i, (label, c) in enumerate(curves):
        col = SERIES[i % len(SERIES)]
        ax.plot(c.index, c.to_numpy(), color=col, lw=2, label=label)
    xu = _index(ctx.xu100[ctx.xu100.index >= start])
    ax.plot(xu.index, xu.to_numpy(), color=MUTED, lw=1.5, ls="--", label="XU100")
    cash = _cash_index(xu.index, ctx)
    if cash is not None:
        ax.plot(cash.index, cash.to_numpy(), color=MUTED, lw=1.5, ls=":", label="Nakit")
    ax.axhline(100, color=GRID, lw=1)
    _style(ax, f"Kâğıt portföyler — değer (başlangıç = 100, {start.date()})", "endeks")
    ax.legend(loc="upper left", fontsize=8, frameon=False, ncol=4)
    fig.autofmt_xdate()
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def backtest_chart(ctx, bt, path: str) -> str | None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    eq = bt.portfolio.get("equity") if bt is not None and bt.portfolio else None
    if eq is None or len(eq) < 2:
        return None
    eq = _index(eq)
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=110)
    ax.plot(eq.index, eq.to_numpy(), color=SERIES[0], lw=2, label="Strateji portföyü")
    _end_label(ax, eq, f"{eq.iloc[-1]:.0f}", SERIES[0])
    xu = _index(ctx.xu100.reindex(eq.index).ffill())
    ax.plot(xu.index, xu.to_numpy(), color=MUTED, lw=1.5, ls="--", label="XU100")
    _end_label(ax, xu, f"{xu.iloc[-1]:.0f}", MUTED)
    cash = _cash_index(eq.index, ctx)
    if cash is not None:
        ax.plot(cash.index, cash.to_numpy(), color=MUTED, lw=1.5, ls=":", label="Nakit (politika faizinin %85'i)")
        _end_label(ax, cash, f"{cash.iloc[-1]:.0f}", MUTED)
    ax.set_yscale("log")
    from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter
    ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5)))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
    ax.yaxis.set_minor_formatter(NullFormatter())
    _style(ax, f"Backtest portföyü — TL değer (başlangıç = 100, logaritmik)", "endeks")
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path
