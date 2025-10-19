import requests
import pandas as pd
from tqdm import tqdm
from pinecone import ServerlessSpec, Pinecone
from langchain_openai import OpenAIEmbeddings
import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv(override=True)

AI_SUBFIELD_ID = "1702"
N_PAPERS = 100  # Total papers to fetch
PER_PAGE = 100   # OpenAlex API maximum per-page limit

url: str = os.environ.get("SUPABASE_URL")
key: str = os.environ.get("SUPABASE_API")
pinecone_key: str = os.environ.get("PINECONE_API_KEY")
openai_key: str = os.environ.get("OPENAI_API_KEY")

pinecone_index = "research-papers"

if not url:
    raise ValueError("SUPABASE_URL not found in environment variables. Check your .env file!")
if not key:
    raise ValueError("SUPABASE_API not found in environment variables. Check your .env file!")
if not openai_key:
    raise ValueError("OPENAI_API_KEY not found in environment variables. Check your .env file!")
if not pinecone_key:
    raise ValueError("PINECONE_API_KEY not found in environment variables. Check your .env file!")

print(f"Connecting to Supabase: {url}")
supabase: Client = create_client(url, key)


def fetch_ai_papers():
    """Fetch AI research papers with citation data and return as DataFrame"""
    
    # Calculate how many pages we need
    num_pages = (N_PAPERS + PER_PAGE - 1) // PER_PAGE  # Ceiling division
    
    print(f"Fetching {N_PAPERS} AI papers from all AI topics...")
    print(f"Will make {num_pages} API requests ({PER_PAGE} papers per page)")
    
    all_papers_data = []
    
    # Fetch papers page by page
    for page in range(1, num_pages + 1):
        print(f"\n📄 Fetching page {page}/{num_pages}...")
        
        response = requests.get(
            "https://api.openalex.org/works",
            params={
                "filter": f"topics.subfield.id:{AI_SUBFIELD_ID},language:en,cited_by_count:>5,is_oa:true",
                "sort": "publication_date:desc",
                "per-page": PER_PAGE,
                "page": page
            }
        )
        
        # Check if request was successful
        if response.status_code != 200:
            print(f"❌ API Error on page {page}: Status {response.status_code}")
            print(f"Response: {response.text[:500]}")
            break
        
        data = response.json()
        
        # Check if results exist
        if "results" not in data:
            print(f"❌ No 'results' key in response for page {page}")
            print(f"Response keys: {data.keys()}")
            break
        
        page_papers = data["results"]
        
        if not page_papers:
            print(f"No more papers available (got {len(all_papers_data)} total)")
            break
        
        all_papers_data.extend(page_papers)
        print(f"✅ Got {len(page_papers)} papers (total: {len(all_papers_data)})")
        
        # Stop if we've reached our target
        if len(all_papers_data) >= N_PAPERS:
            all_papers_data = all_papers_data[:N_PAPERS]
            break
    
    papers = all_papers_data
    print(f"\n📊 Total papers fetched: {len(papers)}")
    
    # Process each paper
    all_papers = []
    for paper in tqdm(papers, desc="Processing papers"):
        paper_id = paper["id"].split("/")[-1]
        
        # Handle nested fields safely
        primary_location = paper.get("primary_location") or {}
        source = primary_location.get("source") or {}
        open_access = paper.get("open_access") or {}
        
        # Get basic info
        paper_data = {
            "id": paper.get("id"),
            "title": paper.get("title") or paper.get("display_name"),
            "doi": paper.get("doi"),
            "publication_year": paper.get("publication_year"),
            "publication_date": paper.get("publication_date"),
            "cited_by_count": paper.get("cited_by_count", 0),
            "primary_url": primary_location.get("landing_page_url"),
            "source": source.get("display_name"),
            "is_open_access": open_access.get("is_oa"),
            "open_access_url": open_access.get("oa_url"),
            "authors": "; ".join([a.get("author", {}).get("display_name", "") for a in paper.get("authorships", [])]),
            "concepts": "; ".join([c.get("display_name", "") for c in paper.get("concepts", [])]),
        }
        
        # Get papers it cites (referenced works)
        paper_data["references"] = "; ".join(paper.get("referenced_works", []))
        
        # Get papers that cite this one
        citing_response = requests.get(
            "https://api.openalex.org/works",
            params={
                "filter": f"cites:{paper_id}",
                "per-page": 200
            }
        )
        citing_works = [w["id"] for w in citing_response.json().get("results", [])]
        paper_data["cited_by"] = "; ".join(citing_works)
        
        all_papers.append(paper_data)
    
    return pd.DataFrame(all_papers)


def main():
    df = fetch_ai_papers()
    
    # CRITICAL: Deduplicate by ID before inserting!
    print(f"\n🔍 Checking for duplicates in {len(df)} papers...")
    original_count = len(df)
    df = df.drop_duplicates(subset=['id'], keep='first')
    deduped_count = len(df)
    
    if original_count > deduped_count:
        print(f"⚠️  Removed {original_count - deduped_count} duplicate papers")
    
    print(f"\n💾 Saving {deduped_count} unique papers to Supabase...")
    records = df.to_dict('records')
    
    # Save backup first (YOUR 2 HOURS ARE SAFE!)
    import json
    backup_file = 'papers_backup.json'
    with open(backup_file, 'w') as f:
        json.dump(records, f, indent=2)
    print(f"✅ BACKUP SAVED to {backup_file}")
    
    # Insert in batches to avoid conflicts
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
            print(f"   ⚠️  Data is safe in {backup_file}")
            raise
    
    print(f"\n🎉 Successfully inserted {len(records)} papers into Supabase!")
    pc = Pinecone(api_key = pinecone_key)
    if pinecone_index not in [i["name"] for i in pc.list_indexes()]:
        pc.create_index(
            name = pinecone_index,
            dimensions = 1024,
            metric = "cosine",
            spec = ServerlessSpec(cloud = "aws", region = "us-east-1")
        )
    index = pc.Index(pinecone_index)
    embeddings = OpenAIEmbeddings(model = "text-embedding-3-small", dimensions = 1024)
    
    # Create text from each paper for embeddings
    texts = [f"{r['title']} {r.get('authors', '')} {r.get('concepts', '')}" for r in records]
    vectors_data = embeddings.embed_documents(texts)
    
    # Format vectors for Pinecone (id, values, metadata)
    vectors = []
    for i, (record, vector, text) in enumerate(zip(records, vectors_data, texts)):
        # Filter out None values from metadata (Pinecone doesn't accept nulls)
        clean_metadata = {k: v for k, v in record.items() if v is not None}
        # Add the text content for langchain compatibility
        clean_metadata['text'] = text
        vectors.append({
            "id": record.get("id", f"paper-{i}"),
            "values": vector,
            "metadata": clean_metadata  # Store all paper data (excluding None values)
        })
    
    index.upsert(vectors=vectors)
    print("Done!")

    
if __name__ == "__main__":
    main()