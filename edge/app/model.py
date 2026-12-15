"""Stand-in for our trained model. The model file is encrypted; the key must be
supplied at run time. The output is the Health Indicator (HI): it is low while
the structure is healthy and rises as the structure degrades.
"""

import json

from cryptography.fernet import Fernet


class HealthModel:
    def __init__(self, model_path: str, key: str):
        with open(model_path, "rb") as f:
            params = json.loads(Fernet(key.encode()).decrypt(f.read()))
        self.version = params["version"]
        self.mean = params["mean"]
        self.scale = params["scale"]
        self.weights = params["weights"]
        self.bias = params["bias"]

    def predict(self, feats: list[float]) -> float:
        z = self.bias + sum(
            w * (x - m) / s for w, x, m, s in zip(self.weights, feats, self.mean, self.scale)
        )
        return max(0.0, z)
