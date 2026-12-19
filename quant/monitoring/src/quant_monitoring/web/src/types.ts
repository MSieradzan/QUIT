// Mirrors the pydantic response models in
// quant/monitoring/src/quant_monitoring/api/routes.py (design.md §3.7) field-for-field.
// Decimal columns are serialized by pydantic as JSON strings; they're typed `string` here
// and never parsed to `number` for display, matching CLAUDE.md §2's Decimal rule.

export interface StrategyOut {
  id: string
  version: string
  enabled: boolean
  stage: string
}

export interface PositionOut {
  strategy_id: string
  instrument_id: string
  net_qty: string
  avg_price: string
  updated_at: string
}

export interface LiveEvaluationMetricsOut {
  id: string
  strategy_id: string
  computed_at: string
  window_start: string
  window_end: string
  pnl: string
  sharpe: string | null
  sortino: string | null
  max_drawdown: string | null
  win_rate: string | null
}

export interface BrokerPositionOut {
  instrument_id: string
  net_qty: string
  as_of: string
}

export interface InstrumentPositionsOut {
  instrument_id: string
  strategy_positions: PositionOut[]
  broker_position: BrokerPositionOut | null
}

export interface RiskEventOut {
  id: string
  scope: string
  reason: string
  action: string
  triggered_at: string
  cleared_at: string | null
}

export interface FillOut {
  fill_id: string
  order_id: string
  broker_fill_id: string | null
  qty: string
  price: string
  fill_time: string
}

export interface OrderOut {
  order_id: string
  strategy_id: string
  instrument_id: string
  side: string
  requested_qty: string
  status: string
  broker_order_id: string | null
  created_at: string
  updated_at: string
  fills: FillOut[]
}
