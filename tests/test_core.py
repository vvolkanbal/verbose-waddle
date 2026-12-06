import math

import numpy as np
import pandas as pd
import pytest

from bist import backtest, fundamental, strategies, technical
from bist.config import Settings
from bist.data import isyatirim, universe


# ------------------------------------------------------------------ evren
SAMPLE_CSV = (
    "BILESEN KODU;BULTEN_ADI;ENDEKS KODU;ENDEKS ADI;ENDEKS INGILIZCE ADI;TARIH(GG/AA/YYYY)\n"
    "CONSTITUENT CODE;CONSTITUENT NAME;INDEX CODE;INDEX NAME IN TURKISH;INDEX NAME IN ENGLISH;DATE(DD/MM/YYYY)\n"
    "AKBNK.E;AKBANK;XU100;BIST 100;BIST 100;07/12/2026\n"
    "KCHOL.E;KOC HOLDING;XU100;BIST 100;BIST 100;07/12/2026\n"
    "THYAO.E;TURK HAVA YOLLARI;XU100;BIST 100;BIST 100;07/12/2026\n"
    "AKBNK.E;AKBANK;XBANK;BIST BANKA;BIST BANKS;07/12/2026\n"
    "KCHOL.E;KOC HOLDING;XHOLD;BIST HOLDING;BIST HOLDING;07/12/2026\n"
    "XXXXX.E;BASKA;XBANK;BIST BANKA;BIST BANKS;07/12/2026\n"
)


def test_universe_parse_and_groups():
    m = universe.parse_index_csv(SAMPLE_CSV)
    assert set(m["code"]) == {"AKBNK", "KCHOL", "THYAO", "XXXXX"}
    u = universe.build_universe(m)
    g = u.set_index("code")["group"].to_dict()
    assert g == {"AKBNK": "finans", "KCHOL": "holding_gyo", "THYAO": "sanayi"}


def test_sector_table_parse():
    page = ('<table id="summaryBasicData"><tr><td><a href="x">THYAO</a></td><td>Türk Hava Yolları</td>'
            '<td>Havayolları ve Hizm.</td><td>317,25</td></tr></table>')
    t = universe.parse_sector_table(page)
    assert t.iloc[0].to_dict() == {"code": "THYAO", "company": "Türk Hava Yolları",
                                   "sector": "Havayolları ve Hizm."}


def test_quarter_list():
    q = isyatirim.quarter_list(2025, end=pd.Timestamp("2026-05-01").date())
    assert q == [202503, 202506, 202509, 202512, 202603]


# ------------------------------------------------------------------ teknik
def test_indicators_basic():
    c = pd.Series(np.arange(1, 61, dtype=float))
    assert technical.sma(c, 5).iloc[-1] == pytest.approx(58.0)
    assert technical.rsi(c, 14).iloc[-1] == pytest.approx(100.0)
    h, lo = c + 1, c - 1
    a = technical.atr(h, lo, c, 14)
    assert a.iloc[-1] == pytest.approx(2.0)
    x = technical.adx(h, lo, c, 14).dropna()
    assert ((x >= 0) & (x <= 100)).all()


def test_rsi_range_random():
    rng = np.random.default_rng(0)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 500))))
    r = technical.rsi(c).dropna()
    assert r.between(0, 100).all()


def test_breakout_signal_first_day_only():
    n = 120
    close = pd.Series(100.0, index=pd.bdate_range("2024-01-01", periods=n))
    close.iloc[100:] = 120.0
    d = pd.DataFrame({"close": close, "high": close, "low": close, "volume": 1e6})
    d.loc[d.index[100], "volume"] = 5e6
    d = technical.add_indicators(d)
    d["adx14"] = 30.0
    sig = strategies.kirilim(d)
    assert sig.sum() == 1 and sig.iloc[100]


# ------------------------------------------------------------------ temel
def _long(code, group, data):
    rows = []
    for period, items in data.items():
        for item, v in items.items():
            rows.append({"code": code, "period": period, "item": item, "name": item, "value": v, "group": group})
    return pd.DataFrame(rows)


def test_ttm_and_availability():
    s = Settings()
    data = {
        202203: {"3C": 10, "3Z": 1, "1BL": 100, "2O": 50},
        202212: {"3C": 50, "3Z": 5, "1BL": 100, "2O": 50},
        202303: {"3C": 15, "3Z": 2, "1BL": 100, "2O": 50},
    }
    w = fundamental.add_ttm(fundamental.statements_wide(_long("AAA", "XI_29", data)))
    assert w.loc[("AAA", 202303), "revenue_ttm"] == pytest.approx(15 + 50 - 10)
    assert w.loc[("AAA", 202212), "revenue_ttm"] == pytest.approx(50)
    assert w.loc[("AAA", 202303), "net_income_ttm"] == pytest.approx(2 + 5 - 1)
    av = fundamental.availability_date(pd.Series([202303, 202306, 202312]), s)
    assert list(av) == [pd.Timestamp("2023-03-31") + pd.Timedelta(days=s.lag_q1_q3),
                        pd.Timestamp("2023-06-30") + pd.Timedelta(days=s.lag_q2),
                        pd.Timestamp("2023-12-31") + pd.Timedelta(days=s.lag_annual)]


