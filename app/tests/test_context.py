from maxio.pet.context import Context, classify


def kind(title, exe=""):
    offer = classify(title, exe)
    return offer.kind if offer else None


def test_chart_sites_and_pairs():
    assert kind("BTCUSDT 97,412.5 ▲ +1.20% Unnamed — TradingView — Google Chrome", "chrome.exe") == "chart"
    assert kind("ETH/USDT | Binance Spot - Mozilla Firefox", "firefox.exe") == "chart"
    assert kind("SOL-PERP 182.40 - Hyperliquid", "msedge.exe") == "chart"
    assert kind("MetaTrader 5 - EURUSD,H1") == "chart"


def test_pdf_by_title_or_program():
    assert kind("ethereum-whitepaper.pdf - Adobe Acrobat Reader", "Acrobat.exe") == "pdf"
    assert kind("Quarterly report.pdf - Google Chrome", "chrome.exe") == "pdf"
    assert kind("Untitled", "SumatraPDF.exe") == "pdf"


def test_wallet_pages():
    assert kind("Token Approvals | Etherscan - Google Chrome") == "guard"
    assert kind("Revoke.cash - Brave", "brave.exe") == "guard"


def test_ordinary_windows_get_nothing():
    assert kind("Inbox - Outlook", "olk.exe") is None
    assert kind("Daniel's notes - Notepad", "notepad.exe") is None
    assert kind("Price list 2026 - Excel", "excel.exe") is None  # a number alone is not a chart
    assert kind("", "chrome.exe") is None
    assert kind("TradingView", "explorer.exe") is None
    assert kind("maxio") is None


def test_settle_stops_the_offer_for_that_window():
    clock = [0.0]
    ctx = Context(ttl=30, clock=lambda: clock[0])
    title = "BTCUSDT 97,412.5 — TradingView"
    assert ctx.report(title).kind == "chart"
    ctx.settle()
    assert ctx.current() is None
    assert ctx.report(title) is None  # same window again: no second offer
    assert ctx.report("ETH/USDT | Binance").kind == "chart"  # another window still gets one


def test_offer_expires_without_news_and_can_be_switched_off():
    clock = [0.0]
    ctx = Context(ttl=30, clock=lambda: clock[0])
    ctx.report("BTCUSDT 97,412.5 — TradingView")
    clock[0] = 29
    assert ctx.current() is not None
    clock[0] = 31
    assert ctx.current() is None
    ctx.enabled = False
    assert ctx.report("BTCUSDT 97,412.5 — TradingView") is None
