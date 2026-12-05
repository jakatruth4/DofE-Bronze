import argparse
import shutil
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from chat_core import chat, client

console = Console()

parser = argparse.ArgumentParser(description="Interactive AI CLI")
parser.add_argument(
    "--model", default="openai/gpt-oss-20b", help="Model to use for chat"
)
parser.add_argument(
    "--list-models", action="store_true", help="List available models and exit"
)
args = parser.parse_args()


def wrap_line(line: str, max_width: int) -> str:
  if max_width < 10 or len(line) <= max_width:
    return line

  words = line.split(" ")
  lines: list[str] = []
  current = ""

  for word in words:
    if not current:
      current = word
    elif len(current) + 1 + len(word) <= max_width:
      current += " " + word
    else:
      lines.append(current)
      current = word

  if current:
    lines.append(current)

  return "\n".join(lines)


def wrap_text_for_window(text: str) -> str:
  width = max(20, shutil.get_terminal_size(fallback=(80, 24)).columns - 2)
  in_code_block = False
  out: list[str] = []

  for raw_line in text.splitlines():
    if raw_line.lstrip().startswith("```"):
      in_code_block = not in_code_block
      out.append(raw_line)
      continue

    if in_code_block:
      out.append(raw_line)
    else:
      out.append(wrap_line(raw_line, width))

  return "\n".join(out)


if args.list_models:
  with console.status("Fetching models...", spinner="dots"):
    models = sorted(m.id for m in client.models.list().data)

  table = Table(
      title="Available Models", show_header=True, header_style="bold cyan"
  )
  table.add_column("Model ID", style="green")
  for model_id in models:
    table.add_row(model_id)

  console.print()
  console.print(table)
  console.print()
  raise SystemExit(0)

console.print()
console.print(
    Panel.fit(
        f"[bold cyan]Chat CLI[/bold cyan]  [dim]•[/dim]  Model:"
        f" [green]{args.model}[/green]\n[dim]Commands: [bold]/clear[/bold],"
        " [bold]/help[/bold], [bold]exit[/bold] or [bold]quit[/bold][/dim]",
        border_style="dim",
    )
)

while True:
  try:
    prompt = console.input("\n[bold cyan]:[/bold cyan] ").strip()
  except (KeyboardInterrupt, EOFError):
    console.print("\n[dim]Bye.[/dim]")
    break

  if not prompt:
    continue

  cmd = prompt.lower()
  if cmd in ("exit", "quit"):
    console.print("[dim]Bye.[/dim]")
    break
  if cmd == "/clear":
    console.clear()
    continue
  if cmd == "/help":
    console.print(
        "\n[bold]Commands:[/bold]\n"
        "  [cyan]/clear[/cyan]   Clear the screen\n"
        "  [cyan]/help[/cyan]    Show this help message\n"
        "  [cyan]exit[/cyan]     Quit the CLI"
    )
    continue

  with console.status("[dim]Thinking...[/dim]", spinner="dots"):
    reply = chat(prompt, model=args.model)

  formatted_reply = wrap_text_for_window(reply)
  console.print()
  console.print(Rule(style="dim"))
  console.print(Markdown(formatted_reply, code_theme="monokai"))