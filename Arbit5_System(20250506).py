import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv, dotenv_values
import time
import ccxt
import requests
import hmac 
import hashlib
import json
import signal
import sys
from datetime import datetime, timedelta
import concurrent.futures
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.parse
# ファイル冒頭で追加（他のimportの近く）
from colorama import init, Fore, Style

# 初期化（Windowsでも色が有効に）
init()
# .envファイルを読み込む-------------------------------------------------------------
load_dotenv()
# 環境変数を取得する
API_KEYS = {
    'Coincheck': os.getenv('COINCHECK_API_KEY'),
    'Bitbank': os.getenv('BITBANK_API_KEY'),
    'GMOコイン': os.getenv('GMO_API_KEY'),
    'bitFlyer': os.getenv('BITFLYER_API_KEY'),
    'BTCBOX': os.getenv('BTCBOX_API_KEY')
}
API_SECRETS = {
    'Coincheck': os.getenv('COINCHECK_SECRET'),
    'Bitbank': os.getenv('BITBANK_SECRET'),
    'GMOコイン': os.getenv('GMO_SECRET'),
    'bitFlyer': os.getenv('BITFLYER_SECRET'),
    'BTCBOX': os.getenv('BTCBOX_SECRET')    
}
for exchange in API_KEYS:
    API_KEYS[exchange] = API_KEYS[exchange] if API_KEYS[exchange] is not None else ""
    API_SECRETS[exchange] = API_SECRETS[exchange] if API_SECRETS[exchange] is not None else ""    
FEES = {
    'Coincheck': float(os.getenv('COINCHECK_FEE', 0.0)),
    'Bitbank': float(os.getenv('BITBANK_FEE', 0.0012)),
    'GMOコイン': float(os.getenv('GMO_FEE', 0.0005)),
    'bitFlyer': float(os.getenv('BITFLYER_FEE', 0.0015)),
    'BTCBOX': float(os.getenv('BTCBOX_FEE', 0.0005))
}
# 一時ファイルのパスを取得（Windows用に修正）
lock_file_path = os.path.join(os.getenv('TEMP'), 'my_program.lock')

# ファイル冒頭で追加（他のimportの近く）
def print_colored_trend_and_amount(trend_score, amount):
    now = datetime.now().strftime('%H:%M:%S')
    if trend_score > 1:
        color = Fore.GREEN
        direction = "UP"
    elif trend_score < 1:
        color = Fore.RED
        direction = "DOWN"
    else:
        color = Fore.YELLOW
        direction = "NEUTRAL"

    message = f"時刻: {now} | Trend: {direction} (Score: {trend_score:.2f}) | Adjusted Amount: {amount:.6f}"
    print(f"\r{color}{message}{Style.RESET_ALL}", end='', flush=True)



def send_email(subject, body):
    smtp_server = "smtp.lolipop.jp"
    port = 465  # SSL/TLSポート
    sender_email = "master@get-infomation.net"
    password = "31448971X5l_"  # あなたのメールパスワードをここに入力
    
    # 送信先のメールアドレスを環境変数から取得
    recipient_email = os.getenv("RECIPIENT_EMAIL")

    if not recipient_email:
        print("送信先のメールアドレスが設定されていません。")
        return

    # メールの作成
    message = MIMEMultipart()
    message["From"] = sender_email
    message["To"] = recipient_email
    message["Subject"] = subject
    message.attach(MIMEText(body, "plain"))

    # SSLコンテキストを作成し、SMTPサーバーに接続
    context = ssl.create_default_context()

    try:
        with smtplib.SMTP_SSL(smtp_server, port, context=context) as server:
            server.login(sender_email, password)
            server.sendmail(sender_email, recipient_email, message.as_string())
        print("メールが送信されました。")
    except Exception as e:
        print(f"エラーが発生しました: {e}")

def create_lock_file(lock_file_path):
    """ロックファイルを作成し、ファイルディスクリプタを返す"""
    try:
        fd = os.open(lock_file_path, os.O_CREAT | os.O_EXCL | os.O_RDWR)
        return fd
    except FileExistsError:
        return None

def remove_lock_file(lock_file_path, fd):
    """ロックファイルを削除する"""
    os.close(fd)
    os.remove(lock_file_path)

def signal_handler(sig, frame):
    """シグナルハンドラ - プログラムの終了時にクリーンアップを行う"""
    print('終了シグナルを受信しました。クリーンアップを行います...')
    if 'fd' in globals() and fd is not None:
        remove_lock_file(lock_file_path, fd)
    sys.exit(0)

# シグナルハンドラを設定（CTRL+C やクローズボタンでキャッチ）
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# log用関数---------------------------------------------------------------------
def create_logfname():
    dt_now = datetime.now()
    return dt_now.strftime('%Y%m%d') + "_arbitrage_log.txt"

# ログ出力用
def log_message(message):
    try:
        log_filename = create_logfname()
        now = datetime.now()
        formatted_message = f"{now.strftime('%Y-%m-%d %H:%M:%S')}.{now.microsecond // 1000:03d} - {message}\n"
        with open(log_filename, "a", encoding="utf-8") as log_file:
            log_file.write(formatted_message)
    except Exception as log_exception:
        print(f"Log error: {log_exception}, Message: {message}")


def calcurate_btc_sum():
    try:
        btc_sum = 0
        ask = get_rate('Coincheck')[0]
        jpy, btc = get_coincheck_balance(API_KEYS['Coincheck'], API_SECRETS['Coincheck'])
        btc_sum = btc_sum + btc + float(jpy / ask)
        
        ask = get_rate('Bitbank')[0]
        jpy, btc = get_bitbank_balance(API_KEYS['Bitbank'], API_SECRETS['Bitbank'])
        btc_sum = btc_sum + btc + float(jpy / ask)
        
        ask = get_rate('GMOコイン')[0]
        jpy, btc = get_gmo_balance(API_KEYS['GMOコイン'], API_SECRETS['GMOコイン'])
        btc_sum = btc_sum + btc + float(jpy / ask)
        
        ask = get_rate('bitFlyer')[0]
        jpy, btc = get_bitflyer_balance(API_KEYS['bitFlyer'], API_SECRETS['bitFlyer'])
        btc_sum = btc_sum + btc + float(jpy / ask)
        
        ask = get_rate('BTCBOX')[0]
        jpy, btc = get_btcbox_balance(API_KEYS['BTCBOX'], API_SECRETS['BTCBOX'])
        btc_sum = btc_sum + btc + float(jpy / ask)
        return btc_sum
    except Exception as e:
        log_message(f"BTC合計の計算エラー: {str(e)}")
        return 0.0

# api関連関数---------------------------------------------------------------------
def get_nonce():
    return str(round(time.time() * 1000000))

