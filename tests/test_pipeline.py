"""End-to-end run of analyse_one with all network calls mocked. Also writes the DEMO page data."""
import json

from src import ai, config, data, nse, run
from tests.test_core import INFO, fake_fin, make_box_series

DEMO_ANSWERS = {
    "q1": "DEMO: Sells grey cement (82% of revenue) and ready-mix concrete (18%) to builders and dealers in 4 states.",
    "q2": "DEMO: Moat is low-cost limestone next to its plants; it raised prices 3 times in 2 years with volumes still up 9%.",
    "q3": "DEMO: Industry demand UNVERIFIED: ~7% a year to 2031 on housing and roads.",
    "q4": "Revenue grew 14.1% a year and rose every year; EPS grew 21.3% a year. Consistent.",
    "q5": "ROIC 20.8% vs ~12% cost of capital. Every ₹100 invested earns ₹8 more than it costs.",
    "q6": "Net cash of ₹110 cr; debt is just 0.3x one year of EBITDA. Very safe.",
    "q7": "86% of profit became real free cash over 5 years. Good, capex is eating some of it.",
    "q8": "Promoters own 55% with 0% pledged. Aligned.",
    "q9": "Of ₹1,300 cr operating cash: 31% reinvested, 16% dividends, 13% to repay debt. Sensible.",
    "q10": "P/E 25.7 vs 22.4 five-year median — slightly rich. #1 bear risk: a price war if new capacity floods the region.",
    "unit_economics": [
        {"metric": "Cost per tonne", "value": "₹4,310/t", "plain": "DEMO: It costs them ₹4,310 to make one tonne of cement and they sell it for ₹5,450.", "source": "investor presentation"},
        {"metric": "EBITDA per tonne", "value": "₹1,140/t", "plain": "DEMO: They keep ₹1,140 per tonne before interest, tax and wear & tear.", "source": "computed"},
        {"metric": "RMC cost per m³", "value": "UNVERIFIED: ₹4,900/m³", "plain": "DEMO: Ready-mix costs roughly ₹4,900 per cubic metre to deliver.", "source": "UNVERIFIED"},
    ],
    "industry_metric": "cost per tonne (₹/t), EBITDA per tonne",
    "bull": "DEMO: Low-cost producer with net cash, compounding EPS 20%+ while expanding capacity.",
    "bear": "DEMO: New capacity in the region could cut prices; trading above its own average P/E.",
    "verdict": "DEMO: Quality business at a fair-to-full price — buy only on a box breakout. BUY-WATCH",
    "peer_note": "DEMO: ₹200/t cheaper to produce than the peer average.",
    "flags": [],
}


def test_pipeline(tmp_path, monkeypatch):
    hist = make_box_series()
    hist = __import__("pandas").concat([hist] * 3)  # >250 rows
    hist.index = __import__("pandas").bdate_range("2023-01-02", periods=len(hist))
    hist[["Open", "High", "Low", "Close"]] *= 4.85  # align with INFO price ~750
    fin = fake_fin()
    monkeypatch.setattr(data, "fetch", lambda s: {"info": dict(INFO, name="Demo Cement Ltd" if s == "DEMO" else f"{s} Ltd"),
                                                   "fin": fin, "quarterly": fin, "history": hist, "calendar": {}})
    monkeypatch.setattr(nse, "announcements", lambda s, days=30: [
        {"id": "1", "date": "2026-12-01", "subject": "Resignation of Statutory Auditor", "text": "", "url": "",
         "investor_doc": False, "red_flags": ["Auditor resigned"]}])
    monkeypatch.setattr(nse, "insider_trades", lambda s: {"buy_cr": 0.5, "sell_cr": 4.2, "days": 90})
    monkeypatch.setattr(nse, "pledge", lambda s: 0.0)
    monkeypatch.setattr(nse, "next_results_date", lambda s: {"date": "2027-01-20", "purpose": "Financial Results", "days_away": 39})
    monkeypatch.setattr(nse, "news", lambda n, s: [{"id": "n1", "title": "DEMO headline: capacity expansion approved", "link": "https://example.com", "date": "Fri, 11 Dec 2026", "source": "Demo"}])
    monkeypatch.setattr(nse, "pdf_text", lambda u: "")
    sent = []
    monkeypatch.setattr(run, "send", lambda t: sent.append(t))
    monkeypatch.setattr(config, "STOCK_DIR", tmp_path)

    st = {"sent": {}, "seen_news": [], "seen_docs": [], "status": {}, "tg_offset": 0}
    row = run.analyse_one({"symbol": "TEST", "peers": ["PEER1"]}, st)  # no AI key -> fallback text
    rec = json.loads((tmp_path / "TEST.json").read_text())
    assert rec["answers"]["q4"].startswith("Revenue CAGR")
    types = {f["type"] for f in rec["red_flags"]}
    assert {"Auditor resigned", "Insider selling"} <= types
    assert row["darvas"] and sent and "TEST" in sent[0]

    # DEMO data for the GitHub page preview
    monkeypatch.setattr(ai, "analyse", lambda *a, **k: DEMO_ANSWERS)
    monkeypatch.setattr(config, "STOCK_DIR", config.DOCS_DATA / "stocks")
    demo = run.analyse_one({"symbol": "DEMO", "added": "2026-12-12", "peers": ["PEER1", "PEER2"]}, st, notify=False)
    rec = json.loads((config.STOCK_DIR / "DEMO.json").read_text())
    rec["reports"] = [{"date": "2026-11-08", "subject": "DEMO: Investor Presentation Q2 FY27", "url": "https://example.com/demo.pdf",
                       "debrief": {"headline": "DEMO: Volumes +9%, cost per tonne down 3% on cheaper fuel",
                                   "key_numbers": ["Revenue ₹1,720 cr (+12% YoY)", "EBITDA margin 21% (vs 19%)"],
                                   "unit_metrics": ["Cost per tonne ₹4,310 (vs ₹4,450 last qtr)"],
                                   "guidance": "5 MTPA new capacity by FY28", "changes": "Fuel cost fell; pricing held",
                                   "red_flags": [], "impact": "positive", "action": "Hold; add only on a close above the box top."}}]
    rec["peers"] = [{"symbol": "PEER1", "name": "Peer One Cement", "revenue_cr": 2400, "ebitda_margin": 18.2, "direct_cost_per_100": 55.1,
                     "revenue_cagr": 9.8, "roic": 14.1, "net_debt_ebitda": 1.2, "pe": 31.0},
                    {"symbol": "PEER2", "name": "Peer Two Cements", "revenue_cr": 1100, "ebitda_margin": 15.0, "direct_cost_per_100": 58.4,
                     "revenue_cagr": 7.2, "roic": 10.5, "net_debt_ebitda": 2.1, "pe": 19.5}]
    (config.STOCK_DIR / "DEMO.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    run.write_index([dict(demo, red_flags=len(rec["red_flags"]))])
