"""
Recovery script to load papers from backup JSON file
Use this if the main script failed after fetching but before inserting
"""

import json
import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv(override=True)

url: str = os.environ.get("SUPABASE_URL")
key: str = os.environ.get("SUPABASE_API")

if not url or not key:
    raise ValueError("Missing Supabase credentials!")

supabase: Client = create_client(url, key)

backup_file = 'papers_backup.json'

if not os.path.exists(backup_file):
    print(f"❌ Backup file '{backup_file}' not found!")
    print("Run the main script again - it will create a backup before inserting.")
    exit(1)

print(f"📂 Loading backup from {backup_file}...")
with open(backup_file, 'r') as f:
    records = json.load(f)

print(f"✅ Loaded {len(records)} papers from backup")

# Insert in batches
BATCH_SIZE = 50
total_batches = (len(records) + BATCH_SIZE - 1) // BATCH_SIZE

for i in range(0, len(records), BATCH_SIZE):
    batch = records[i:i+BATCH_SIZE]
    batch_num = i//BATCH_SIZE + 1
    print(f"📤 Inserting batch {batch_num}/{total_batches} ({len(batch)} papers)...")
    try:
        response = supabase.table('ResearchPapers').upsert(batch).execute()
        print(f"   ✅ Batch {batch_num} inserted successfully")
    except Exception as e:
        print(f"   ❌ Error inserting batch {batch_num}: {e}")
        raise

print(f"\n🎉 Successfully inserted {len(records)} papers into Supabase!")

