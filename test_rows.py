import pandas as pd
import os
path = os.path.join(r'd:\DATA\Personal\Nithum\New ai', 'data', 'products.xlsx')
df = pd.read_excel(path)
print(f'Total rows in df: {len(df)}')
if 'DECRIPTION' in df.columns:
    print(f"Rows with DECRIPTION not NA: {df['DECRIPTION'].notna().sum()}")
    print(f"Rows after ffill: {df['DECRIPTION'].ffill().notna().sum()}")
print("Columns:", list(df.columns))
