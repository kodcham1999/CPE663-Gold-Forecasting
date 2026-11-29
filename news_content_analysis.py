
import argparse
import numpy as np
import pandas as pd

TOPICS = {
    "Local retail prices (India, Pakistan, Viet Nam)":
        r"\bindia|indian|\brs\.? ?\d|₹|rupee|\bmcx\b|mumbai|delhi|kerala|chennai|hyderabad|kolkata|bengaluru|bangalore"
        r"|akshaya|dhanteras|diwali|\btola\b|10 grams?|pakistan|karachi|lahore|vietnam|viet nam|\bsjc\b",
    "Fed, rates and inflation": r"\bfed\b|federal reserve|powell|rate cut|rate hike|interest rate|inflation|\bcpi\b|yields?\b|treasur",
    "US dollar": r"dollar|\busd\b|greenback|\bdxy\b",
    "Political: geopolitics and trade":
        r"\bwar\b|ukraine|russia|israel|iran|gaza|middle east|geopolit|conflict|attack|missile|tariff|trade war|trade deal|trade talks|trump",
    "Mining companies": r"mining|miner|mines\b|\bmine\b|barrick|newmont|production|quarter|\bq[1-4]\b|results|exploration|drill",
    "Central banks and ETF flows":
        r"central bank.*(?:buy|purchas|reserve)|(?:buy|purchas).*central bank|\bpboc\b|\betfs?\b|spdr|\bgld\b|holdings|inflows|outflows",
    "Thailand": r"\bthai|thailand|bangkok",
}


def main(data):
    news = pd.read_csv(f"{data}/headline_sentiment.csv", parse_dates=["seendate"])
    gold = pd.read_csv(f"{data}/yf_GC_F.csv", parse_dates=["Date"]).dropna().set_index("Date").iloc[:, 0]
    r = 100 * np.log(gold).diff()                                    # daily log return, %
    days = r.index
    # same rule as the notebook: +3 h, then the next trading day on or after that date
    d = (news.seendate.dt.tz_localize(None) + pd.Timedelta(hours=3)).dt.normalize()
    pos = days.searchsorted(d)
    news = news[pos < len(days)].copy()
    news["day"] = days[pos[pos < len(days)]]
    title = news.title.str.lower()

    rows = []
    for name, pattern in TOPICS.items():
        m = title.str.contains(pattern, regex=True)
        sub = news[m]
        daily = sub.groupby("day").sent.mean()
        daily = daily[daily.abs() > 0.05]                              # days with a clear tone
        same = np.sign(daily) == np.sign(r.reindex(daily.index))
        nxt = np.sign(daily) == np.sign(r.shift(-1).reindex(daily.index))
        rows.append([name, m.sum(), 100 * m.mean(), sub.sent.mean(), 100 * same.mean(), 100 * nxt.dropna().mean(), len(daily)])
    out = pd.DataFrame(rows, columns=["topic", "headlines", "share_%", "mean_sent", "agree_same_%", "agree_next_%", "days"])
    print(out.round(2).to_string(index=False))

    # political-news intensity versus the size of the move
    pol = title.str.contains(TOPICS["Political: geopolitics and trade"], regex=True)
    cnt = news[pol].groupby("day").size().reindex(days, fill_value=0)
    test = days >= "2025-01-01"
    absr = r.abs()
    top = cnt[test] >= cnt[test].quantile(0.75)
    print(f"\nTest period: mean |r_gold| on top-quartile political-news days {absr[test][top.values].mean():.2f}% "
          f"vs other days {absr[test][~top.values].mean():.2f}%; next day {absr.shift(-1)[test][top.values].mean():.2f}% "
          f"vs {absr.shift(-1)[test][~top.values].mean():.2f}%")
    s = news.sent
    print(f"Sentiment: >0.5 {100*(s>0.5).mean():.1f}%, < -0.5 {100*(s<-0.5).mean():.1f}%, |s|<0.2 {100*(s.abs()<0.2).mean():.1f}%")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    main(ap.parse_args().data)
