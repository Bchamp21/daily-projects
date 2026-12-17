-- Reference table: which ticker belongs to which sector, and shares outstanding
CREATE SCHEMA IF NOT EXISTS market.ref;
CREATE OR REPLACE TABLE market.ref.sector_constituents (ticker STRING, sector STRING, shares DOUBLE);
INSERT INTO market.ref.sector_constituents VALUES
  ('AAPL','TECH',10), ('MSFT','TECH',5), ('NVDA','TECH',20),
  ('JPM','FIN',4), ('GS','FIN',2), ('XOM','ENERGY',10);
