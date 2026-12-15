import pandas as pd
from sqlalchemy import create_engine
import os
import urllib.parse

# PostgreSQL connection parameters
DB_HOST = 'localhost'
DB_NAME = 'argo_data3'
DB_USER = 'postgres'
DB_PASSWORD = 'Vivek@07'
DB_PORT = '5432'

# Encode password and build connection string
encoded_password = urllib.parse.quote(DB_PASSWORD)
connection_string = f'postgresql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
engine = create_engine(connection_string)

# CSV folder path
csv_folder = r'C:\Users\potnu\OneDrive\Desktop\SIH\argo_csv_files'
csv_files = [os.path.join(csv_folder, f) for f in os.listdir(csv_folder) if f.endswith('.csv')][:10]

table_name = 'argo_measurements'

def clean_metadata(df):
    # Strip byte-string artifacts
    df = df.applymap(lambda x: x.decode('utf-8').strip() if isinstance(x, bytes) else x)

    # Convert date_creation and date_update to proper datetime
    for col in ['date_creation', 'date_update']:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col].astype(str), format='%Y%m%d%H%M%S', errors='coerce')

    return df
import pandas as pd

def clean_measurements(df):
    # 1. Decode byte strings
    df = df.applymap(lambda x: x.decode('utf-8').strip() if isinstance(x, bytes) else x)

    # 2. Convert history/scientific dates (8 or 14 digit formats)
    for col in ['scientific_calib_date', 'history_date']:
        if col in df.columns:
            df[col] = df[col].astype(str).str.extract(r'(\d{8,14})')[0]  # 8 or 14 digits
            df[col] = pd.to_datetime(df[col], format='%Y%m%d%H%M%S', errors='coerce').fillna(
                pd.to_datetime(df[col], format='%Y%m%d', errors='coerce')
            )

    # 3. Convert history_start_pres to numeric (preserve NaN if invalid)
    if 'history_start_pres' in df.columns:
        df['history_start_pres'] = pd.to_numeric(df['history_start_pres'], errors='coerce')

    # 4. Force history_previous_value to plain string (keep "NA" for empty)
    if 'history_previous_value' in df.columns:
        df['history_previous_value'] = (
            df['history_previous_value']
            .fillna("NA")
            .astype(str)
            .replace("nan", "NA")
        )

    return df



# All columns for measurement schema
measurement_columns = [
    'platform_number','cycle_number','direction','vertical_sampling_scheme','config_mission_number',
    'juld','juld_qc','juld_location','latitude','longitude','position_qc','positioning_system',
    'pres','pres_qc','pres_adjusted','pres_adjusted_qc','pres_adjusted_error',
    'temp','temp_qc','temp_adjusted','temp_adjusted_qc','temp_adjusted_error',
    'psal','psal_qc','psal_adjusted','psal_adjusted_qc','psal_adjusted_error',
    'parameter','scientific_calib_equation','scientific_calib_coefficient',
    'scientific_calib_comment','scientific_calib_date',
    'history_institution','history_step','history_software','history_software_release',
    'history_reference','history_date','history_action','history_parameter',
    'history_start_pres','history_stop_pres','history_previous_value','history_qctest',
    'crs'
]

def load_measurements(csv_file_path, engine, table_name, platform_to_id):
    df = pd.read_csv(csv_file_path, low_memory=False)

    # Keep only available measurement columns
    df = df[[col for col in measurement_columns if col in df.columns]]

    # Map platform_number → metadata_id
    if 'platform_number' in df.columns:
        df['metadata_id'] = df['platform_number'].map(platform_to_id)
    else:
        df['metadata_id'] = None

    # Convert datetime-like columns
    for date_col in ['juld', 'scientific_calib_date', 'history_date']:
        if date_col in df.columns:
            df[date_col] = pd.to_datetime(df[date_col], errors='coerce')

    # Drop platform_number (since metadata_id is the FK now)
    if 'platform_number' in df.columns:
        df = df.drop(columns=['platform_number'])

    # Insert into DB
    df.to_sql(table_name, engine, if_exists='append', index=False, method='multi', chunksize=10000)
    print(f"✅ Loaded measurements from {os.path.basename(csv_file_path)} → {table_name}")
if not csv_files:
    print("❌ No CSV files found")
else:
    # Load metadata lookup from DB
    metadata_df = pd.read_sql("SELECT metadata_id, platform_number FROM argo_metadata", engine)
    platform_to_id = dict(zip(metadata_df.platform_number.astype(str).str.strip(),
                              metadata_df.metadata_id))

    for csv_file in csv_files:
        load_measurements(csv_file, engine, table_name, platform_to_id)

engine.dispose()
print("🎉 Measurement loading finished.")