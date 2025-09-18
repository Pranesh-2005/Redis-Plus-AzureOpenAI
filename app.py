import os
import gradio as gr
import redis
import numpy as np
import json
from datetime import timedelta
from openai import AzureOpenAI
from sentence_transformers import SentenceTransformer

# Redis Cloud connection
redis_client = redis.Redis(
    host="redis-12628.c14.us-east-1-2.ec2.redns.redis-cloud.com",
    port=12628,
    decode_responses=True,
    username="default",
    password=os.getenv("REDIS_PASSWORD")
)

# Azure OpenAI client
client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY").strip(),
    api_version="2025-01-01-preview",
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT").strip()
)

CHAT_DEPLOYMENT = "gpt-4.1"

# 🚀 Super lightweight multilingual embedding model
embedder = SentenceTransformer("intfloat/multilingual-e5-small")

# Cache expiration: 2 days (in seconds)
CACHE_TTL = int(timedelta(days=2).total_seconds())

# Helper: get embedding
def get_embedding(text):
    return embedder.encode(text, convert_to_numpy=True).astype(np.float32)

# Helper: cosine similarity
def cosine_similarity(vec1, vec2):
    return float(np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2)))

def search_cache(user_id, user_input, threshold=0.8):
    query_vec = get_embedding(user_input)
    best_key, best_score, best_val = None, -1, None
    cache_key = f"cache:{user_id}"

    for key, val in redis_client.hgetall(cache_key).items():
        entry = json.loads(val)
        vec = np.array(entry["embedding"], dtype=np.float32)
        score = cosine_similarity(query_vec, vec)
        if score > best_score:
            best_score, best_key, best_val = score, key, entry["output"]

    if best_score >= threshold:
        return best_val
    return None

def store_cache(user_id, user_input, output):
    vec = get_embedding(user_input).tolist()
    cache_key = f"cache:{user_id}"
    redis_client.hset(cache_key, user_input, json.dumps({
        "embedding": vec,
        "output": output
    }))
    # ⏳ Reset TTL every time user stores something
    redis_client.expire(cache_key, CACHE_TTL)

def clear_user_cache(user_id):
    cache_key = f"cache:{user_id}"
    redis_client.delete(cache_key)

def view_user_cache(user_id):
    cache_key = f"cache:{user_id}"
    entries = redis_client.hgetall(cache_key)
    if not entries:
        return "⚠️ No cache stored."
    lines = []
    for q, val in entries.items():
        entry = json.loads(val)
        lines.append(f"**Q:** {q}\n**A:** {entry['output']}")
    return "\n\n---\n\n".join(lines)

def chat_with_ai(user_id, user_input):
    if not user_input:
        return "Please type something."

    # 🔍 Check Redis semantic cache
    cached = search_cache(user_id, user_input)
    if cached:
        return f"[From Redis] {cached}"

    # Otherwise query Azure OpenAI
    response = client.chat.completions.create(
        model=CHAT_DEPLOYMENT,
        messages=[{"role": "user", "content": user_input}],
        temperature=0.8,
        max_tokens=700
    )
    output = response.choices[0].message.content.strip()

    # 💾 Save with embedding in Redis
    store_cache(user_id, user_input, output)

    return f"[From OpenAI] {output}"

# Gradio UI
with gr.Blocks(title="Azure OpenAI + Redis Cloud Chat") as demo:
    gr.Markdown("# 💬 Azure OpenAI + Redis Cloud (Semantic Cache, Multi-User, Auto Clean)")

    user_id_state = gr.State("")

    with gr.Row():
        user_id_input = gr.Textbox(label="Enter Username (only once)", placeholder="Your username")
        save_user = gr.Button("✅ Save Username")

    with gr.Row():
        chatbot = gr.Chatbot(type="messages")

    with gr.Row():
        msg = gr.Textbox(placeholder="Type your message here...")
        send = gr.Button("Send")

    with gr.Row():
        clear = gr.Button("🧹 Clear Cache")
        view = gr.Button("👀 View Cache")
        cache_output = gr.Markdown("")

    def set_user_id(uid):
        return uid, f"✅ Username set as **{uid}**"

    def respond(message, history, user_id):
        if not user_id:
            return history, "⚠️ Please set username first!"
        bot_reply = chat_with_ai(user_id, message)
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": bot_reply})
        return history, ""

    def clear_cache_ui(user_id, history):
        if not user_id:
            return history, "⚠️ Please set username first!"
        clear_user_cache(user_id)
        return [], f"✅ Cache cleared for {user_id}"

    def view_cache_ui(user_id):
        if not user_id:
            return "⚠️ Please set username first!"
        return view_user_cache(user_id)

    save_user.click(set_user_id, user_id_input, [user_id_state, cache_output])
    send.click(respond, [msg, chatbot, user_id_state], [chatbot, msg])
    msg.submit(respond, [msg, chatbot, user_id_state], [chatbot, msg])
    clear.click(clear_cache_ui, [user_id_state, chatbot], [chatbot, cache_output])
    view.click(view_cache_ui, user_id_state, cache_output)

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860, debug=True, pwa=True)