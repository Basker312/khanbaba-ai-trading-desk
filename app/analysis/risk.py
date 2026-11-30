"""Position sizing from the broker's own instrument specs. Calculation only."""
import math

import MetaTrader5 as mt5


def _per_unit_loss(info):
    """Account-currency loss per 1.0 price unit for 1 lot."""
    tick_value = info.trade_tick_value_loss or info.trade_tick_value
    if not info.trade_tick_size or not tick_value:
        return None
    return tick_value / info.trade_tick_size


def position_size(symbol, entry, stop, balance, risk_percent):
    info = mt5.symbol_info(symbol)
    per_unit = _per_unit_loss(info)
    dist = abs(entry - stop)
    if not per_unit or dist <= 0:
        return None
    loss_per_lot = dist * per_unit
    risk_amount = balance * risk_percent / 100
    step = info.volume_step or 0.01
    lots = math.floor(risk_amount / loss_per_lot / step + 1e-9) * step
    lots = round(min(lots, info.volume_max), 3)
    return {
        "risk_amount": risk_amount,
        "lots": lots,
        "ok": lots >= info.volume_min,
        "min_lot": info.volume_min,
        "risk_at_min_lot": info.volume_min * loss_per_lot,
        "loss_per_lot": loss_per_lot,
    }


def value_of_move(symbol, dist, lots):
    info = mt5.symbol_info(symbol)
    tv = info.trade_tick_value_profit or info.trade_tick_value
    if not info.trade_tick_size or not tv:
        return None
    return dist / info.trade_tick_size * tv * lots
