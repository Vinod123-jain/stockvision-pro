# 📈 StockVision Pro
**AI-Powered Stock Market Recommendation System**
Built with Python · Flask · SQLite · Chart.js · Bootstrap 5

---

## ✅ Prerequisites (install these first)
- **Python 3.10 or higher** → https://python.org/downloads
- **pip** (comes with Python)
- **Internet connection** (for live stock data from Yahoo Finance)

Check your Python version:
```
python --version
```

---

## 🚀 Setup & Run (Step by Step)

### Step 1 — Extract the ZIP
Unzip `stockvision_pro.zip` anywhere on your computer.

### Step 2 — Open Terminal / Command Prompt
Navigate into the project folder:
```bash
cd stockvision_pro
```

### Step 3 — Create Virtual Environment
```bash
python -m venv venv
```

### Step 4 — Activate Virtual Environment

**Windows:**
```bash
venv\Scripts\activate
```
**macOS / Linux:**
```bash
source venv/bin/activate
```
You should see `(venv)` appear in your terminal prompt.

### Step 5 — Install Dependencies
```bash
pip install -r requirements.txt
```
This installs Flask, yfinance, pandas, scikit-learn, etc.
Takes 1–3 minutes depending on your internet speed.

### Step 6 — Run the Application
```bash
python run.py
```
You will see:
```
==================================================
  StockVision Pro — Starting...
==================================================
  Initialising database...
  Database ready.
  Open your browser: http://127.0.0.1:5000
  Press CTRL+C to stop.
==================================================
```

### Step 7 — Open Browser
Go to: **http://127.0.0.1:5000**

Register a new account and start using the app!

---

## 📧 Email Setup (Optional)
Email is used for: account verification, forgot password, price alerts.

**If you skip this:** accounts are auto-verified and all pages still work.

To enable email:
1. Edit the `.env` file
2. Replace `your_gmail@gmail.com` with your Gmail
3. Generate a Gmail App Password:
   - Go to https://myaccount.google.com/security
   - Enable 2-Step Verification
   - Search "App Passwords" → create one → copy the 16-char code
4. Paste the code into `MAIL_PASSWORD=` in `.env`
5. Restart the app

---

## 🌐 Supported Stocks
**US:** AAPL, TSLA, MSFT, NVDA, GOOGL, AMZN, META, AMD, NFLX, JPM, and 1000s more
**India (NSE):** RELIANCE.NS, TCS.NS, INFY.NS, HDFCBANK.NS, SBIN.NS, and more

---

## 📁 Project Structure
```
stockvision_pro/
├── run.py              ← START HERE (python run.py)
├── app.py              ← Main Flask application
├── requirements.txt    ← Python packages
├── .env                ← Configuration (edit for email)
├── README.md
├── stockvision.db      ← Auto-created SQLite database
├── static/
│   ├── css/style.css   ← Dark/light theme styles
│   └── js/script.js    ← Charts, search, interactions
├── templates/          ← 17 HTML pages
│   ├── base.html
│   ├── _app_layout.html
│   ├── _auth_layout.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── stock_details.html
│   ├── portfolio.html
│   ├── watchlist.html
│   ├── history.html
│   ├── alerts.html
│   ├── prediction.html
│   ├── compare.html
│   ├── sector_analysis.html
│   └── ...
└── models/             ← ML model storage
```

---

## 🔧 Troubleshooting

| Problem | Solution |
|---|---|
| `python: command not found` | Use `python3` instead of `python` |
| `No module named flask` | Run `pip install -r requirements.txt` inside venv |
| `(venv) not showing` | Re-run the activate command for your OS |
| Port 5000 already in use | Edit run.py, change port=5000 to port=5001 |
| Stock prices not loading | Check your internet connection |
| Database error | Delete `stockvision.db` and restart — it auto-recreates |
| `pip install` fails | Try `pip install --upgrade pip` then retry |

---

## 🛠️ Tech Stack
| Layer | Technology |
|---|---|
| Backend | Python 3.10+, Flask |
| Database | SQLite (zero configuration) |
| Frontend | HTML5, Bootstrap 5.3, CSS3 |
| Charts | Chart.js 4.4 |
| Icons | Font Awesome 6 |
| Stock Data | yfinance (Yahoo Finance) |
| ML | scikit-learn Linear Regression |
| Auth | Werkzeug password hashing, Flask sessions |

---

*For educational purposes only — not financial advice.*