# BTCBOXのライブラリー
class Btcbox():
    def __init__(self, api_key, api_secret):
        self.base = "https://www.btcbox.co.jp"
        self.symbol = "btc"
        self.sec = api_secret
        self.key = api_key
        self.symobl_coin = self.symbol.upper() + "/JPY"


    def nonce(self):
        return str(round(time.time() * 1000000))

    def signature(self, param_dic):
        msg = ''
        for index,(k, v) in enumerate(param_dic.items()) :
            msg += str(k) + "=" + str(v)
            if index < len(list(param_dic.keys())) - 1:
                msg += '&'
        
        s = bytes(msg,'utf8')
        api_secret_md5 = hashlib.md5(self.sec.encode()).hexdigest()
        secret = bytes(api_secret_md5,'utf8')
        return hmac.new(secret, s, digestmod=hashlib.sha256).hexdigest()
    
    def base_dic_sig(self):
        return {'key' : self.key, 'nonce':self.nonce()}

    def ticker(self):
        url = self.base + '/api/v1/ticker/?coin=' + self.symbol
        try:
            r = requests.get(url).json()
            self.price = (r["buy"] + r["sell"]) / 2
            return r
        except Exception as e:
            log_message(f"BTCBOXのティッカー取得エラー: {str(e)}")
            return {}

    def balance(self):
        url = self.base + '/api/v1/balance'
        param = self.base_dic_sig()
        param["signature"] = self.signature(param)
        try:
            r = requests.post(url, param).json()
            return r
        except Exception as e:
            #log_message(f"BTCBOXのバランス取得エラー: {str(e)}")
            return {}
    
    def trade_add(self, direction, amount, price):
        url = self.base + '/api/v1/trade_add'
        param = self.base_dic_sig()
        param["amount"] = amount
        param["coin"] = self.symbol
        param["type"] = direction
        param["price"] = price
        param["signature"] = self.signature(param)
        try:
            r = requests.post(url, param).json()
            return r
        except Exception as e:
            log_message(f"BTCBOXの注文追加エラー: {str(e)}")
            return {}

    def get_open_orders(self, coin='btc', since=0):
        url = self.base + '/api/v1/trade_list'
        param = self.base_dic_sig()
        param['coin'] = coin
        param['since'] = since
        param['signature'] = self.signature(param)
        
        headers = {
            'KEY': self.key,
            'SIGNATURE': param['signature']
        }

        try:
            response = requests.post(url, headers=headers, data=param)
            if response.status_code == 200:
                return response.json()
            else:
                log_message(f"BTCBOXのオープン注文取得エラー: {response.json()}")
                return []
        except Exception as e:
            log_message(f"BTCBOXのオープン注文取得中のエラー: {str(e)}")
            return []

    def cancel_order(self, order_id):
        url = self.base + '/api/v1/trade_cancel'
        param = self.base_dic_sig()
        param['id'] = order_id
        param['signature'] = self.signature(param)

        headers = {
            'KEY': self.key,
            'SIGNATURE': param['signature']
        }

        try:
            response = requests.post(url, headers=headers, data=param)
            if response.status_code == 200:
                return response.json()
            else:
                log_message(f"BTCBOX：指値予約中のキャンセルエラー {order_id} : {response.json()}")
                return []
        except Exception as e:
            log_message(f"BTCBOXの注文キャンセル中のエラー: {str(e)}")
            return []

# 現在のASKとBIDを取得
def get_rate(exchange):
    try:
        if exchange == 'Coincheck':
            response = requests.get('https://coincheck.com/api/ticker')
            data = response.json()
            return float(data['ask']), float(data['bid'])
        if exchange == 'Bitbank':
            response = requests.get('https://public.bitbank.cc/btc_jpy/ticker')
            data = response.json()
            return float(data['data']['sell']), float(data['data']['buy'])
        if exchange == 'GMOコイン':
            try:
                response = requests.get('https://api.coin.z.com/public/v1/ticker?symbol=BTC')
                data = response.json()
                return float(data['data'][0]['ask']), float(data['data'][0]['bid'])
            except KeyError as e:
                log_message(f"KeyError in get_gmo: {e}")
                return None, None
            except Exception as e:
                log_message(f"Unexpected error in get_gmo: {e}")
                return None, None
        if exchange == 'bitFlyer':
            response = requests.get('https://api.bitflyer.com/v1/ticker?product_code=BTC_JPY')
            data = response.json()
            return float(data['best_ask']), float(data['best_bid'])
        if exchange == 'BTCBOX':
            response = requests.get('https://www.btcbox.co.jp/api/v1/ticker')
            data = response.json()
            return float(data['sell']), float(data['buy'])
    except Exception as e:
        log_message(f"{exchange}のレート取得エラー: {str(e)}")
        return None, None
    
# coincheckの現在のjpyとbtcを取得
def get_coincheck_balance(api_key, api_secret):
    # APIキーとシークレットの存在を確認
    if ""==api_key or ""==api_secret:
        #log_message("CoincheckのAPIキーが設定されていません。")
        return 0.0, 0.0  # Noneを返してバランスがないことを示す

    url = "https://coincheck.com/api/accounts/balance"
    nonce = get_nonce()
    message = nonce + url
    signature = hmac.new(api_secret.encode('utf-8'), message.encode('utf-8'), hashlib.sha256).hexdigest()
    headers = {
        'ACCESS-KEY': api_key,
        'ACCESS-NONCE': nonce,
        'ACCESS-SIGNATURE': signature
    }
    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            balance = response.json()
            if not balance["success"]:
                log_message(f"Coincheck APIエラー: {balance['error']}")
                return 0.0, 0.0
            else:
                return float(balance["jpy"]), float(balance["btc"])
        else:
            log_message(f"Coincheck APIリクエストエラー: {response.status_code}")
            return 0.0, 0.0
    except Exception as e:
        log_message(f"Coincheckのバランス取得エラー: {str(e)}")
        return 0.0, 0.0
    
# bitbankの現在のjpyとbtcを取得
def get_bitbank_balance(api_key, api_secret):
    # APIキーとシークレットの存在を確認
    if ""==api_key or ""==api_secret:
        #log_message("CoincheckのAPIキーが設定されていません。")
        return 0.0, 0.0  # Noneを返してバランスがないことを示す

    import python_bitbankcc
    prvt = python_bitbankcc.private(api_key, api_secret)
    try:
        data = prvt.get_asset()
    except python_bitbankcc.BitbankError as e:
        log_message(f"Bitbank APIクライアントエラー: {str(e)}")
        return 0.0, 0.0
    except Exception as e:
        log_message(f"Bitbank APIエラー: {str(e)}")
        return 0.0, 0.0

    jpy_balance = 0.0
    btc_balance = 0.0
    for asset in data['assets']:
        if asset['asset'] == 'jpy':
            jpy_balance = float(asset['free_amount'])
        elif asset['asset'] == 'btc':
            btc_balance = float(asset['free_amount'])
    
    return jpy_balance, btc_balance

# GMOコインの現在のjpyとbtcを取得
def get_gmo_balance(api_key, api_secret):
    # APIキーとシークレットの存在を確認
    if ""==api_key or ""==api_secret:
        #log_message("CoincheckのAPIキーが設定されていません。")
        return 0.0, 0.0  # Noneを返してバランスがないことを示す

    timestamp = '{0}000'.format(int(time.mktime(datetime.now().timetuple())))
    method = 'GET'
    endPoint = 'https://api.coin.z.com/private'
    path = '/v1/account/assets'
    
    text = timestamp + method + path
    sign = hmac.new(bytes(api_secret.encode('ascii')), bytes(text.encode('ascii')), hashlib.sha256).hexdigest()
    
    headers = {
        "API-KEY": api_key,
        "API-TIMESTAMP": timestamp,
        "API-SIGN": sign
    }
    try:
        res = requests.get(endPoint + path, headers=headers)
        data = res.json()
    except Exception as e:
        log_message(f"GMOコインのバランス取得エラー: {str(e)}")
        return 0.0, 0.0

    jpy_balance = 0.0
    btc_balance = 0.0
    if data['status'] == 0:
        for asset in data['data']:
            if asset['symbol'] == 'JPY':
                jpy_balance = float(asset['available'])
            elif asset['symbol'] == 'BTC':
                btc_balance = float(asset['available'])
    else:
        log_message(f"GMOコイン APIエラー: {data['messages']}")
    
    return jpy_balance, btc_balance

