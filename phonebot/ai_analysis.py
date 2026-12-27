import json
import urllib.error
import urllib.request
from typing import Optional
from phonebot.quotes import Quote


def generate_price_commentary(brent: Optional[Quote], btc: Optional[Quote], api_key: str) -> str:
    # Fallback template if no API key or API call fails
    brent_trend = "стабільна" if brent and abs(brent.change_percent) < 0.5 else ("зростає" if brent and brent.change_percent > 0 else "знижується")
    btc_trend = "стабільний" if btc and abs(btc.change_percent) < 0.5 else ("зростає" if btc and btc.change_percent > 0 else "падає")
    
    fallback = (
        f"💡 **Аналітика ринку:** Нафта Brent {brent_trend} на тлі поточного балансу попиту та пропозиції, "
        f"а Bitcoin {btc_trend} через волатильність криптовалютного ринку."
    )

    if not api_key or api_key == "your_gemini_api_key_here":
        return fallback

    prompt = (
        f"Дані ринку: Brent = ${brent.price if brent else 'N/A'} ({brent.change_percent if brent else 0:.2f}%), "
        f"Bitcoin = ${btc.price if btc else 'N/A'} ({btc.change_percent if btc else 0:.2f}%). "
        "Напиши українською мовою рівно 1-2 короткі речення з аналізом можливих причин такої зміни цін на ринку."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
    payload = {
        "contents": [
            {
                "parts": [{"text": prompt}]
            }
        ]
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.load(response)
            candidates = result.get("candidates", [])
            if candidates and isinstance(candidates, list):
                content = candidates[0].get("content", {})
                parts = content.get("parts", [])
                if parts and isinstance(parts, list):
                    text = parts[0].get("text", "").strip()
                    if text:
                        return f"🤖 **AI Analysis:** {text}"
    except Exception:
        pass

    return fallback
