"""Self-contained SVG chart renderer for CSIF CRT/FVG/Supply-Demand zones."""
from __future__ import annotations
from datetime import datetime
from html import escape
from pathlib import Path
from .engine import Bar


def render_chart_html(bars: list[Bar], signals: list[dict], output: str,
                      title: str = "CSIF Market Structure") -> str:
    if not bars:
        raise ValueError("Cannot render a chart without OHLCV bars")
    view = bars[-120:]
    width, height = 1100, 620
    left, right, top, bottom = 72, 1060, 42, 535
    values = [v for b in view for v in (b.high, b.low)]
    for s in signals:
        for key in ("crt_high", "crt_low", "fvg_low", "fvg_high", "sd_zone_low", "sd_zone_high"):
            if key in s:
                values.append(float(s[key]))
    lo, hi = min(values), max(values)
    pad = max((hi - lo) * 0.08, abs(hi) * 0.001)
    lo, hi = lo - pad, hi + pad
    x_step = (right - left) / max(1, len(view))
    candle_w = max(2.0, min(8.0, x_step * 0.58))

    def y(price: float) -> float:
        return bottom - (price - lo) / (hi - lo) * (bottom - top)

    def x(index: int) -> float:
        return left + (index + 0.5) * x_step

    def idx_for(ts: str) -> int:
        try:
            stamp = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
            return max(0, next((i for i, b in enumerate(view) if b.timestamp >= stamp), len(view)-1))
        except (TypeError, ValueError):
            return 0

    svg = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Candlestick chart with CRT, FVG and supply demand zones">']
    for tick in range(6):
        price = lo + (hi - lo) * tick / 5
        yy = y(price)
        svg.append(f'<line x1="{left}" x2="{right}" y1="{yy:.2f}" y2="{yy:.2f}" stroke="#263449" stroke-width="1"/>')
        svg.append(f'<text x="8" y="{yy+4:.2f}" fill="#a8b5c7" font-size="12">{price:.2f}</text>')

    # Plot rectangles first so candles remain legible above them.
    for signal in signals:
        start_x = x(idx_for(signal.get("sd_zone_created_at", signal.get("timestamp", ""))))
        end_x = right
        zones = [
            ("SUPPLY" if signal.get("sd_zone_type") == "SUPPLY" else "DEMAND",
             float(signal["sd_zone_low"]), float(signal["sd_zone_high"]),
             "#fb7185" if signal.get("sd_zone_type") == "SUPPLY" else "#34d399", 0.19),
            ("FVG", float(signal["fvg_low"]), float(signal["fvg_high"]), "#60a5fa", 0.20),
            ("CRT", float(signal["crt_low"]), float(signal["crt_high"]), "#fbbf24", 0.10),
        ]
        for label, zlo, zhi, color, opacity in zones:
            y1, y2 = y(zhi), y(zlo)
            svg.append(f'<rect x="{start_x:.2f}" y="{y1:.2f}" width="{max(2,end_x-start_x):.2f}" height="{max(1,y2-y1):.2f}" fill="{color}" fill-opacity="{opacity}" stroke="{color}" stroke-opacity=".85" stroke-dasharray="5 4"/>')
            svg.append(f'<text x="{start_x+5:.2f}" y="{max(top+12,y1+13):.2f}" fill="{color}" font-size="11" font-weight="700">{escape(label)}</text>')
        for label, price, color in (("ENTRY", float(signal["entry_reference"]), "#e2e8f0"),
                                    ("STOP", float(signal["stop"]), "#fb7185"),
                                    ("TARGET", float(signal["target"]), "#34d399")):
            yy = y(price)
            svg.append(f'<line x1="{left}" x2="{right}" y1="{yy:.2f}" y2="{yy:.2f}" stroke="{color}" stroke-width="1.4" stroke-dasharray="7 5"/>')
            svg.append(f'<text x="{right-4}" y="{yy-5:.2f}" text-anchor="end" fill="{color}" font-size="11">{label} {price:.2f}</text>')

    for i, bar in enumerate(view):
        xx, yo, yc, yh, yl = x(i), y(bar.open), y(bar.close), y(bar.high), y(bar.low)
        color = "#34d399" if bar.close >= bar.open else "#fb7185"
        svg.append(f'<line x1="{xx:.2f}" x2="{xx:.2f}" y1="{yh:.2f}" y2="{yl:.2f}" stroke="{color}" stroke-width="1.5"/>')
        svg.append(f'<rect x="{xx-candle_w/2:.2f}" y="{min(yo,yc):.2f}" width="{candle_w:.2f}" height="{max(1,abs(yc-yo)):.2f}" fill="{color}" rx="1"/>')
    svg.append("</svg>")
    cards = []
    for signal in signals:
        cards.append(
            "<article><b>{}</b> · {} {} · score {} · RR 1:{}<br>"
            "CRT {} · FVG {:.2f}–{:.2f} · {} zone {:.2f}–{:.2f}<br>"
            "Entry {:.2f} · SL {:.2f} · Target {:.2f}</article>".format(
                escape(signal.get("symbol", "")), escape(signal.get("exchange", "")),
                escape(signal.get("direction", "")), int(signal.get("score", 0)),
                float(signal.get("risk_reward", 0)), escape(signal.get("crt_source", "")),
                float(signal["fvg_low"]), float(signal["fvg_high"]),
                escape(signal.get("sd_zone_type", "")), float(signal["sd_zone_low"]),
                float(signal["sd_zone_high"]), float(signal["entry_reference"]),
                float(signal["stop"]), float(signal["target"]))
        )
    if not cards:
        cards.append("<article>No qualified CSIF setup in the supplied data.</article>")
    page = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{}</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#0b1220;color:#e5edf7;font:14px Inter,system-ui,sans-serif;padding:22px}}
main{{max-width:1200px;margin:auto}}h1{{font-size:23px}}p{{color:#9aabc2}}.chart{{background:#101b2d;border:1px solid #263449;border-radius:14px;padding:12px;overflow:hidden}}
svg{{display:block;width:100%;height:auto}}article{{background:#101b2d;border:1px solid #263449;border-radius:10px;padding:13px;margin-top:10px;line-height:1.8}}
.legend{{display:flex;flex-wrap:wrap;gap:16px;color:#a8b5c7;margin:12px 0}}.dot{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}}
</style></head><body><main><h1>{}</h1><p>Completed OHLCV bars · CRT range · FVG · Supply/Demand · Entry / Stop / Target</p>
<div class="legend"><span><i class="dot" style="background:#34d399"></i>Demand / Bullish</span>
<span><i class="dot" style="background:#fb7185"></i>Supply / Bearish</span>
<span><i class="dot" style="background:#60a5fa"></i>FVG</span>
<span><i class="dot" style="background:#fbbf24"></i>CRT</span></div>
<div class="chart">{}</div>{}
<p>Research visualization only. No live data or broker orders are generated by this report.</p>
</main></body></html>""".format(escape(title), escape(title), "".join(svg), "".join(cards))
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8")
    return str(target)
