from pathlib import Path

import yaml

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
        "thresholds": config["settings"]["fuzzy_threshold"],
        "default": config["settings"]["default_category"],
    }


        