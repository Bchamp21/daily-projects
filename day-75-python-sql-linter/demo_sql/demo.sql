-- demo: one file with a few problems
select * from silver.prices;                       -- L001 warn
select ticker, count(*) from silver.prices group by ticker;   -- fine
delete from bronze.prices_raw;                     -- L002 error
update silver.prices set close = round(close, 2)
  where trade_date >= '2026-12-01';                -- fine, has WHERE
drop table gold.tmp_candles;                       -- L004 warn
select 'no; split here' as note;                   -- fine
