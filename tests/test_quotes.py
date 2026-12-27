import unittest
from phonebot.quotes import Quote, format_quote_text


class TestQuotes(unittest.TestCase):
    def test_change_percent_positive(self):
        q = Quote(symbol="BZ=F", name="Brent Oil", price=90.0, previous_close=80.0, currency="USD")
        self.assertAlmostEqual(q.change_percent, 12.5)

    def test_format_quote(self):
        q = Quote(symbol="BTC-USD", name="Bitcoin", price=50000.0, previous_close=48000.0, currency="USD")
        text = format_quote_text(q, "₿")
        self.assertIn("Bitcoin", text)
        self.assertIn("$50,000.00", text)
        self.assertIn("+", text)


if __name__ == "__main__":
    unittest.main()
