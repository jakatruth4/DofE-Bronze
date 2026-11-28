import argparse
from chat_core import chat, client

parser = argparse.ArgumentParser()
parser.add_argument("--model", default="openai/gpt-oss-20b", help="Model to use for chat")
parser.add_argument("--list-models", action="store_true", help="List available models and exit")
args = parser.parse_args()

if args.list_models:
    for m in client.models.list().data:
        print(m.id)
    raise SystemExit

while True:
    prompt = input(": ")
    if prompt.strip().lower() in ("exit", "quit"):
        break
    print(chat(prompt, model=args.model))