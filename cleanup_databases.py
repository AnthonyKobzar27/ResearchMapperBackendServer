"""
Cleanup script to remove all data from Supabase and Pinecone databases.
WARNING: This will permanently delete ALL data!
"""

import os
from supabase import create_client, Client
from pinecone import Pinecone
from dotenv import load_dotenv
import sys

# Load environment variables
load_dotenv(override=True)

# Get credentials
url: str = os.environ.get("SUPABASE_URL")
key: str = os.environ.get("SUPABASE_API")
pinecone_key: str = os.environ.get("PINECONE_API_KEY")
pinecone_index_name = "research-papers"

# Validate credentials
if not url:
    raise ValueError("SUPABASE_URL not found in environment variables!")
if not key:
    raise ValueError("SUPABASE_API not found in environment variables!")
if not pinecone_key:
    raise ValueError("PINECONE_API_KEY not found in environment variables!")

def cleanup_supabase():
    """Delete all records from Supabase papers table"""
    print("\n🗑️  Cleaning up Supabase...")
    try:
        supabase: Client = create_client(url, key)
        
        # Check how many records exist
        response = supabase.table("ResearchPapers").select("id", count="exact").execute()
        count = response.count if hasattr(response, 'count') else len(response.data)
        
        if count == 0:
            print("✅ Supabase is already empty (0 records)")
            return True
        
        print(f"📊 Found {count} records in Supabase")
        
        # Delete all records
        # Note: Supabase doesn't have a truncate method, so we delete all
        result = supabase.table("ResearchPapers").delete().neq("id", "").execute()
        
        print(f"✅ Deleted all records from Supabase")
        return True
        
    except Exception as e:
        print(f"❌ Error cleaning Supabase: {e}")
        return False

def cleanup_pinecone():
    """Delete all vectors from Pinecone index"""
    print("\n🗑️  Cleaning up Pinecone...")
    try:
        pc = Pinecone(api_key=pinecone_key)
        
        # Check if index exists
        indexes = pc.list_indexes()
        index_names = [idx.name for idx in indexes]
        
        if pinecone_index_name not in index_names:
            print(f"✅ Pinecone index '{pinecone_index_name}' doesn't exist")
            return True
        
        # Get the index
        index = pc.Index(pinecone_index_name)
        
        # Get stats
        stats = index.describe_index_stats()
        total_vectors = stats.get('total_vector_count', 0)
        
        if total_vectors == 0:
            print("✅ Pinecone is already empty (0 vectors)")
            return True
        
        print(f"📊 Found {total_vectors} vectors in Pinecone")
        
        # Delete all vectors by deleting all IDs
        # First, we need to get all vector IDs
        print("🔍 Fetching all vector IDs...")
        
        # Delete all vectors in all namespaces
        namespaces = stats.get('namespaces', {})
        if not namespaces:
            # If no namespace info, try default namespace
            print("🗑️  Deleting all vectors from default namespace...")
            index.delete(delete_all=True)
        else:
            for namespace in namespaces.keys():
                print(f"🗑️  Deleting vectors from namespace: {namespace}")
                index.delete(delete_all=True, namespace=namespace)
        
        print(f"✅ Deleted all vectors from Pinecone")
        return True
        
    except Exception as e:
        print(f"❌ Error cleaning Pinecone: {e}")
        return False

def main():
    print("=" * 60)
    print("🚨 DATABASE CLEANUP SCRIPT 🚨")
    print("=" * 60)
    print("\nThis script will PERMANENTLY DELETE ALL DATA from:")
    print("  - Supabase papers table")
    print("  - Pinecone research-papers index")
    print("\n⚠️  WARNING: This action CANNOT be undone! ⚠️")
    print("=" * 60)
    
    # Get user confirmation
    confirmation = input("\nType 'DELETE ALL' to confirm: ")
    
    if confirmation != "DELETE ALL":
        print("\n❌ Cleanup cancelled. No data was deleted.")
        sys.exit(0)
    
    print("\n🚀 Starting cleanup process...\n")
    
    # Cleanup both databases
    supabase_success = cleanup_supabase()
    pinecone_success = cleanup_pinecone()
    
    # Summary
    print("\n" + "=" * 60)
    print("📋 CLEANUP SUMMARY")
    print("=" * 60)
    print(f"Supabase: {'✅ Cleaned' if supabase_success else '❌ Failed'}")
    print(f"Pinecone: {'✅ Cleaned' if pinecone_success else '❌ Failed'}")
    print("=" * 60)
    
    if supabase_success and pinecone_success:
        print("\n✅ All databases cleaned successfully!")
        sys.exit(0)
    else:
        print("\n❌ Some operations failed. Check the errors above.")
        sys.exit(1)

if __name__ == "__main__":
    main()

