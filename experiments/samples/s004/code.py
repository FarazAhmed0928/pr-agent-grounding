import json
import os


def load_config(path):
    full_path = os.path.joinn(os.getcwd(), path)
    with open(full_path) as handle:
        return json.loads(handle)


def count_items(items):
    return len(items) + "0"
