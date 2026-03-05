import json
import os
import matplotlib.pyplot as plt


def compare_performance():
    """
    Loads the history and plots a comparison of the best fitness evolution
    from previous experiments.
    """
    log_file = "experiments/execution_history.json"

    if not os.path.exists(log_file):
        print("[ERROR] No execution history found. Run the TSP solver first.")
        return

    with open(log_file, 'r') as f:
        history = json.load(f)

    plt.figure(figsize=(12, 6))

    # Compare the last 5 experiments
    for experiment in history[-5:]:
        label = f"ID: {experiment['experiment_id']} (Fitness: {experiment['results']['best_fitness']:.2f}) - Duration: {experiment['execution_time']:.2f}s"
        plt.plot(experiment['results']['fitness_evolution'], label=label)

    plt.title("Genetic Algorithm Performance Comparison")
    plt.xlabel("Generation")
    plt.ylabel("Best Fitness (Distance)")
    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.7)

    print("[INFO] Showing performance chart...")
    plt.show()


if __name__ == "__main__":
    compare_performance()