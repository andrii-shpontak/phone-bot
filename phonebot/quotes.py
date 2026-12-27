import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class Quote:
    symbol: str
    name: str
    price: float
    previous_close: float
    currency: str

    @property
    def change_percent(self) -> float:
        if self.previous_close <= 0:
            return 0.0
        return ((self.price - self.previous_close) / self.previous_close) * 100.0


_quote_cache: Dict[str, Tuple[float, Quote]] = {}
CACHE_TTL_SECONDS = 300


def fetch_yahoo_quote(symbol: str, display_name: str) -> Optional[Quote]:
    now = time.time()
    if symbol in _quote_cache:
        cached_time, cached_quote = _quote_cache[symbol]
        if now - cached_time < CACHE_TTL_SECONDS:
            return cached_quote

    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?range=1d&interval=1m"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.load(response)
            result = data.get("chart", {}).get("result")
            if not result or not isinstance(result, list):
                return None
            meta = result[0].get("meta", {})
            price = float(meta.get("regularMarketPrice", 0.0))
            prev_close = float(meta.get("chartPreviousClose", meta.get("previousClose", price)))
            currency = str(meta.get("currency", "USD"))
            quote = Quote(
                symbol=symbol,
                name=display_name,
                price=price,
                previous_close=prev_close,
                currency=currency,
            )
            _quote_cache[symbol] = (now, quote)
            return quote
    except Exception:
        return None


def format_quote_text(quote: Optional[Quote], emoji: str) -> str:
    if quote is None:
        return f"{emoji} Asset: ⚠️ Не вдалося отримати дані"
    sign = "+" if quote.change_percent >= 0 else ""
    cur_symbol = "$" if quote.currency == "USD" else quote.currency
    return f"{emoji} *{quote.name}*: {cur_symbol}{quote.price:,.2f} ({sign}{quote.change_percent:.2f}%)"
