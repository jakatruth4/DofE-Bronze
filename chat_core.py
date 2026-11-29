import json
import os
from dotenv import load_dotenv
from groq import Groq
import sys
from datetime import datetime
import urllib.parse
import urllib.request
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


def get_current_time():
    return datetime.now().isoformat(timespec="seconds")


def get_weather(city, **kwargs):
    query = urllib.parse.urlencode({"name": city, "count": 1})
    with urllib.request.urlopen(f"https://geocoding-api.open-meteo.com/v1/search?{query}") as r:
        results = json.load(r).get("results")
    if not results:
        return f"Could not find a place called {city}."
    place = results[0]
    query = urllib.parse.urlencode({
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
    })
    with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{query}") as r:
        current = json.load(r)["current"]
    return json.dumps({"place": f"{place['name']}, {place.get('country', '')}", **current})


TOOL_FUNCTIONS = {"get_current_time": get_current_time, "get_weather": get_weather}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "Get the current local date and time.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get the current weather for a city. weather_code uses WMO codes (0 = clear, 1-3 = cloudy, 61-65 = rain, 95 = thunderstorm).",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string", "description": "City name, e.g. Jakarta"}},
                "required": ["city"],
            },
        },
    },
]


def chat(message, model=MODEL):
    memory = load_memory()
    messages = [
        {"role": "system", "content": f"You are a helpful assistant. Use this memory about the user when relevant: {json.dumps(memory)}"},
        {"role": "user", "content": message},
    ]
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=TOOLS,
    )
    msg = response.choices[0].message

    while msg.tool_calls:
        messages.append(msg)
        for tool_call in msg.tool_calls:
            args = json.loads(tool_call.function.arguments or "{}")
            result = TOOL_FUNCTIONS[tool_call.function.name](**args)
            messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": str(result)})
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS,
        )
        msg = response.choices[0].message

    reply = msg.content
    memory.update(extract_facts(memory, message, reply, model))
    save_memory(memory)
    return reply