def test_daily_panel_no_lookahead():
    s = Settings(lag_q1_q3=60, lag_q2=60, lag_annual=60, restated_annual_from=0)
    data = {p: {"3C": 100.0 * (p % 100) / 12, "3Z": 10.0 * (p % 100) / 12, "1BL": 1000, "2O": 500,
                "1A": 300, "2A": 200, "3D": 30.0 * (p % 100) / 12}
            for p in (202203, 202206, 202209, 202212, 202303)}
    long = _long("AAA", "XI_29", data)
    idx = pd.bdate_range("2022-01-01", "2023-12-31")
    daily = {"AAA": pd.DataFrame({"close": 10.0, "mcap": 1000.0, "usdtry": 20.0}, index=idx.rename("date"))}
    uni = pd.DataFrame({"code": ["AAA"], "group": ["sanayi"], "company": ["A"], "sector": ["X"]})
    fund = fundamental.build_fundamentals(long, daily, s)
    p = fundamental.daily_panel(fund, daily, uni, s).set_index("date")
    # 2022/12 yıllık tablosu 2023-03-01'de (31 Aralık + 60 gün) kullanılabilir olur
    assert p.loc["2023-02-28", "period"] == 202209
    assert p.loc["2023-03-01", "period"] == 202212
    assert p.loc["2023-03-01", "pe"] == pytest.approx(1000 / 10)
    assert np.isnan(p.loc["2022-03-01", "pe"])  # henüz hiçbir tablo açıklanmamış


def test_cheapness_rank_within_group():
    s = Settings()
    p = pd.DataFrame({
        "date": pd.Timestamp("2024-01-02"), "code": ["A", "B", "C", "D"],
        "group": ["sanayi", "sanayi", "sanayi", "finans"],
        "pe": [5.0, 10.0, 20.0, 3.0], "pb": [1.0, 2.0, 3.0, 0.5],
        "ev_ebitda": np.nan, "ev_sales": np.nan, "quality": 100.0, "net_income_ttm": 1.0,
    })
    out = fundamental.add_scores(p, s).set_index("code")
    assert out.loc["A", "value_score"] == pytest.approx(100)
    assert out.loc["C", "value_score"] == pytest.approx(0)
    assert out.loc["D", "value_score"] == pytest.approx(50)  # grubunda tek hisse


# ------------------------------------------------------------------ backtest
def _frame(close, high=None, low=None, vwap=None, atr=1.0):
    idx = pd.bdate_range("2024-01-01", periods=len(close))
    close = np.asarray(close, float)
    d = pd.DataFrame({
        "close": close,
        "high": np.asarray(high if high is not None else close + 0.5, float),
        "low": np.asarray(low if low is not None else close - 0.5, float),
        "vwap": np.asarray(vwap if vwap is not None else close, float),
        "atr14": atr,
    }, index=idx)
    return d


def test_trade_hits_stop_with_costs():
    s = Settings(stop_atr=2, trail_atr=0, target_atr=0, commission=0.001, slippage=0.0)
    d = _frame([100, 100, 100, 99, 97], low=[99.5, 99.5, 99.5, 98.5, 96])
    r = backtest.simulate_trade(d, 0, s)
    assert r["entry"] == 100 and r["stop0"] == 98
    assert r["reason"] == "stop" and r["exit_date"] == d.index[4]
    assert r["exit_px"] == pytest.approx(97)  # AOF (97) stopun altında: boşluklu düşüş
    assert r["ret"] == pytest.approx(97 * 0.999 / (100 * 1.001) - 1)


def test_trade_hits_target():
    s = Settings(stop_atr=2, trail_atr=0, target_atr=4, commission=0, slippage=0)
    d = _frame([100, 100, 102, 104.2], high=[100.5, 100.5, 102.5, 104.6])
    r = backtest.simulate_trade(d, 0, s)
    assert r["reason"] == "hedef" and r["exit_px"] == pytest.approx(104)
    assert r["r_multiple"] == pytest.approx(2.0)


def test_trade_time_exit_and_open():
    s = Settings(stop_atr=5, trail_atr=0, target_atr=0, max_hold_days=3, commission=0, slippage=0)
    d = _frame([100, 100, 101, 102, 103, 104])
    r = backtest.simulate_trade(d, 0, s)
    assert r["reason"] == "sure" and r["days"] == 3 and r["exit_px"] == 102
    s2 = Settings(stop_atr=5, trail_atr=0, target_atr=0, max_hold_days=50, commission=0, slippage=0)
    assert backtest.simulate_trade(d, 0, s2)["status"] == "acik"
    assert backtest.simulate_trade(d, 5, s2)["status"] == "bekliyor"


def test_trailing_stop():
    s = Settings(stop_atr=2, trail_atr=3, target_atr=0, commission=0, slippage=0)
    close = [100, 100, 105, 110, 108, 106.5]
    low = [99.5, 99.5, 104.5, 109.5, 107.5, 106.5]
    vwap = close[:-1] + [107.5]  # gün içi ortalama stopun üstünde: çıkış stoptan
    r = backtest.simulate_trade(_frame(close, low=low, vwap=vwap), 0, s)
    assert r["reason"] == "iz_stop" and r["exit_px"] == pytest.approx(107)


def test_limit_up_locked_entry_skipped():
    s = Settings()
    d = _frame([100, 110, 111], high=[100.5, 110, 111.5], low=[99.5, 110, 110.5])
    assert backtest.simulate_trade(d, 0, s) is None


def test_portfolio_accounting():
    s = Settings(capital=10_000, risk_per_trade=0.01, max_weight=0.5, max_positions=2,
                 commission=0, slippage=0, backtest_start="2024-01-01")
    idx = pd.bdate_range("2024-01-01", periods=5)
    closes = pd.DataFrame({"A": [10, 10, 11, 12, 12]}, index=idx, dtype=float)
    trades = pd.DataFrame([{
        "code": "A", "strategy": "x", "status": "kapali", "signal_date": idx[0], "entry_date": idx[1],
        "entry": 10.0, "stop0": 9.0, "target": np.nan, "exit_date": idx[3], "exit_px": 12.0,
        "reason": "hedef", "days": 3, "mark_px": 12.0, "ret": 0.2, "r_multiple": 2.0}])
    res = backtest.run_portfolio(trades, closes, s)
    # risk 100 TL / hisse başı risk 1 TL = 100 lot; azami ağırlık 5000 TL / 10 = 500 lot
    assert res["trades"]["lot"].iloc[0] == 100
    assert res["equity"].iloc[-1] == pytest.approx(10_000 + 100 * 2)
    st = backtest.trade_stats(trades)
    assert st["islem"] == 1 and st["isabet_%"] == 100


