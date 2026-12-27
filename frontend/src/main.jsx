import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const API = "http://localhost:8000/api";

function App() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Hi! I can help with orders, returns, shipping, payments, or create a support ticket.",
    },
  ]);
  const [conversationId, setConversationId] = useState(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [tickets, setTickets] = useState([]);
  const [health, setHealth] = useState("checking");
  const bottomRef = useRef(null);

  useEffect(() => {
    fetch(`${API}/health`)
      .then((response) => response.ok ? setHealth("online") : setHealth("offline"))
      .catch(() => setHealth("offline"));
    loadTickets();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function loadTickets() {
    try {
      const response = await fetch(`${API}/tickets`);
      if (response.ok) setTickets(await response.json());
    } catch {
      setTickets([]);
    }
  }

  async function sendMessage(event) {
    event.preventDefault();
    const message = input.trim();
    if (!message || loading) return;

    setMessages((current) => [...current, { role: "user", content: message }]);
    setInput("");
    setLoading(true);

    try {
      const response = await fetch(`${API}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ conversation_id: conversationId, message }),
      });
      if (!response.ok) throw new Error("The support service is unavailable.");
      const data = await response.json();
      setConversationId(data.conversation_id);
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: data.reply,
          meta: data.status,
        },
      ]);
      if (data.requires_human) loadTickets();
    } catch (error) {
      setMessages((current) => [
        ...current,
        { role: "assistant", content: error.message, error: true },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function quickMessage(message) {
    setInput(message);
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">S</div>
          <div>
            <strong>Support Agent</strong>
            <span><i className={`status-dot ${health}`} /> Agent {health}</span>
          </div>
        </div>

        <nav>
          <button className="nav-item active">Agent</button>
        </nav>

        <section className="quick-actions">
          <h3>Quick actions</h3>
          <button onClick={() => quickMessage("Where is my order ORD-1001?")}>Track an order</button>
          <button onClick={() => quickMessage("What is the return policy?")}>Return policy</button>
          <button onClick={() => quickMessage("I want to speak to a human agent")}>Escalate</button>
        </section>

        <section className="tickets">
          <h3>Recent tickets</h3>
          {tickets.length === 0 ? (
            <p>No tickets yet</p>
          ) : tickets.slice(0, 4).map((ticket) => (
            <div className="ticket" key={ticket.id}>
              <span>#{ticket.id}</span>
              <strong>{ticket.status}</strong>
            </div>
          ))}
        </section>
      </aside>

      <section className="chat-panel">
        <header>
          <div>
            <h1>Customer support</h1>
            <p>AI assistant with human escalation</p>
          </div>
          {conversationId && <span className="conversation-id">Session active</span>}
        </header>

        <div className="messages">
          {messages.map((message, index) => (
            <div className={`message-row ${message.role}`} key={index}>
              {message.role === "assistant" && <div className="avatar">S</div>}
              <div className={`bubble ${message.error ? "error" : ""}`}>
                {message.content}
                {message.meta && <small>{message.meta}</small>}
              </div>
            </div>
          ))}
          {loading && (
            <div className="message-row assistant">
              <div className="avatar">S</div>
              <div className="bubble typing"><span /><span /><span /></div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form className="composer" onSubmit={sendMessage}>
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Ask about an order, policy, or support issue..."
            aria-label="Message"
          />
          <button type="submit" disabled={!input.trim() || loading}>Send</button>
        </form>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);

