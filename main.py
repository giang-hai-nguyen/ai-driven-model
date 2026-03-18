from rag.rag_store import FlowRAG
from core.engine import run

if __name__ == "__main__":
    rag = FlowRAG()

    # One-time ingest
    rag.ingest_folder("flows")

    # user_request = input("What do you want to generate?\n> ")
    user_request = "generate playwright scripts for payment flow"

    script = run(user_request)

    print("\n===== GENERATED SCRIPT =====\n")
    # print(script)
