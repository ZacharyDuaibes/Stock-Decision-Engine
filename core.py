from decimal import Decimal, InvalidOperation


def holdings(rows):
    values = {}
    for line, (symbol, raw) in enumerate(rows, 2):
        symbol = (symbol or "").strip().upper()
        try:
            value = Decimal((raw or "").strip())
        except InvalidOperation:
            raise ValueError(f"Line {line}: market_value must be a number.") from None
        if not symbol or not value.is_finite() or value < 0:
            raise ValueError(
                f"Line {line}: each holding needs a symbol and a finite, nonnegative market value."
            )
        values[symbol] = values.get(symbol, Decimal(0)) + value
    if sum(values.values()) <= 0:
        raise ValueError("Portfolio market value must be greater than zero.")
    return values


def weights(values):
    total = sum(values.values())
    ordered = sorted(values, key=values.get, reverse=True)
    return {symbol: values[symbol] / total for symbol in ordered}


def scenario(ranked, entries):
    shocks = {}
    for symbol, raw in entries:
        symbol = symbol.strip().upper()
        if symbol not in ranked:
            raise ValueError(f"{symbol} is not in the portfolio.")
        if symbol in shocks:
            raise ValueError(f"Specify only one shock for {symbol}.")
        try:
            percent = Decimal(raw)
        except InvalidOperation:
            raise ValueError("Shock percent must be a number.") from None
        if not percent.is_finite() or percent < -100:
            raise ValueError("Shock percent must be finite and at least -100.")
        shocks[symbol] = percent / 100
    changes = {s: w * shocks.get(s, 0) for s, w in ranked.items()}
    stressed = {s: w + changes[s] for s, w in ranked.items()}
    total = sum(stressed.values())
    return sum(changes.values()), [
        (s, w, stressed[s] / total if total else None, changes[s] * 100)
        for s, w in ranked.items()
    ]
