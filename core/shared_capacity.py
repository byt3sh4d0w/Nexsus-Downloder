"""Passive HTTP transfer measurements used to report a possible shared ceiling."""

class SharedCapacityObserver:
    WINDOW = 1.5
    SETTLE = 0.5
    REFERENCE_MAX_AGE = 12.0
    VOTE_MAX_AGE = 6.0

    def __init__(self):
        self.plan = None
        self.since = 0.0
        self.start = None
        self.previous = None
        self.stable = None
        self.reference = None
        self.solo = None
        self.votes = 0
        self.last_vote = None
        self.report = None
        self.marginal = None
        self.observed_at = None

    def observe(self, now, workers, totals, *, loaded):
        """Sample committed payload bytes while every assigned path has work."""
        plan = tuple(sorted(workers.items())) if workers else ()
        previous_sample = self.observed_at
        self.observed_at = now
        if self.last_vote is not None and now - self.last_vote > self.VOTE_MAX_AGE:
            self.votes = 0
            self.last_vote = self.report = None
        if (not plan or totals.keys() != workers.keys()
                or previous_sample is not None and not 0 < now - previous_sample <= 1.25):
            self.plan = self.start = self.previous = self.stable = self.reference = None
            self.report = self.marginal = None
            self.solo = None
            self.votes = 0
            self.last_vote = None
            return
        if plan != self.plan:
            if self.solo and self.solo[0] not in workers:
                self.solo = None
            self.reference = self.stable
            self.stable = self.previous = None
            self.plan, self.since, self.start = plan, now, None
            self.votes = 0
            self.last_vote = None
            self.report = self.marginal = None
        if not loaded:
            # A short period without work invalidates the current rate window.
            # A completed window remains evidence until it ages out.
            self.start = self.previous = self.marginal = None
            return
        if now - self.since < self.SETTLE:
            return
        if self.start is None:
            self.start = now, totals.copy()
            return
        when, initial = self.start
        elapsed = now - when
        if elapsed < self.WINDOW:
            return
        self.start = now, totals.copy()
        rates = {ip: (value - initial[ip]) / elapsed for ip, value in totals.items()}
        if any(rate <= 0 for rate in rates.values()):
            self.previous = self.stable = self.report = self.marginal = None
            self.votes = 0
            self.last_vote = None
            return
        total = sum(rates.values())
        previous = self.previous
        self.previous = (plan, now, total)
        steady = previous is not None and abs(total - previous[2]) <= .15 * total
        self.stable = (plan, now, (total + previous[2]) / 2) if steady else None
        if self.reference and self.stable and now - self.reference[1] <= self.REFERENCE_MAX_AGE:
            old_plan = dict(self.reference[0])
            increases = {ip: count - old_plan.get(ip, 0) for ip, count in plan if count > old_plan.get(ip, 0)}
            if increases:
                self.marginal = {
                    "added_workers": increases,
                    "before_bytes_per_second": self.reference[2],
                    "after_bytes_per_second": self.stable[2],
                    "gain_bytes_per_second": self.stable[2] - self.reference[2],
                }
        if len(rates) == 1:
            ip = next(iter(rates))
            self.solo = (ip, now, self.stable[2]) if steady else None
            return
        if not self.solo:
            return
        ip, measured_at, solo = self.solo
        if ip not in rates or now - measured_at > self.REFERENCE_MAX_AGE:
            self.solo = self.report = None
            self.votes = 0
            self.last_vote = None
            return
        overlap = sum(rate for other, rate in rates.items() if other != ip)
        if .85 * solo <= total <= 1.12 * solo and rates[ip] <= .8 * solo and overlap >= .15 * solo:
            self.votes = min(2, self.votes + 1)
            self.last_vote = now
            if self.votes == 2:
                self.report = {
                    "reference_adapter": ip,
                    "paths": tuple(rates),
                    "solo_bytes_per_second": solo,
                    "combined_bytes_per_second": total,
                }
        else:
            self.votes = max(0, self.votes - 1)
            if not self.votes:
                self.report = None
