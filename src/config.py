from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"

# FY2026 = July 1, 2025 to June 30, 2026
FISCAL_YEAR = 2026
FISCAL_YEAR_START = pd.Timestamp("2025-07-01")
AS_OF_DATE = pd.Timestamp("2025-12-31")
