import os

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

excel_data = os.getenv('EXCEL_PATH')

df = pd.read_excel(excel_data, sheet_name='Itemized Expenses', usecols=['Date', 'Description / Item', 'Family Expense (YES/NO)', 'Amount Paid'])

unique_categories_count = df['Description / Item'].str.lower().value_counts().sort_values(ascending=False).head(50)


# small funcs for testing and cleaning dataframes
def standardize_headers(df):
    df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_').str.replace(r'[^\w\s]', '')
    return df

print(standardize_headers(df).head(50))

