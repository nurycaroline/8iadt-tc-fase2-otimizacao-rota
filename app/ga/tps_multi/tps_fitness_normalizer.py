class FitnessNormalizer:
    def __init__(self):
        self.max_dist = 1.0
        self.max_prio = 1.0
        self.max_cap = 1.0

    def update(self, dist, prio, cap):
        self.max_dist = max(self.max_dist, dist)
        self.max_prio = max(self.max_prio, prio)
        self.max_cap  = max(self.max_cap, cap)

    def normalize(self, dist, prio, cap):
        n_dist = dist / self.max_dist if self.max_dist else 0
        n_prio = prio / self.max_prio if self.max_prio else 0
        n_cap  = cap  / self.max_cap  if self.max_cap  else 0

        # suaviza extremos
        n_dist = n_dist ** 0.5
        n_prio = n_prio ** 0.5

        return n_dist * 100, n_prio * 100, n_cap * 100