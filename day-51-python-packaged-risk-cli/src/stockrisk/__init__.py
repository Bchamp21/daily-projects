"""stockrisk: price-series risk metrics (stdlib only)."""
from .metrics import (load_prices, daily_returns, annualized_vol,
                      max_drawdown, sharpe, summarize)

__all__ = ["load_prices", "daily_returns", "annualized_vol",
           "max_drawdown", "sharpe", "summarize"]
__version__ = "0.1.0"
