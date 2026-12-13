import pandas as pd

path = "/Users/ibrahimanwar/Desktop/DLSTG_PROJECT/data/pm25/india/openaq_india_pm25_2023_2024.csv"

df = pd.read_csv(path)

# 1. Basic dataset information
print("\n=== DATASET OVERVIEW ===")
print("Shape:", df.shape)
print("Columns:", df.columns.tolist())
print(df.head())

# 2. Missing values
print("\n=== MISSING VALUES ===")
print(pd.DataFrame({
    "Missing": df.isnull().sum(),
    "Percentage": (df.isnull().mean() * 100).round(2)
}))

# 3. Duplicate rows
print("\n=== DUPLICATES ===")
print("Duplicate rows:", df.duplicated().sum())

# 4. Numerical statistics
print("\n=== NUMERICAL STATISTICS ===")
print(df.describe())

# 5. Column-level inspection
print("\n=== UNIQUE VALUES ===")
for col in df.columns:
    print(f"{col}: {df[col].nunique()} unique values")

# 6. Automatically identify relevant columns
print("\n=== TEMPORAL COVERAGE ===")

for col in df.columns:
    if any(x in col.lower() for x in ["date", "datetime", "timestamp"]):
        dates = pd.to_datetime(df[col], errors="coerce", utc=True)

        print(f"\nColumn: {col}")
        print("Start:", dates.min())
        print("End:", dates.max())
        print("Unique days:", dates.dt.date.nunique())
        print("Invalid timestamps:", dates.isna().sum())
        print("Rows per month:")
        print(dates.dt.strftime("%Y-%m").value_counts().sort_index())

# 7. Monitoring station coverage
print("\n=== STATION COVERAGE ===")

for col in df.columns:
    if any(x in col.lower() for x in ["station", "location", "sensor"]):
        print(f"\nColumn: {col}")
        print("Unique values:", df[col].nunique())
        print(df[col].value_counts().describe())
        print("Top 10:")
        print(df[col].value_counts().head(10))

# 8. PM2.5 measurement validity
print("\n=== PM2.5 VALIDITY ===")

for col in ["value", "pm25", "pm2.5", "pm2_5"]:
    if col in df.columns:
        values = pd.to_numeric(df[col], errors="coerce")

        print("Negative measurements:", (values < 0).sum())
        print("Zero measurements:", (values == 0).sum())
        print("Above 500:", (values > 500).sum())
        print(values.describe())

# 9. Measurement units
if "unit" in df.columns:
    print("\n=== MEASUREMENT UNITS ===")
    print(df["unit"].value_counts())