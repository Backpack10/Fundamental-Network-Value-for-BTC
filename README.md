Bitcoin Regime-Aware Fundamental Valuation Model
Overview
This repository implements a regime-aware fundamental valuation framework for Bitcoin.
The model estimates a slow-moving fundamental value using:
On-chain economic throughput
Network adoption
Investor cost basis
Network security economics
Outputs:
Fundamental market cap
Fundamental price per BTC
Mispricing (% deviation from fundamental value)
Historical valuation percentile
Regime classification
This is a valuation state model, not a short-term trading signal.
Valuation Components
1. NVT (Economic Throughput)
Input
On-chain transaction value (USD)
Source: Blockchain.com
Formula
MarketCap_NVT = TransactionValue_USD × TargetNVT
Target NVT is calibrated historically.
Captures network usage relative to valuation.
2. Network Effects (Adoption Model)
Input
Active Bitcoin addresses
Source: CoinMetrics
Formula
MarketCap_Network = k × (ActiveAddresses)^α
Parameters k and α estimated via log-linear regression.
Captures nonlinear adoption-driven value.
3. MVRV (Cost Basis Anchor)
Inputs
Spot price
Realized price proxy (rolling historical average)
Circulating supply
Formula
MarketCap_MVRV = Supply × RealizedPrice
Captures investor positioning and cycle behavior.
4. Production Cost (Security Floor)
Inputs
Hashrate (mempool.space)
ASIC efficiency assumption
Energy cost assumption
Annual BTC issuance
Formula
CostPerBTC =
(Hashrate × Efficiency × 24 × 365 × EnergyCost)
÷ AnnualBTCIssued
MarketCap_Production = CostPerBTC × Supply
Acts as a floor in stress regimes.
Regime Classification
Regimes are determined using:
MVRV ratio
Distance from production cost
Regimes:
Capitulation
Accumulation
Expansion
Mania
Each regime applies different weights to the valuation components.
Fundamental Value
FundamentalMarketCap =
Σ (weight_i × MarketCap_i)
FundamentalPrice =
FundamentalMarketCap ÷ Supply
Mispricing:
Mispricing =
(SpotPrice − FundamentalPrice)
÷ FundamentalPrice
Mispricing percentiles classify valuation as:
CHEAP
NEUTRAL
EXPENSIVE
Backtest
Under development.
Intended Use
Designed for:
Long-horizon valuation assessment
Regime classification
Risk and exposure management
Not designed for:
Short-term trading
Monthly alpha extraction
Status
Active research framework.
Backtest and portfolio integration modules under development.
