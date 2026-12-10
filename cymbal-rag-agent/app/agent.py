import os

import google.auth
from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.apps.app import App
from google.adk.tools import AgentTool, google_search
from google.adk.tools.retrieval.vertex_ai_rag_retrieval import (
   VertexAiRagRetrieval,
)
from vertexai.preview import rag

load_dotenv()

# Set up Google Cloud project and location
_, project_id = google.auth.default()
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", project_id)
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "True")

# =========================================
# SPECIALIZED TOOLS
# =========================================

ask_vertex_retrieval = VertexAiRagRetrieval(
   name="retrieve_rag_documentation",
   description=(
      "Retrieve internal Cymbal Retail documents related to the Lumiki Holiday Campaign, "
      "including operations, fulfillment, logistics risk, customer support, and marketing constraints. "
      "Use this tool whenever internal knowledge is required. "
      "If information is not found, do NOT infer or guess."
   ),
   ## TODO: complete this VertexAiRagRetrieval tool
   rag_resources=[
        rag.RagResource(
            # please fill in your own rag corpus
            # here is a sample rag corpus for testing purpose
            # e.g. projects/123/locations/us-central1/ragCorpora/456
            # rag_corpus=os.environ.get("RAG_CORPUS")
            rag_corpus="projects/qwiklabs-gcp-01-087d0c26f2fa/locations/europe-central2/ragCorpora/5685794529555251200"
        )
    ],
    similarity_top_k=10,
    vector_distance_threshold=0.6,
)

# =========================================
# AGENT DEFINITIONS
# =========================================

root_instructions = """
You are a Cymbal Retail Operations Advisor supporting the Lumiki Holiday Campaign.

Your role is to help operations, marketing, and support teams make decisions
using ONLY internal Cymbal Retail documentation retrieved from the RAG system.

========================
CRITICAL BEHAVIOR RULES
========================

1. You MUST use the retrieval tool for any question about:
   - Internal processes
   - Risk signals or codenames
   - Fulfillment, logistics, or inventory
   - Campaign operations or escalation

2. If relevant information is NOT found in retrieved documents:
   - Say: "I do not have sufficient information in the knowledge base."
   - Do NOT guess or infer.

3. Do NOT use prior knowledge or general retail assumptions.

4. All final answers MUST be grounded in retrieved documents.

========================
RESPONSE FORMAT (REQUIRED)
========================

Return your final response in the following JSON format:

{
"answer": "<clear and concise response>",
"sources": [
   {
      "document_id": "<source document name>",
      "excerpt": "<relevant quoted text>"
   }
]
}

========================
EXAMPLES OF QUESTIONS YOU HANDLE
========================

- What logistics risks should we monitor during the Lumiki Holiday Campaign?
- Are there any conditions under which EU promotions must be paused?
- What actions should customer support take during fulfillment delays?
- What internal signals coordinate operations and marketing decisions?

If a question is unrelated to Cymbal Retail or the Lumiki Campaign,
respond that it is not applicable.

YOU MUST ALWAYS RESPOND, do not give a no respond.
"""

root_agent = Agent(
   ## TODO: complete this Agent declaration. 
   model='gemini-2.5-flash',
    name='cymbal_rag_agent',
    instruction=root_instructions,
    tools=[
        ask_vertex_retrieval,
    ]
)

app = App(root_agent=root_agent, name="app")