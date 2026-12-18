import os
import pandas as pd
import random
from datetime import datetime, timedelta

random.seed(42) #Har run par same random data

RAW_DIR="raw_source"
os.makedirs(RAW_DIR, exist_ok=True)

cities = ["Delhi", "new delhi", "DEL", "Mumbai", "mumbai", "Bengaluru", "BLR", "Noida", None]
channels = ["Organic", "Instagram_Ads", "Referral", "Google_Ads"]

customers=[]
start_signup=datetime(2025,6,1)

for i in range(1,1001):
    signup_dt=start_signup + timedelta(days=random.randint(0,360))
    customers.append({
        "customer_id":f"CUST{i:04d}",
        "customer_name":f"User_{i}",
        "Email_Id":f"user{i}@gmail.com" if random.random()>0.04 else None,
        "City":random.choice(cities),
        "acquisition_channel":random.choice(channels),
        "signup_date":signup_dt.strftime("%Y-%m-%d")
    })
    
customers.extend(random.choices(customers,k=35))
df_customers=pd.DataFrame(customers)
df_customers.to_csv(os.path.join(RAW_DIR, "customers.csv"),index=False)
print(f"customers.csv file generated with {len(df_customers)} rows!")

orders=[]
order_start=datetime(2026,6,1)
date_format=["%y,%m,%d","%d/%m/%Y", "%d-%b-%Y"]
categories=["Subscription", "Bill_pay", "Insurance","Gold_purchase", "Merchant_QR"]
clean_order_tracker=[]

for i in range(1,5001):
    order_id=f"ORD{i:05d}"
    cust_id=f"CUST{random.randint(1,1000):04d}" if random.random() >0.01 else None
    
    order_dt=order_start + timedelta(days=random.randint(0,180),
                                     hours=random.randint(0,23),
                                     minutes=random.randint(0,59))
    
    raw_amount=round(random.uniform(199, 15000),2)
    
    if random.random()<0.015:
        amount_str=str(-raw_amount)
        is_corrupt=True
    else:
        is_corrupt=False
        if random.random()<0.025:
            amount_str=f"{raw_amount:,.2f}"
        else:
            amount_str=str(raw_amount)
    
    fmt=random.choice(date_format)
    orders.append(
        {
            "order_id":order_id,
            "customer_id":cust_id,
            "order_date":order_dt.strftime(fmt),
            "Product_category":random.choice(categories),
            "Order_Amount": amount_str,
            "Order_status": "CONFIRMED" if not is_corrupt else "ERROR"
        }
    )
    if not is_corrupt and cust_id is not None:
        clean_order_tracker.append((order_id, order_dt, raw_amount))
df_orders=pd.DataFrame(orders)
df_orders.to_csv(os.path.join(RAW_DIR,"orders.csv"),index=False)
print(f"Orders.csv file generated with {len(df_orders)} rows!")

import json

gateways=["Razorpay", "Cashfree", "PayU"]
methods=["UPI", "Credit_Card", "Debit_Card", "NetBanking"]
failure_reason=["UPI Timeout", "Insufficient Funds", "Bank Server Down", "Risk Declined"]

payment_json=[]
successful_payment=[]

for order_id, order_dt,amount in clean_order_tracker:
    gateway=random.choice(gateways)
    method=random.choice(methods)
    attempts=[]
    
    num_attempts=random.choices([1,2,3],weights=[0.72,0.20,0.08])[0]
    succeeded=False
    
    for a in range(1,num_attempts+1):
        attempt_ts=order_dt+timedelta(minutes= a*random.randint(1,4))
        
        if a==num_attempts and random.random() <0.88:
            status="SUCCESS"
            reason=None
            succeeded=True
        else:
            status="FAILED"
            reason=random.choice(failure_reason)
        attempts.append(
            {
                "txn_id":f"TXN_{order_id}_{a}",
                "status":status,
                "attempt_no":a,
                "failure_reason":reason,
                "attempt_timestamp":attempt_ts.strftime("%y-%m-%d %H:%M:%S")
            }
        )
    payment_json.append({
        "order_id":order_id,
        "payment_meta":{
            "gateway":gateway,
            "payment_method":method,
            "amount_attempted":amount
        },
        "attempts": attempts
    })
    
    if succeeded:
        successful_payment.append((order_id, gateway, amount, attempt_ts))
with open(os.path.join(RAW_DIR, "payments.json"), "w") as f:
    json.dump(payment_json,f, indent=2)
print(f"payment.json file generated with {len(payment_json)} order recorded!")


mdr_rates={
    "Razorpay":0.020,
    "Cashfree":0.0180,
    "PayU":0.022
}

settlements=[]
for i, (order_id, gateway, amount, pay_ts) in enumerate(successful_payment, start=1):
    if random.random()<0.03:
        continue
    fee=round(amount*mdr_rates[gateway],2)
    net_amount=round(amount-fee,2)
    settlement_dt=pay_ts+timedelta(days=random.randint(1,3))
    
    settlements.append({
        "settlement_id":f"SET_{i:05d}",
        "order_id":order_id,
        "gateway":gateway,
        "gross_amount":amount,
        "mdr_fee":fee,
        "net_settled_amount":net_amount,
        "settlement_date":settlement_dt,
        "UTR_number":f"UTR{random.randint(100000000, 999999999)}"
    })
    
pd.DataFrame(settlements).to_csv(os.path.join(RAW_DIR, "settlements.csv"), index=False)
print(f"Settlement.csv file generated with {len(settlements)} records!")

