class AdaptivePenalty:
    def __init__(self):
        self.cap_factor = 1.0
        self.idle_factor = 1.0
        self.bal_factor = 1.0

    def update(self, pop_metrics):
        """
        pop_metrics: lista de métricas da população
        """
        viol_cap  = sum(1 for m in pop_metrics if m["capacidade_penalty"] > 0)
        viol_idle = sum(1 for m in pop_metrics if m["ociosidade_penalty"] > 0)
        viol_bal  = sum(1 for m in pop_metrics if m["balanceamento_penalty"] > 0)

        n = len(pop_metrics)

        self.cap_factor  = 1 + viol_cap  / n
        self.idle_factor = 1 + viol_idle / n
        self.bal_factor  = 1 + viol_bal  / n