def test_excess_return_vs_index():
    idx = pd.bdate_range("2024-01-01", periods=5)
    df = pd.DataFrame({"entry_date": [idx[1]], "exit_date": [idx[3]], "ret": [0.10]})
    bench = pd.Series([100, 100, 102, 105, 106], index=idx, dtype=float)
    backtest.add_benchmark(df, bench)
    assert df["xu100_ret"].iloc[0] == pytest.approx(0.05)
    assert df["excess"].iloc[0] == pytest.approx(0.05)


# ------------------------------------------------------------------ kâğıt takip
def test_paper_log_marks_late_signals(tmp_path):
    from bist import paper
    s = Settings(data_dir=str(tmp_path))
    idx = pd.bdate_range("2026-01-01", periods=5)
    t = pd.DataFrame({"signal_date": [idx[1], idx[4]], "code": ["A", "B"], "strategy": "kirilim",
                      "signal_close": [10.0, 20.0], "value_score": [70.0, 80.0]})
    log = paper.update_log(s, t, last_date=idx[4], now="x")
    assert list(log["kayit"]) == ["sonradan", "zamanında"]
    # ikinci çalıştırma eski kaydı değiştirmez
    log2 = paper.update_log(s, t, last_date=idx[4] + pd.Timedelta(days=3), now="y")
    assert len(log2) == 2 and list(log2["ilk_gorulme"]) == ["x", "x"]


def test_paper_state_is_sticky_and_reset_archives(tmp_path):
    from bist import paper
    s = Settings(data_dir=str(tmp_path))
    a = paper.init_state(s, pd.Timestamp("2026-01-05"), 50_000)
    b = paper.init_state(s, pd.Timestamp("2026-03-01"), 99_000)  # form değişse de kayıt korunur
    assert b["baslangic"] == a["baslangic"] == "2026-01-05" and b["sermaye"] == 50_000
    c = paper.init_state(s, pd.Timestamp("2026-03-01"), 99_000, reset=True)
    assert c["baslangic"] == "2026-03-01"
    assert any("arsiv" in p.name for p in (tmp_path / "gunluk").iterdir())


def test_paper_verdict_thresholds():
    from bist import paper
    s = Settings()
    base = pd.Series(np.r_[np.full(50, 2.0), np.full(50, -1.0)])  # ort. R 0.5
    lo, hi = paper.expected_range(base, 30)
    assert lo < 0.5 < hi
    assert paper.verdict(5, 1.0, (lo, hi), 3, 1, s)[0] == "YETERSİZ ÖRNEK"
    assert paper.verdict(25, lo - 0.5, (lo, hi), 0.5, -1, s)[0] == "BEKLENTİNİN ALTINDA"
    assert paper.verdict(25, 0.5, (lo, hi), 1.5, 1, s)[0] == "BACKTEST İLE UYUMLU"
    assert paper.verdict(35, 0.5, (lo, hi), 1.5, 1, s)[0] == "GEÇİŞ ÖLÇÜTLERİ SAĞLANDI"


def test_notebook_cells_compile():
    import json
    import pathlib
    for p in pathlib.Path(__file__).parents[1].joinpath("notebooks").glob("*.ipynb"):
        for c in json.loads(p.read_text(encoding="utf-8"))["cells"]:
            if c["cell_type"] == "code":
                compile("".join(c["source"]), f"{p.name}", "exec")


# ------------------------------------------------------------------ sağlamlık
def test_holm_adjustment():
    from bist import robustness
    p = pd.Series({"a": 0.01, "b": 0.04, "c": 0.03})
    adj = robustness.holm(p)
    assert adj["a"] == pytest.approx(0.03) and adj["c"] == pytest.approx(0.06) and adj["b"] == pytest.approx(0.06)


def _synthetic_ctx(n=600, seed=1):
    from types import SimpleNamespace
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-01", periods=n)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, n)))
    d = pd.DataFrame({"close": close, "high": close * 1.01, "low": close * 0.99, "vwap": close,
                      "volume": 1e6}, index=idx)
    d = technical.add_indicators(d)
    s = Settings(backtest_start="2016-06-01", oos_start="2017-06-01", regime_filter=False)
    sig = pd.DataFrame({"kirilim": False}, index=idx)
    sig.iloc[150::40, 0] = True
    xu = pd.Series(close, index=idx)
    ctx = SimpleNamespace(settings=s, indicators={"AAA": d}, signals={"AAA": sig}, regime=pd.Series(dtype=bool),
                          xu100=xu, last_date=idx[-1])
    trades = backtest.run_trades(ctx.indicators, ctx.signals, s, bench=xu)
    return ctx, trades


def test_random_entry_and_bootstrap_run():
    from bist import robustness
    ctx, trades = _synthetic_ctx()
    r = robustness.random_entry(ctx, trades, cheap=None, sims=20)
    tab = r.tables["Sinyal ve rastgele giriş karşılaştırması"]
    assert len(tab) and tab["p_degeri"].between(0, 1).all()
    b = robustness.bootstrap(ctx, trades, draws=500).tables["Güven aralıkları (%5 - %95)"]
    row = b.iloc[0]
    assert row["ort_R_alt"] <= row["ort_R"] <= row["ort_R_ust"]