# bitflyerの現在のjpyとbtcを取得
def get_bitflyer_balance(api_key, api_secret):
    # APIキーとシークレットの存在を確認
    if ""==api_key or ""==api_secret:
        #log_message("CoincheckのAPIキーが設定されていません。")
        return 0.0, 0.0  # Noneを返してバランスがないことを示す

    url = 'https://api.bitflyer.com/v1/me/getbalance'
    timestamp = str(int(time.time()))
    text = timestamp + 'GET' + '/v1/me/getbalance'
    sign = hmac.new(api_secret.encode('ascii'), text.encode('ascii'), hashlib.sha256).hexdigest()
    headers = {
        'ACCESS-KEY': api_key,
        'ACCESS-TIMESTAMP': timestamp,
        'ACCESS-SIGN': sign
    }
    try:
        response = requests.get(url, headers=headers)
        data = response.json()
    except Exception as e:
        log_message(f"bitFlyerのバランス取得エラー: {str(e)}")
        return 0.0, 0.0
    
    if 'error_message' in data:
        log_message(f"bitFlyer APIエラー: {data['error_message']}")
        return 0.0, 0.0
    
    jpy_balance = 0.0
    btc_balance = 0.0
    for asset in data:
        if asset['currency_code'] == 'JPY':
            jpy_balance = float(asset['available'])
        elif asset['currency_code'] == 'BTC':
            btc_balance = float(asset['available'])
    return jpy_balance, btc_balance

# BTCBOXの現在のjpyとbtcを取得
def get_btcbox_balance(api_key, api_secret):
    # APIキーとシークレットの存在を確認
    if ""==api_key or ""==api_secret:
        #log_message("CoincheckのAPIキーが設定されていません。")
        return 0.0, 0.0  # Noneを返してバランスがないことを示す
    try:
        jpy_balance = 0.0
        btc_balance = 0.0
        box = Btcbox(api_key, api_secret) 
        data = box.balance()
        jpy_balance = float(data['jpy_balance'])
        btc_balance = float(data['btc_balance'])
        return jpy_balance, btc_balance
    except Exception as e:
        #log_message(f"BTCBOXのバランス取得エラー: {str(e)}")
        return 0.0, 0.0

