import { Client } from "https://cdn.jsdelivr.net/npm/@gradio/client/dist/index.min.js";

let client;
let history = [];
let uid = localStorage.getItem("uid");

// Utility API functions with logs
async function setUserId(uid) {
  const result = await client.predict("/set_user_id", { uid });
  console.log("/set_user_id result:", result.data);
  return result.data;
}

async function sendMessage(message, history) {
  const result = await client.predict("/respond", { message, history });
  console.log("/respond result:", result.data);
  return result.data;
}

async function sendMessage1(message, history) {
  const result = await client.predict("/respond_1", { message, history });
  console.log("/respond_1 result:", result.data);
  return result.data;
}

async function clearCache(history) {
  const result = await client.predict("/clear_cache_ui", { history });
  console.log("/clear_cache_ui result:", result.data);
  return result.data;
}

async function viewCache() {
  const result = await client.predict("/view_cache_ui", {});
  console.log("/view_cache_ui result:", result.data);
  return result.data;
}

// Enhanced UI helper functions
function setButtonLoading(button, loading) {
  if (loading) {
    button.classList.add('loading');
    button.disabled = true;
  } else {
    button.classList.remove('loading');
    button.disabled = false;
  }
}

async function init() {
  uid = localStorage.getItem("uid");
  if (uid) {
    document.getElementById("username").value = uid;
    document.getElementById("username-section").style.display = "none";
    document.getElementById("chat-section").style.display = "block";
    // Connect and set user in background
    Client.connect("PraneshJs/Redis-AzureAI").then(c => {
      client = c;
      setUserId(uid);
    });
  } else {
    document.getElementById("username-section").style.display = "block";
    document.getElementById("chat-section").style.display = "none";
    client = await Client.connect("PraneshJs/Redis-AzureAI");
  }
}

document.getElementById("set-username").addEventListener("click", async () => {
  const input = document.getElementById("username").value.trim();
  if (!input) return;
  
  const button = document.getElementById("set-username");
  setButtonLoading(button, true);
  
  try {
    uid = input;
    localStorage.setItem("uid", uid);
    await setUserId(uid);
    document.getElementById("username-section").style.display = "none";
    document.getElementById("chat-section").style.display = "block";
  } finally {
    setButtonLoading(button, false);
  }
});

document.getElementById("remove-username").addEventListener("click", () => {
  localStorage.removeItem("uid");
  uid = null;
  history = [];
  document.getElementById("chatbox").innerHTML = "";
  document.getElementById("username").value = "";
  document.getElementById("username-section").style.display = "block";
  document.getElementById("chat-section").style.display = "none";
});

document.getElementById("send").addEventListener("click", async () => {
  if (!uid) {
    addMessage("assistant", "⚠️ Please set username first!");
    return;
  }
  const message = document.getElementById("message").value.trim();
  if (!message) return;
  
  const sendButton = document.getElementById("send");
  setButtonLoading(sendButton, true);
  document.getElementById("message").value = "";

  addMessage("user", message);
  history.push({ role: "user", metadata: null, content: message, options: null });

  try {
    const data = await sendMessage(message, history);
    const newHistory = data[0];
    const lastAssistantMsg = [...newHistory].reverse().find(msg => msg.role === "assistant");
    const reply = lastAssistantMsg ? lastAssistantMsg.content : "No response from assistant.";

    addMessage("assistant", reply);
    history = newHistory;
  } finally {
    setButtonLoading(sendButton, false);
  }
});

document.getElementById("clear-cache").addEventListener("click", async () => {
  const button = document.getElementById("clear-cache");
  setButtonLoading(button, true);
  
  try {
    await clearCache(history);
    history = [];
    document.getElementById("chatbox").innerHTML = "";
    addMessage("assistant", "✅ Chat history cleared successfully!");
  } finally {
    setButtonLoading(button, false);
  }
});

document.getElementById("view-cache").addEventListener("click", async () => {
  const button = document.getElementById("view-cache");
  setButtonLoading(button, true);
  
  try {
    const cache = await viewCache();
    addMessage("assistant", "📋 **Cache Contents:**\n\n" + cache);
  } finally {
    setButtonLoading(button, false);
  }
});

// Enhanced message handling with better formatting
function addMessage(role, text) {
  const chatbox = document.getElementById("chatbox");
  const div = document.createElement("div");
  div.className = "msg " + role;
  
  if (role === "assistant" || text.startsWith("📋")) {
    if (text.startsWith("Cache:")) {
      const cacheText = text.substring(7);
      div.innerHTML = marked.parse(cacheText);
    } else {
      div.innerHTML = marked.parse(text);
    }
  } else {
    div.textContent = text;
  }
  
  chatbox.appendChild(div);
  chatbox.scrollTop = chatbox.scrollHeight;
  
  // Remove welcome message when first message is sent
  const welcomeMsg = document.querySelector('.welcome-message');
  if (welcomeMsg) {
    welcomeMsg.remove();
  }
}

// Enhanced keyboard support
document.getElementById("message").addEventListener("keypress", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    document.getElementById("send").click();
  }
});

document.getElementById("username").addEventListener("keypress", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    document.getElementById("set-username").click();
  }
});

init();