import os
import pandas as pd
from sqlalchemy import create_engine, text, URL
from dotenv import load_dotenv

# .env file se database credentials load
load_dotenv()

DB_USER=os.getenv("DB_USER")
DB_PASSWORD=os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT","3306")
DB_NAME = os.getenv("DB_NAME","fintech_revops")

if not DB_PASSWORD or not DB_USER:
    raise ValueError("Password or User is missing from .env file")

connection_url = URL.create(
    drivername="mysql+pymysql",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
)
engine = create_engine(connection_url)

# read cleaned file
customers_df=pd.read_csv("cleaned_data/customers_clean.csv")
orders_df = pd.read_csv("cleaned_data/orders_clean.csv")
payments_df = pd.read_csv("cleaned_data/payments_clean.csv")
settlements_df = pd.read_csv("cleaned_data/settlements_clean.csv")

# convert into SQL date format
customers_df["signup_date"]=pd.to_datetime(customers_df["signup_date"]).dt.date
orders_df["order_date"]=pd.to_datetime(orders_df["order_date"]).dt.date
payments_df["attempt_timestamp"]=pd.to_datetime(payments_df["attempt_timestamp"])
settlements_df["settlement_date"]=pd.to_datetime(settlements_df["settlement_date"]).dt.date

tables = [
    ("customers", customers_df),
    ("orders", orders_df),
    ("payments", payments_df),
    ("settlements", settlements_df),
]
# load data
with engine.begin() as conn:
    for table_name, _ in reversed(tables):
        conn.execute(text(f"TRUNCATE TABLE {table_name};"))
        
    for table_name, df in tables:
        df.to_sql(name=table_name, con=conn, if_exists="append", index=False)
        count=conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
        print(f"Loaded {table_name}: {count} rows")
        
print("\nAll tables loaded successfully into fintech_revops!")