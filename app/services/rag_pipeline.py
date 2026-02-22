"""
RAG Pipeline — Guest research via vector search + LLM synthesis.
Falls back gracefully when Pinecone is not configured.
"""
import time
from app.config import settings
from app.utils.logging import logger
from app.utils.metrics import rag_retrieval_duration


class RAGPipeline:
    def __init__(self):
        self._ready = False
        self._vectorstore = None
        self._llm = None
        self._setup()

    def _setup(self):
        try:
            from langchain_openai import OpenAIEmbeddings, ChatOpenAI
            from langchain_pinecone import PineconeVectorStore
            import pinecone

            if settings.PINECONE_API_KEY in ("placeholder", ""):
                logger.warning("Pinecone not configured — RAG disabled")
                return

            self._embeddings = OpenAIEmbeddings(
                model="text-embedding-3-small",
                api_key=settings.OPENAI_API_KEY,
            )
            pc = pinecone.Pinecone(api_key=settings.PINECONE_API_KEY)
            self._index = pc.Index(settings.PINECONE_INDEX_NAME)
            self._llm = ChatOpenAI(model="gpt-4o", temperature=0, api_key=settings.OPENAI_API_KEY)
            self._PineconeVectorStore = PineconeVectorStore
            self._ready = True
            logger.info("RAG pipeline initialized")
        except Exception as e:
            logger.warning("RAG pipeline setup failed — degraded mode", error=str(e))

    def _get_vectorstore(self, namespace: str):
        return self._PineconeVectorStore(
            index=self._index,
            embedding=self._embeddings,
            namespace=namespace,
        )

    async def research_guest(self, guest_email: str, guest_name: str) -> dict:
        t0 = time.time()

        if not self._ready:
            return self._fallback_profile(guest_name, guest_email)

        try:
            from langchain.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import StrOutputParser

            query = f"Guest: {guest_name}, Email: {guest_email}"
            results = []
            for ns in ["guest_profiles", "meeting_history"]:
                vs = self._get_vectorstore(ns)
                docs = vs.similarity_search(query, k=3)
                results.extend(docs)

            context = "\n\n".join([d.page_content for d in results]) or "No prior history found."

            prompt = ChatPromptTemplate.from_template("""
You are an executive assistant. Assess this guest for the executive.

Guest: {guest_name} ({guest_email})
Context: {context}

Return:
1. Background summary (2-3 sentences)
2. Past relationship quality (positive/neutral/negative/unknown)
3. Recommended priority (high/medium/low/blocked)
4. Key flags for the executive

Be concise and factual.
""")
            chain = prompt | self._llm | StrOutputParser()
            synthesis = await chain.ainvoke({"guest_name": guest_name, "guest_email": guest_email, "context": context})

            rag_retrieval_duration.observe(time.time() - t0)
            return {"rag_summary": synthesis, "context_docs": len(results), "has_history": bool(results)}

        except Exception as e:
            logger.error("RAG research failed", error=str(e))
            return self._fallback_profile(guest_name, guest_email)

    def _fallback_profile(self, name: str, email: str) -> dict:
        return {
            "rag_summary": f"No history found for {name} ({email}). Treat as new contact.",
            "context_docs": 0,
            "has_history": False,
        }

    async def upsert_meeting_outcome(self, conversation_id: str, outcome: dict) -> None:
        if not self._ready:
            return
        try:
            vs = self._get_vectorstore("meeting_history")
            text = (
                f"Meeting ID: {conversation_id}\n"
                f"Guest: {outcome.get('guest_name')} ({outcome.get('guest_email')})\n"
                f"Outcome: {outcome.get('status')}\n"
                f"Date: {outcome.get('date')}"
            )
            vs.add_texts(
                texts=[text],
                metadatas=[{"conversation_id": conversation_id, "guest_email": outcome.get("guest_email")}],
            )
        except Exception as e:
            logger.error("Failed to upsert meeting outcome", error=str(e))


_pipeline = RAGPipeline()


def get_rag_pipeline() -> RAGPipeline:
    return _pipeline
