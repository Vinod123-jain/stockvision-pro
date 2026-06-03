"""
StockVision Pro - AI-Powered Stock Market Recommendation System
Flask Application - Main Entry Point
"""

import os
import sqlite3
import json
import random
import hashlib
import secrets
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, jsonify)
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import yfinance as yf
import pandas as pd
import numpy as np

# ── Load environment ──────────────────────────────────────────────────────────
load_dotenv()

# ── Flask app ─────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'stockvision-secret-2024')

# ── Mail config ───────────────────────────────────────────────────────────────
app.config['MAIL_SERVER']         = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT']           = int(os.getenv('MAIL_PORT', 587))
app.config['MAIL_USE_TLS']        = os.getenv('MAIL_USE_TLS', 'True') == 'True'
app.config['MAIL_USERNAME']       = os.getenv('MAIL_USERNAME', '')
app.config['MAIL_PASSWORD']       = os.getenv('MAIL_PASSWORD', '')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER', '')
BASE_URL = os.getenv('BASE_URL', 'http://127.0.0.1:5000')

mail = Mail(app)

# ── Database path ─────────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(__file__), 'stockvision.db')


# ─────────────────────────────────────────────────────────────────────────────
# DATABASE HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def get_db():
    """Open a new SQLite connection with safe settings."""
    conn = sqlite3.connect(DB_PATH, timeout=20, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create all tables if they don't exist."""
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL UNIQUE,
                email         TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                is_verified   INTEGER DEFAULT 0,
                verify_token  TEXT,
                reset_token   TEXT,
                reset_expiry  TEXT,
                created_at    TEXT    DEFAULT (datetime('now')),
                dark_mode     INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS portfolio (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL,
                symbol       TEXT    NOT NULL,
                company_name TEXT,
                quantity     REAL    NOT NULL DEFAULT 0,
                avg_price    REAL    NOT NULL DEFAULT 0,
                bought_at    TEXT    DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS history (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL,
                symbol       TEXT    NOT NULL,
                company_name TEXT,
                action       TEXT    NOT NULL,
                quantity     REAL    NOT NULL,
                price        REAL    NOT NULL,
                total_value  REAL    NOT NULL,
                traded_at    TEXT    DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS watchlist (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                symbol     TEXT    NOT NULL,
                added_at   TEXT    DEFAULT (datetime('now')),
                UNIQUE(user_id, symbol),
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL,
                symbol       TEXT    NOT NULL,
                target_price REAL    NOT NULL,
                condition    TEXT    NOT NULL,
                is_active    INTEGER DEFAULT 1,
                created_at   TEXT    DEFAULT (datetime('now')),
                triggered_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS search_history (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                symbol     TEXT    NOT NULL,
                searched_at TEXT   DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
        """)
        conn.commit()
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# AUTH HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to continue.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def current_user():
    if 'user_id' not in session:
        return None
    conn = get_db()
    try:
        user = conn.execute('SELECT * FROM users WHERE id=?',
                            (session['user_id'],)).fetchone()
        return user
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# STOCK DATA HELPERS
# ─────────────────────────────────────────────────────────────────────────────

POPULAR_STOCKS = {

    'US': [
        'AAPL','TSLA','MSFT','NVDA','GOOGL','AMZN','META','AMD','NFLX',
        'BABA','JPM','V','MA','PYPL','INTC','ORCL','CRM','ADBE','QCOM',
        'BAC','WMT','KO','PEP','JNJ','PFE','XOM','CVX','GS','UNH','DIS',
        'IBM','CSCO','AVGO','SHOP','UBER','LYFT','ABNB','SPOT','SNOW',
        'PLTR','SQ','COIN','RBLX','ZM','CAT','GE','BA','NKE','MCD',
        'SBUX','HD','LOW','COST','TGT','MRNA','LLY','ABBV','GILD',
        'BMY','CVS','TMO','BLK','AXP','MS','WFC','C','F','GM',
        'RIVN','LCID','NIO','COP','SLB','OXY'
    ],

    'IN': [
        'RELIANCE.NS','TCS.NS','INFY.NS','HDFCBANK.NS','ICICIBANK.NS',
        'HINDUNILVR.NS','SBIN.NS','BAJFINANCE.NS','BHARTIARTL.NS',
        'KOTAKBANK.NS','ITC.NS','AXISBANK.NS','LT.NS','WIPRO.NS',
        'MARUTI.NS','SUNPHARMA.NS','TITAN.NS','ULTRACEMCO.NS',
        'NESTLEIND.NS','POWERGRID.NS','NTPC.NS','ONGC.NS',
        'TATAMOTORS.NS','TATASTEEL.NS','ADANIENT.NS',

        'HCLTECH.NS','TECHM.NS','ASIANPAINT.NS','BAJAJFINSV.NS',
        'HDFCLIFE.NS','SBILIFE.NS','DRREDDY.NS','CIPLA.NS',
        'DIVISLAB.NS','APOLLOHOSP.NS','M_M.NS','HEROMOTOCO.NS',
        'EICHERMOT.NS','BAJAJ-AUTO.NS','GRASIM.NS','JSWSTEEL.NS',
        'HINDALCO.NS','COALINDIA.NS','ADANIPORTS.NS','BRITANNIA.NS',
        'TATACONSUM.NS','DABUR.NS','GODREJCP.NS','PIDILITIND.NS',
        'DMART.NS','TRENT.NS','NYKAA.NS','ZOMATO.NS','PAYTM.NS',
        'NAUKRI.NS','IRCTC.NS','INDIGO.NS','HAL.NS','BEL.NS',
        'BHEL.NS','SAIL.NS','VEDL.NS','BPCL.NS','IOC.NS',
        'GAIL.NS','HINDPETRO.NS','TATAPOWER.NS','BANKBARODA.NS',
        'PNB.NS','CANBK.NS','IDFCFIRSTB.NS','FEDERALBNK.NS',
        'LICHSGFIN.NS','CHOLAFIN.NS','MUTHOOTFIN.NS'
    ]
}


SECTORS = {

    'IT': [
        'TCS.NS','INFY.NS','WIPRO.NS','TECHM.NS','HCLTECH.NS',
        'AAPL','MSFT','GOOGL','META','NVDA','AMD','ORCL','IBM','CSCO'
    ],

    'Banking': [
        'HDFCBANK.NS','ICICIBANK.NS','SBIN.NS','KOTAKBANK.NS',
        'AXISBANK.NS','BANKBARODA.NS','PNB.NS','CANBK.NS',
        'IDFCFIRSTB.NS','FEDERALBNK.NS',
        'JPM','BAC','GS','WFC','C','MS','AXP'
    ],

    'Pharma': [
        'SUNPHARMA.NS','DRREDDY.NS','CIPLA.NS','DIVISLAB.NS',
        'APOLLOHOSP.NS','PFE','JNJ','ABBV','MRNA',
        'LLY','GILD','BMY','CVS','TMO'
    ],

    'Automobile': [
        'MARUTI.NS','TATAMOTORS.NS','M_M.NS',
        'HEROMOTOCO.NS','EICHERMOT.NS','BAJAJ-AUTO.NS',
        'TSLA','F','GM','RIVN','LCID','NIO'
    ],

    'Energy': [
        'RELIANCE.NS','ONGC.NS','NTPC.NS','POWERGRID.NS',
        'BPCL.NS','IOC.NS','GAIL.NS','HINDPETRO.NS',
        'TATAPOWER.NS','XOM','CVX','COP','SLB','OXY'
    ],

    'FMCG': [
        'HINDUNILVR.NS','ITC.NS','NESTLEIND.NS',
        'BRITANNIA.NS','DABUR.NS','GODREJCP.NS',
        'KO','PEP','WMT','COST','TGT','MCD','SBUX'
    ],

    'Finance': [
        'BAJFINANCE.NS','BAJAJFINSV.NS','HDFCLIFE.NS',
        'SBILIFE.NS','LICHSGFIN.NS','CHOLAFIN.NS',
        'MUTHOOTFIN.NS','V','MA','PYPL','BLK'
    ],

    'Retail': [
        'DMART.NS','TRENT.NS','NYKAA.NS',
        'AMZN','SHOP','WMT','COST','HD','LOW'
    ],

    'Telecom': [
        'BHARTIARTL.NS','RELIANCE.NS',
        'VZ','T','TMUS'
    ],

    'Entertainment': [
        'NFLX','DIS','SPOT','RBLX'
    ],

    'Travel': [
        'INDIGO.NS','IRCTC.NS','ABNB','UBER','LYFT'
    ],

    'Defence': [
        'HAL.NS','BEL.NS','BHEL.NS','BA','GE'
    ]
}

INDEX_STOCKS = {
    "NIFTY 50": [
        "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS",
        "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "LT.NS", "AXISBANK.NS",
        "KOTAKBANK.NS", "HINDUNILVR.NS", "BAJFINANCE.NS", "MARUTI.NS",
        "SUNPHARMA.NS", "TITAN.NS", "ULTRACEMCO.NS", "NESTLEIND.NS",
        "POWERGRID.NS", "NTPC.NS", "ONGC.NS", "TATAMOTORS.NS",
        "TATASTEEL.NS", "ADANIENT.NS", "ADANIPORTS.NS", "HCLTECH.NS",
        "TECHM.NS", "ASIANPAINT.NS", "BAJAJFINSV.NS", "HDFCLIFE.NS",
        "SBILIFE.NS", "DRREDDY.NS", "CIPLA.NS", "DIVISLAB.NS",
        "APOLLOHOSP.NS", "M_M.NS", "HEROMOTOCO.NS", "EICHERMOT.NS",
        "BAJAJ-AUTO.NS", "GRASIM.NS", "JSWSTEEL.NS", "HINDALCO.NS",
        "COALINDIA.NS", "BRITANNIA.NS", "TATACONSUM.NS", "BPCL.NS",
        "IOC.NS", "GAIL.NS", "TATAPOWER.NS", "WIPRO.NS"
    ],

    "SENSEX": [
        "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS",
        "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "LT.NS", "AXISBANK.NS",
        "KOTAKBANK.NS", "HINDUNILVR.NS", "BAJFINANCE.NS", "MARUTI.NS",
        "SUNPHARMA.NS", "TITAN.NS", "ULTRACEMCO.NS", "NESTLEIND.NS",
        "POWERGRID.NS", "NTPC.NS", "ONGC.NS", "TATAMOTORS.NS",
        "TATASTEEL.NS", "ASIANPAINT.NS", "BAJAJFINSV.NS", "HCLTECH.NS",
        "TECHM.NS", "WIPRO.NS", "M_M.NS", "INDUSINDBK.NS"
    ],

    "BANK NIFTY": [
        "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "AXISBANK.NS",
        "KOTAKBANK.NS", "BANKBARODA.NS", "PNB.NS", "CANBK.NS",
        "IDFCFIRSTB.NS", "FEDERALBNK.NS", "INDUSINDBK.NS",
        "AUBANK.NS"
    ]
}


def safe_float(val, default=0.0):
    try:
        f = float(val)
        return f if not (f != f or f == float('inf') or f == float('-inf')) else default
    except Exception:
        return default


def fetch_stock_info(symbol: str) -> dict:
    """Fetch stock info from yfinance with error handling."""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info or {}
        hist = ticker.history(period='1d', interval='1m')

        price = safe_float(info.get('currentPrice') or
                           info.get('regularMarketPrice') or
                           (hist['Close'].iloc[-1] if not hist.empty else 0))

        prev_close = safe_float(info.get('previousClose') or
                                info.get('regularMarketPreviousClose') or price)
        change = price - prev_close
        change_pct = (change / prev_close * 100) if prev_close else 0

        return {
            'symbol':        symbol,
            'name':          info.get('longName') or info.get('shortName') or symbol,
            'price':         round(price, 2),
            'prev_close':    round(prev_close, 2),
            'change':        round(change, 2),
            'change_pct':    round(change_pct, 2),
            'open':          safe_float(info.get('open') or info.get('regularMarketOpen')),
            'high':          safe_float(info.get('dayHigh') or info.get('regularMarketDayHigh')),
            'low':           safe_float(info.get('dayLow') or info.get('regularMarketDayLow')),
            'volume':        info.get('volume') or info.get('regularMarketVolume') or 0,
            'market_cap':    info.get('marketCap') or 0,
            'pe_ratio':      safe_float(info.get('trailingPE')),
            'week52_high':   safe_float(info.get('fiftyTwoWeekHigh')),
            'week52_low':    safe_float(info.get('fiftyTwoWeekLow')),
            'sector':        info.get('sector') or 'N/A',
            'industry':      info.get('industry') or 'N/A',
            'description':   (info.get('longBusinessSummary') or '')[:400],
            'currency':      info.get('currency') or 'USD',
        }
    except Exception as e:
        return {'symbol': symbol, 'name': symbol, 'price': 0,
                'error': str(e), 'change': 0, 'change_pct': 0}


def fetch_chart_data(symbol: str, period: str = '1y') -> dict:
    """Return OHLCV + technical indicators for Chart.js."""
    try:
        ticker = yf.Ticker(symbol)
        hist   = ticker.history(period=period)
        if hist.empty:
            return {}

        closes  = hist['Close'].round(2).tolist()
        dates   = [d.strftime('%Y-%m-%d') for d in hist.index]
        volumes = hist['Volume'].tolist()
        highs   = hist['High'].round(2).tolist()
        lows    = hist['Low'].round(2).tolist()
        opens   = hist['Open'].round(2).tolist()

        # SMA 20 / 50
        s = hist['Close']
        sma20 = s.rolling(20).mean().round(2).tolist()
        sma50 = s.rolling(50).mean().round(2).tolist()

        # RSI
        delta = s.diff()
        gain  = delta.clip(lower=0).rolling(14).mean()
        loss  = (-delta.clip(upper=0)).rolling(14).mean()
        rs    = gain / loss.replace(0, np.nan)
        rsi   = (100 - 100 / (1 + rs)).round(2).tolist()

        # MACD
        ema12 = s.ewm(span=12, adjust=False).mean()
        ema26 = s.ewm(span=26, adjust=False).mean()
        macd  = (ema12 - ema26).round(2).tolist()
        signal= (ema12 - ema26).ewm(span=9, adjust=False).mean().round(2).tolist()

        return {
            'dates': dates, 'closes': closes, 'volumes': volumes,
            'highs': highs, 'lows': lows, 'opens': opens,
            'sma20': sma20, 'sma50': sma50,
            'rsi': rsi, 'macd': macd, 'signal': signal,
        }
    except Exception:
        return {}


def get_recommendation(symbol: str) -> dict:
    """Simple rule-based Buy/Sell/Hold recommendation."""
    try:
        ticker = yf.Ticker(symbol)
        hist   = ticker.history(period='6mo')
        if hist.empty or len(hist) < 30:
            return {'action': 'HOLD', 'confidence': 50, 'reason': 'Insufficient data'}

        close = hist['Close']
        sma20 = close.rolling(20).mean().iloc[-1]
        sma50 = close.rolling(50).mean().iloc[-1]
        price = close.iloc[-1]

        delta = close.diff()
        gain  = delta.clip(lower=0).rolling(14).mean().iloc[-1]
        loss  = abs(delta.clip(upper=0)).rolling(14).mean().iloc[-1]
        rsi   = 100 - 100 / (1 + gain / loss) if loss != 0 else 50

        ema12  = close.ewm(span=12, adjust=False).mean().iloc[-1]
        ema26  = close.ewm(span=26, adjust=False).mean().iloc[-1]
        macd_v = ema12 - ema26

        score = 0
        reasons = []

        if price > sma20: score += 1; reasons.append('Price above SMA20')
        else: score -= 1; reasons.append('Price below SMA20')
        if price > sma50: score += 1; reasons.append('Price above SMA50')
        else: score -= 1; reasons.append('Price below SMA50')
        if rsi < 35: score += 2; reasons.append(f'RSI oversold ({rsi:.0f})')
        elif rsi > 65: score -= 2; reasons.append(f'RSI overbought ({rsi:.0f})')
        if macd_v > 0: score += 1; reasons.append('Positive MACD')
        else: score -= 1; reasons.append('Negative MACD')

        if score >= 2:
            action = 'BUY'
            confidence = min(95, 55 + score * 8)
        elif score <= -2:
            action = 'SELL'
            confidence = min(95, 55 + abs(score) * 8)
        else:
            action = 'HOLD'
            confidence = 50

        risk = 'LOW' if rsi < 40 else ('HIGH' if rsi > 70 else 'MEDIUM')
        return {
            'action': action, 'confidence': int(confidence),
            'rsi': round(rsi, 2), 'macd': round(macd_v, 4),
            'sma20': round(sma20, 2), 'sma50': round(sma50, 2),
            'risk': risk, 'reasons': reasons[:3],
        }
    except Exception:
        return {'action': 'HOLD', 'confidence': 50, 'risk': 'MEDIUM', 'reasons': []}


def ml_predict(symbol: str) -> dict:
    """Linear Regression prediction for next 7 days."""
    try:
        from sklearn.linear_model import LinearRegression
        ticker = yf.Ticker(symbol)
        hist   = ticker.history(period='1y')
        if len(hist) < 60:
            return {}

        close = hist['Close'].values
        X = np.arange(len(close)).reshape(-1, 1)
        model = LinearRegression()
        model.fit(X, close)
        score = model.score(X, close)

        future_X = np.arange(len(close), len(close) + 7).reshape(-1, 1)
        preds = model.predict(future_X)

        last_date = hist.index[-1]
        future_dates = [(last_date + timedelta(days=i+1)).strftime('%Y-%m-%d')
                        for i in range(7)]

        # last 30 days for context
        hist_dates  = [d.strftime('%Y-%m-%d') for d in hist.index[-30:]]
        hist_prices = close[-30:].round(2).tolist()

        return {
            'future_dates':  future_dates,
            'future_prices': [round(p, 2) for p in preds],
            'hist_dates':    hist_dates,
            'hist_prices':   hist_prices,
            'accuracy':      round(score * 100, 1),
            'trend':         'UP' if preds[-1] > preds[0] else 'DOWN',
        }
    except Exception:
        return {}


def format_market_cap(mc):
    try:
        mc = float(mc)
        if mc >= 1e12: return f'${mc/1e12:.2f}T'
        if mc >= 1e9:  return f'${mc/1e9:.2f}B'
        if mc >= 1e6:  return f'${mc/1e6:.2f}M'
        return f'${mc:,.0f}'
    except Exception:
        return 'N/A'


def get_market_status():
    """Return NSE/BSE style market status with weekend and holiday check."""
    now = datetime.now()

    # Indian stock market normal session timing
    market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)

    # Add stock market / government holidays here
    holidays = [
        "2026-01-26",  # Republic Day
        "2026-03-06",  # Holi
        "2026-03-31",  # Ramzan Eid
        "2026-04-14",  # Dr Ambedkar Jayanti
        "2026-05-01",  # Maharashtra Day
        "2026-08-15",  # Independence Day
        "2026-08-27",  # Ganesh Chaturthi
        "2026-10-02",  # Gandhi Jayanti
        "2026-11-08",  # Diwali
        "2026-12-25",  # Christmas
    ]

    today = now.strftime("%Y-%m-%d")

    if now.weekday() >= 5:
        return {
            "status": "CLOSED",
            "text": "Weekend Holiday",
            "class": "badge-sell",
            "icon": "fa-calendar-xmark"
        }

    if today in holidays:
        return {
            "status": "CLOSED",
            "text": "Market Holiday",
            "class": "badge-sell",
            "icon": "fa-building-columns"
        }

    if market_open <= now <= market_close:
        return {
            "status": "OPEN",
            "text": "Market Open",
            "class": "badge-buy",
            "icon": "fa-circle-check"
        }

    return {
        "status": "CLOSED",
        "text": "Market Closed",
        "class": "badge-sell",
        "icon": "fa-circle-xmark"
    }


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def send_verification_email(user_email, username, token):
    try:
        link = f"{BASE_URL}/verify-email/{token}"
        msg = Message('Verify Your StockVision Pro Account',
                      recipients=[user_email])
        msg.html = f"""
        <div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;
                    background:#0f172a;color:#e2e8f0;padding:32px;border-radius:12px;">
            <h2 style="color:#38bdf8;">StockVision Pro</h2>
            <h3>Hello {username}, verify your email!</h3>
            <p>Click the button below to verify your account:</p>
            <a href="{link}" style="display:inline-block;background:#38bdf8;color:#0f172a;
               padding:12px 28px;border-radius:8px;text-decoration:none;font-weight:bold;">
               Verify Email
            </a>
            <p style="margin-top:20px;font-size:12px;color:#94a3b8;">
                Link expires in 24 hours. If you didn't register, ignore this.
            </p>
        </div>"""
        mail.send(msg)
        print("Verification email sent successfully")
        return True
    except Exception as e:
        print("VERIFICATION MAIL ERROR:", e)
        return False


def send_reset_email(user_email, username, token):
    try:
        link = f"{BASE_URL}/reset-password/{token}"
        msg = Message('Reset Your StockVision Pro Password',
                      recipients=[user_email])
        msg.html = f"""
        <div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;
                    background:#0f172a;color:#e2e8f0;padding:32px;border-radius:12px;">
            <h2 style="color:#38bdf8;">StockVision Pro</h2>
            <h3>Password Reset Request</h3>
            <p>Hello {username}, click below to reset your password:</p>
            <a href="{link}" style="display:inline-block;background:#f43f5e;color:#fff;
               padding:12px 28px;border-radius:8px;text-decoration:none;font-weight:bold;">
               Reset Password
            </a>
            <p style="margin-top:20px;font-size:12px;color:#94a3b8;">
                Link expires in 1 hour. If you didn't request this, ignore it.
            </p>
        </div>"""
        mail.send(msg)
        print("Reset email sent successfully")
        return True
    except Exception as e:
        print("RESET MAIL ERROR:", e)
        return False


def send_alert_email(user_email, symbol, condition, target_price, current_price):
    try:
        msg = Message(f'Price Alert Triggered: {symbol}', recipients=[user_email])
        msg.html = f"""
        <div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;
                    background:#0f172a;color:#e2e8f0;padding:32px;border-radius:12px;">
            <h2 style="color:#38bdf8;">StockVision Pro – Alert</h2>
            <p><b>{symbol}</b> has reached your target!</p>
            <p>Condition: Price {condition} ₹{target_price}</p>
            <p>Current Price: <b style="color:#4ade80;">₹{current_price}</b></p>
        </div>"""
        mail.send(msg)
        print("Alert email sent successfully")
        return True
    except Exception as e:
        print("ALERT MAIL ERROR:", e)
        return False


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – AUTH
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm_password', '')

        if not all([username, email, password, confirm]):
            flash('All fields are required.', 'danger')
            return render_template('register.html')

        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')

        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return render_template('register.html')

        conn = get_db()

        try:
            existing_username = conn.execute(
                "SELECT id FROM users WHERE LOWER(username)=LOWER(?)",
                (username,)
            ).fetchone()

            if existing_username:
                flash('Username already exists. Try another username.', 'danger')
                return render_template('register.html')

            existing_email = conn.execute(
                "SELECT id FROM users WHERE LOWER(email)=LOWER(?)",
                (email,)
            ).fetchone()

            if existing_email:
                flash('Email already exists. Try another email.', 'danger')
                return render_template('register.html')

            token = secrets.token_urlsafe(32)
            pw_hash = generate_password_hash(password)

            conn.execute(
                "INSERT INTO users (username, email, password_hash, verify_token, is_verified) VALUES (?, ?, ?, ?, ?)",
                (username, email, pw_hash, token, 0)
            )

            conn.commit()

            sent = send_verification_email(email, username, token)

            if sent:
                flash('Account created! Verification link sent to your email.', 'success')
            else:
                flash(f'Account created, but email failed. Dev link: {BASE_URL}/verify-email/{token}', 'warning')

            return redirect(url_for('login'))

        except Exception as e:
            conn.rollback()
            flash(f'Registration error: {str(e)}', 'danger')

        finally:
            conn.close()

    return render_template('register.html')


@app.route('/verify-email/<token>')
def verify_email(token):
    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM users WHERE verify_token=?", (token,)).fetchone()
        if not user:
            flash('Invalid or expired verification link.', 'danger')
            return redirect(url_for('login'))
        conn.execute("UPDATE users SET is_verified=1, verify_token=NULL WHERE id=?", (user['id'],))
        conn.commit()
        flash('Email verified! You can now login.', 'success')
        return redirect(url_for('login'))
    finally:
        conn.close()


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        conn = get_db()
        try:
            user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if not user or not check_password_hash(user['password_hash'], password):
                flash('Invalid email or password.', 'danger')
                return render_template('login.html')
            if not user['is_verified']:
                flash('Please verify your email first.', 'warning')
                return render_template('login.html')
            session['user_id']   = user['id']
            session['username']  = user['username']
            session['dark_mode'] = bool(user['dark_mode'])
            flash(f'Welcome back, {user["username"]}!', 'success')
            return redirect(url_for('dashboard'))
        finally:
            conn.close()
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))


@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        conn = get_db()
        try:
            user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if user:
                token  = secrets.token_urlsafe(32)
                expiry = (datetime.now() + timedelta(hours=1)).isoformat()
                conn.execute("UPDATE users SET reset_token=?, reset_expiry=? WHERE id=?",
                             (token, expiry, user['id']))
                conn.commit()
                sent = send_reset_email(email, user['username'], token)
                if not sent:
                    flash(f'Mail not configured. Reset link (dev only): /reset-password/{token}', 'info')
                    return redirect(url_for('forgot_password'))
            flash('If that email exists, a reset link has been sent.', 'info')
            return redirect(url_for('login'))
        finally:
            conn.close()
    return render_template('forgot_password.html')


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM users WHERE reset_token=?", (token,)).fetchone()
        if not user:
            flash('Invalid or expired reset link.', 'danger')
            return redirect(url_for('login'))
        if datetime.fromisoformat(user['reset_expiry']) < datetime.now():
            flash('Reset link has expired.', 'danger')
            return redirect(url_for('forgot_password'))
        if request.method == 'POST':
            pw = request.form.get('password', '')
            if len(pw) < 6:
                flash('Password must be at least 6 characters.', 'danger')
                return render_template('reset_password.html', token=token)
            conn.execute(
                "UPDATE users SET password_hash=?, reset_token=NULL, reset_expiry=NULL WHERE id=?",
                (generate_password_hash(pw), user['id'])
            )
            conn.commit()
            flash('Password reset successfully!', 'success')
            return redirect(url_for('login'))
        return render_template('reset_password.html', token=token)
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    user = current_user()
    market_status = get_market_status()
    trending = ['AAPL', 'TSLA', 'NVDA', 'RELIANCE.NS', 'TCS.NS', 'INFY.NS',
                'MSFT', 'GOOGL', 'HDFCBANK.NS', 'BAJFINANCE.NS']

    # Most Bought Stocks Today
    # This reads today's BUY transactions from history table
    # and shows which stocks were bought the most today.
    conn = get_db()
    try:
        top_bought = conn.execute("""
            SELECT symbol,
                   company_name,
                   SUM(quantity) AS total_qty,
                   COUNT(*) AS buy_count,
                   SUM(total_value) AS total_value
            FROM history
            WHERE action='BUY'
              AND date(traded_at)=date('now')
            GROUP BY symbol, company_name
            ORDER BY total_qty DESC
            LIMIT 6
        """).fetchall()
    finally:
        conn.close()

    return render_template('dashboard.html', user=user,
                           trending=trending, sectors=list(SECTORS.keys()),
                           now=datetime.now(),
                           top_bought=top_bought,
                           market_status=market_status)


@app.route('/index-details/<index_name>')
@login_required
def index_details(index_name):
    """Show chart and constituent stocks for NIFTY 50, SENSEX and BANK NIFTY."""
    user = current_user()

    index_map = {
        "nifty50": {
            "name": "NIFTY 50",
            "symbol": "^NSEI",
            "description": "Top 50 large-cap companies listed on NSE."
        },
        "sensex": {
            "name": "SENSEX",
            "symbol": "^BSESN",
            "description": "30 major companies listed on BSE."
        },
        "banknifty": {
            "name": "BANK NIFTY",
            "symbol": "^NSEBANK",
            "description": "Major banking stocks listed on NSE."
        }
    }

    data = index_map.get(index_name.lower())

    if not data:
        flash("Invalid index selected.", "danger")
        return redirect(url_for("dashboard"))

    info = fetch_stock_info(data["symbol"])
    chart = fetch_chart_data(data["symbol"], "1y")
    stocks = INDEX_STOCKS.get(data["name"], [])

    stock_items = []
    for sym in stocks:
        stock_info = fetch_stock_info(sym)
        stock_items.append({
            "symbol": sym,
            "name": stock_info.get("name", sym),
            "price": stock_info.get("price", 0),
            "change": stock_info.get("change", 0),
            "change_pct": stock_info.get("change_pct", 0),
            "sector": stock_info.get("sector", "N/A")
        })

    return render_template(
        "index_details.html",
        user=user,
        index_name=data["name"],
        index_symbol=data["symbol"],
        description=data["description"],
        info=info,
        chart=json.dumps(chart),
        stocks=stock_items
    )


@app.route('/api/market-overview')
@login_required
def api_market_overview():
    """Quick overview of a few major indices / stocks."""
    symbols = ['AAPL', 'TSLA', 'MSFT', 'RELIANCE.NS', 'TCS.NS', 'NVDA']
    result  = []
    for sym in symbols:
        try:
            t    = yf.Ticker(sym)
            info = t.info
            price= safe_float(info.get('currentPrice') or info.get('regularMarketPrice'))
            prev = safe_float(info.get('previousClose') or info.get('regularMarketPreviousClose') or price)
            chg  = price - prev
            pct  = (chg / prev * 100) if prev else 0
            result.append({'symbol': sym,
                           'name':   (info.get('shortName') or sym)[:20],
                           'price':  round(price, 2),
                           'change': round(chg, 2),
                           'change_pct': round(pct, 2)})
        except Exception:
            pass
    return jsonify(result)


@app.route('/api/search')
@login_required
def api_search():
    q = request.args.get('q', '').strip().upper()
    if not q or len(q) < 1:
        return jsonify([])
    # Simple local match first
    all_syms = POPULAR_STOCKS['US'] + POPULAR_STOCKS['IN']
    matches  = [s for s in all_syms if q in s.upper()][:10]
    result   = []
    for sym in matches:
        try:
            info = yf.Ticker(sym).info
            result.append({
                'symbol': sym,
                'name':   info.get('shortName') or sym,
                'price':  safe_float(info.get('currentPrice') or
                                     info.get('regularMarketPrice')),
            })
        except Exception:
            result.append({'symbol': sym, 'name': sym, 'price': 0})
    return jsonify(result)


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – STOCK DETAILS
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/stock/<symbol>')
@login_required
def stock_details(symbol):
    symbol = symbol.upper()
    user   = current_user()
    info   = fetch_stock_info(symbol)
    rec    = get_recommendation(symbol)
    pred   = ml_predict(symbol)
    chart  = fetch_chart_data(symbol)

    # Save search history
    conn = get_db()
    try:
        conn.execute("INSERT INTO search_history (user_id, symbol) VALUES (?,?)",
                     (session['user_id'], symbol))
        conn.commit()
        in_watchlist = conn.execute(
            "SELECT 1 FROM watchlist WHERE user_id=? AND symbol=?",
            (session['user_id'], symbol)
        ).fetchone() is not None
    finally:
        conn.close()

    info['market_cap_fmt'] = format_market_cap(info.get('market_cap', 0))
    return render_template('stock_details.html', user=user, info=info,
                           rec=rec, pred=pred,
                           chart=json.dumps(chart),
                           symbol=symbol,
                           in_watchlist=in_watchlist)


@app.route('/api/stock-quick/<symbol>')
@login_required
def api_stock_quick(symbol):
    info = fetch_stock_info(symbol.upper())
    return jsonify(info)


@app.route('/api/chart-data/<symbol>')
@login_required
def api_chart_data(symbol):
    period = request.args.get('period', '1y')
    data   = fetch_chart_data(symbol.upper(), period)
    return jsonify(data)


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – PORTFOLIO
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/portfolio')
@login_required
def portfolio():
    user = current_user()
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM portfolio WHERE user_id=? ORDER BY symbol",
            (session['user_id'],)
        ).fetchall()
    finally:
        conn.close()

    holdings = []
    total_inv = total_cur = 0
    for row in rows:
        if row['quantity'] <= 0:
            continue
        info = fetch_stock_info(row['symbol'])
        cur_price = info.get('price', 0)
        inv       = row['avg_price'] * row['quantity']
        cur_val   = cur_price * row['quantity']
        pnl       = cur_val - inv
        pnl_pct   = (pnl / inv * 100) if inv else 0
        holdings.append({
            'symbol':    row['symbol'],
            'name':      row['company_name'] or row['symbol'],
            'qty':       row['quantity'],
            'avg_price': row['avg_price'],
            'cur_price': cur_price,
            'invested':  round(inv, 2),
            'cur_val':   round(cur_val, 2),
            'pnl':       round(pnl, 2),
            'pnl_pct':   round(pnl_pct, 2),
            'change':    info.get('change', 0),
            'change_pct':info.get('change_pct', 0),
        })
        total_inv += inv
        total_cur += cur_val

    total_pnl     = total_cur - total_inv
    total_pnl_pct = (total_pnl / total_inv * 100) if total_inv else 0

    # Professional Portfolio Summary
    # Best performing stock = highest profit/loss percentage
    # Worst performing stock = lowest profit/loss percentage
    best_stock = None
    worst_stock = None

    if holdings:
        best_stock = max(holdings, key=lambda x: x['pnl_pct'])
        worst_stock = min(holdings, key=lambda x: x['pnl_pct'])

    # Market summary cards data
    market_summary = {
        'total_investment': round(total_inv, 2),
        'current_value': round(total_cur, 2),
        'total_profit_loss': round(total_pnl, 2),
        'total_profit_loss_pct': round(total_pnl_pct, 2),
        'stocks_owned': len(holdings),
        'profit_status': 'Profit' if total_pnl >= 0 else 'Loss'
    }

    return render_template('portfolio.html', user=user, holdings=holdings,
                           total_inv=round(total_inv, 2),
                           total_cur=round(total_cur, 2),
                           total_pnl=round(total_pnl, 2),
                           total_pnl_pct=round(total_pnl_pct, 2),
                           best_stock=best_stock,
                           worst_stock=worst_stock,
                           market_summary=market_summary)


@app.route('/portfolio/buy', methods=['POST'])
@login_required
def buy_stock():
    symbol   = request.form.get('symbol', '').strip().upper()
    qty      = float(request.form.get('quantity', 0))
    price    = float(request.form.get('price', 0))
    if not symbol or qty <= 0 or price <= 0:
        flash('Invalid buy details.', 'danger')
        return redirect(url_for('stock_details', symbol=symbol or 'AAPL'))

    info  = fetch_stock_info(symbol)
    name  = info.get('name', symbol)
    uid   = session['user_id']
    conn  = get_db()
    try:
        existing = conn.execute(
            "SELECT * FROM portfolio WHERE user_id=? AND symbol=?",
            (uid, symbol)
        ).fetchone()
        if existing:
            new_qty   = existing['quantity'] + qty
            new_avg   = (existing['avg_price'] * existing['quantity'] + price * qty) / new_qty
            conn.execute(
                "UPDATE portfolio SET quantity=?, avg_price=? WHERE id=?",
                (new_qty, round(new_avg, 4), existing['id'])
            )
        else:
            conn.execute(
                "INSERT INTO portfolio (user_id,symbol,company_name,quantity,avg_price) VALUES (?,?,?,?,?)",
                (uid, symbol, name, qty, price)
            )
        conn.execute(
            "INSERT INTO history (user_id,symbol,company_name,action,quantity,price,total_value) VALUES (?,?,?,?,?,?,?)",
            (uid, symbol, name, 'BUY', qty, price, round(qty * price, 2))
        )
        conn.commit()
        flash(f'Bought {qty} shares of {symbol} at ₹{price}', 'success')
    finally:
        conn.close()
    return redirect(url_for('portfolio'))


@app.route('/portfolio/sell', methods=['POST'])
@login_required
def sell_stock():
    symbol = request.form.get('symbol', '').strip().upper()
    qty    = float(request.form.get('quantity', 0))
    price  = float(request.form.get('price', 0))
    uid    = session['user_id']
    conn   = get_db()
    try:
        existing = conn.execute(
            "SELECT * FROM portfolio WHERE user_id=? AND symbol=?",
            (uid, symbol)
        ).fetchone()
        if not existing or existing['quantity'] < qty:
            flash('Insufficient shares to sell.', 'danger')
            return redirect(url_for('portfolio'))
        new_qty = existing['quantity'] - qty
        if new_qty <= 0:
            conn.execute("DELETE FROM portfolio WHERE id=?", (existing['id'],))
        else:
            conn.execute("UPDATE portfolio SET quantity=? WHERE id=?",
                         (new_qty, existing['id']))
        conn.execute(
            "INSERT INTO history (user_id,symbol,company_name,action,quantity,price,total_value) VALUES (?,?,?,?,?,?,?)",
            (uid, symbol, existing['company_name'], 'SELL', qty, price, round(qty * price, 2))
        )
        conn.commit()
        flash(f'Sold {qty} shares of {symbol} at ₹{price}', 'success')
    finally:
        conn.close()
    return redirect(url_for('portfolio'))


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – HISTORY
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/history')
@login_required
def history():
    user = current_user()
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM history WHERE user_id=? ORDER BY traded_at DESC",
            (session['user_id'],)
        ).fetchall()
    finally:
        conn.close()
    return render_template('history.html', user=user, rows=rows)


@app.route('/history/delete/<int:hid>')
@login_required
def delete_history(hid):
    conn = get_db()
    try:
        conn.execute("DELETE FROM history WHERE id=? AND user_id=?",
                     (hid, session['user_id']))
        conn.commit()
    finally:
        conn.close()
    flash('History entry deleted.', 'info')
    return redirect(url_for('history'))


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – WATCHLIST
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/watchlist')
@login_required
def watchlist():
    user = current_user()
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM watchlist WHERE user_id=? ORDER BY added_at DESC",
            (session['user_id'],)
        ).fetchall()
    finally:
        conn.close()

    items = []
    for row in rows:
        info = fetch_stock_info(row['symbol'])
        items.append({'symbol': row['symbol'], **info, 'wid': row['id']})
    return render_template('watchlist.html', user=user, items=items)


@app.route('/watchlist/add/<symbol>')
@login_required
def watchlist_add(symbol):
    conn = get_db()
    try:
        conn.execute("INSERT OR IGNORE INTO watchlist (user_id,symbol) VALUES (?,?)",
                     (session['user_id'], symbol.upper()))
        conn.commit()
        flash(f'{symbol} added to watchlist.', 'success')
    finally:
        conn.close()
    return redirect(request.referrer or url_for('watchlist'))


@app.route('/watchlist/remove/<symbol>')
@login_required
def watchlist_remove(symbol):
    conn = get_db()
    try:
        conn.execute("DELETE FROM watchlist WHERE user_id=? AND symbol=?",
                     (session['user_id'], symbol.upper()))
        conn.commit()
        flash(f'{symbol} removed from watchlist.', 'info')
    finally:
        conn.close()
    return redirect(request.referrer or url_for('watchlist'))


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – ALERTS
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/alerts')
@login_required
def alerts():
    user = current_user()
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM alerts WHERE user_id=? ORDER BY created_at DESC",
            (session['user_id'],)
        ).fetchall()
    finally:
        conn.close()
    return render_template('alerts.html', user=user, rows=rows)


@app.route('/alerts/add', methods=['POST'])
@login_required
def add_alert():
    symbol       = request.form.get('symbol', '').strip().upper()
    target_price = float(request.form.get('target_price', 0))
    condition    = request.form.get('condition', 'above')
    if not symbol or target_price <= 0:
        flash('Invalid alert details.', 'danger')
        return redirect(url_for('alerts'))
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO alerts (user_id,symbol,target_price,condition) VALUES (?,?,?,?)",
            (session['user_id'], symbol, target_price, condition)
        )
        conn.commit()
        flash(f'Alert set for {symbol} {condition} {target_price}', 'success')
    finally:
        conn.close()
    return redirect(url_for('alerts'))


@app.route('/alerts/delete/<int:aid>')
@login_required
def delete_alert(aid):
    conn = get_db()
    try:
        conn.execute("DELETE FROM alerts WHERE id=? AND user_id=?",
                     (aid, session['user_id']))
        conn.commit()
        flash('Alert deleted.', 'info')
    finally:
        conn.close()
    return redirect(url_for('alerts'))


@app.route('/alerts/check')
@login_required
def check_alerts():
    """Manual alert check (can be called via cron/API)."""
    conn = get_db()
    triggered = 0
    try:
        alerts_list = conn.execute(
            "SELECT a.*, u.email FROM alerts a JOIN users u ON a.user_id=u.id WHERE a.is_active=1"
        ).fetchall()
        for alert in alerts_list:
            info = fetch_stock_info(alert['symbol'])
            price = info.get('price', 0)
            hit = (alert['condition'] == 'above' and price >= alert['target_price']) or \
                  (alert['condition'] == 'below' and price <= alert['target_price'])
            if hit:
                send_alert_email(alert['email'], alert['symbol'],
                                 alert['condition'], alert['target_price'], price)
                conn.execute(
                    "UPDATE alerts SET is_active=0, triggered_at=? WHERE id=?",
                    (datetime.now().isoformat(), alert['id'])
                )
                triggered += 1
        conn.commit()
    finally:
        conn.close()
    flash(f'{triggered} alert(s) triggered.', 'info')
    return redirect(url_for('alerts'))


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – ML PREDICTION
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/prediction', methods=['GET', 'POST'])
@login_required
def prediction():
    user   = current_user()
    symbol = request.args.get('symbol', 'AAPL').upper()
    pred   = ml_predict(symbol)
    info   = fetch_stock_info(symbol)
    return render_template('prediction.html', user=user, symbol=symbol,
                           pred=pred, pred_json=json.dumps(pred), info=info)


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – COMPARE
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/compare', methods=['GET', 'POST'])
@login_required
def compare():
    user = current_user()
    s1   = request.args.get('s1', 'AAPL').upper()
    s2   = request.args.get('s2', 'MSFT').upper()

    info1 = fetch_stock_info(s1)
    info2 = fetch_stock_info(s2)
    rec1  = get_recommendation(s1)
    rec2  = get_recommendation(s2)
    c1    = fetch_chart_data(s1, '6mo')
    c2    = fetch_chart_data(s2, '6mo')

    info1['market_cap_fmt'] = format_market_cap(info1.get('market_cap', 0))
    info2['market_cap_fmt'] = format_market_cap(info2.get('market_cap', 0))

    return render_template('compare.html', user=user,
                           s1=s1, s2=s2,
                           info1=info1, info2=info2,
                           rec1=rec1, rec2=rec2,
                           c1=json.dumps(c1), c2=json.dumps(c2))


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – SECTOR ANALYSIS
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/sector-analysis')
@login_required
def sector_analysis():
    user   = current_user()
    sector = request.args.get('sector', 'IT')
    stocks = SECTORS.get(sector, SECTORS['IT'])
    items  = []
    for sym in stocks[:6]:
        info = fetch_stock_info(sym)
        rec  = get_recommendation(sym)
        items.append({'symbol': sym, **info, 'rec': rec})
    return render_template('sector_analysis.html', user=user,
                           sectors=list(SECTORS.keys()),
                           current_sector=sector, items=items)


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES – TOGGLE DARK MODE
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/toggle-dark-mode')
@login_required
def toggle_dark_mode():
    conn = get_db()
    try:
        user = current_user()
        new_mode = 0 if user['dark_mode'] else 1
        conn.execute("UPDATE users SET dark_mode=? WHERE id=?",
                     (new_mode, session['user_id']))
        conn.commit()
        session['dark_mode'] = bool(new_mode)
    finally:
        conn.close()
    return redirect(request.referrer or url_for('dashboard'))


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
