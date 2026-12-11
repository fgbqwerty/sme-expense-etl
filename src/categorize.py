import os
import re
from pathlib import Path

import pandas as pd
import yaml
from rapidfuzz import fuzz, process

DEFAULT_LOCAL_CONFIG = Path("config/category_map.local.yaml")
DEFAULT_EXAMPLE_CONFIG = Path("config/category_map.example.yaml")

def load_category_config(config_path: Path | None = None) -> dict: # tells callers that config_path can be a Path or None, and the function returns a dict
    if config_path is None: 
        config_path = ( # here config_path is assigned a value 
            DEFAULT_LOCAL_CONFIG 
            if DEFAULT_LOCAL_CONFIG.exists() 
            else DEFAULT_EXAMPLE_CONFIG
        )

    with config_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)

# dont loop through yaml file. 
# instead make a flat lookup table of all the keys and values. 
# then use rapidfuzz to find the best match for a given description. 
# this will be faster than looping through the yaml file for each description @ O(1) lookup time.

def lookup_match(config: dict) -> dict:
    exact_lookup: dict[str, str] = {}  # this will hold exact matches for descriptions to categories
    keyword_rules: list[tuple[str, list[str]]] = [] # this will hold keyword rules for descriptions to categories

    for category, rules in config["categories"].items():
        for term in rules.get("exact", []):
            exact_lookup[term.strip().lower()] = category
        keywords = [kw.strip().lower() for kw in rules.get("keywords", [])] 
        if keywords:
            keyword_rules.append((category, keywords))

    return {
        "exact_lookup": exact_lookup,
        "keyword_rules": keyword_rules,
        "fuzzy_choices": [term for term in exact_lookup if len(term) > 4],
            # only include terms longer than 4 characters for fuzzy matching

        "invalid": {item.strip().lower() for item in config.get("invalid_descriptions", [])},
        "threshold": config["settings"]["fuzzy_threshold"],
        "default": config["settings"]["default_category"],
    }


# 4-cute assign_category function

def normalize_text(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip().lower()
    return re.sub(r"\s+", " ", text)  # replace multiple whitespace with a single space

def assign_category(raw_description: object, matchers: dict) -> tuple[str, str]:
    text = normalize_text(raw_description)


    # 1st chute = blan or garbage paceholders -> uncategorized
    if not text or text in matchers["invalid"]:
        return matchers["default"], "invalid"

    #2nd chute = exact match
    if text in matchers["exact_lookup"]:
        return matchers["exact_lookup"][text], "exact"

    #3rd chute = keyword match
    for category, keywords in matchers["keyword_rules"]:
        if any(re.search(rf"\b{re.escape(keyword)}\b", text) for keyword in keywords):
            return category, "keyword"

    #4th chute = fuzzy match only for texts equal or longer than 4 chars
    if len(text) >= 4 and matchers["fuzzy_choices"]:
        result = process.extractOne(text, matchers["fuzzy_choices"], scorer=fuzz.ratio)
        if result and result[1] >= matchers["threshold"]:
            matched_term = result[0]
            return matchers["exact_lookup"][matched_term], "fuzzy"

    # bottom funnel: unmapped goes to quarantine
    return matchers["default"], "unmapped"


def export_reports(df: pd.DataFrame, output_dir: Path = Path("output")) -> None:
    # export autocategorized, fuzzy matched, and unmatched items
    output_dir.mkdir(parents=True, exist_ok=True)

    # autocategorized rows (exact + keyword + fuzzy)
    auto_df = df.loc[df["match_method"].isin(["exact", "keyword", "fuzzy"])]
    auto_df.to_csv(output_dir / "autocategorized.csv", index=False, encoding="utf-8-sig")

    # fuzzy matches only (for yaml file revision - dali mabasa for me)
    fuzzy_df = df.loc[
        df["match_method"] == "fuzzy",
        ["excel_row", "raw_description", "category", "amount_php"],
    ]
    fuzzy_df.to_csv(output_dir / "fuzzy_review.csv", index=False, encoding="utf-8-sig")

    # unmapped + invalid rows (full transaction detail)
    unmapped_df = df.loc[df["match_method"].isin(["unmapped", "invalid"])]
    unmapped_df.to_csv(output_dir / "unmapped_rows.csv", index=False, encoding="utf-8-sig")

    # unmapped summary ranked by total pesos
    unmapped_summary = (
        df.loc[df["match_method"] == "unmapped"]
        .groupby("raw_description", dropna=False)
        .agg(
            occurrences=("raw_description", "size"),
            total_php=("amount_php", "sum"),
        )
        .sort_values(by=["total_php", "occurrences"], ascending=False)
        .reset_index()
    )
    unmapped_summary.to_csv(
        output_dir / "unmapped_summary.csv", index=False, encoding="utf-8-sig"
    )

    # audit check/screen test
    assert len(auto_df) + len(unmapped_df) == len(df), "Row count mismatch during export"
    print(f"\nExported 4 reports to '{output_dir}/':")
    print(f"  - autocategorized.csv  ({len(auto_df)} rows)")
    print(f"  - fuzzy_review.csv     ({len(fuzzy_df)} rows)")
    print(f"  - unmapped_rows.csv    ({len(unmapped_df)} rows)")
    print(f"  - unmapped_summary.csv ({len(unmapped_summary)} unique items)")


if __name__ == "__main__":
    from clean import (
        drop_empty_rows,
        parse_amounts,
        parse_dates,
        parse_yes_no,
        standardize_headers,
    )

    excel_data = os.getenv('EXCEL_PATH') 
    raw_df = pd.read_excel(excel_data, sheet_name='Itemized Expenses', usecols=['Date', 'Description / Item', 'Family Expense (YES/NO)', 'Amount Paid'])
    
    # clean df using clen.py file

    df = standardize_headers(raw_df)
    print(f"Total rows: {len(df)}")
    df, spacer_count = drop_empty_rows(df)
    print(f"Removed spacer rows: {spacer_count}")
    df["expense_date"] = parse_dates(df["expense_date"])
    df["is_family_expense"] = parse_yes_no(df["is_family_expense"])
    df["amount_php"] = parse_amounts(df["amount_php"])

    print(df.head(20))

    # categorization funnel starts here
    config = load_category_config()
    matchers = lookup_match(config)

    results = df["raw_description"].apply(lambda x: assign_category(x, matchers))
    df[["category", "match_method"]] = pd.DataFrame(results.tolist(), index=df.index)

    # print KPI report
    auto_count = df["match_method"].isin(["exact", "keyword", "fuzzy"]).sum()
    auto_rate = (auto_count / len(df)) * 100

    print("Match Method")
    print(f"Auto-categorized rows: {auto_count} ({auto_rate:.2f}%)")
    print(df["match_method"].value_counts())
    print("*" * 30)

    print("Fuzzy matches")
    fuzzy_rows = df.loc[df["match_method"] == "fuzzy", ["raw_description", "category"]]
    print(fuzzy_rows.drop_duplicates().to_string(index=False) if not fuzzy_rows.empty else "No fuzzy matches found.")
    print("*" * 30)

    print("Unmapped rows")
    print(df.loc[df["match_method"] == "unmapped", ["raw_description"]].value_counts().head(15))

    export_reports(df)