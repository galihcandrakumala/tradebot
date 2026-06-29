# Simpan sebagai main.py
# Install dependencies: pip install fastapi uvicorn websockets pandas ta
import json
import asyncio
import pandas as pd
import ta # Library untuk Technical Analysis
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# Izinkan frontend mengakses API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Menyimpan data harga historis sementara di memori
market_data = []
current_signal = {"price": 0, "signal": "HOLD", "tp": 0, "sl": 0}

async def fetch_binance_data():
    """Koneksi WebSocket Real-time ke Binance untuk BTC/USDT"""
    uri = "wss://stream.binance.com:9443/ws/btcusdt@ticker"
    while True:
        try:
            import websockets
            async with websockets.connect(uri) as ws:
                while True:
                    response = await ws.recv()
                    data = json.loads(response)
                    price = float(data['c']) # 'c' adalah current/last price
                    
                    market_data.append(price)
                    if len(market_data) > 50: # Simpan 50 tick terakhir
                        market_data.pop(0)
                        
                    analyze_market(price)
        except Exception as e:
            print(f"Koneksi terputus, mencoba lagi... Error: {e}")
            await asyncio.sleep(2)

def analyze_market(current_price):
    """Fungsi sederhana membaca pergerakan dan menentukan TP/SL"""
    global current_signal
    if len(market_data) < 20:
        return # Butuh lebih banyak data untuk analisis
        
    df = pd.DataFrame(market_data, columns=['close'])
    
    # Hitung SMA (Simple Moving Average) sebagai contoh dasar
    df['SMA_5'] = df['close'].rolling(window=5).mean()
    df['SMA_15'] = df['close'].rolling(window=15).mean()
    
    # Simulasi perhitungan Volatilitas (Pengganti ATR untuk data tick tunggal)
    volatility = df['close'].std()
    
    sma_5 = df['SMA_5'].iloc[-1]
    sma_15 = df['SMA_15'].iloc[-1]
    
    # Logika Crossover untuk Keputusan
    if sma_5 > sma_15:
        signal = "BUY"
        sl = current_price - (volatility * 1.5)
        tp = current_price + (volatility * 2.0)
    elif sma_5 < sma_15:
        signal = "SELL"
        sl = current_price + (volatility * 1.5)
        tp = current_price - (volatility * 2.0)
    else:
        signal = "HOLD"
        sl = 0
        tp = 0
        
    current_signal = {
        "price": round(current_price, 2),
        "signal": signal,
        "tp": round(tp, 2),
        "sl": round(sl, 2)
    }

@app.on_event("startup")
async def startup_event():
    # Jalankan koneksi market di background saat server menyala
    asyncio.create_task(fetch_binance_data())

@app.websocket("/ws/signal")
async def websocket_endpoint(websocket: WebSocket):
    """Mengirim data ke website (Frontend) secara real-time"""
    await websocket.accept()
    try:
        while True:
            await websocket.send_json(current_signal)
            await asyncio.sleep(1) # Kirim update setiap 1 detik
    except:
        print("Frontend terputus")