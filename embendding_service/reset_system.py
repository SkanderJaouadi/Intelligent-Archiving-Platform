import sys
import requests
from pathlib import Path

# Add service directories to path
SERVICE_ROOT = Path(__file__).parent.resolve()
PROJECT_ROOT = SERVICE_ROOT.parent

sys.path.insert(0, str(SERVICE_ROOT))

def reset():
    print("\n" + "="*60)
    print("  OPENSEARCH SYSTEM RESET")
    print("="*60 + "\n")

    # 1. Load config
    try:
        from config import config
    except ImportError:
        # Fallback for different environments
        import config

    # 2. Clear OpenSearch Index
    print("[*] Deleting Search Index...")
    index_url = f"{config.OPENSEARCH_URL}/{config.INDEX_NAME}"
    
    try:
        r = requests.delete(index_url, timeout=10)
        if r.status_code == 200:
            print(f"  - Index '{config.INDEX_NAME}' deleted successfully.")
        elif r.status_code == 404:
            print(f"  - Index '{config.INDEX_NAME}' not found (already clean).")
        else:
            print(f"  - Failed to delete index: {r.status_code} {r.text}")
    except Exception as e:
        print(f"  - Error deleting index: {e}")
        return

    # 3. Re-initialize Index (recreates with proper mapping)
    print("\n[*] Re-initializing Index...")
    try:
        # Importing opensearch_client triggers _ensure_index_exists()
        import opensearch_client
        print(f"  - Index '{config.INDEX_NAME}' re-initialized with correct mappings.")
    except Exception as e:
        print(f"  - Error re-initializing index: {e}")

    print("\n" + "="*60)
    print("  RESET COMPLETE - OPENSEARCH IS READY FOR FRESH DATA")
    print("="*60 + "\n")

if __name__ == "__main__":
    reset()
