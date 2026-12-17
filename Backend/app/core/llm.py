import os
import httpx
from dotenv import load_dotenv
from langchain.agents.middleware import ModelRetryMiddleware
from langchain.chat_models import init_chat_model
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_google_genai.chat_models import GoogleRateLimitError

load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Windows networks can advertise IPv6 without a working route to Google.
def google_options():
    if os.getenv("GEMINI_IPV4", "1" if os.name == "nt" else "0") != "1":
        return {}
    return {"client_args": {"transport": httpx.HTTPTransport(local_address="0.0.0.0")}}


model = init_chat_model("google_genai:" + MODEL_NAME, **google_options())

retry = ModelRetryMiddleware(max_retries=4, retry_on=(GoogleRateLimitError,), on_failure="error", initial_delay=15, max_delay=60)

embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001", output_dimensionality=768, **google_options())
