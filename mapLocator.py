import pandas as pd
import requests
import numpy as np
import os 
import dotenv
from pinecone import Pinecone
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore

dotenv.load_dotenv(override=True)

PINECONE_API_KEY = os.environ.get("PINECONE_API_KEY")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
INDEX_NAME = "research-papers"

if not PINECONE_API_KEY:
    raise ValueError("PINECONE_API_KEY not found in environment variables. Check your .env file!")
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY not found in environment variables. Check your .env file!")

def init_retriever():
    """Initialize the Pinecone vector store retriever"""
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small", dimensions=1024)
    vectorstore = PineconeVectorStore.from_existing_index(INDEX_NAME, embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": 5})
    return retriever
    
def agenticMapper(query, verbose=False):
    """
    Search for similar research papers based on query.
    Returns only the title of the most relevant paper.
    
    Args:
        query: Search query string
        verbose: If True, prints debug information
    """
    retriever = init_retriever()
    results = retriever.invoke(query)
    
    if not results:
        return "No papers found"
    
    most_relevant = results[0]
    title = most_relevant.metadata.get('title', 'Unknown Title')
    
    if verbose:
        print(f"Found {len(results)} similar papers. Most relevant: {title}")
    
    return title

def get_top_papers(query, k=5):
    """
    Get top K most similar papers with full metadata.
    Returns list of papers with all their information.
    """
    retriever = init_retriever()
    retriever.search_kwargs = {"k": k}
    results = retriever.invoke(query)
    
    papers = []
    for doc in results:
        papers.append({
            'title': doc.metadata.get('title', 'Unknown'),
            'authors': doc.metadata.get('authors', 'Unknown'),
            'publication_year': doc.metadata.get('publication_year', 'N/A'),
            'cited_by_count': doc.metadata.get('cited_by_count', 0),
            'doi': doc.metadata.get('doi', 'N/A'),
            'url': doc.metadata.get('primary_url', 'N/A'),
        })
    
    return papers

if __name__ == "__main__":
    result = agenticMapper("What are the most similar research papers about AI and Machine Learning?", verbose=True)
    print(result)
