import json
import os
from dotenv import load_dotenv
from groq import Groq
import sys
sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")

load_dotenv()
client = Groq(api_key=os.environ["GROQ_API_KEY"])

MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")
MODEL = "openai/gpt-oss-20b"


def load_memory():
    if not os.path.exists(MEMORY_FILE):
        return {}
    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_memory(memory):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, indent=2)


def extract_facts(memory, user_message, reply, model=MODEL):
    prompt = (
        "You maintain a short memory about the USER only.\n"
        f"Existing memory (JSON): {json.dumps(memory)}\n\n"
        "From the exchange below, extract only facts the USER states about themselves "
        "(name, preferences, personal details, lasting goals).\n"
        "Rules:\n"
        "- Reuse an existing key if it matches the fact. Do not create a new key for a fact already stored.\n"
        "- Ignore anything about the assistant, code, projects, or APIs.\n"
        "- Ignore temporary or one-off requests.\n"
        "- Reply with a JSON object containing only new or changed facts. Reply with {} if there are none.\n"
        "- No other text.\n\n"
        f"User: {user_message}\nAssistant: {reply}"
    )
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    text = response.choices[0].message.content.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}


def chat(message, model=MODEL):
    memory = load_memory()
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": f"You are a helpful assistant. Use this memory about the user when relevant: {json.dumps(memory)}"},
            {"role": "user", "content": message},
        ],
    )
    reply = response.choices[0].message.content
    memory.update(extract_facts(memory, message, reply, model))
    save_memory(memory)
    return reply