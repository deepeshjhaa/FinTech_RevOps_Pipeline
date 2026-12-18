import os
import pandas as pd
import json


RAW_DIR="raw_source"
CLEAN_DIR="cleaned_data"
os.makedirs(CLEAN_DIR, exist_ok=True)

# Customer.csv Cleaning

customers_df=pd.read_csv(os.path.join(RAW_DIR, "customers.csv"))
print(f"Raw customers count: {len(customers_df)}")

# Duplicate rows
customers_df=customers_df.drop_duplicates(subset=["customer_id"], keep="first")

# Missing value
print("Missing Values in customers:\n", customers_df.isnull().sum())

# Clean file save karna
customers_df.to_csv(os.path.join(CLEAN_DIR, "customers_clean.csv"), index=False)
print(f"Clean customer count: {len(customers_df)} (Saved!)")

# Orders

orders_df=pd.read_csv(os.path.join(RAW_DIR, "orders.csv"))
print(f"\nRaw orders count: {len(orders_df)}")

# Duplicate
orders_df=orders_df.drop_duplicates(subset=["order_id"], keep="first")

# missing customer_id:
orders_df=orders_df.dropna(subset=["customer_id"])

# orphan orders removal
valid_customer=set(customers_df["customer_id"])
orders_df=orders_df[orders_df["customer_id"].isin(valid_customer)]

orders_df["Order_Amount"]=orders_df["Order_Amount"].astype(str).str.replace(r"[^\d.-]", "", regex=True)
orders_df["Order_Amount"]=pd.to_numeric(orders_df["Order_Amount"], errors="coerce")
orders_df=orders_df[orders_df["Order_Amount"]>0]

# Mixed date
orders_df["order_date"] = orders_df["order_date"].astype(str).str.replace(",", "-")
orders_df["order_date"]=pd.to_datetime(orders_df["order_date"], format="mixed", errors="coerce").dt.strftime("%Y-%m-%d")

orders_df.to_csv(os.path.join(CLEAN_DIR, "orders_clean.csv"), index=False)
print(f"Clean orders count: {len(orders_df)} (saved!)")

with open("raw_source/payments.json","r") as f:
    raw_payment=json.load(f)
    
# converted json in table
payments_df=pd.json_normalize(raw_payment, record_path=["attempts"],
                              meta=["order_id",["payment_meta", "gateway"],
        ["payment_meta", "payment_method"],
        ["payment_meta", "amount_attempted"],
    ],
)
payments_df=payments_df.rename(columns={
    "payment_meta.gateway": "gateway",
    "payment_meta.payment_method": "payment_method",
    "payment_meta.amount_attempted": "amount_attempted",
})

# duplicates
payments_df=payments_df.drop_duplicates(subset=["txn_id"])


# correct date format
payments_df["attempt_timestamp"]=pd.to_datetime(payments_df["attempt_timestamp"], format="%y-%m-%d %H:%M:%S", errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")


payments_df["amount_attempted"] = pd.to_numeric(payments_df["amount_attempted"], errors="coerce")
payments_df["status"] = payments_df["status"].astype(str).str.strip().str.upper()

payments_df.to_csv("cleaned_data/payments_clean.csv", index=False)
print(f"Payments cleaned! Rows: {len(payments_df)}")

# settlements
settlements_df=pd.read_csv(os.path.join(RAW_DIR,"settlements.csv"))

# Duplicate settlement
settlements_df=settlements_df.drop_duplicates(subset=["settlement_id"])

# columns into numeric
num_col=["gross_amount", "mdr_fee", "net_settled_amount"]
for i in num_col:
    settlements_df[i]=pd.to_numeric(settlements_df[i], errors="coerce")
    
# correct date format
settlements_df["settlement_date"]=pd.to_datetime(settlements_df["settlement_date"],errors="coerce").dt.strftime("%Y-%m-%d")

settlements_df.to_csv("cleaned_data/settlements_clean.csv", index=False)
print(f"Settlements cleaned ! Total rows: {len(settlements_df)}")

