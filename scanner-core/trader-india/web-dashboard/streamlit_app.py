"""Algos 5.0 dashboard with optional DhanHQ broker panel."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
import csv
import io
import sys
import shlex
import pandas as pd
import streamlit as st
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from csif.engine import parse_bars
from csif.agents import AgentPolicy, run_multi_agent_scan
from csif.backtest import run_backtest
from csif.agent_fusion import NSE_SKILLS, agent_roster, run_nse_skill
from dhan_broker import DhanAPIError, DhanClient, live_orders_enabled

st.set_page_config(page_title="Algos 5.0 | Market Dashboard", page_icon="📈", layout="wide")
st.markdown("""<style>.block-container{padding-top:1.5rem;padding-bottom:2.5rem}[data-testid="stMetric"]{background:#f4f7fb;padding:14px 16px;border-radius:12px;border:1px solid #e4eaf3}</style>""", unsafe_allow_html=True)
st.title("📈 Algos 5.0")
st.caption("US · NSE · BSE · DhanHQ | Market research, broker data and user-confirmed order tickets")

def records_from_json(raw: Any) -> list[dict[str, Any]]:
    if isinstance(raw, list): rows = raw
    elif isinstance(raw, dict):
        rows = raw.get("results", raw.get("signals", raw.get("rows", [])))
        if isinstance(rows, dict): rows = list(rows.values())
        if not isinstance(rows, list): rows = [raw] if raw else []
    else: rows = []
    return [row for row in rows if isinstance(row, dict)]

def infer_market(filename: str) -> str:
    name = filename.lower()
    if "nse" in name or "india" in name: return "NSE"
    if "bse" in name: return "BSE"
    if any(token in name for token in ("us", "nasdaq", "nyse", "sp500", "s&p")): return "US"
    return "Other"

def load_uploaded_file(upload):
    try:
        payload = json.loads(upload.getvalue().decode("utf-8-sig"))
        return {"name": upload.name, "market": infer_market(upload.name), "rows": records_from_json(payload)}, None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {}, f"{upload.name}: invalid JSON ({exc})"

scanner_tab, csif_tab, fusion_tab, broker_tab = st.tabs(["📊 Scanner Dashboard", "🧠 CSIF QUANT PILOT", "🤖 20-Agent Command Center", "🔗 Dhan Broker Connect"])

with scanner_tab:
    with st.sidebar:
        st.header("Dashboard controls")
        market_filter = st.multiselect("Markets", ["US", "NSE", "BSE", "Other"], default=["US", "NSE", "BSE", "Other"])
        search_text = st.text_input("Search symbol, setup or value")
        st.divider()
        uploads = st.file_uploader("Upload scanner JSON files", type=["json"], accept_multiple_files=True,
            help="Select multiple US, NSE and BSE scanner output files together.")
    if not uploads:
        st.info("Upload scanner JSON output files to populate the dashboard. Dhan Broker Connect is available in the second tab.")
        st.markdown("""Generate India outputs from the scanner-core directory:
- python trader-india/india.py --universe trader-india/universe.csv --output trader/india-daily.json
- python trader-india/intraday.py --universe trader-india/universe.csv --output trader/india-intraday.json
- python trader-india/bse.py --universe trader-india/bse-universe.csv --output trader/bse-daily.json
- python trader-india/bse_intraday.py --universe trader-india/bse-universe.csv --output trader/bse-intraday.json
""")
    else:
        sections, errors = [], []
        for upload in uploads:
            section, error = load_uploaded_file(upload)
            if error: errors.append(error)
            else: sections.append(section)
        for error in errors: st.error(error)
        visible = [s for s in sections if s["market"] in market_filter]
        if search_text.strip():
            needle = search_text.strip().lower()
            visible = [s for s in visible if needle in s["name"].lower() or needle in json.dumps(s["rows"], ensure_ascii=False, default=str).lower()]
        total_records = sum(len(s["rows"]) for s in visible)
        st.session_state["dhan_scanner_signals"] = [
            {"market": section["market"], **row}
            for section in sections for row in section["rows"]
        ]
        a, b, c = st.columns(3)
        a.metric("Data sections", len(visible))
        b.metric("Total records", total_records)
        c.metric("Markets represented", len({s["market"] for s in visible}))
        if not visible: st.warning("No matching records. Check selected markets or search text.")
        for section in visible:
            with st.container(border=True):
                left, right = st.columns([4, 1])
                left.subheader(f'{section["market"]} · {Path(section["name"]).stem}')
                right.metric("Records", len(section["rows"]))
                st.caption(f'Source file: {section["name"]}')
                if section["rows"]:
                    st.dataframe(pd.json_normalize(section["rows"], sep="."), use_container_width=True, hide_index=True)
                else: st.info("Valid JSON file, but no tabular records were found.")
    st.caption("Scanner signals are research outputs, not guaranteed recommendations. Verify symbol, Security ID, price, quantity and risk before any trade.")


with csif_tab:
    st.subheader("CSIF QUANT PILOT")
    st.caption("CRT + SMC + ICT Fusion · Scout → Cartographer → Hunter → Analyst → Guardian → Executioner → Chronicler")
    st.info("यह mode फिलहाल NSE/BSE के timestamped 5-minute OHLCV CSV पर Research Scan, Historical Backtest और स्पष्ट अनुमति पर local Paper Trading चलाता है। यह live broker order नहीं भेजता।")

    csv_file = st.file_uploader("5-minute OHLCV CSV अपलोड करें", type=["csv"], key="csif_ohlcv")
    c1, c2, c3 = st.columns(3)
    with c1:
        csif_symbol = st.text_input("Symbol", value="RELIANCE", key="csif_symbol").strip().upper()
        csif_exchange = st.selectbox("Exchange", ["NSE", "BSE"], key="csif_exchange")
    with c2:
        csif_mode_label = st.selectbox("Strategy timeframe", ["Both", "Intraday", "Swing"], key="csif_mode")
        csif_action = st.selectbox("Action", ["Research Scan", "Backtest"], key="csif_action")
    with c3:
        csif_capital = st.number_input("Capital (₹)", min_value=1000.0, value=100000.0, step=5000.0, key="csif_capital")
        csif_risk = st.number_input("Risk per trade (%)", min_value=0.1, max_value=1.0, value=0.5, step=0.1, key="csif_risk")

    csif_paper = False
    daily_pnl = 0.0
    fee_bps = 5.0
    slippage_bps = 5.0
    if csif_action == "Research Scan":
        csif_paper = st.checkbox("मैं स्पष्ट रूप से local PAPER-ONLY position खोलने की अनुमति देता/देती हूँ", value=False, key="csif_paper_enable")
        if csif_paper:
            st.warning("केवल local JSON paper ledger में entry बनेगी। Dhan या किसी broker को order नहीं भेजा जाएगा।")
            daily_pnl = st.number_input("आज का पहले से realized P&L (₹)", value=0.0, step=100.0, key="csif_daily_pnl")
    else:
        fee_bps = st.number_input("Estimated fees (bps per side)", min_value=0.0, value=5.0, step=1.0, key="csif_fee")
        slippage_bps = st.number_input("Estimated slippage (bps per side)", min_value=0.0, value=5.0, step=1.0, key="csif_slippage")

    if csv_file is not None:
        try:
            decoded = csv_file.getvalue().decode("utf-8-sig")
            csif_bars = parse_bars(csv.DictReader(io.StringIO(decoded)))
            if any(bar.timestamp.tzinfo is None or bar.timestamp.utcoffset() is None for bar in csif_bars):
                raise ValueError("हर timestamp में timezone offset होना चाहिए, जैसे +05:30")
            if len(csif_bars) < 60:
                raise ValueError("कम-से-कम 60 valid 5-minute bars आवश्यक हैं")
            st.caption(f"Validated bars: {len(csif_bars):,} · First: {csif_bars[0].timestamp.isoformat()} · Latest: {csif_bars[-1].timestamp.isoformat()}")
            if csif_action == "Backtest" and len(csif_bars) < 700:
                st.warning("Backtest के लिए कम-से-कम 700 bars आवश्यक हैं; अधिक history upload करें।")
            run_csif = st.button("Run CSIF " + ("Backtest" if csif_action == "Backtest" else "Scan"), type="primary", key="csif_run")
            if run_csif:
                selected_modes = ("intraday", "swing") if csif_mode_label == "Both" else (("intraday",) if csif_mode_label == "Intraday" else ("swing",))
                if csif_action == "Backtest":
                    report = run_backtest(csif_bars, csif_symbol, csif_exchange,
                        initial_capital=csif_capital, risk_pct=csif_risk,
                        fee_bps=fee_bps, slippage_bps=slippage_bps, modes=selected_modes)
                    st.session_state["csif_last_report"] = report
                    st.success("Backtest completed. Results are historical simulation only.")
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Net P&L", f"₹{report['net_pnl']:,.2f}")
                    m2.metric("Trades", report["trade_count"])
                    m3.metric("Win rate", f"{report['win_rate_pct']:.2f}%")
                    m4.metric("Max drawdown", f"{report['max_drawdown_pct']:.2f}%")
                    if report.get("trades"):
                        st.dataframe(pd.DataFrame(report["trades"]), use_container_width=True, hide_index=True)
                    st.caption("यह result भविष्य के returns का प्रमाण नहीं है। Fees, slippage और data quality की assumptions रिपोर्ट में देखें।")
                else:
                    ledger_path = str(Path(__file__).resolve().parent / "data" / "csif-quant-pilot-paper-ledger.json")
                    report = run_multi_agent_scan(csif_bars, csif_symbol, csif_exchange, selected_modes,
                        policy=AgentPolicy(risk_per_trade_pct=csif_risk),
                        capital=csif_capital, daily_realized_pnl=daily_pnl,
                        execute_paper=csif_paper, paper_ledger=ledger_path)
                    st.session_state["csif_last_report"] = report
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Candidates", report["candidate_count"])
                    m2.metric("Guardian approved", report["approved_count"])
                    m3.metric("Paper positions opened", report["paper_opened_count"])
                    if report["results"]:
                        for index, item in enumerate(report["results"], start=1):
                            signal = item["signal"]
                            with st.expander(f"{signal['direction']} · {signal['symbol']} · Score {signal['score']}/100 · {signal['mode']}", expanded=True):
                                st.json(signal)
                                st.write("Guardian:", "APPROVED" if item["approved"] else "VETO")
                                if item["veto_reasons"]:
                                    st.warning("; ".join(item["veto_reasons"]))
                                st.dataframe(pd.DataFrame(item["agents"]), use_container_width=True, hide_index=True)
                    else:
                        st.info("इस डेटा और configuration पर कोई qualified CSIF setup नहीं मिला।")
            if "csif_last_report" in st.session_state:
                st.download_button("Download latest CSIF report (JSON)",
                    data=json.dumps(st.session_state["csif_last_report"], indent=2, default=str),
                    file_name="csif-quant-pilot-report.json", mime="application/json", key="csif_download")
        except Exception as exc:
            st.error(f"CSIF input/run error: {exc}")
    else:
        st.markdown("CSV columns: timestamp, open, high, low, close, volume. Timestamp timezone-aware होना चाहिए; उदाहरण: 2026-12-01T09:15:00+05:30.")
    st.caption("Live execution disabled · Research is default · Paper mode requires explicit opt-in · Gemini/LLM is not used to alter signals or Guardian decisions.")


with fusion_tab:
    st.subheader("20-Agent Command Center")
    st.caption("7 native CSIF agents + 13 NSE Day Trader Skills · explicit invocation · no automatic live orders")
    roster = agent_roster()
    left, right = st.columns(2)
    with left:
        st.markdown("#### CSIF - 7 native agents")
        st.write(" → ".join(roster["csif_agents"][i]["name"] for i in range(7)))
        st.caption("Scout → Cartographer → Hunter → Analyst → Guardian → Executioner → Chronicler")
    with right:
        st.markdown("#### NSE Day Trader - 13 skills")
        st.write("Router + 12 specialist skills")
        st.caption("Market · Scanner · Flows · News · Analyst · Entry · Exit · Time Machine · Budget · Risk · Broker Ticket · Alerts")
    st.metric("Integrated components", roster["total"])
    st.dataframe(pd.DataFrame([
        {"Component": a["name"], "Group": "CSIF", "Runtime": a["runtime"]}
        for a in roster["csif_agents"]
    ] + [
        {"Component": a["name"], "Group": "NSE Day Trader", "Runtime": a["runtime"]}
        for a in roster["day_trader_skills"]
    ]), use_container_width=True, hide_index=True)

    st.markdown("#### Run one NSE specialist")
    skill_labels = {f'{item["name"]} · {item["id"]}': item["id"] for item in NSE_SKILLS}
    chosen_label = st.selectbox("Select skill", list(skill_labels), key="fusion_skill")
    chosen_id = skill_labels[chosen_label]
    args_text = st.text_input(
        "CLI arguments (optional)",
        placeholder='उदाहरण: --ticker RELIANCE --session last',
        key="fusion_args",
        help="Arguments उसी चुने हुए skill के upstream CLI के अनुसार दें। खाली छोड़ने पर कोई argument नहीं जाएगा।"
    )
    st.caption("यह NSE skill pack के deterministic Python CLI को चलाता है। Router केवल workflow guidance देता है। Risk skill का PASS/BLOCK जाँचे बिना manual broker ticket न बनाएँ।")
    if st.button("Run selected skill", type="primary", key="fusion_run"):
        try:
            result = run_nse_skill(chosen_id, shlex.split(args_text))
            st.session_state["fusion_last_result"] = result
        except Exception as exc:
            st.error(f"Skill run failed: {exc}")
    if "fusion_last_result" in st.session_state:
        result = st.session_state["fusion_last_result"]
        if result["returncode"] == 0:
            st.success(f'{result["skill_id"]} completed (exit 0).')
        else:
            st.warning(f'{result["skill_id"]} returned exit code {result["returncode"]}.')
        if result.get("command"):
            st.code(" ".join(result["command"]), language="bash")
        if result.get("stdout"):
            st.text_area("Skill output", result["stdout"], height=260, key="fusion_stdout")
        if result.get("stderr"):
            st.text_area("Warnings / errors", result["stderr"], height=160, key="fusion_stderr")
    st.info("यह integration skills को एक ही command center से उपलब्ध कराता है; यह 20 स्वतंत्र autonomous AI agents को एक साथ चलाने का दावा नहीं करता। NSE skill pack की state अलग local folder में रखी जाती है। कोई broker order इस tab से submit नहीं होता।")

with broker_tab:
    st.subheader("DhanHQ Broker Connect")
    st.warning("यह सुविधा वास्तविक ट्रेडिंग अकाउंट से जुड़ती है। Token कोड/फाइल में सेव नहीं होता; यह केवल वर्तमान browser session में रहता है। किसी को भी अपना Token, PIN या API Secret न दें।")
    if "dhan_client_id" not in st.session_state: st.session_state.dhan_client_id = ""
    if "dhan_access_token" not in st.session_state: st.session_state.dhan_access_token = ""
    with st.form("dhan_connect_form"):
        client_id_input = st.text_input("Dhan Client ID", value=st.session_state.dhan_client_id)
        token_input = st.text_input("Dhan Access Token (24-hour token)", value=st.session_state.dhan_access_token, type="password")
        connect = st.form_submit_button("Connect / Verify Dhan Account", type="primary")
    if connect:
        try:
            client = DhanClient(client_id_input, token_input)
            profile = client.profile()
            st.session_state.dhan_client_id = client_id_input.strip()
            st.session_state.dhan_access_token = token_input.strip()
            st.session_state.dhan_profile = profile
            st.success("Dhan account connected and token verified.")
        except DhanAPIError as exc:
            st.error(f"Connection failed: {exc}")
    if st.session_state.dhan_access_token and st.session_state.get("dhan_profile"):
        client = DhanClient(st.session_state.dhan_client_id, st.session_state.dhan_access_token)
        profile = st.session_state.dhan_profile
        st.success(f"Connected · Client ID: {profile.get('dhanClientId', st.session_state.dhan_client_id)}")
        p1, p2, p3 = st.columns(3)
        p1.metric("Token validity", profile.get("tokenValidity", "Not provided"))
        p2.metric("Active segments", profile.get("activeSegment", "Not provided"))
        p3.metric("Data API plan", profile.get("dataPlan", "Unknown"))
        if profile.get("dataPlan") != "Active":
            st.info("Live Market Quote के लिए Dhan Data API subscription आवश्यक हो सकती है। Trading API और account endpoints अलग हैं।")
        st.markdown("#### Live Market Quote")
        q1, q2, q3 = st.columns([1.2, 1.2, 1])
        with q1:
            quote_segment = st.selectbox("Exchange Segment", ["NSE_EQ", "BSE_EQ", "NSE_FNO", "BSE_FNO", "MCX_COMM"])
        with q2:
            quote_security_id = st.text_input("Security ID", placeholder="उदाहरण: 11536")
        with q3:
            st.write("")
            st.write("")
            refresh_quote = st.button("Refresh LTP")
        if refresh_quote:
            try:
                quote = client.ltp(quote_segment, quote_security_id)
                quote_data = quote.get("data", {}).get(quote_segment, {}).get(str(quote_security_id), {})
                if quote_data:
                    st.metric("Last Traded Price", f"₹ {quote_data.get('last_price', 'N/A')}")
                    st.caption("यह Dhan API का request-time real-time quote snapshot है।")
                else: st.json(quote)
            except DhanAPIError as exc: st.error(str(exc))
        st.markdown("#### Account Overview")
        c1, c2, c3, c4 = st.columns(4)
        for col, label, fn in [
            (c1, "Funds & Margin", client.funds), (c2, "Holdings", client.holdings),
            (c3, "Positions", client.positions), (c4, "Today's Orders", client.orders),
        ]:
            if col.button(f"Load {label}"):
                try: st.session_state[f"dhan_{label}"] = fn()
                except DhanAPIError as exc: col.error(str(exc))
            if f"dhan_{label}" in st.session_state:
                with col: st.json(st.session_state[f"dhan_{label}"])
        st.divider()
        st.markdown("#### Scanner Signal → Manual Order Ticket")
        signal_rows = st.session_state.get("dhan_scanner_signals", [])
        signal_labels = ["Manual entry"] + [
            f'{row.get("market", "N/A")} · {row.get("symbol", row.get("tradingSymbol", row.get("ticker", "Unknown")))} · {row.get("signal", row.get("action", row.get("setup", "Signal")))}'
            for row in signal_rows
        ]
        selected_label = st.selectbox("Import a scanner signal (optional)", signal_labels)
        selected_signal = None
        if selected_label != "Manual entry":
            selected_signal = signal_rows[signal_labels.index(selected_label) - 1]
            st.info("Signal केवल Order Ticket में सुझाव भरेगा। यह अपने-आप ऑर्डर नहीं भेजेगा।")
        suggested_side_raw = str((selected_signal or {}).get("transactionType", (selected_signal or {}).get("side", (selected_signal or {}).get("action", "")))).upper()
        suggested_side = "SELL" if "SELL" in suggested_side_raw else "BUY"
        suggested_security = str((selected_signal or {}).get("securityId", (selected_signal or {}).get("security_id", "")))
        if not live_orders_enabled():
            st.error("Live order transmission अभी बंद है। Render सर्वर पर DHAN_ENABLE_LIVE_ORDERS=true और DHAN_STATIC_IP=<Dhan में whitelisted वही स्थिर outbound IP> सेट होने तक order button सक्रिय नहीं होगा। Streamlit Community Cloud को static outbound IP मानकर उपयोग न करें।")
        with st.form("dhan_order_form"):
            o1, o2, o3 = st.columns(3)
            with o1:
                side = st.selectbox("Transaction", ["BUY", "SELL"], index=1 if suggested_side == "SELL" else 0)
                order_segment = st.selectbox("Order Segment", ["NSE_EQ", "BSE_EQ", "NSE_FNO", "BSE_FNO", "MCX_COMM"])
                security_id = st.text_input("Security ID", value=suggested_security, placeholder="Exchange instrument ID")
            with o2:
                product = st.selectbox("Product", ["CNC", "INTRADAY", "MARGIN", "MTF"])
                order_type = st.selectbox("Order Type", ["LIMIT", "MARKET", "STOP_LOSS", "STOP_LOSS_MARKET"])
                validity = st.selectbox("Validity", ["DAY", "IOC"])
            with o3:
                quantity = st.number_input("Quantity", min_value=1, max_value=100000, value=1, step=1)
                price = st.number_input("Limit / SL Price", min_value=0.0, value=0.0, step=0.05)
                trigger = st.number_input("Trigger Price (SL)", min_value=0.0, value=0.0, step=0.05)
            ack = st.checkbox("मैंने Symbol, Security ID, BUY/SELL, Quantity और अनुमानित जोखिम जाँच लिया है।")
            confirm_text = st.text_input('Live order भेजने के लिए "PLACE LIVE ORDER" लिखें')
            submit_order = st.form_submit_button("Review & Place Live Order", type="primary", disabled=not live_orders_enabled())
        if submit_order:
            if not ack or confirm_text.strip() != "PLACE LIVE ORDER":
                st.error("Order भेजने से पहले checkbox और exact confirmation आवश्यक है।")
            else:
                try:
                    response = client.place_order(transaction_type=side, exchange_segment=order_segment,
                        product_type=product, order_type=order_type, validity=validity,
                        security_id=security_id, quantity=int(quantity), price=float(price),
                        trigger_price=float(trigger))
                    st.success("Order request Dhan को भेजी गई। यह fill होने की गारंटी नहीं है।")
                    st.json(response)
                except DhanAPIError as exc: st.error(str(exc))
        if st.button("Disconnect Dhan"):
            for key in list(st.session_state.keys()):
                if key.startswith("dhan_"): del st.session_state[key]
            st.rerun()
    else:
        st.info("Connect करने के लिए Dhan Client ID और 24-hour Access Token भरें। Token Dhan Web → Profile → Access DhanHQ APIs से बनता है।")
        st.markdown("[Open Dhan Web](https://web.dhan.co/) · [DhanHQ API Documentation](https://dhanhq.co/docs/v2/)")