def test_changelog_consistent():
    import pathlib
    import bist
    from bist import changelog
    assert changelog.current_version() == bist.__version__
    md = pathlib.Path(__file__).parents[1].joinpath("CHANGELOG.md").read_text(encoding="utf-8")
    assert md == changelog.to_markdown(), "CHANGELOG.md güncel değil: python tools/make_changelog.py"
    assert changelog.levels_table().drop(columns="Tarih (TR)").max().max() <= 4


def test_paper_variants_use_separate_files(tmp_path):
    from bist import paper
    s = Settings(data_dir=str(tmp_path))
    a = paper.init_state(s, pd.Timestamp("2026-01-05"), 1, key="kirilim")
    b = paper.init_state(s, pd.Timestamp("2026-02-05"), 2, key="ucuz_rejim")
    assert a["baslangic"] != b["baslangic"]
    names = {p.name for p in (tmp_path / "gunluk").iterdir()}
    assert names == {"kagit_ayar.json", "kagit_ucuz_rejim_ayar.json"}
    assert set(paper.VARIANTS) >= {"kirilim", "kirilim_hedefsiz", "ucuz_rejim"}
    assert paper.VARIANTS["kirilim_hedefsiz"]["overrides"]["target_atr"] == 0


def test_cheap_regime_strategy_reenters_after_exit():
    ctx, _ = _synthetic_ctx()
    sig = strategies.signals(ctx.indicators["AAA"], ["ucuz_rejim"])
    t = backtest.run_trades(ctx.indicators, {"AAA": sig}, ctx.settings)
    closed = t[t["status"] == "kapali"].reset_index(drop=True)
    assert len(closed) > 3
    # her yeni işlem, öncekinin çıkışından hemen sonraki gün sinyal verir
    idx = ctx.indicators["AAA"].index
    nxt = [idx[idx.get_loc(e) + 1] for e in closed["exit_date"].iloc[:-1]]
    assert list(closed["signal_date"].iloc[1:]) == nxt


# ------------------------------------------------------------------ nakit getirisi
def test_policy_rate_lookup_and_override(tmp_path):
    from bist import rates
    idx = pd.DatetimeIndex(["2023-06-21", "2023-06-22", "2026-10-23"])
    r = rates.policy_rate(idx)
    assert list(r) == [pytest.approx(0.085), pytest.approx(0.15), pytest.approx(0.36)]
    (tmp_path / "ayarlar").mkdir()
    (tmp_path / "ayarlar" / "faiz.csv").write_text("tarih,faiz\n2026-12-10,33\n")
    r2 = rates.policy_rate(pd.DatetimeIndex(["2026-12-11"]), str(tmp_path))
    assert r2.iloc[0] == pytest.approx(0.33)
    assert rates.stale_warning(pd.Timestamp("2027-06-01")) is not None


def test_idle_cash_earns_interest():
    s = Settings(capital=100_000, backtest_start="2024-01-01", cash_yield=True, cash_yield_factor=0.5)
    idx = pd.date_range("2024-01-01", periods=366, freq="D")
    closes = pd.DataFrame({"A": 10.0}, index=idx)
    empty = pd.DataFrame(columns=["code", "status", "signal_date", "entry_date", "entry", "stop0", "exit_date",
                                  "exit_px"])
    rate = pd.Series(0.20, index=idx)
    res = backtest.run_portfolio(empty, closes, s, cash_rate=rate)
    assert res["equity"].iloc[-1] == pytest.approx(100_000 * (1 + 0.10 / 365) ** 365)  # %20 × 0,5 = %10, günlük bileşik
    off = backtest.run_portfolio(empty, closes, s.with_overrides(cash_yield=False), cash_rate=rate)
    assert off["equity"].iloc[-1] == pytest.approx(100_000)


def test_markdown_table_format():
    from bist.otomatik import md_table
    t = md_table(pd.DataFrame({"kod": ["A|B"], "deger": [1234.5], "bos": [np.nan]}))
    assert t.splitlines()[2] == "| A/B | 1.234,50 |  |"
    assert md_table(pd.DataFrame()) == "_Yok._"


# ------------------------------------------------------------------ zamanında evren
def test_point_in_time_membership():
    from bist.data import membership
    idx = pd.bdate_range("2023-01-02", "2024-06-28")
    vol = {"A": 100.0, "B": 50.0, "C": 10.0}
    daily = {c: pd.DataFrame({"volume": v, "mcap": v}, index=idx) for c, v in vol.items()}
    # B 2024'te likiditesini kaybeder
    daily["B"].loc["2023-10-01":, "volume"] = 1.0
    mem = membership.estimate_membership(daily, current=["A", "C"], start="2024-01-01", size=2,
                                         lookback=20, min_history=20, pool=2)
    q1 = set(mem.loc[mem["date"] == pd.Timestamp("2024-01-01"), "code"])
    assert q1 == {"A", "C"}  # B likidite havuzuna giremez (piyasa değeri C'den büyük olsa da)
    last = mem[mem["date"] == mem["date"].max()]
    assert set(last["code"]) == {"A", "C"} and (last["source"] == "resmi").all()
    m = membership.daily_mask(mem, "C", pd.DatetimeIndex(["2023-12-29", "2024-01-02", "2024-05-02"]))
    assert list(m) == [False, True, True]


