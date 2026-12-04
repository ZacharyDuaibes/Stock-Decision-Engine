import argparse
import csv
from core import holdings, weights, scenario
from pathlib import Path


def position_weights(csv_path):
    with csv_path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not {"symbol", "market_value"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV must contain symbol and market_value columns.")
        return weights(holdings((row["symbol"], row["market_value"]) for row in reader))


def main():
    parser = argparse.ArgumentParser(
        description="Rank portfolio holdings and simulate price shocks."
    )
    parser.add_argument("csv_path", type=Path, help="Path to a holdings CSV.")
    parser.add_argument(
        "--shock",
        action="append",
        nargs=2,
        metavar=("SYMBOL", "PERCENT"),
        help="Simulate a price change, e.g. --shock AAA -20. May be repeated.",
    )
    args = parser.parse_args()

    try:
        weights = position_weights(args.csv_path)
    except (OSError, csv.Error, ValueError) as error:
        parser.error(str(error))

    if not args.shock:
        for symbol, weight in weights.items():
            print(f"{symbol}: {weight:.1%}")
        return
    try:
        portfolio_impact, rows = scenario(weights, args.shock)
    except ValueError as error:
        parser.error(str(error))

    print(f"Portfolio impact: {portfolio_impact:+.1%}")
    print(f"{'Symbol':<10}{'Before':>10}{'After':>10}{'Impact (pp)':>14}")

    for symbol, weight, new_weight, contribution_pp in rows:
        after = f"{new_weight:.1%}" if new_weight is not None else "N/A"
        print(f"{symbol:<10}{weight:>10.1%}{after:>10}{contribution_pp:>+14.1f}")


if __name__ == "__main__":
    main()
