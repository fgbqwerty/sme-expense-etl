import os

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

EXPECTED_COLUMNS = {
    "Date": "expense_date",
    "Description / Item": "raw_description",
    "Family Expense (YES/NO)": "is_family_expense",
    "Amount Paid": "amount_php",
}


# small funcs for cleaning and parsing data
def standardize_headers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = df.columns.str.strip()

    missing = set(EXPECTED_COLUMNS) - set(df.columns) #  wahtdahale brayta diay ani na logic oy i-minus
    if missing:
        raise ValueError(f"Missing expected columns: {sorted(missing)}")

    return df[list(EXPECTED_COLUMNS)].rename(columns=EXPECTED_COLUMNS)

def drop_empty_rows(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    df = df.copy()

    if "excel_row" not in df.columns:
        df["excel_row"] = df.index + 2
    
    data_cols = ["expense_date", "raw_description", "amount_php"]
    
    is_blank = df[data_cols].apply(
        lambda col: col.isna() | col.astype("string").str.strip().eq("").fillna(False)
    )
    
    spacer_mask = is_blank.all(axis=1)
    
    dropped_count = int(spacer_mask.sum())
    cleaned_df = df.loc[~spacer_mask, :].reset_index(drop=True)
    
    return cleaned_df, dropped_count

def parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce", format="mixed")

def parse_yes_no(series: pd.Series) -> pd.Series:
    yesno_cleaned = (
        series.astype("string")
        .str.strip()
        .str.lower()
        .map({"yes": True, "no": False, "y": True, "n": False})
        )
    
    return yesno_cleaned

def parse_amounts(series: pd.Series) -> pd.Series:
    amount_cleaned = (
        series.astype("string")
        .str.replace(r"(?i)php|[₱,]", "", regex=True) # strip currency and commas (if ever there's one)
        .str.strip()
    )
    return pd.to_numeric(amount_cleaned, errors="coerce")

if __name__ == "__main__":

    excel_data = os.getenv('EXCEL_PATH') 
    df = pd.read_excel(excel_data, sheet_name='Itemized Expenses', usecols=['Date', 'Description / Item', 'Family Expense (YES/NO)', 'Amount Paid'])
    df = standardize_headers(df)
    print(f"Total rows: {len(df)}")
    df, spacer_count = drop_empty_rows(df)

    # unique_categories_count = df['Description / Item'].str.lower().value_counts().sort_values(ascending=False).head(50)

    
    df["expense_date"] = parse_dates(df["expense_date"])
    df["raw_description"] = df["raw_description"].astype("string").str.strip()
    df["is_family_expense"] = parse_yes_no(df["is_family_expense"])
    df["amount_php"] = parse_amounts(df["amount_php"])


    # smoke test to see if the data is being read and parsed correctly
   
    print(f"Blank spacer rows: {spacer_count}")
    print(f"Data rows: {len(df)}")
    print("*" * 20)

    print(f"Blank description/item names: {df['raw_description'].isna().sum()}")
    print(f"Invalid yes/no values: {df['is_family_expense'].isna().sum()}")
    print(f"Invalid dates: {df['expense_date'].isna().sum()}")
    print(f"Invalid amounts: {df['amount_php'].isna().sum()}")
    print("*" * 20)
    
    print(df.head(20))