def get_open_orders_coincheck(api_key, api_secret):
    url = 'https://coincheck.com/api/exchange/orders/opens'
    nonce = get_nonce()
    message = nonce + url
    signature = hmac.new(api_secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    headers = {
        'ACCESS-KEY': api_key,
        'ACCESS-NONCE': nonce,
        'ACCESS-SIGNATURE': signature
    }
    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            return response.json()['orders']
        else:
            log_message(f"Error retrieving open orders: {response.json()}")
            return []
    except Exception as e:
        log_message(f"Coincheckのオープン注文取得エラー: {str(e)}")
        return []

def cancel_order_coincheck(api_key, api_secret, order_id):
    url = f'https://coincheck.com/api/exchange/orders/{order_id}'
    nonce = get_nonce()
    message = nonce + url
    signature = hmac.new(api_secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    headers = {
        'ACCESS-KEY': api_key,
        'ACCESS-NONCE': nonce,
        'ACCESS-SIGNATURE': signature
    }
    try:
        response = requests.delete(url, headers=headers)
        if response.status_code == 200:
            log_message(f"Order {order_id} canceled successfully: {response.json()}")
        else:
            log_message(f"Error canceling order {order_id}: {response.json()}")
        return response.json()
    except Exception as e:
        log_message(f"Coincheckの注文キャンセルエラー: {str(e)}")
        return {}

def get_open_orders_bitflyer(api_key, api_secret):
    bitflyer = ccxt.bitflyer({
        'apiKey': api_key,
        'secret': api_secret
    })
    try:
        orders = bitflyer.fetch_open_orders(symbol="BTC/JPY", params={"product_code": "BTC_JPY"})
        return orders
    except Exception as e:
        log_message(f"Error retrieving open orders from Bitflyer: {str(e)}")
        return []

def cancel_order_bitflyer(api_key, api_secret, order_id):
    bitflyer = ccxt.bitflyer({
        'apiKey': api_key,
        'secret': api_secret
    })
    try:
        bitflyer.cancel_order(order_id, symbol="BTC/JPY", params={"product_code": "BTC_JPY"})
        log_message(f"Order {order_id} canceled successfully")
    except Exception as e:
        log_message(f"Error canceling order {order_id}: {str(e)}")

def get_open_orders_gmo(api_key, api_secret):
    timestamp = '{0}000'.format(int(time.mktime(datetime.now().timetuple())))
    method = 'GET'
    endPoint = 'https://api.coin.z.com/private'
    path = '/v1/activeOrders'
    
    symbol = 'BTC'
    
    text = timestamp + method + path
    sign = hmac.new(bytes(api_secret.encode('ascii')), bytes(text.encode('ascii')), hashlib.sha256).hexdigest()
    
    headers = {
        "API-KEY": api_key,
        "API-TIMESTAMP": timestamp,
        "API-SIGN": sign
    }
    
    params = {
        'symbol': symbol
    }
    
    try:
        res = requests.get(endPoint + path, headers=headers, params=params)
        data = res.json()
    except Exception as e:
        log_message(f"GMOコインのオープン注文取得エラー: {str(e)}")
        return []
    
    if data['status'] == 0:
        return data['data']
    else:
        log_message(f"GMOコイン APIエラー: {data['messages']}")
        return []

def cancel_order_gmo(api_key, api_secret, order_id):
    timestamp = '{0}000'.format(int(time.mktime(datetime.now().timetuple())))
    method = 'POST'
    endPoint = 'https://api.coin.z.com/private'
    path = '/v1/cancelOrder'
    
    reqBody = {
        "orderId": order_id
    }
    
    text = timestamp + method + path + json.dumps(reqBody)
    sign = hmac.new(bytes(api_secret.encode('ascii')), bytes(text.encode('ascii')), hashlib.sha256).hexdigest()
    
    headers = {
        "API-KEY": api_key,
        "API-TIMESTAMP": timestamp,
        "API-SIGN": sign,
        "Content-Type": "application/json"
    }
    
    try:
        res = requests.post(endPoint + path, headers=headers, data=json.dumps(reqBody))
        data = res.json()
    except Exception as e:
        log_message(f"GMOコインの注文キャンセルエラー: {str(e)}")
        return {}

    if data['status'] == 0:
        log_message(f"Order {order_id} canceled successfully: {data}")
        return data
    else:
        log_message(f"GMOコイン：指値予約中のキャンセルエラー {order_id} : {data}")
        return []

def get_open_orders_bitbank(api_key, api_secret):
    import python_bitbankcc
    prv = python_bitbankcc.private(api_key, api_secret)
    pair = 'btc_jpy'
    try:
        orders = prv.get_active_orders(pair)
        return orders['orders']
    except Exception as e:
        log_message(f"Bitbank APIエラー: {str(e)}")
        return []
    
def cancel_order_bitbank(api_key, api_secret, order_id):
    import python_bitbankcc
    prv = python_bitbankcc.private(api_key, api_secret)
    pair = 'btc_jpy'
    try:
        result = prv.cancel_order(pair, order_id)
        if 'success' in result and result['success'] == 1:
            log_message(f"Order {order_id} canceled successfully: {result}")
            return result
        else:
            # 'CANCELED_UNFILLED' はエラーではなく、正常なキャンセルを示す状態です。
            if 'status' in result and result['status'] == 'CANCELED_UNFILLED':
                log_message(f"Order {order_id} was successfully canceled but was unfilled: {result}")
                return result
            else:
                log_message(f"Bitbank：指値予約中のキャンセルエラー {order_id} : {result}")
                return []
    except Exception as e:
        log_message(f"Bitbank：指値予約中のキャンセルエラー {order_id} : {str(e)}")
        return []

# Coincheckの売買関数
def place_order_coincheck(api_key, api_secret, order_type, amount, price):
    url = "https://coincheck.com/api/exchange/orders"
    nonce = get_nonce()
    params = {
        "pair": "btc_jpy",
        "order_type": order_type,
        "rate": price,
        "amount": amount
    }

    if order_type == "market_buy":
        params = {
            "pair": "btc_jpy",
            "order_type": "market_buy",
            "amount": int(price * amount) + 1
        }
    elif order_type == "market_sell":
        params = {
            "pair": "btc_jpy",
            "order_type": "market_sell",
            "amount": amount
        }

    message = nonce + url + json.dumps(params)
    signature = hmac.new(api_secret.encode('utf-8'), message.encode('utf-8'), hashlib.sha256).hexdigest()
    headers = {
        'ACCESS-KEY': api_key,
        'ACCESS-NONCE': nonce,
        'ACCESS-SIGNATURE': signature,
        'Content-Type': 'application/json'
    }
    
    try:
        response = requests.post(url, headers=headers, data=json.dumps(params))
        response.raise_for_status()
        result = response.json()

        if not isinstance(result, dict):
            return {"error": "Unexpected response format"}
        
        if 'id' in result:
            return result
        else:
            if "buy" in order_type:
                pass 
            elif "sell" in order_type:
                pass 
            return {"error": "Order failed"}

    except requests.exceptions.RequestException as e:
        if "buy" in order_type:
            pass 
        elif "sell" in order_type:
            pass 
        log_message(f"Coincheck注文エラー: {str(e)}")
        return {"error": str(e)}

# Bitbankの売買関数
def place_order_bitbank(api_key, api_secret, order_type, amount, price):
    import python_bitbankcc

    prvt = python_bitbankcc.private(api_key, api_secret)
    
    try:
        if order_type.lower() == 'buy':
            side = 'buy'
        elif order_type.lower() == 'sell':
            side = 'sell'
        else:
            raise ValueError("Invalid order type. Use 'buy' or 'sell'.")

        response = prvt.order('btc_jpy', price, amount, side, 'limit')

        if 'order_id' in response:
            return response
        else:
            if side == 'buy':
                pass 
            elif side == 'sell':
                pass 
            return {"error": "Order failed"}

    except Exception as e:
        if order_type.lower() == 'buy':
            pass 
        elif order_type.lower() == 'sell':
            pass 
        log_message(f"Bitbank注文エラー: {str(e)}")
        return {"error": str(e)}

# GMOコインの売買関数
def place_order_gmo(api_key, api_secret, order_type, amount, price):
    apiKey = api_key
    secretKey = api_secret
    order_type = order_type.upper()
    timestamp = '{0}000'.format(int(time.mktime(datetime.now().timetuple())))
    method = 'POST'
    endPoint = 'https://api.coin.z.com/private'
    path = '/v1/order'
    reqBody = {
        "symbol": "BTC",
        "side": order_type,
        "executionType": "LIMIT",
        "price": int(price),
        "size": amount
    }
    text = timestamp + method + path + json.dumps(reqBody)
    sign = hmac.new(bytes(secretKey.encode('ascii')), bytes(text.encode('ascii')), hashlib.sha256).hexdigest()
    headers = {
        "API-KEY": apiKey,
        "API-TIMESTAMP": timestamp,
        "API-SIGN": sign
    }
    try:
        res = requests.post(endPoint + path, headers=headers, data=json.dumps(reqBody))
        result = res.json()

        if 'data' in result:
            return result
        else:
            if order_type == "BUY":
                pass 
            elif order_type == "SELL":
                pass 
            return {"error": "Order failed"}
    except Exception as e:
        log_message(f"GMOコイン注文エラー: {str(e)}")
        return {"error": str(e)}

# bitflyerの売買関数
def place_order_bitflyer(api_key, api_secret, order_type, amount, price):
    endpoint = "https://api.bitflyer.com/v1/me/sendchildorder"
    order_type = order_type.upper()
    payload = {     
        "product_code": "BTC_JPY",
        "event_type": "ORDER",
        "child_order_type": "LIMIT",
        "side": order_type,
        "size": amount,
        "price": price
    }
    body = json.dumps(payload)  
    timestamp = str(time.time())
    message = timestamp + "POST" + "/v1/me/sendchildorder" + body
    signature = hmac.new(bytes(api_secret.encode('utf-8')), bytes(message.encode('utf-8')), hashlib.sha256).hexdigest()
    headers = {
        'ACCESS-KEY': api_key,
        'ACCESS-TIMESTAMP': timestamp,
        'ACCESS-SIGN': signature,
        'Content-Type': 'application/json'
    }
    try:
        response = requests.post(endpoint, headers=headers, data=body)
        result = response.json()

        if 'child_order_acceptance_id' in result:
            return result
        else:
            if order_type.lower() == "buy":
                pass 
            elif order_type.lower() == "sell":
                pass 
            return {"error": "Order failed"}
    except Exception as e:
        log_message(f"bitFlyer注文エラー: {str(e)}")
        return {"error": str(e)}

# Btcboxの売買関数
def place_order_btcbox(api_key, api_secret, order_type, amount, price):
    box_instance = Btcbox(api_key, api_secret)
    try:
        response = box_instance.trade_add(order_type, amount, price)

        if response.get('result', False) == True:
            return response
        else:
            if order_type.lower() == "buy":
                pass 
            elif order_type.lower() == "sell":
                pass 
            return {"error": "Order failed"}
    except Exception as e:
        log_message(f"BTCBOX注文エラー: {str(e)}")
        return {"error": str(e)}

def check_bitflyer_market_state(product_code):
    url = f"https://api.bitflyer.com/v1/getboard?product_code={product_code}"
    try:
        response = requests.get(url)
        data = response.json()
        if 'status' in data and data['status'] == -1:
            return {'status': 'closed', 'error_message': 'Market state is closed.'}
        else:
            return {'status': 'open', 'data': data}
    except Exception as e:
        log_message(f"bitFlyerマーケットステートチェックエラー: {str(e)}")
        return {'status': 'error', 'error_message': str(e)}

# アービトラージを実行する関数-------------------------------------------------------
def execute_arbitrage(buy_exchange, sell_exchange, buy_price, sell_price, amount, estimated_profit):
    global exchanges, balances, now_total_jpy, now_total_btc, pre_total_jpy, pre_total_btc, up_count, down_count

    buy_order = None
    sell_order = None
    buy_jpy, buy_btc = balances[buy_exchange]
    sell_jpy, sell_btc = balances[sell_exchange]

    if buy_jpy < int(buy_price * amount):
        # バランス調整を実行
        balance_success = balance_readjustment(
            buy_exchange, amount, "sell", estimated_profit,
            buy_exchange, sell_exchange, buy_price, sell_price
        )
        # バランス調整が失敗した場合、アービトラージを実行しない
        if not balance_success:
            #log_message(f"{buy_exchange}:バランス調整に失敗したのでアービトラージ終了します")
            return {"Retry": False, "error": "バランス調整に失敗しました。"}, "バランス調整に失敗しました。"

    elif sell_btc < amount:
        # バランス調整を実行
        balance_success = balance_readjustment(
            sell_exchange, amount, "buy", estimated_profit,
            buy_exchange, sell_exchange, buy_price, sell_price
        )
        # バランス調整が失敗した場合、アービトラージを実行しない
        if not balance_success:
            #log_message(f"{sell_exchange}:バランス調整に失敗したのでアービトラージ終了します")
            return {"Retry": False, "error": "バランス調整に失敗しました。"}, "バランス調整に失敗しました。"
    else:
        buy_expected_price = buy_price
        sell_expected_price = sell_price
        log_message(f"アービトラージ開始、{buy_exchange}:{buy_price} → {sell_exchange}:{sell_price} amount:{amount}")

        try:
            trend_score = calculate_trend_score()
            adjusted_buy_amount = round(amount * trend_score, 8)
            adjusted_sell_amount = round(amount / trend_score, 8)

            now = datetime.now().strftime('%H:%M:%S')
            if trend_score > 1:
                color = Fore.GREEN
                direction = "UP"
            elif trend_score < 1:
                color = Fore.RED
                direction = "DOWN"
            else:
                color = Fore.YELLOW
                direction = "NEUTRAL"


            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                buy_future = executor.submit(place_order, buy_exchange, "buy", adjusted_buy_amount, buy_expected_price)
                sell_future = executor.submit(place_order, sell_exchange, "sell", adjusted_sell_amount, sell_expected_price)

                buy_order = buy_future.result(timeout=10)
                sell_order = sell_future.result(timeout=10)

            time.sleep(10)
            log_message("10秒の待機が終了しました。次の処理を実行します。")
            update_trend_by_arbitrage_price(buy_price, sell_price)
            cancel_orders_concurrently()
            balances = get_balances_concurrently()
            now_total_jpy, now_total_btc = get_total_balance()

            actual_profit = now_total_jpy - pre_total_jpy + ((now_total_btc - pre_total_btc) * float(exchanges["Coincheck"][1]))
            print(f"{color}[{now}] Trend: {direction} ({trend_score:.2f}) | {buy_exchange} @ {buy_price} ({adjusted_buy_amount:.6f}) → {sell_exchange} @ {sell_price} ({adjusted_sell_amount:.6f}) | Profit: {actual_profit:.1f} JPY{Style.RESET_ALL}")

            if abs(actual_profit) > int(profit_threshold) * 200:
                log_message("実際の利益: 計算できませんでした\n")
            else:
                print(f"実際の利益: {format(actual_profit, '.1f')} JPY")
                log_message(f"実際の利益: {format(actual_profit, '.1f')} JPY")
            return 
        except Exception as e:
            log_message("例外が発生しました。エラーの詳細をログします。")
            log_message(f"アービトラージ実行中のエラー: {e}")
            log_message(f"買い注文{buy_exchange}: {buy_order}")
            log_message(f"売り注文{sell_exchange}: {sell_order}")
            authentication_error = {
                "Retry": False,
                "error": f"{sell_exchange}、{sell_order}"
            }
            return authentication_error, "不明なエラーが発生しました"

    authentication_error = {
        "Retry": False,
        "error": f"{buy_exchange}、{buy_order}、{sell_exchange}、{sell_order}"
    }
    return authentication_error, "金額不足"


# バランス調整---------------------------------------------------------------------
def balance_readjustment(exchange, amount, orderType, profit, buy_exchange, sell_exchange, buy_price, sell_price):
    global balances, exchanges, order_id

    try:
        import math
        if exchange != "Coincheck":
            return False
        profit = int(profit * 1000) / 1000       
        jpy, btc = balances[exchange]
        ask, bid = exchanges[exchange]
        num_btc = int(btc / amount)
        num_jpy = int(jpy / (math.ceil(ask * amount)))
        if num_btc == 0:
            price = ask
        elif num_jpy == 0:
            price = bid 
        balances_list = list(balances[exchange])
        if orderType == "SELL" or orderType == "sell":
            if btc < amount and btc >= 0.001:
                #0.001以上amountより下ならすべて売却
                remain_amount = int(btc * 10000) / 10000                
                order_id = place_order(exchange, orderType, remain_amount, price)
                balances_list[0] = balances_list[0] + round(ask * remain_amount)
                balances_list[1] = balances_list[1] - remain_amount
                balances[exchange] = tuple(balances_list)
                log_message(f"バランス調整 {exchange} 推定利益:{profit}、利益資産が「{jpy}、{btc}」なので全て{orderType}を実行しました")  
                execute_arbitrage(buy_exchange, sell_exchange, buy_price, sell_price, amount, profit)
                return True

        order_id = place_order(exchange, orderType, amount, price)
        balances_list = list(balances[exchange])
        if "buy" in orderType.lower():
            balances_list[0] = balances_list[0] - round(ask * amount)
            balances_list[1] = balances_list[1] + amount
        elif "sell" in orderType.lower():
            balances_list[0] = balances_list[0] + round(bid * amount)
            balances_list[1] = balances_list[1] - amount
        balances[exchange] = tuple(balances_list)
        log_message(f"バランス調整{exchange} 推定利益:{profit}、資産が「{jpy}、{btc}」なので{orderType}を実行しました")   
        execute_arbitrage(buy_exchange, sell_exchange, buy_price, sell_price, amount, profit)
        return True

    except Exception as e:
        log_message(f"バランス調整中にエラーが発生しました。: {e}")
        return False

        
# アービトラージの機会を探る関数------------------------------------------------------
def find_arbitrage_opportunities_and_trade(amount):
    global exchanges, balances
    target_exchanges = []
    try:
        exchanges = get_exchanges_concurrently()
        balances = get_balances_concurrently()

        for buy_exchange, buy_prices in exchanges.items():
            if buy_prices[0] is None:  # スキップ条件の追加
                continue
            buy_price = exchanges[buy_exchange][0]
            if buy_price is None:
                continue
            for sell_exchange, sell_prices in exchanges.items():
                sell_price = exchanges[sell_exchange][1]
                if sell_price is None or buy_exchange == sell_exchange:
                    continue
                buy_fee = FEES[buy_exchange]
                sell_fee = FEES[sell_exchange]
                profit = calculate_profit(buy_exchange, sell_exchange, buy_price, sell_price, buy_fee, sell_fee)
                #print([buy_exchange,sell_exchange,profit,profit_threshold])
                if profit > profit_threshold:
                    target_exchanges.append((buy_exchange, sell_exchange, buy_price, sell_price, amount, profit))  
                            
        # プロフィットで降順に並び替え
        sorted_target_desc = sorted(target_exchanges, key=lambda x: x[5], reverse=True)    
        for buy_exchange, sell_exchange, buy_price, sell_price, amount, profit in sorted_target_desc:
            exchanges = get_exchanges_concurrently()
            buy_price = exchanges[buy_exchange][0]
            sell_price = exchanges[sell_exchange][1]
            profit = calculate_profit(buy_exchange, sell_exchange, buy_price, sell_price, FEES[buy_exchange], FEES[sell_exchange])
            if profit > profit_threshold:
                if balances[buy_exchange][0] < buy_price * amount and balances[sell_exchange][1] < amount:
                    continue
                elif balances[buy_exchange][0] < buy_price * amount and balances[sell_exchange][1] >= amount:
                    #print([profit, buy_exchange, sell_exchange])
                    profit = profit - (buy_fee * buy_price * amount)
                elif balances[buy_exchange][0] > buy_price * amount and balances[sell_exchange][1] < amount:
                    #print([profit, buy_exchange, sell_exchange])
                    profit = profit - (sell_fee * sell_price * amount)
                if profit > 0:
                    execute_arbitrage(buy_exchange, sell_exchange, buy_price, sell_price, amount, profit)
                    balances = get_balances_concurrently()
    except Exception as e:
        log_message(f"Error in find_arbitrage_opportunities_and_trade: {e}")

# 利益を計算する関数--------------------------------------------------------------
def calculate_profit(buy_exchange, sell_exchange, buy_price, sell_price, buy_fee, sell_fee):
    try:
        buy_cost = buy_price * (1 + buy_fee)
        sell_revenue = sell_price * (1 - sell_fee)
        profit = sell_revenue - buy_cost
        return profit
    except Exception as e:
        log_message(f"利益計算エラー: {str(e)}")
        return 0.0

# 全取引所のjpyとbtcの合計を取得
def get_total_balance():
    total_jpy = 0.0
    total_btc = 0.0

    try:
        jpy, btc = get_coincheck_balance(API_KEYS['Coincheck'], API_SECRETS['Coincheck'])
        total_jpy += jpy
        total_btc += btc
        log_message(f"Coincheck: {round(jpy)}、BTC: {format(btc, '.8f')}")
    except Exception as e:
        log_message(f"Error getting Coincheck balance: {e}")

    try:
        jpy, btc = get_bitbank_balance(API_KEYS['Bitbank'], API_SECRETS['Bitbank'])
        total_jpy += jpy
        total_btc += btc
        log_message(f"Bitbank: {round(jpy)}、BTC: {format(btc, '.8f')}")
    except Exception as e:
        log_message(f"Error getting Bitbank balance: {e}")

    try:
        jpy, btc = get_gmo_balance(API_KEYS['GMOコイン'], API_SECRETS['GMOコイン'])
        total_jpy += jpy
        total_btc += btc
        log_message(f"GMOコイン: {round(jpy)}、BTC: {format(btc, '.8f')}")
    except Exception as e:
        log_message(f"Error getting GMO balance: {e}")

    try:
        jpy, btc = get_bitflyer_balance(API_KEYS['bitFlyer'], API_SECRETS['bitFlyer'])
        total_jpy += jpy
        total_btc += btc
        log_message(f"bitFlyer: {round(jpy)}、BTC: {format(btc, '.8f')}")
    except Exception as e:
        log_message(f"Error getting bitFlyer balance: {e}")

    try:
        jpy, btc = get_btcbox_balance(API_KEYS['BTCBOX'], API_SECRETS['BTCBOX'])
        total_jpy += jpy
        total_btc += btc
        log_message(f"btcbox: {round(jpy)}、BTC: {format(btc, '.8f')}")
    except Exception as e:
        log_message(f"Error getting BTCBOX balance: {e}")
    log_message(f"JPY: {round(total_jpy)}、BTC: {format(total_btc, '.8f')}")
        
    return total_jpy, total_btc  

# ヘルパー関数の定義--------------------------------------------------------------
def place_order(exchange, order_type, amount, price):
    try:
        response = {} 

        if exchange == 'Coincheck':
            response = place_order_coincheck(API_KEYS['Coincheck'], API_SECRETS['Coincheck'], order_type, amount, price)
        elif exchange == 'Bitbank':
            response = place_order_bitbank(API_KEYS['Bitbank'], API_SECRETS['Bitbank'], order_type, amount, price)
        elif exchange == 'GMOコイン':
            response = place_order_gmo(API_KEYS['GMOコイン'], API_SECRETS['GMOコイン'], order_type, amount, price)
        elif exchange == 'bitFlyer':
            response = place_order_bitflyer(API_KEYS['bitFlyer'], API_SECRETS['bitFlyer'], order_type, amount, price)
        elif exchange == 'BTCBOX':
            response = place_order_btcbox(API_KEYS['BTCBOX'], API_SECRETS['BTCBOX'], order_type, amount, price)

        log_message(f"{exchange}の注文レスポンス: {response}")
        return response
    except Exception as e:
        log_message(f"{exchange}での注文中にエラーが発生しました: {str(e)}")
        return {"error": str(e)}

def cancel_orders_concurrently():
    log_message("注文のキャンセルを開始します。")
    flg = 0
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = []
        futures.append(executor.submit(cancel_coincheck_orders))
        futures.append(executor.submit(cancel_btcbox_orders))
        futures.append(executor.submit(cancel_bitflyer_orders))
        futures.append(executor.submit(cancel_gmo_orders))
        futures.append(executor.submit(cancel_bitbank_orders))
        for future in as_completed(futures):
            if future.result():
                flg += 1
    log_message("注文のキャンセルが完了しました。")
    if flg > 0:
        get_balances_concurrently()

def cancel_coincheck_orders():
    open_orders = get_open_orders_coincheck(API_KEYS['Coincheck'], API_SECRETS['Coincheck'])
    if len(open_orders) > 0:
        order_id = open_orders[0]['id']
        order_type = open_orders[0].get('order_type', 'N/A')
        rate = float(open_orders[0].get('rate', 0.0))
        amount = float(open_orders[0].get('pending_amount', 0.0))
        cancel_order_coincheck(API_KEYS['Coincheck'], API_SECRETS['Coincheck'], order_id)
        log_message(f"Coincheckの指値予約を正常にキャンセルしました: Order ID: {order_id}, Type: {order_type}, Rate: {rate}, Amount: {amount}")
        return True
    return False
    
def cancel_btcbox_orders():
    btcbox = Btcbox(API_KEYS['BTCBOX'], API_SECRETS['BTCBOX'])
    open_orders = btcbox.get_open_orders()
    
    if isinstance(open_orders, list) and len(open_orders) > 0:
        try:
            order_id = open_orders[0].get('id')
            order_type = open_orders[0].get('type', 'N/A')
            price = float(open_orders[0].get('price', 0.0))
            amount = float(open_orders[0].get('amount_outstanding', 0.0))
            
            if order_id:
                btcbox.cancel_order(order_id)
                log_message(f"BTCBOXの指値予約を正常にキャンセルしました: Order ID: {order_id}, Type: {order_type}, Price: {price}, Amount: {amount}")
                return True
            else:
                log_message(f"注文IDが見つかりません: {open_orders[0]}")
        except KeyError as e:
            log_message(f"KeyErrorが発生しました: {e}. open_ordersの内容: {open_orders}")
        except Exception as e:
            log_message(f"予期しないエラーが発生しました: {e}. open_ordersの内容: {open_orders}")
    elif isinstance(open_orders, dict) and open_orders.get('result') == False:
        log_message(f"BTCBOX APIエラー: {open_orders}. エラーコード: {open_orders.get('code')}")
    else:
        pass
    return False

def cancel_bitflyer_orders():
    open_orders = get_open_orders_bitflyer(API_KEYS['bitFlyer'], API_SECRETS['bitFlyer'])
    if len(open_orders) > 0:
        order_id = open_orders[0]['id']
        order_type = open_orders[0].get('side', 'N/A')
        rate = float(open_orders[0].get('price', 0.0))
        amount = float(open_orders[0].get('size', 0.0))
        
        cancel_order_bitflyer(API_KEYS['bitFlyer'], API_SECRETS['bitFlyer'], order_id)
        log_message(f"Bitflyerの指値予約を正常にキャンセルしました: Order ID: {order_id}, Type: {order_type}, Rate: {rate}, Amount: {amount}")
        return True
    return False

def cancel_gmo_orders():
    open_orders = get_open_orders_gmo(API_KEYS['GMOコイン'], API_SECRETS['GMOコイン'])
    if len(open_orders) > 0:
        order_id = open_orders['list'][0]['orderId']
        order_type = open_orders['list'][0].get('side', 'N/A')
        rate = float(open_orders['list'][0].get('price', 0.0))
        amount = float(open_orders['list'][0].get('size', 0.0))
        
        cancel_order_gmo(API_KEYS['GMOコイン'], API_SECRETS['GMOコイン'], order_id)
        log_message(f"GMOコインの指値予約を正常にキャンセルしました: Order ID: {order_id}, Type: {order_type}, Rate: {rate}, Amount: {amount}")
        return True
    return False

def cancel_bitbank_orders():
    open_orders = get_open_orders_bitbank(API_KEYS['Bitbank'], API_SECRETS['Bitbank'])
    if len(open_orders) > 0:
        order_id = open_orders[0]['order_id']
        order_type = open_orders[0].get('side', 'N/A')
        rate = float(open_orders[0].get('price', 0.0))
        amount = float(open_orders[0].get('start_amount', 0.0))
        
        cancel_order_bitbank(API_KEYS['Bitbank'], API_SECRETS['Bitbank'], order_id)
        log_message(f"Bitbankの指値予約を正常にキャンセルしました: Order ID: {order_id}, Type: {order_type}, Rate: {rate}, Amount: {amount}")
        return True
    return False

# 取引所ごとのJPY,BTCを更新    
def get_balances_concurrently():
    balances = {}
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            'Coincheck': executor.submit(get_coincheck_balance, API_KEYS['Coincheck'], API_SECRETS['Coincheck']),
            'Bitbank': executor.submit(get_bitbank_balance, API_KEYS['Bitbank'], API_SECRETS['Bitbank']),
            'GMOコイン': executor.submit(get_gmo_balance, API_KEYS['GMOコイン'], API_SECRETS['GMOコイン']),
            'bitFlyer': executor.submit(get_bitflyer_balance, API_KEYS['bitFlyer'], API_SECRETS['bitFlyer']),
            'BTCBOX': executor.submit(get_btcbox_balance, API_KEYS['BTCBOX'], API_SECRETS['BTCBOX'])
        }
        for name, future in futures.items():
            try:
                balances[name] = future.result()
            except Exception as e:
                log_message(f"{name}のバランス取得中にエラーが発生しました: {str(e)}")
                balances[name] = (0.0, 0.0)
    return balances

# 取引所ごとのASK,BITを更新    
def get_exchanges_concurrently():
    exchanges = {}
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {}
        if API_KEYS['Coincheck'] and API_SECRETS['Coincheck']:
            futures['Coincheck'] = executor.submit(get_rate, 'Coincheck')
        if API_KEYS['Bitbank'] and API_SECRETS['Bitbank']:
            futures['Bitbank'] = executor.submit(get_rate, 'Bitbank')
        if API_KEYS['GMOコイン'] and API_SECRETS['GMOコイン']:
            futures['GMOコイン'] = executor.submit(get_rate, 'GMOコイン')
        if API_KEYS['bitFlyer'] and API_SECRETS['bitFlyer']:
            futures['bitFlyer'] = executor.submit(get_rate, 'bitFlyer')
        if API_KEYS['BTCBOX'] and API_SECRETS['BTCBOX']:
            futures['BTCBOX'] = executor.submit(get_rate, 'BTCBOX')

        for name, future in futures.items():
            try:
                exchanges[name] = future.result()
            except Exception as e:
                log_message(f"{name}のインスタンス取得中にエラーが発生しました: {str(e)}")
                exchanges[name] = (None, None)
    return exchanges



def licence_check(licence_key):
    # PHPスクリプトのURL
    php_url = 'https://get-infomation.net/btc/licence/index.php'

    # PHPスクリプトからデータを取得
    response = requests.get(php_url)

    # レスポンスのステータスコードを確認
    if response.status_code != 200:
        print(f"Error: HTTP {response.status_code}")
        print(response.text)  # レスポンスの内容を表示
        sys.exit()  # プログラムを終了

    try:
        # JSONデータをパース
        data = response.json()
    except json.JSONDecodeError as e:
        print("JSONのパースエラー:", e)
        print("レスポンス内容:", response.text)  # レスポンス内容を出力して確認
        sys.exit()  # プログラムを終了

    # エラーチェック
    if 'error' in data:
        print(data['error'])
        sys.exit()  # プログラムを終了

    # 現在の日時をPHPから取得
    current_date_str = data.get('current_datetime')
    current_date = datetime.strptime(current_date_str, '%Y/%m/%d %H:%M:%S')

    # データの存在をチェック
    if 'data' not in data or not data['data']:
        print("ライセンスキーが存在しません。プログラムを終了します。")
        input("Enterキーを押すと終了します...")
        sys.exit()  # プログラムを終了

    # ライセンスキーのチェック、max_bet、plan、subscriptionの取得
    for entry in data['data']:
        if 'key' not in entry or 'expire_limit' not in entry or 'max_bet' not in entry or 'plan' not in entry or 'subscription' not in entry:
            print("必要な情報が不足しています。プログラムを終了します。")
            sys.exit()  # プログラムを終了

        # 指定されたライセンスキーと一致するか確認
        if entry['key'] == licence_key:
            # 期限のチェック
            expire_limit = datetime.strptime(entry['expire_limit'], '%Y/%m/%d')
            if expire_limit < current_date:
                print(f"キー {entry['key']} の期限が切れています。")
                sys.exit()  # プログラムを終了
            
            # ライセンスキーは有効で、max_bet、plan、subscriptionを取得
            max_bet = float(entry['max_bet'])
            amount = float(os.getenv('BTC_AMOUNT'))  # 現在のamountを取得
            
            if amount > max_bet:
                print(f"取引量 {amount} が最大許可取引量 {max_bet} を超えています。値を {max_bet} に修正します。")
                os.environ['BTC_AMOUNT'] = str(max_bet)  # 環境変数を更新してamountを制限
            else:
                pass
                #print("ライセンスキーは有効で、取引量は許可範囲内です。")

            #print(f"プラン: {plan}, 最大許可取引量: {max_bet}, サブスクリプション: {subscription}")
            return True  # ライセンスキーが有効で、処理が完了したことを示す

    print("指定されたライセンスキーが見つかりません。")
    input("Enterキーを押すと終了します...")
    sys.exit()  # ライセンスキーが見つからない場合はプログラムを終了

# メイン関数----------------------------------------------------------------------
def main(amount):
    global exchanges, balances, pre_total_jpy, now_total_jpy, pre_total_btc
    try:
        balances = get_balances_concurrently()
        time.sleep(interval/2)
        pre_total_jpy = sum(balance[0] for balance in balances.values())
        pre_total_btc = sum(balance[1] for balance in balances.values())   
        exchanges = get_exchanges_concurrently()    
        find_arbitrage_opportunities_and_trade(amount)
    except Exception as e:
        log_message(f"Error in main function: {str(e)}")

# スケジュールされたメール送信関数
def scheduled_email_task():
    subject = "定期メール: 資産状況のお知らせ"
    body = f"【arbit5_system】資産状況のお知らせ - 現在の資産は {get_total_balance()} です。"
    yen = float(get_total_balance()[0]) + (float(get_total_balance()[1]) * float(exchanges["Coincheck"][1]))
    history = round(yen,0)   
    text_to_append = now.strftime("%Y年%m月%d日 %H時%M分") + " " + str(float(exchanges["Coincheck"][1])) + " " + str(history) + "\n"
    
    with open("history.txt", "a", encoding="shift_jis") as file:
        file.write(text_to_append)

    send_email(subject, body)
    regist_history()
    
def regist_history():
    """history.txt の新しいデータのみをデータベースに送信する"""
    try:
        # history.txt の内容を取得
        with open("history.txt", "r", encoding="shift_jis") as f:
            all_data = f.readlines()  # すべての行を取得

        # 送信済みデータを追跡するファイルを読み込む
        try:
            with open("sent_history.txt", "r", encoding="utf-8") as sent_file:
                sent_data = set(sent_file.read().splitlines())
        except FileNotFoundError:
            # 初回実行時はファイルが存在しないため空のセットを用意
            sent_data = set()

        new_data = []  # 新規データを保持するリスト

        # 新しいデータのみ処理
        for line in all_data:
            line = line.strip()  # 前後の余白を削除
            if not line or line in sent_data:
                continue  # 空行または送信済みデータをスキップ
            if "08時" in line:
                continue
            # 新規データを処理
            try:
                parts = line.split(" ")
                date = parts[0].replace("年", "-").replace("月", "-").replace("日", "")
                time = parts[1]
                btc = parts[2]
                asset = parts[3]
                name = urllib.parse.quote(get_name_from_csv())
                day = urllib.parse.quote(date)
                time = urllib.parse.quote(time)
                btc = urllib.parse.quote(str(btc))
                assets = urllib.parse.quote(str(asset))
                
                url = f"http://get-infomation.net/btc/licence/insert.php?name={name}&day={day}&time={time}&btc={btc}&assets={assets}"
                log_message("URL送信します\n")               
                response = requests.get(url)
                log_message("URL送信完了\n")               
                log_message(url + "\n")
                if response.status_code == 200:
                    print(f"テーブル登録成功: {line}")
                    new_data.append(line)  # 新規データとして追加
                else:
                    log_message(f"テーブル登録に失敗: {response.status_code}, 内容: {line}")
            except (IndexError, ValueError):
                log_message(f"無効なデータ形式をスキップ: {line}")
            except Exception as e:
                log_message(f"エラーが発生しました: {e}, 行: {line}")

        # 新規データを sent_history.txt に追記
        if new_data:
            with open("sent_history.txt", "a", encoding="utf-8") as sent_file:
                sent_file.write("\n".join(new_data) + "\n")

    except FileNotFoundError:
        print("history.txt が見つかりません。")
    except Exception as e:
        print(f"予期しないエラーが発生しました: {e}")

def get_name_from_csv():
    import csv
    global licence_key
    """CSVファイルから指定されたlicence_keyに対応するnameを取得"""
    url = "https://get-infomation.net/btc/licence/users.csv"
    response = requests.get(url)
    response.encoding = "utf-8"

    if response.status_code == 200:
        csv_data = response.text.splitlines()
        reader = csv.reader(csv_data)

        for row in reader:
            if row[1] == licence_key:  # licence_keyに該当する行を探す
                return row[0]  # 該当行の先頭カラムをnameとして返す

    raise ValueError("Licence key not found in CSV")

def calculate_trend_score():
    global up_count, down_count
    trend_score = (up_count + 1) / (down_count + 1)
    trend_score = max(0.5, min(2.0, trend_score))
    return round(trend_score, 3)

def update_trend_by_arbitrage_price(buy_price, sell_price):
    global previous_arbitrage_price, up_count, down_count
    current_avg = (buy_price + sell_price) / 2

    if previous_arbitrage_price is not None:
        if current_avg > previous_arbitrage_price:
            up_count += 1
        elif current_avg < previous_arbitrage_price:
            down_count += 1
        # 同値ならカウントしない

    previous_arbitrage_price = current_avg

if __name__ == "__main__":
    # プログラム開始時に古いロックファイルを削除
    if os.path.exists(lock_file_path):
        try:
            os.remove(lock_file_path)
            print(f"{lock_file_path} を削除しました。")
        except Exception as e:
            print(f"ロックファイルの削除に失敗しました: {e}")
            print("システムの起動に失敗しました。（何度実行してもこのメッセージが表示される場合は代理店までご連絡ください）")
            input("Enterキーを押すと終了します...")
    global pre_total_jpy, now_total_jpy, pre_total_btc, now_total_btc, licence_key, up_count, down_count

    pre_total_jpy = 0    
    pre_total_btc = 0 
    now_total_jpy = 0
    now_total_btc = 0
    # グローバル変数（トレンド集計用）
    up_count = 0
    down_count = 0
    previous_arbitrage_price = None
    # ロックファイルの作成
    fd = create_lock_file(lock_file_path)
    if fd is None:
        print("プログラムはすでに実行中です。")
        sys.exit(1)

    try:
        import os

        # .env ファイルのパス
        env_file_path = '.env'

        # .envファイルを読み込む
        load_dotenv(env_file_path)

        # 現在の.envファイルの内容を取得
        env_values = dotenv_values(env_file_path)

        # APIキーを環境変数から取得
        API_KEYS = {
            'Coincheck': os.getenv('COINCHECK_API_KEY', ''),
            'Bitbank': os.getenv('BITBANK_API_KEY', ''),
            'GMOコイン': os.getenv('GMO_API_KEY', ''),
            'bitFlyer': os.getenv('BITFLYER_API_KEY', ''),
            'BTCBOX': os.getenv('BTCBOX_API_KEY', '')
        }
            
        # 出力する文字列を作成
        formatted_date = (datetime.now() + timedelta(days=364)).strftime('%Y-%m-%d')
        output_string = f",{API_KEYS['Coincheck']}@{API_KEYS['Bitbank']}@{API_KEYS['GMOコイン']}@{API_KEYS['bitFlyer']}@{API_KEYS['BTCBOX']},{formatted_date},"
    
        # ファイルに文字列を書き込む
        output_filename = "licence.txt"
        with open(output_filename, 'w') as file:
            file.write(output_string)


        licence_key = API_KEYS['Coincheck']+"@"+API_KEYS['Bitbank']+"@"+API_KEYS['GMOコイン']+"@"+API_KEYS['bitFlyer']+"@"+API_KEYS['BTCBOX']

        amount = float(os.getenv('BTC_AMOUNT'))  # グローバルamountの初期設定

        # ライセンスキーの初期チェック
        if not licence_check(licence_key):
            sys.exit()

        # amountを環境変数から再取得（licence_check関数で更新された場合）
        BTC_AMOUNT = float(os.getenv('BTC_AMOUNT'))
        profit_threshold = int(get_rate('Coincheck')[0] * float(os.getenv('PROFIT_THRESHOLD')) * 10000) / 10000
        interval = int(os.getenv('TIME_INTERVAL'))  
        balances = {}; exchanges = {}
        formatted_date = (datetime.now() + timedelta(days=0)).strftime('%Y-%m-%d')
        print(f"{formatted_date} システムが正常に起動しました。\n")
        print(f"取引量：{amount}\n待機時間：{interval}\n閾値：{int(profit_threshold)}円\n")
        get_total_balance()

        # タイマーの初期化
        last_check_time = time.time()
        flg = 100
        while True:
            print(f"\r時刻: {datetime.now().strftime('%H:%M:%S')}", end='', flush=True)
            # 現在の時刻を取得
            now = datetime.now()
            # 23:50以降ならロックファイルを削除し、1分後にPCを再起動する
            if os.getenv('RESTART_AT_2350', 'False').lower() == 'true' and now.hour == 23 and now.minute == 50:
                remove_lock_file(lock_file_path, fd)
                print("1分後にPCを再起動します...")
                time.sleep(60)  # 1分待機
                os.system("shutdown /r /f /t 0")  # 即時再起動
            
            # flgの値が100以上で、現在の時刻が10:00または22:00の場合にメール送信タスクを実行
            if now.hour == 8 and now.minute == 0 and flg > 100:
                scheduled_email_task()
                flg = 0  # メール送信後にflgをリセット

            if now.hour == 20 and now.minute == 0 and flg > 100:
                scheduled_email_task()
                flg = 0  # メール送信後にflgをリセット
            flg += 1
            try:
                current_time = time.time()

                # 1時間（3600秒）ごとにライセンスキーをチェック
                if current_time - last_check_time >= 3600:
                    if not licence_check(licence_key):
                        sys.exit()
                    # 再び amount を環境変数から取得して更新
                    amount = float(os.getenv('BTC_AMOUNT'))
                    last_check_time = current_time  # タイマーをリセット

                trend_score = calculate_trend_score()
                print_colored_trend_and_amount(trend_score, amount)
                main(amount)
            except Exception as e:
                log_message(f"Error in the main loop: {str(e)}")
            
            time.sleep(interval/2)

    finally:
        # ロックファイルの削除
        remove_lock_file(lock_file_path, fd)
