import hashlib
import json
from pathlib import Path
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from analysis.flow_parser import parse_flow_markdown


class FlowRAG:
    def __init__(self, persist_dir="rag/rag_db/chroma"):
        self.persist_dir = persist_dir
        Path(persist_dir).mkdir(parents=True, exist_ok=True)

        self.embeddings = HuggingFaceEmbeddings(
            model_name="paraphrase-multilingual-MiniLM-L12-v2",
            encode_kwargs={"normalize_embeddings": True},
        )

        self.db = Chroma(
            persist_directory=persist_dir,
            embedding_function=self.embeddings,
            collection_name="automation_flows",
        )

    def _doc_id(self, content: str) -> str:
        """Stable hash to avoid duplicate ingest"""
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def ingest_folder(self, flows_folder: str):
        from pathlib import Path

        for md_path in Path(flows_folder).glob("*.md"):
            self._ingest_file(md_path)

    def _ingest_file(self, md_path: Path):
        content = md_path.read_text(encoding="utf-8")

        flows = parse_flow_markdown(content)

        for flow in flows:
            chunk_text = self._build_flow_text(flow)
            doc_id = self._doc_id(chunk_text)

            existing = self.db.get(ids=[doc_id])
            if existing and existing["ids"]:
                print(f"[RAG] Flow already exists: {flow['flow_id']}")
                continue

            self.db.add_texts(
                texts=[chunk_text],
                ids=[doc_id],
                metadatas=[{
                    "flow_id": flow["flow_id"],
                    "flow_json": json.dumps(flow)
                }],
            )

            print(f"[RAG] Ingested flow: {flow['flow_id']}")

    def _build_flow_text(self, flow: dict) -> str:
        lines = [
            f"Flow ID: {flow['flow_id']}",
            f"Description: {flow.get('description')}"
        ]

        for step in flow["steps"]:
            lines.append(f"Step: {step['name']}")
            for action in step["actions"]:
                lines.append(
                    f"{action['action']} {action['target']}"
                )

        return "\n".join(lines)

    def query(self, user_request: str) -> str:
        docs = self.db.similarity_search(user_request, k=1)
        if not docs:
            raise RuntimeError("No matching flow found in RAG")
        return docs[0]
