"""The two specified deployable baselines; no ground truth access."""
from collections import defaultdict


class Uniform:
    def __init__(self, creatives, daily_budget, seed):
        self.ids = sorted(c["creative_id"] for c in creatives)

    def allocate(self, day, history):
        return {cid: 1 / len(self.ids) for cid in self.ids}


class WindowedGreedy(Uniform):
    """B2: population mean is pooled trailing revenue / pooled trailing spend."""
    def allocate(self, day, history):
        stats = defaultdict(lambda: [0., 0., 0.])
        for row in history:
            cid = row["creative_id"]
            if cid in self.ids and day - 7 <= row["day"] < day:
                stats[cid][0] += row["revenue"]
                stats[cid][1] += row["spend"]
                stats[cid][2] += row["impressions"]
        population = sum(v[0] for v in stats.values()) / max(1e-12, sum(v[1] for v in stats.values()))
        rates = {}
        for cid in self.ids:
            revenue, spend, impressions = stats[cid]
            rates[cid] = population if impressions < 2000 or spend <= 0 else revenue / spend
        top = set(sorted(self.ids, key=lambda cid: (-rates[cid], cid))[:5])
        if len(top) == len(self.ids):
            return {cid: 1 / len(self.ids) for cid in self.ids}
        return {cid: .75 / len(top) if cid in top else .25 / (len(self.ids) - len(top)) for cid in self.ids}
