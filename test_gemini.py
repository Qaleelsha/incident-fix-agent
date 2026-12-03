import os
from google import genai

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
reply = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Reply with one word: working",
)
print(reply.text)
