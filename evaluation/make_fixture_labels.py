"""Auto-generate pseudo-labels from real Elasticsearch data for pipeline testing."""
import csv
import json
import httpx
from pathlib import Path

# Cấu hình URL API tìm kiếm của bạn (giống trong evaluate.py)
API_URL = "http://localhost:8000/search"

def main():
    folder = Path(__file__).parent
    queries_file = folder / "queries.json"
    labels_file = folder / "relevance_labels.csv"
    
    if not queries_file.exists():
        print(f"Không tìm thấy {queries_file}")
        return
        
    queries = json.loads(queries_file.read_text(encoding="utf-8"))
    
    with labels_file.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["query_id", "paper_id", "relevant", "assessor", "criterion"])
        
        with httpx.Client(timeout=30) as client:
            for query in queries:
                try:
                    res = client.get(API_URL, params={"q": query["q"], "size": 5, "ranking": "baseline"})
                    res.raise_for_status()
                    items = res.json().get("items", [])
                    
                    # Top 1 = 2, Top 2-5 = 1
                    for rank, item in enumerate(items):
                        score = 2 if rank == 0 else 1
                        writer.writerow([
                            query["id"], 
                            item["id"], 
                            score, 
                            "auto-bootstrap", 
                            "Pseudo-relevance for pipeline testing"
                        ])
                    print(f"Đã tạo nhãn cho truy vấn: {query['q']}")
                except Exception as e:
                    print(f"Lỗi khi lấy dữ liệu cho '{query['q']}': {e}")

if __name__ == "__main__":
    main()