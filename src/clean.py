import os

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

excel_data = os.getenv('EXCEL_PATH')

df = pd.read_excel(excel_data, sheet_name='Itemized Expenses')

unique_categories_count = df['Description / Item'].value_counts().sort_values(ascending=False)

print(unique_categories_count)