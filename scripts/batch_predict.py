import argparse
import time

import mlflow.sklearn
import pandas as pd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        default="data/processed/test.csv",
        help="Input CSV file",
    )
    parser.add_argument(
        "--output",
        default="data/processed/batch_predictions.csv",
        help="Output CSV file",
    )
    args = parser.parse_args()

    df = pd.read_csv(args.input)

    # Load the champion model once.
    model = mlflow.sklearn.load_model("models:/churn@champion")

    # Keep only input features for prediction.
    features = df.drop(columns=["churn"], errors="ignore")

    # Predict all rows in one batch.
    start = time.perf_counter()

    probabilities = model.predict_proba(features)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)

    elapsed = time.perf_counter() - start

    result = df.copy()
    result["churn_probability"] = probabilities
    result["churn"] = predictions

    result.to_csv(args.output, index=False)

    print(f"Scored {len(result)} rows in {elapsed:.4f} seconds")
    print(f"Throughput: {len(result) / elapsed:.2f} rows/second")
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()
