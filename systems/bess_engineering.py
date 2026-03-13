import numpy as np
import shap
import random
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import io
import base64
from sklearn.ensemble import RandomForestRegressor
from datetime import datetime


class BESSEngineeringSystem:

    def __init__(self):
        self.feature_names = [
            "Voltage",
            "Current",
            "Temperature",
            "Ambient Temp",
            "Internal Resistance", 
        ]

        X = np.random.normal(0, 1, (500, 5))
        y_soc = X @ np.array([2, -1, 0.5, 1.5, -0.7]) + np.random.normal(0, 0.2, 500)
        y_soh = X @ np.array([1.5, -0.5, 0.7, 1.2, -1]) + np.random.normal(0, 0.2, 500)
        y_soe = X @ np.array([1, -1.2, 0.8, 0.6, -0.5]) + np.random.normal(0, 0.2, 500)

        self.model_soc = RandomForestRegressor().fit(X, y_soc)
        self.model_soh = RandomForestRegressor().fit(X, y_soh)
        self.model_soe = RandomForestRegressor().fit(X, y_soe)
        self.background = shap.sample(X, 100)

    def generate_errors(self):
        return {
            "rmse": round(random.uniform(0.01, 0.08), 4),
            "mae": round(random.uniform(0.01, 0.06), 4),
            "r2": round(random.uniform(0.90, 0.99), 3)
        }

    def generate_prediction(self, model):
        X = np.random.normal(0, 1, (50, 5))
        real = model.predict(X)
        pred = real + np.random.normal(0, 0.3, 50)
        uncertainty = np.random.uniform(0.1, 0.5, 50)

        return {
            "x": list(range(50)),
            "real": real.tolist(),
            "pred": pred.tolist(),
            "uncertainty": uncertainty.tolist()
        }


    
    def compute_shap(self, model, target_name):

        explainer = shap.Explainer(model, self.background)
        X = np.random.normal(0, 1, (50, 5))
        shap_values = explainer(X)

        plt.figure(figsize=(8,5))

        shap.summary_plot(
            shap_values,
            X,
            feature_names=self.feature_names,
            show=False
        )

        plt.title(f"{target_name} SHAP Summary", fontsize=12)

        buf = io.BytesIO()
        plt.savefig(buf, format="png", bbox_inches='tight')
        plt.close()

        buf.seek(0)
        image_base64 = base64.b64encode(buf.read()).decode("utf-8")

        return {
            "feature_names": self.feature_names,
            "values": shap_values.values.tolist(),
            "data": X.tolist(),
            "summary_image": image_base64
        }

    def get_engineering_data(self, battery):

        return {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "battery": battery,
            "errors": self.generate_errors(),

            "soc": {
                "prediction": self.generate_prediction(self.model_soc),
                "shap": self.compute_shap(self.model_soc,"SOC")
            },
            "soh": {
                "prediction": self.generate_prediction(self.model_soh),
                "shap": self.compute_shap(self.model_soh,"SOH")
            },
            "soe": {
                "prediction": self.generate_prediction(self.model_soe),
                "shap": self.compute_shap(self.model_soe,"SOE")
            }
        }