def test_membership_uses_only_past_data():
    from bist.data import membership
    idx = pd.bdate_range("2023-01-02", "2024-03-29")
    daily = {"A": pd.DataFrame({"volume": 10.0, "mcap": 10.0}, index=idx),
             "B": pd.DataFrame({"volume": 5.0, "mcap": 5.0}, index=idx)}
    daily["B"].loc["2024-01-01":, ["volume", "mcap"]] = 1000.0  # çeyrek başından sonra artış görülmemeli
    mem = membership.estimate_membership(daily, current=[], start="2024-01-01", size=1, lookback=20, min_history=20)
    assert set(mem.loc[mem["date"] == pd.Timestamp("2024-01-01"), "code"]) == {"A"}


def test_preregistered_variants_and_quality_filter():
    from bist import paper
    from types import SimpleNamespace
    from bist.pipeline import cheap_map
    assert paper.VARIANTS["kirilim_kalite"]["min_quality"] == 70
    assert "ucuz_trend" in strategies.STRATEGIES
    p = pd.DataFrame({"date": pd.to_datetime(["2024-01-02"] * 2), "code": ["A", "B"],
                      "is_cheap": [True, True], "quality": [80.0, 60.0]})
    m = cheap_map(SimpleNamespace(panel=p), min_quality=70)
    assert bool(m["A"].iloc[0]) and not bool(m["B"].iloc[0])


# ------------------------------------------------------------------ denetim düzeltmeleri (0.9.0)
def test_same_day_exit_is_closed():
    """Giriş günü stop olan işlem portföyden çıkmalı (eskiden sonsuza kadar açık kalıyordu)."""
    s = Settings(capital=100_000, backtest_start="2024-01-01", cash_yield=False, commission=0.0, slippage=0.0,
                 risk_per_trade=0.01, max_weight=0.2)
    idx = pd.bdate_range("2024-01-01", periods=5)
    closes = pd.DataFrame({"X": [10, 10, 10, 20, 40]}, index=idx, dtype=float)
    tr = pd.DataFrame([{"code": "X", "status": "kapali", "signal_date": idx[0], "entry_date": idx[1],
                        "entry": 10.0, "stop0": 9.0, "exit_date": idx[1], "exit_px": 9.0}])
    res = backtest.run_portfolio(tr, closes, s)
    assert res["open_positions"] == {}
    lot = res["trades"]["lot"].iloc[0]
    assert res["equity"].iloc[-1] == pytest.approx(100_000 - lot * 1.0)


def test_adjustment_change_detected():
    from bist.data.update import adjustment_changed
    idx = pd.bdate_range("2026-07-20", periods=10)
    old = pd.DataFrame({"close": np.linspace(100, 109, 10)}, index=idx)
    same = old.iloc[3:].copy()
    assert not adjustment_changed(old, same)
    adj = same * 0.6  # arada bedelsiz: kaynak tüm geçmişi yeniden düzeltmiş
    assert adjustment_changed(old, adj)
    tiny = pd.DataFrame({"close": [0.0305, 0.0306]}, index=idx[:2])
    assert not adjustment_changed(pd.concat([tiny, old.iloc[2:]]), pd.DataFrame({"close": [0.0306, 0.0306]}, index=idx[:2]).pipe(lambda d: pd.concat([d, old.iloc[2:]])))


def test_non_trading_rows_dropped():
    from bist.pipeline import drop_non_trading
    idx = pd.bdate_range("2024-01-01", periods=3)
    d = pd.DataFrame({"close": [10, 10, 11], "low": [9.5, 0, 10.5], "high": [10.5, 0, 11.2],
                      "volume": [1e6, 0, 2e6]}, index=idx)
    assert list(drop_non_trading(d).index) == [idx[0], idx[2]]


def test_restated_annual_rows_dropped():
    """TMS 29: 2022+ yıllık satırlar atılır, ara dönem TTM'i YTD × 12/ay olur."""
    s = Settings(lag_q1_q3=60, lag_q2=60, lag_annual=60, restated_annual_from=2022)
    data = {p: {"3C": 100.0 * (p % 100) / 12, "3Z": 10.0 * (p % 100) / 12, "1BL": 1000, "2O": 500,
                "1A": 300, "2A": 200, "3D": 30.0 * (p % 100) / 12}
            for p in (202209, 202212, 202303, 202306)}
    data[202212]["2O"] = 1500  # yeniden düzenlenmiş, şişkin yıllık özkaynak
    idx = pd.bdate_range("2022-01-01", "2023-12-31")
    daily = {"AAA": pd.DataFrame({"close": 10.0, "mcap": 1000.0, "usdtry": 20.0}, index=idx.rename("date"))}
    fund = fundamental.build_fundamentals(_long("AAA", "XI_29", data), daily, s)
    pers = set(fund.index.get_level_values("period"))
    assert 202212 not in pers and 202303 in pers
    assert fund.xs(202303, level="period")["revenue_ttm"].iloc[0] == pytest.approx(25.0 * 4)


def test_seasonal_share_from_clean_years():
    idx = pd.MultiIndex.from_tuples([("A", 202003), ("A", 202012), ("A", 202103), ("A", 202112), ("A", 202403)],
                                    names=["code", "period"])
    w = pd.DataFrame({"revenue": [20.0, 100.0, 22.0, 110.0, 50.0]}, index=idx)
    sh = fundamental.seasonal_share(w, 2022)
    # 2021/3: YTD 22, TTM = 22 + 100 - 20 = 102 -> pay 22/102 (yıl sonu gelirine değil TTM'ye göre)
    assert sh[-1] == pytest.approx(22 / 102)
    assert sh[1] == pytest.approx(1.0)


