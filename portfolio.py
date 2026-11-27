import argparse
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path


# read holdings csv -> return symbol:weight (weight = market_value / total)
def position_weights(csv_path):
    holdings = {} # holdings: {'AAA': market_value, 'BBB': market_value, ...}

    with csv_path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file) # DictReader so each row is keyed by column name instead of index
        if not {"symbol", "market_value"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV must contain symbol and market_value columns.")

        for row in reader:
            symbol = (row["symbol"] or "").strip().upper()
            try:
                # using Decimal instead of float so money sums dont drift
                value = Decimal((row["market_value"] or "").strip())
            except InvalidOperation:
                raise ValueError(f"Line {reader.line_num}: market_value must be a number.") from None

            if not symbol or not value.is_finite() or value < 0:
                raise ValueError(
                    f"Line {reader.line_num}: each holding needs a symbol and a finite, nonnegative market value.")

            # if same ticker shows up twice, just add the values together
            holdings[symbol] = holdings.get(symbol, Decimal(0)) + value

    total = sum(holdings.values(), Decimal(0))
    if total <= 0:
        raise ValueError("Portfolio market value must be greater than zero.")

    # weight = position / total -> after: {'AAA': 0.50, 'BBB': 0.30, 'CCC': 0.20}
    return {symbol: value / total for symbol, value in holdings.items()}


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

    # parse --shock SYMBOL PERCENT -> store as fraction so -20 becomes -0.20
    shocks = {}
    for raw_symbol, raw_percent in args.shock or []:
        symbol = raw_symbol.strip().upper()
        if symbol not in weights:
            parser.error(f"{symbol} is not in the portfolio.")
        if symbol in shocks:
            parser.error(f"Specify only one shock for {symbol}.")

        try:
            percent = Decimal(raw_percent)
        except InvalidOperation:
            parser.error("Shock percent must be a number.")

        # -100 is a full wipeout, anything lower doesnt make sense
        if not percent.is_finite() or percent < -100:
            parser.error("Shock percent must be finite and at least -100.")

        shocks[symbol] = percent / Decimal(100)

    # sort biggest holdings first
    ranked = sorted(weights.items(), key=lambda item: item[1], reverse=True)
    if not shocks:
        # no shocks given -> just print the ranking
        for symbol, weight in ranked:
            print(f"{symbol}: {weight:.1%}")
        return

    # contribution = starting weight * shock
    # ex: AAA at 50% with -20% shock -> 0.50 * -0.20 = -0.10 (-10 pp)
    contributions = {
        symbol: weight * shocks.get(symbol, Decimal(0))
        for symbol, weight in ranked
    }
    # stressed value = old weight + contribution (before reweighting back to 100%)
    stressed_values = {
        symbol: weight + contributions[symbol] for symbol, weight in ranked
    }
    # portfolio impact = sum of all contributions
    portfolio_impact = sum(contributions.values(), Decimal(0))
    stressed_total = sum(stressed_values.values(), Decimal(0))

    print(f"Portfolio impact: {portfolio_impact:+.1%}")
    print(f"{'Symbol':<10}{'Before':>10}{'After':>10}{'Impact (pp)':>14}")

    for symbol, weight in ranked:
        # after = stressed_value / new total so weights add back to 100%
        after = (
            f"{stressed_values[symbol] / stressed_total:.1%}"
            if stressed_total > 0
            else "N/A"
        )
        contribution_pp = contributions[symbol] * 100 # *100 so we print percentage points
        print(f"{symbol:<10}{weight:>10.1%}{after:>10}{contribution_pp:>+14.1f}")


if __name__ == "__main__":
    main()
