import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

excel_data = os.getenv('EXCEL_PATH')

df = pd.read_excel(excel_data, sheet_name='Itemized Expenses', usecols=['Date', 'Description / Item', 'Family Expense (YES/NO)', 'Amount Paid'])

unique_categories_count = df['Description / Item'].str.lower().value_counts().sort_values(ascending=False).head(50)

EXPECTED_COLUMNS = {
    "Date": "expense_date",
    "Description / Item": "raw_description",
    "Family Expense (YES/NO)": "is_family_expense",
    "Amount Paid": "amount_php",
}

# small funcs for testing and cleaning dataframes
def standardize_headers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = df.columns.str.strip()

    missing = set(EXPECTED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Missing expected columns: {sorted(missing)}")

    return df[list(EXPECTED_COLUMNS)].rename(columns=EXPECTED_COLUMNS)

if __name__ == "__main__":
    df = standardize_headers(df)
    print(df.head())