# ------------------------------------------------------------------ ek göstergeler (0.10.0)
def test_dividend_detection_skips_capital_events():
    from bist import extras
    idx = pd.bdate_range("2025-01-01", periods=400)
    raw = pd.Series(100.0, index=idx)
    k = pd.Series(1.0, index=idx)
    raw.iloc[100:] = 95.0
    k.iloc[:100] = 0.95  # 5 TL nakit temettü (hak kullanım 100. gün)
    raw.iloc[200:] = 47.5
    k.iloc[:200] *= 0.5  # %100 bedelsiz; sermaye bir gün önce değişiyor
    cap = pd.Series(1e9, index=idx)
    cap.iloc[199:] = 2e9
    d = pd.DataFrame({"close_raw": raw, "close": raw * k, "capital": cap})
    ev = extras.dividend_events(d)
    assert list(ev.index) == [idx[100]]
    y = extras.dividend_yield(d)
    assert y.iloc[150] == pytest.approx(5 / 95.0, rel=1e-6)
    assert y.iloc[-1] == pytest.approx(0.0)  # 365 gün geçti


def test_holding_discount_and_peg():
    from bist import extras
    idx = pd.bdate_range("2025-01-01", periods=5)
    mcap = {"H": pd.Series(60.0, index=idx), "A": pd.Series(100.0, index=idx), "B": pd.Series(100.0, index=idx)}
    st = pd.DataFrame({"holding": ["H", "H"], "istirak": ["A", "B"], "pay": [50.0, 50.0]})
    assert extras.holding_discount(mcap, st)["H"].iloc[-1] == pytest.approx(0.4)
    assert "H" not in extras.holding_discount({"H": mcap["H"], "A": mcap["A"]}, st)  # eksik iştirak: hesaplanmaz
    pg = extras.peg(pd.Series([10.0, 10.0, -5.0]), pd.Series([0.20, 0.01, 0.30]))
    assert pg.iloc[0] == pytest.approx(0.5) and np.isnan(pg.iloc[1]) and np.isnan(pg.iloc[2])


def test_balance_identity_check():
    rows = [("A", 202609, "XI_29", k, v) for k, v in {"1BL": 100.0, "2ODB": 100.0, "2O": 60.0, "2ODA": 5.0, "2N": 65.0}.items()]
    rows += [("B", 202609, "XI_29", k, v) for k, v in {"1BL": 100.0, "2ODB": 100.0, "2O": 60.0, "2ODA": 5.0, "2N": 80.0}.items()]
    long = pd.DataFrame(rows, columns=["code", "period", "group", "item", "value"])
    bad = fundamental.identity_check(long)
    assert list(bad["kod"]) == ["B"]


def test_paper_gate_requires_beating_cash():
    from bist.paper import portfolio_gate
    ev = {"status": "GEÇİŞ ÖLÇÜTLERİ SAĞLANDI", "text": ""}
    assert portfolio_gate(ev, {"getiri_%": 10.0, "nakit_ayni_donem_%": 20.0})["status"] == "NAKDİ GEÇEMEDİ"
    assert portfolio_gate(ev, {"getiri_%": 25.0, "nakit_ayni_donem_%": 20.0})["status"] == "GEÇİŞ ÖLÇÜTLERİ SAĞLANDI"
    assert portfolio_gate({"status": "YETERSİZ ÖRNEK"}, {"getiri_%": 1.0, "nakit_ayni_donem_%": 2.0})["status"] == "YETERSİZ ÖRNEK"


def test_pbo_and_deflated_sharpe():
    from bist import robustness
    rng = np.random.default_rng(0)
    noise = rng.normal(0, 0.05, size=(120, 20))  # hiçbir varyantın gerçek üstünlüğü yok
    vals = [robustness.pbo(np.random.default_rng(k).normal(0, 0.05, size=(120, 20)), n_blocks=8)["pbo"]
            for k in range(20)]
    assert 0.35 < np.mean(vals) < 0.65  # gürültüde PBO ~0,5 olmalı
    good = noise.copy()
    good[:, 0] += 0.04  # bir varyant gerçekten iyi
    assert robustness.pbo(good, n_blocks=8)["pbo"] < 0.1
    srs = robustness._sharpe(noise)
    d_noise = robustness.deflated_sharpe(noise[:, int(np.argmax(srs))], srs)
    d_good = robustness.deflated_sharpe(good[:, 0], robustness._sharpe(good))
    assert d_noise["dsr"] < 0.9 and d_good["dsr"] > 0.95


def test_dividend_tax_and_liquidity_limits():
    idx = pd.bdate_range("2024-01-01", periods=60)
    close = pd.Series(100.0, index=idx)
    d = pd.DataFrame({"close": close, "high": close * 1.01, "low": close * 0.99, "vwap": close,
                      "volume": 1e6, "atr14": 2.0, "close_raw": close.copy(), "capital": 1e9})
    # 20. gün 5 TL temettü: düzeltilmiş fiyat öncesinde 0,95 katı
    d.loc[idx[:20], "close"] = 95.0
    d.loc[idx[:20], ["high", "low", "vwap"]] = [95.95, 94.05, 95.0]
    s = Settings(stop_atr=2.0, trail_atr=0.0, target_atr=0.0, max_hold_days=30, commission=0.0, slippage=0.0)
    a = backtest.prepare_arrays(d)
    taxed = backtest.simulate_trade(d, 15, s, a)
    free = backtest.simulate_trade(d, 15, s.with_overrides(dividend_tax=0.0), a)
    assert taxed["div_tax"] == pytest.approx(0.15 * 5.0, rel=1e-3)
    assert taxed["ret"] < free["ret"]
    # likidite: 1 milyon TL günlük hacmin %5'i = 50 bin TL → en fazla 500 lot
    tr = pd.DataFrame([{**free, "code": "X", "strategy": "k"}])
    closes = d[["close"]].rename(columns={"close": "X"})
    st = s.with_overrides(capital=10_000_000, max_weight=1.0, risk_per_trade=1.0, backtest_start="2024-01-01",
                          cash_yield=False, impact_k=0.0)
    res = backtest.run_portfolio(tr, closes, st)
    assert res["trades"]["lot"].iloc[0] <= 0.05 * 1e6 / free["entry"] + 1
    imp = backtest.run_portfolio(tr, closes, st.with_overrides(impact_k=1.0))
    assert imp["impact_paid"] > 0 and imp["equity"].iloc[-1] < res["equity"].iloc[-1]


