import json
import os
from datetime import datetime


def save_experiment_results(config, fitness_history, best_route, execution_time, experiment_id = None):
    """
        Saves the current execution data into a persistent JSON file.
        """
    log_directory = "experiments"
    log_file = os.path.join(log_directory, "execution_history.json")

    # Ensure the directory exists
    if not os.path.exists(log_directory):
        os.makedirs(log_directory)

    # Prepare current run data
    experiment_data = {
        "experiment_id": datetime.now().strftime("%Y%m%d_%H%M%S") if experiment_id is None else experiment_id,
        "timestamp": datetime.now().isoformat(),
        "execution_time": execution_time,
        "parameters": config,
        "results": {
            "best_fitness": min(fitness_history) if fitness_history else None,
            "generations": len(fitness_history),
            "fitness_evolution": fitness_history,  # Needed for progress charts
            "route_indices": best_route
        }
    }

    # Load existing history
    history = []
    if os.path.exists(log_file):
        with open(log_file, 'r') as f:
            try:
                history = json.load(f)
            except json.JSONDecodeError:
                history = []

    # Append and save
    history.append(experiment_data)
    with open(log_file, 'w') as f:
        json.dump(history, f, indent=4)

    print(f"\n[SUCCESS] Experiment saved with ID: {experiment_data['experiment_id']}")