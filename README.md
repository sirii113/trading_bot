# Binance Futures Testnet Trading Bot

## Features
- Place MARKET orders
- Place LIMIT orders
- BUY and SELL support
- Input validation
- Logging
- Error handling
- Binance Futures Testnet support

## Installation

```bash
pip install -r requirements.txt
```

## Setup

Create a `.env` file:

```
API_KEY=YOUR_API_KEY
API_SECRET=YOUR_API_SECRET
```

## Run MARKET Order

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

## Run LIMIT Order

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 120000
```