def test_delisted_trade_closed_at_last_price():
    idx = pd.bdate_range("2024-01-01", periods=80)
    def mk(n):
        c = pd.Series(np.linspace(100, 110, n), index=idx[:n])
        return pd.DataFrame({"close": c, "high": c * 1.005, "low": c * 0.995, "vwap": c, "atr14": 1.0})
    ind = {"GONE": mk(40), "LIVE": mk(80)}
    sig = {k: pd.DataFrame({"k": False}, index=v.index) for k, v in ind.items()}
    sig["GONE"].iloc[30, 0] = True
    s = Settings(stop_atr=5, trail_atr=0, target_atr=0, max_hold_days=100, regime_filter=False,
                 backtest_start="2024-01-01")
    t = backtest.run_trades(ind, sig, s)
    assert t.iloc[0]["status"] == "kapali" and t.iloc[0]["reason"] == "borsadan_cikis"
    assert t.iloc[0]["exit_date"] == idx[39]


def test_bank_pb_gap_regression_residual():
    from bist import extras
    roe = np.array([0.10, 0.15, 0.20, 0.25, 0.30, 0.35])
    pb = np.exp(0.5 + 3 * roe)
    pb[2] *= 0.7  # ROE'sine göre %30 ucuz
    p = pd.DataFrame({"code": list("ABCDEF") + ["X"], "date": pd.Timestamp("2026-01-02"),
                      "roe": list(roe) + [0.2], "pb": list(pb) + [5.0]})
    g = extras.bank_pb_gap(p, set("ABCDEF"))
    assert np.isnan(g.iloc[-1])  # banka değil
    assert g.iloc[2] == g.iloc[:6].min() and g.iloc[2] < -0.2
    assert np.isnan(extras.bank_pb_gap(p.iloc[:5], set("ABCDE"))).all()  # 6'dan az banka


def test_repair_corporate_actions():
    from bist.data.clean import repair_corporate_actions
    idx = pd.bdate_range("2025-01-01", periods=10)
    # ters bölünme 5'e 1, kaynak düzeltmemiş; o gün gerçek getiri -%5
    raw = np.array([4.0] * 5 + [19.0] * 5)
    cap = np.array([5e9] * 5 + [1e9] * 5)
    d = pd.DataFrame({"close": raw, "close_raw": raw, "high": raw, "low": raw, "capital": cap}, index=idx)
    out, ev = repair_corporate_actions(d)
    assert len(ev) == 1 and ev[0]["yontem"].startswith("sermaye")
    assert out["close"].pct_change().iloc[5] == pytest.approx(-0.05)
    assert out["close"].iloc[-1] == 19.0  # son fiyatlar değişmez
    # bedelli artırım: sermaye oranı açıklamıyor -> sıçrama sıfırlanır
    raw2 = np.array([4.0] * 5 + [2.07] * 5)
    cap2 = np.array([3.4e8] * 5 + [9e8] * 5)
    d2 = pd.DataFrame({"close": raw2, "close_raw": raw2, "capital": cap2}, index=idx)
    out2, ev2 = repair_corporate_actions(d2)
    assert ev2[0]["yontem"].startswith("sıçrama") and out2["close"].pct_change().iloc[5] == pytest.approx(0)
    # sermaye değişmeden büyük hareket: dokunulmaz
    d3 = d2.assign(capital=1e9)
    out3, ev3 = repair_corporate_actions(d3)
    assert ev3 == [] and out3["close"].iloc[0] == 4.0


def test_crosscheck_compare_and_failure(tmp_path):
    from datetime import date
    from bist.data import crosscheck
    idx = pd.bdate_range("2026-11-02", periods=20)
    own = pd.Series(100.0, index=idx)
    other = own.copy()
    other.iloc[5] = 103.0
    assert crosscheck.compare(own, other) == {"gun": 20, "fark_gun": 1, "en_buyuk_fark_%": pytest.approx(2.91, abs=0.01)}
    s = crosscheck.sample_codes(["THYAO", "A", "B", "C"], date(2026, 12, 7), n=5)
    assert s[0] == "THYAO" and len(s) == 4

    class Down:
        def get_json(self, *a, **k):
            raise RuntimeError("HTTP 429")
    daily = {"THYAO": pd.DataFrame({"close": own, "close_raw": own})}
    res, warn = crosscheck.run(daily, ["THYAO"], str(tmp_path / "x.csv"), fetcher=Down(), today=date(2026, 12, 7))
    assert res is None and "yapılamadı" in warn


def test_ppk_warning(tmp_path):
    from bist import rates
    assert rates.ppk_warning(pd.Timestamp("2026-12-06"), str(tmp_path)) is None
    assert rates.ppk_warning(pd.Timestamp("2026-12-10"), str(tmp_path)) is None  # karar günü
    w = rates.ppk_warning(pd.Timestamp("2026-12-11"), str(tmp_path))
    assert w and "2026-12-10" in w
    (tmp_path / "ayarlar").mkdir()
    (tmp_path / "ayarlar" / "faiz.csv").write_text("tarih,faiz\n2026-12-10,36\n")
    assert rates.ppk_warning(pd.Timestamp("2026-12-11"), str(tmp_path)) is None
    assert rates.next_ppk(pd.Timestamp("2026-12-11")) == pd.Timestamp("2027-01-21")


