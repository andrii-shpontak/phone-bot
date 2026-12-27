import json
import time
import urllib.error
import urllib.request

from phonebot.quotes import Quote


def _log(message: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"{stamp} [AI] {message}", flush=True)


def generate_price_commentary(
    brent: Quote | None, btc: Quote | None, api_key: str
) -> str:
    brent_trend = (
        "стабільна"
        if brent and abs(brent.change_percent) < 0.5
        else ("зростає" if brent and brent.change_percent > 0 else "знижується")
    )
    btc_trend = (
        "стабільний"
        if btc and abs(btc.change_percent) < 0.5
        else ("зростає" if btc and btc.change_percent > 0 else "падає")
    )

    fallback = (
        f"💡 **Аналітика ринку:** Нафта Brent {brent_trend} на тлі поточного балансу попиту та пропозиції, "
        f"а Bitcoin {btc_trend} через волатильність криптовалютного ринку."
    )

    if not api_key or api_key == "your_gemini_api_key_here":
        _log(
            "Gemini API key is missing or default placeholder. Using fallback commentary."
        )
        return fallback

    prompt = (
        f"Дані ринку: Brent = ${brent.price if brent else 'N/A'} ({brent.change_percent if brent else 0:.2f}%), "
        f"Bitcoin = ${btc.price if btc else 'N/A'} ({btc.change_percent if btc else 0:.2f}%). "
        "Напиши українською мовою рівно 1-2 короткі речення з аналізом можливих причин такої зміни цін на ринку."
    )

    # Using verified model gemini-3.5-flash-lite
    url = f"https://generativelanguage.googleapis.com/v1/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        _log("Sending request to Gemini API (gemini-3.5-flash-lite)...")
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.load(response)
            candidates = result.get("candidates", [])
            if candidates and isinstance(candidates, list):
                content = candidates[0].get("content", {})
                parts = content.get("parts", [])
                if parts and isinstance(parts, list):
                    text = parts[0].get("text", "").strip()
                    if text:
                        _log("Gemini API commentary successfully generated.")
                        return f"🤖 **AI Analysis:** {text}"
        _log("Gemini API returned empty or invalid response structure. Using fallback.")
    except urllib.error.HTTPError as err:
        error_body = err.read().decode(errors="replace")
        _log(f"Gemini API HTTPError {err.code}: {error_body}. Using fallback.")
    except urllib.error.URLError as err:
        _log(f"Gemini API URLError: {err.reason}. Using fallback.")
    except Exception as err:
        _log(f"Gemini API unexpected error: {err}. Using fallback.")

    return fallback
