"""Grafik ve özet tablo yardımcıları."""

from __future__ import annotations

import pandas as pd


def plot_equity(eq: pd.Series, bench: pd.Series | None = None, usd: pd.Series | None = None,
                title: str = "Portföy değeri (başlangıç = 100)", cash: pd.Series | None = None):
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2 if usd is not None else 1, 1, figsize=(11, 7 if usd is not None else 4),
                             sharex=True, squeeze=False)
    ax = axes[0, 0]
    (100 * eq / eq.iloc[0]).plot(ax=ax, label="Strateji (temel filtreli)", lw=1.6)
    if bench is not None:
        b = bench.reindex(eq.index).ffill()
        (100 * b / b.iloc[0]).plot(ax=ax, label="XU100", lw=1.2, alpha=0.8)
    if cash is not None:
        c = cash.reindex(eq.index).ffill()
        (100 * c / c.iloc[0]).plot(ax=ax, label="Nakit (faiz)", lw=1.0, ls="--", color="gray")
    ax.set_title(title + " — TL")
    ax.set_yscale("log")
    ax.legend()
    ax.grid(alpha=0.3)
    if usd is not None:
        ax2 = axes[1, 0]
        u = usd.reindex(eq.index).ffill()
        e = eq / u
        (100 * e / e.iloc[0]).plot(ax=ax2, label="Strateji", lw=1.6)
        if bench is not None:
            bu = bench.reindex(eq.index).ffill() / u
            (100 * bu / bu.iloc[0]).plot(ax=ax2, label="XU100", lw=1.2, alpha=0.8)
        ax2.set_title("USD bazında")
        ax2.legend()
        ax2.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def _year_end(x: pd.Series) -> pd.Series:
    try:
        return x.resample("YE").last()
    except ValueError:  # pandas < 2.2
        return x.resample("A").last()


def yearly_returns(eq: pd.Series, bench: pd.Series | None = None) -> pd.DataFrame:
    y = _year_end(eq)
    out = pd.DataFrame({"Strateji_%": 100 * y.pct_change()})
    out.iloc[0, 0] = 100 * (y.iloc[0] / eq.iloc[0] - 1)
    if bench is not None:
        b = bench.reindex(eq.index).ffill()
        by = _year_end(b)
        out["XU100_%"] = 100 * by.pct_change()
        out.iloc[0, 1] = 100 * (by.iloc[0] / b.iloc[0] - 1)
    out.index = out.index.year
    return out.round(1)


def pretty(df: pd.DataFrame, digits: int = 2) -> pd.DataFrame:
    return df.round(digits)
