"""
StockVision Pro - Startup Script
Run this file to start the application: python run.py
"""
from app import app, init_db

if __name__ == '__main__':
    print("=" * 50)
    print("  StockVision Pro — Starting...")
    print("=" * 50)
    print("  Initialising database...")
    init_db()
    print("  Database ready.")
    print("  Open your browser: http://127.0.0.1:5000")
    print("  Press CTRL+C to stop.")
    print("=" * 50)
    app.run(debug=True, host='127.0.0.1', port=5000)
