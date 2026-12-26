"""Writes schedule.json: the 52 flips of 2027. Run once, before the first flip. Never run again after January 4, 2027."""
import datetime as dt, json, pathlib

PAIRS = [  # heads is always the name that comes first in the alphabet
    ("AMD", "AMD", "Nvidia", "NVDA"), ("Coke", "KO", "Pepsi", "PEP"), ("Ford", "F", "Tesla", "TSLA"),
    ("Apple", "AAPL", "Microsoft", "MSFT"), ("McDonald's", "MCD", "Starbucks", "SBUX"), ("Disney", "DIS", "Netflix", "NFLX"),
    ("Lululemon", "LULU", "Nike", "NKE"), ("Mastercard", "MA", "Visa", "V"), ("Target", "TGT", "Walmart", "WMT"),
    ("Amazon", "AMZN", "Google", "GOOGL"), ("Lyft", "LYFT", "Uber", "UBER"), ("Home Depot", "HD", "Lowe's", "LOW"),
    ("Boeing", "BA", "Lockheed Martin", "LMT"), ("Goldman Sachs", "GS", "JPMorgan", "JPM"), ("Chevron", "CVX", "Exxon", "XOM"),
    ("Moderna", "MRNA", "Pfizer", "PFE"), ("Delta", "DAL", "United", "UAL"), ("Airbnb", "ABNB", "Booking", "BKNG"),
    ("Costco", "COST", "Kroger", "KR"), ("Meta", "META", "Reddit", "RDDT"), ("Block", "XYZ", "PayPal", "PYPL"),
    ("Coinbase", "COIN", "Robinhood", "HOOD"), ("FedEx", "FDX", "UPS", "UPS"), ("Eli Lilly", "LLY", "Novo Nordisk", "NVO"),
    ("AT&T", "T", "Verizon", "VZ"), ("Chipotle", "CMG", "Domino's", "DPZ"),
]
HOLIDAY_MONDAYS = {"2027-01-18", "2027-02-15", "2027-05-31", "2027-07-05", "2027-09-06"}  # NYSE closed: flip on Tuesday

rows, day = [], dt.date(2027, 1, 4)
for n in range(52):
    d = day + dt.timedelta(1) if day.isoformat() in HOLIDAY_MONDAYS else day
    h, hs, t, ts = PAIRS[n % 26]
    assert h.lower() < t.lower(), (h, t)
    rows.append({"flip": n + 1, "date": d.isoformat(), "heads": h, "headsTicker": hs, "tails": t, "tailsTicker": ts})
    day += dt.timedelta(7)
out = {"start": 10000, "benchmark": "SPY", "lastDay": "2027-12-31", "flips": rows}
pathlib.Path(__file__).with_name("schedule.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
