import { useState } from "react";
import "./App.css";
import { invoke } from "@tauri-apps/api/core";

type Message = { role: "user" | "bot"; text: string };

function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");

  async function send() {
    const text = input.trim();
    if (!text) return;
    setMessages([...messages, { role: "user", text }]);
    setInput("");
    const reply = await invoke<string>("ask_python", { message: text });
    setMessages((prev) => [...prev, { role: "bot", text: reply }]);
}

  return (
    <main className="chat">
      <div className="messages">
        {messages.map((m, i) => (
          <p key={i} className={`message ${m.role}`}>
            {m.text}
          </p>
        ))}
      </div>

      <form
        className="input-bar"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.currentTarget.value)}
          placeholder="Type a message..."
        />
        <button type="submit">Send</button>
      </form>
    </main>
  );
}

export default App;