def test_health_line_status():
    from types import SimpleNamespace as NS
    from bist import otomatik
    from bist.config import Settings
    ctx = NS(last_date=pd.Timestamp("2026-12-04"), warnings=[], settings=Settings(data_dir="/nonexistent"),
             current_codes={"A"}, crosscheck=None)
    h = otomatik.health_line(ctx, None, today=pd.Timestamp("2026-12-07"))
    assert "Sağlık: TAMAM" in h and "sonraki PPK 2026-12-10" in h
    ctx.last_date = pd.Timestamp("2026-12-10")
    h = otomatik.health_line(ctx, None, today=pd.Timestamp("2026-12-11"))
    assert "DİKKAT" in h and "PPK kararı eksik" in h
    h = otomatik.health_line(ctx, None, today=pd.Timestamp("2026-12-18"))
    assert "SORUN" in h  # 6 iş günü eski veri


# ------------------------------------------------------------------ otomatik güncellemeler (0.17.0)
def test_tcmb_parse_and_validate():
    from bist import rates
    from bist.data import tcmb
    known = rates.rate_table()
    k = known[known.index >= "2018-07-01"]
    rows = "".join(f"<tr><td>{(d + pd.Timedelta(days=1)).strftime('%d.%m.%y')}</td><td>-</td>"
                   f"<td>{str(r).replace('.', ',')}</td></tr>" for d, r in k.items())
    page = f"<table><tr><th>Tarih</th><th>Borç Alma</th><th>Borç Verme</th></tr>{rows}" \
           "<tr><td>11.12.26</td><td>-</td><td>35,00</td></tr></table>"
    parsed = tcmb.parse_rate_table(page)
    ok, msg = tcmb.validate(parsed, known)
    assert ok, msg
    new = tcmb.new_decisions(parsed, known)
    assert list(new.index) == [pd.Timestamp("2026-12-11")] and new.iloc[0] == 35.0
    bad = tcmb.parse_rate_table(page.replace("35,00", "x").replace(",", "9"))
    assert not tcmb.validate(bad, known)[0]  # biçim bozulursa veri kullanılmaz


def test_tcmb_refresh_writes_and_confirms(tmp_path):
    from bist import rates
    from bist.data import tcmb
    k = rates.rate_table()
    k = k[k.index >= "2018-07-01"]
    page = "<table>" + "".join(f"<tr><td>{d.strftime('%d.%m.%Y')}</td><td>{r}</td></tr>" for d, r in k.items()) \
           + "<tr><td>10.12.2026</td><td>35</td></tr></table>"

    class F:
        def get(self, url):
            return type("R", (), {"text": page})()
    st = tcmb.refresh(str(tmp_path), fetcher=F(), today=pd.Timestamp("2026-12-11"))
    assert st["basarili"] and st["yeni_karar"] == 1
    assert rates.rate_table(str(tmp_path)).iloc[-1] == 35.0
    assert rates.ppk_warning(pd.Timestamp("2026-12-11"), str(tmp_path)) is None


def test_ppk_confirmed_without_change(tmp_path):
    from bist import rates
    # faiz değişmedi: tabloya satır yok ama toplantıdan sonra TCMB'den teyit edildi -> uyarı yok
    assert rates.ppk_warning(pd.Timestamp("2026-12-12"), str(tmp_path)) is not None
    assert rates.ppk_warning(pd.Timestamp("2026-12-12"), str(tmp_path), pd.Timestamp("2026-12-11")) is None


def test_expected_session():
    from bist import auto
    assert auto.expected_session(pd.Timestamp("2026-12-08 05:50")) == pd.Timestamp("2026-12-07")  # Salı -> Pazartesi
    assert auto.expected_session(pd.Timestamp("2026-12-07 05:50")) == pd.Timestamp("2026-12-04")  # Pazartesi -> Cuma
    assert auto.expected_session(pd.Timestamp("2026-10-30 05:50")) == pd.Timestamp("2026-10-28")  # 29 Ekim tatil


def test_implied_stake_and_delisted_detection(tmp_path):
    from bist import extras
    from bist.data import membership
    rows = [("Diğer", 34.65), ("Koç Finansal Hizmetler Aş", 40.95), ("Koç Holding Anonim Şirketi", 20.22)]
    assert extras.implied_stake("KCHOL", rows) == pytest.approx(61.17)
    assert extras.implied_stake("SAHOL", rows) is None
    page = "var OrtaklikYapisidata = [{name: 'Diğer',y: 35.18},{name: 'Koç Holding Anonim Şirketi',y: 39.32}];"
    assert extras.parse_shareholders(page)[1] == ("Koç Holding Anonim Şirketi", 39.32)
    prev = pd.DataFrame({"code": ["A", "B", "SODA"], "name": ["A", "B", "S"], "company": ["A", "B", "S"],
                         "sector": ["x"] * 3, "group": ["sanayi"] * 3})
    new = prev[prev["code"] == "A"]
    added = membership.detect_delisted(prev, new, {"B": pd.Timestamp("2026-12-01")}, str(tmp_path),
                                       pd.Timestamp("2026-12-07"))
    assert added == ["B"]  # SODA zaten yerleşik listede
    dl = membership.delisted_frame(str(tmp_path))
    assert dl.loc[dl["code"] == "B", "last_date"].iloc[0] == pd.Timestamp("2026-12-01") and dl["auto"].sum() == 1
    membership.detect_delisted(new, prev, {}, str(tmp_path), pd.Timestamp("2026-12-08"))  # listeye geri döndü
    assert membership.delisted_frame(str(tmp_path))["auto"].sum() == 0
