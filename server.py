# server.py
# 이 파일은 웹사이트(React)와 한국투자증권 사이에서 심부름을 하는 '서버 프로그램'입니다.

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
import requests
import json
import os
import uvicorn

app = FastAPI()

# 1. 보안 설정 (CORS)
# 웹사이트가 이 서버에 접속할 수 있도록 허용합니다.
origins = [
    "*", # 테스트를 위해 모든 접속 허용 (나중에 실제 웹사이트 주소로 바꾸면 더 안전해요)
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. 한국투자증권 API 설정 (모의투자 전용)
# 실전투자시에는 "https://openapi.koreainvestment.com:9443" 으로 바꿔야 합니다.
BASE_URL = "https://openapivts.koreainvestment.com:29443"

# 3. 비밀번호 가져오기 (클라우드 금고에서 꺼내오기)
# 클라우드에 설정한 환경변수를 가져옵니다. 없으면 빈 칸으로 둡니다.
APP_KEY = os.environ.get("APP_KEY", "")
APP_SECRET = os.environ.get("APP_SECRET", "")
CANO = os.environ.get("CANO", "")
ACNT_PRDT_CD = os.environ.get("ACNT_PRDT_CD", "01")

# 로그인 토큰을 잠시 저장해두는 변수
token_storage = {"access_token": None}

# 주문할 때 받을 데이터 양식
class OrderRequest(BaseModel):
    ticker: str   # 종목코드 (예: 005930)
    price: int    # 가격 (0이면 시장가)
    quantity: int # 수량
    order_type: str # 'BUY'(매수) 또는 'SELL'(매도)

# --- 기능 구현 (함수들) ---

# [기능 1] 접근 토큰 발급 (로그인)
def get_access_token():
    headers = {"content-type": "application/json"}
    body = {
        "grant_type": "client_credentials",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET
    }
    url = f"{BASE_URL}/oauth2/tokenP"
    
    try:
        res = requests.post(url, headers=headers, data=json.dumps(body))
        data = res.json()
        if "access_token" in data:
            token_storage["access_token"] = data["access_token"]
            print("✅ 증권사 로그인 성공 (토큰 발급 완료)")
            return data["access_token"]
        else:
            print("❌ 로그인 실패:", data)
            return None
    except Exception as e:
        print("❌ 연결 오류 발생:", e)
        return None

# [기능 2] 잔고 조회 (내 돈과 주식 확인)
@app.get("/balance")
def get_balance():
    # 토큰이 없으면 로그인 먼저 시도
    if not token_storage["access_token"]:
        get_access_token()
        
    headers = {
        "content-type": "application/json",
        "authorization": f"Bearer {token_storage['access_token']}",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET,
        "tr_id": "VTTC8434R" # (모의투자용) 주식잔고조회 코드
    }
    
    # 🚨 [중요] 증권사 공지사항 반영: INQR_DVSN을 '02'에서 '01'로 변경함
    params = {
        "CANO": CANO,
        "ACNT_PRDT_CD": ACNT_PRDT_CD,
        "AFHR_FLPR_YN": "N",
        "OFL_YN": "",
        "INQR_DVSN": "01", # 여기가 수정된 부분입니다!
        "UNPR_DVSN": "01",
        "FUND_STTL_ICLD_YN": "N",
        "FNCG_AMT_AUTO_RDPT_YN": "N",
        "PRCS_DVSN": "00",
        "CTX_AREA_FK100": "",
        "CTX_AREA_NK100": ""
    }
    
    res = requests.get(f"{BASE_URL}/uapi/domestic-stock/v1/trading/inquire-balance", headers=headers, params=params)
    return res.json()

# [기능 3] 주문 넣기 (매수/매도)
@app.post("/order")
def place_order(order: OrderRequest):
    if not token_storage["access_token"]:
        get_access_token()
    
    # 모의투자용 주문 코드 (매수: VTTC0802U, 매도: VTTC0801U)
    tr_id = "VTTC0802U" if order.order_type == "BUY" else "VTTC0801U"
    
    headers = {
        "content-type": "application/json",
        "authorization": f"Bearer {token_storage['access_token']}",
        "appkey": APP_KEY,
        "appsecret": APP_SECRET,
        "tr_id": tr_id
    }
    
    body = {
        "CANO": CANO,
        "ACNT_PRDT_CD": ACNT_PRDT_CD,
        "PDNO": order.ticker, # 종목코드
        "ORD_DVSN": "00",     # 00:지정가, 01:시장가
        "ORD_QTY": str(order.quantity),
        "ORD_UNPR": str(order.price) # 시장가는 0
    }
    
    res = requests.post(f"{BASE_URL}/uapi/domestic-stock/v1/trading/order-cash", headers=headers, data=json.dumps(body))
    return res.json()

# 서버가 잘 켜져있는지 확인하는용
@app.get("/")
def read_root():
    return {"status": "Server is running", "message": "주식 자동매매 서버가 정상 작동중입니다."}

# 프로그램 실행 부분 (클라우드에서 포트를 자동으로 잡아줌)
if __name__ == "__main__":
    # Render 등 클라우드 환경에서는 PORT 환경변수가 자동으로 주입됩니다.
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)