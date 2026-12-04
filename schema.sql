CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE TABLE holdings (
    book_id uuid NOT NULL, ordinal integer NOT NULL, symbol text NOT NULL,
    market_value numeric NOT NULL CHECK (market_value >= 0),
    PRIMARY KEY (book_id, symbol), UNIQUE (book_id, ordinal)
);
CREATE TABLE daily_prices (
    symbol text NOT NULL, day date NOT NULL, close numeric NOT NULL CHECK (close > 0),
    volume bigint NOT NULL CHECK (volume >= 0), PRIMARY KEY (symbol, day)
);
SELECT create_hypertable('daily_prices', 'day');
