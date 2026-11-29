import json
import os
from dotenv import load_dotenv
from groq import Groq
import sys
import subprocess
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


def read_file(path, **kwargs):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"Error: {e}"


def write_file(path, content, **kwargs):
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Wrote {len(content)} characters to {path}"
    except Exception as e:
        return f"Error: {e}"


def list_files(path=".", **kwargs):
    try:
        return "\n".join(sorted(os.listdir(path)))
    except Exception as e:
        return f"Error: {e}"


def run_command(command, **kwargs):
    if input(f"Run `{command}`? [y/N] ").strip().lower() != "y":
        return "User declined to run the command."
    result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
    return f"exit code {result.returncode}\n{result.stdout}{result.stderr}"[-4000:]


TOOL_FUNCTIONS = {
    "read_file": read_file,
    "write_file": write_file,
    "list_files": list_files,
    "run_command": run_command,
}


def _tool(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


TOOLS = [
    _tool("read_file", "Read a text file.", {"path": {"type": "string"}}, ["path"]),
    _tool("write_file", "Create or overwrite a file with the given content.",
          {"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"]),
    _tool("list_files", "List files in a directory.", {"path": {"type": "string"}}, []),
    _tool("run_command", "Run a shell command. The user is asked y/N automatically before it runs, so call this directly; never ask for permission in your reply.",
          {"command": {"type": "string"}}, ["command"]),
]


HISTORY = []


def chat(message, model=MODEL):
    memory = load_memory()
    HISTORY.append({"role": "user", "content": message})
    messages = [
        {"role": "system", "content": f"You are a helpful assistant. Use this memory about the user when relevant: {json.dumps(memory)}"},
    ] + HISTORY[-20:]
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
    HISTORY.append({"role": "assistant", "content": reply or ""})
    memory.update(extract_facts(memory, message, reply, model))
    save_memory(memory)
    return reply