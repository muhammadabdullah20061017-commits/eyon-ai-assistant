import os
import io
import time
import datetime
from urllib.parse import quote, quote_plus
import streamlit as st
import speech_recognition as sr
from gtts import gTTS
from PIL import Image

st.set_page_config(page_title="EYON AI Assistant", layout="centered")

TASKS_FILE = "eyon_tasks.txt"
MEMORY_FILE = "eyon_memory.txt"
FAST_MODELS = [
    "gemini-3.5-flash-lite",  # Fastest & reliable for simple everyday questions
    "gemini-helium",          # Backup if busy (503/429)
    "gemini-3.8-flash",       # Extra backup
]
SMART_MODELS = [
    "gemini-helium",          # Strongest free-tier reasoning for complex questions
    "gemini-3.8-flash",       # Strong backup if busy (503/429)
    "gemini-3.5-flash-lite",  # Fast final backup
]

PK_TIMEZONE = datetime.timezone(datetime.timedelta(hours=5))

websites = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "wikipedia": "https://www.wikipedia.org",
    "github": "https://github.com",
    "gmail": "https://mail.google.com"
}

contacts = {
    "abdullah": {"phone": "923098244867", "email": "muhammadabdullah20061017@gmail.com"},
    "ahmed": {"phone": "923017654321", "email": "ahmed@gmail.com"},
    "sister": {"phone": "923021112233", "email": "sister@gmail.com"}
}

defaults = {
    "messages": [{"role": "assistant", "content": "Hello! Welcome to EYON AI Assistant. What is your name?"}],
    "user_name": "Boss",
    "chat_state": "ask_name",
    "last_audio": None,
    "last_reply_audio": None,
    "timer_seconds": 0,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

def now_pakistan():
    return datetime.datetime.now(PK_TIMEZONE)

def read_lines(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as file:
        return [line.strip() for line in file if line.strip() != ""]

def write_lines(path, lines):
    with open(path, "w", encoding="utf-8") as file:
        for line in lines:
            file.write(line + "\n")

def add_line(path, text):
    with open(path, "a", encoding="utf-8") as file:
        file.write(text + "\n")

def numbered_list(title, items):
    text = title + "\n"
    for number, item in enumerate(items, start=1):
        text += f"  {number}. {item}\n"
    return text.strip()

def make_voice_audio(text, voice_on):
    if not voice_on:
        return None
    clean_text = text.replace("*", "").replace("->", "").replace("`", "").replace("\n", " ")
    try:
        tts = gTTS(text=clean_text, lang="en")
        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        return audio_buffer.getvalue()
    except Exception:
        return None

def is_complex_question(text):
    q = text.lower()
    complex_keywords = [
        "solve", "prove", "derive", "calculate", "compute", "equation",
        "integral", "derivative", "matrix", "probability", "statistics",
        "algorithm", "complexity", "code", "program", "python", "debug",
        "error", "fix", "compare", "difference", "advantage", "disadvantage",
        "explain", "detail", "step by step", "analyze", "why ", "how does",
        "write a", "mcq", "quiz", "logic", "puzzle"
    ]
    has_keyword = any(k in q for k in complex_keywords)
    is_long = len(q.split()) > 12
    has_math = any(sym in q for sym in ["+", "-", "*", "/", "=", "^"]) and any(ch.isdigit() for ch in q)
    return has_keyword or is_long or has_math

def ask_gemini(contents, use_deep_thinking=False):
    try:
        api_key = st.secrets["GEMINI_API_KEY"]
    except Exception:
        api_key = os.environ.get("GEMINI_API_KEY", "")

    if api_key == "":
        return "API Key not found! Please add `GEMINI_API_KEY` in Streamlit App Secrets."

    from google import genai
    from google.genai import types
    client = genai.Client(api_key=api_key)
    config = types.GenerateContentConfig(temperature=0.2)

    model_list = SMART_MODELS if use_deep_thinking else FAST_MODELS
    last_error = ""
    for model_name in model_list:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            return response.text
        except Exception as e:
            last_error = str(e)
            # Temporary overload (503) ya rate limit (429) ho to foran agla model try karo
            if any(code in last_error for code in ["429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE"]):
                continue
            return f"Sorry, AI could not answer right now: {last_error}"

    return "Sorry, all AI models are busy right now. Please try again in a few seconds."

def analyze_uploaded_image(uploaded_file, prompt, force_deep=False):
    if uploaded_file is None:
        return "Please upload an image or screenshot from the sidebar first!"
    use_deep = force_deep or is_complex_question(prompt)
    return ask_gemini([Image.open(uploaded_file), prompt], use_deep_thinking=use_deep)

def ask_ai_brain(question, force_deep=False):
    history_text = ""
    # Current question ko chhor kar pichlay 10 messages (lagbhag 5 Q&A turns) lo
    recent_messages = st.session_state.messages[:-1][-10:]

    for msg in recent_messages:
        if msg["role"] == "user":
            history_text += f"User: {msg['content']}\n"
        else:
            history_text += f"EYON: {msg['content']}\n"

    use_deep = force_deep or is_complex_question(question)
    prompt = (
        "You are EYON, a smart and accurate personal AI assistant created by Muhammad Abdullah Razzaq. "
        "Reply in the same language as the user (English, Urdu, or Roman Urdu). "
        "Use the previous conversation below to understand context and follow-up questions. "
        "Give factually accurate, well-structured answers: keep simple facts short (2-3 sentences), "
        "and explain math, coding, science, or conceptual questions clearly step by step. "
        "Double-check calculations and logic before answering. Never guess or make up facts—if you are not sure, say so clearly.\n\n"
        f"Previous conversation:\n{history_text}\n"
        f"Current User Question: {question}"
    )
    return ask_gemini(prompt, use_deep_thinking=use_deep)

def save_memory_item(text):
    clean = text.strip()
    if clean == "":
        return "Nothing to remember."
    add_line(MEMORY_FILE, clean)
    return f"Got it! I will remember: **{clean}**"

def get_all_memories():
    items = read_lines(MEMORY_FILE)
    if len(items) == 0:
        return "My memory is empty. Type 'remember ...' to save something!"
    return numbered_list("Here is what I remember:", items)

def search_memory(question):
    ignore_words = {
        "what", "is", "my", "the", "a", "an", "who", "when", "where", "how", "why",
        "tell", "me", "about", "do", "you", "remember", "in", "on", "at", "to",
        "for", "of", "and", "or", "with", "from", "can", "please", "batao",
        "mujhe", "mughay", "kya", "hai", "mera", "meri", "mere", "kab", "yaad"
    }
    q_words = [w for w in question.split() if w not in ignore_words and len(w) > 1]
    if len(q_words) == 0:
        return None

    best_match = None
    best_score = 0
    for item in read_lines(MEMORY_FILE):
        score = 0
        for w in q_words:
            if w in item.lower():
                score += 1
        if score > best_score:
            best_score = score
            best_match = item

    if best_match is not None:
        return f"From my memory: **{best_match}**"
    return None

def send_message_helper(command):
    person = None
    for name in contacts:
        if name in command:
            person = name
            break

    if person is None:
        return "Contact not found! Add name in contacts list (e.g. Abdullah, Ahmed, Sister)."

    msg = "Hello!"
    for marker in ["that ", "message ", "about ", f"{person} "]:
        if marker in command:
            parts = command.split(marker, 1)
            if parts[1].strip() != "":
                msg = parts[1].strip()
                break

    clean_msg = quote(msg)

    if "email" in command or "mail" in command:
        email_id = contacts[person]["email"]
        gmail_url = f"https://mail.google.com/mail/?view=cm&fs=1&to={email_id}&su=Message%20from%20EYON&body={clean_msg}"
        return f"Click below to open Gmail for **{person.title()}** with message '{msg}':\n\n[Open Gmail Compose]({gmail_url})"

    phone_no = contacts[person]["phone"]
    wa_url = f"https://web.whatsapp.com/send?phone={phone_no}&text={clean_msg}"
    return f"Click below to open WhatsApp for **{person.title()}** with message '{msg}':\n\n[Open WhatsApp Web]({wa_url})"

def setup_countdown_timer(command):
    word_numbers = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "fifteen": 15, "twenty": 20, "thirty": 30
    }
    amount = None

    for w in command.split():
        w_clean = w.rstrip("s")
        if w.isdigit():
            amount = int(w)
            break
        elif w_clean.isdigit():
            amount = int(w_clean)
            break
        elif w in word_numbers:
            amount = word_numbers[w]
            break

    if amount is None or amount <= 0:
        return "Please specify time, e.g. 'set timer 10 seconds' or 'timer 1 minute'."

    if "minute" in command or "min" in command:
        total_seconds = amount * 60
        unit_label = "minute" if amount == 1 else "minutes"
    else:
        total_seconds = amount
        unit_label = "second" if amount == 1 else "seconds"

    st.session_state.timer_seconds = total_seconds
    return f"Starting live countdown for {amount} {unit_label}!"

def get_greeting(name):
    hour = now_pakistan().hour
    if hour < 12:
        greeting = "Good Morning"
    elif hour < 18:
        greeting = "Good Afternoon"
    else:
        greeting = "Good Evening"
    return f"{greeting}, {name}! Ask me anything or click the mic below to speak."

def get_tasks_text():
    tasks = read_lines(TASKS_FILE)
    if len(tasks) == 0:
        return "Your To-Do list is empty. Type 'add task' to add a task!"
    return numbered_list("Your To-Do Tasks:", tasks)

def get_help_text():
    return (
        "Here is everything I can do:\n"
        "- **Ask Any Question or Math** -> AI-powered answers with chat context\n"
        "- **Upload Image/Screenshot** -> Analyze photos, notes, or errors with AI\n"
        "- **remember [fact] / show memory / clear memory** -> Smart AI memory\n"
        "- **add task / show tasks / done task / clear tasks** -> To-Do task manager\n"
        "- **set timer 10 seconds** -> Live countdown timer on screen\n"
        "- **send whatsapp / email to [name] [message]** -> Quick messaging links\n"
        "- **open / play / search [topic] on YouTube / Wikipedia / Google**\n"
        "- **time / date** -> Check current time and date"
    )

def search_and_open(command):
    words = command.split()
    if words and words[0] in ["search", "open", "play", "show"]:
        words.pop(0)

    filler_words = {
        "mughay", "mujhe", "me", "please", "on", "in", "ma", "mein",
        "par", "pe", "se", "sa", "ki", "ka", "ke", "dikhao", "lagao",
        "chalao", "karo", "youtube", "wikipedia", "google"
    }
    topic = " ".join([w for w in words if w not in filler_words]).strip()

    if "youtube" in command or command.startswith("play ") or "lagao" in command or "tilawat" in command or "video" in command:
        site = "YouTube"
        home = "https://www.youtube.com"
        search_link = "https://www.youtube.com/results?search_query="
    elif "wikipedia" in command:
        site = "Wikipedia"
        home = "https://www.wikipedia.org"
        search_link = "https://en.wikipedia.org/wiki/Special:Search?search="
    elif "google" in command or command.startswith("search "):
        site = "Google"
        home = "https://www.google.com"
        search_link = "https://www.google.com/search?q="
    else:
        for site_name, url in websites.items():
            if site_name in command:
                return f"Click to open {site_name.capitalize()}: [Open {site_name.capitalize()}]({url})"
        return None

    if topic == "":
        return f"Click to open {site}: [Open {site}]({home})"
    return f"Results for **'{topic}'** on {site}: [Open {site} Search]({search_link}{quote_plus(topic)})"

def generate_reply(raw_text, uploaded_image=None, force_deep=False):
    command = raw_text.lower().strip().rstrip("?!.")
    words = command.split()
    is_short = len(words) <= 6  # long sentences are real questions, so they go to the AI
    user_name = st.session_state.user_name
    chat_state = st.session_state.chat_state

    if chat_state not in ["ask_name", "normal"] and command == "cancel":
        st.session_state.chat_state = "normal"
        return "Action cancelled. How else can I help you?"

    if chat_state == "ask_name":
        if raw_text.strip() != "":
            st.session_state.user_name = raw_text.strip()
        st.session_state.chat_state = "normal"
        return get_greeting(st.session_state.user_name)

    if chat_state == "save_memory":
        st.session_state.chat_state = "normal"
        return save_memory_item(raw_text)

    if chat_state == "add_task":
        st.session_state.chat_state = "normal"
        if raw_text.strip() == "":
            return "Empty task cancelled."
        add_line(TASKS_FILE, f"[ ] {raw_text.strip()}")
        return f"Task added: **{raw_text.strip()}**"

    if chat_state == "done_task":
        st.session_state.chat_state = "normal"
        if not command.isdigit():
            return "Please enter a valid task number."
        tasks = read_lines(TASKS_FILE)
        task_num = int(command) - 1
        if len(tasks) == 0:
            return "No tasks found."
        if 0 <= task_num < len(tasks):
            tasks[task_num] = tasks[task_num].replace("[ ]", "[Done]", 1)
            write_lines(TASKS_FILE, tasks)
            return f"Marked task {task_num + 1} as Done!"
        return "Task number not found."

    image_keywords = [
        "image", "photo", "pic", "picture", "screenshot", "screen",
        "analyze", "explain", "read", "solve", "error", "diagram",
        "tasveer", "samjhao", "parho", "dekho", "what is this"
    ]
    if "analyze image" in command or (uploaded_image is not None and any(w in command for w in image_keywords)):
        return analyze_uploaded_image(uploaded_image, raw_text, force_deep=force_deep)

    if command.startswith("remember "):
        return save_memory_item(raw_text.strip()[9:])
    elif command.startswith("yaad rakho "):
        return save_memory_item(raw_text.strip()[11:])
    elif command in ["remember", "save memory", "add memory"]:
        st.session_state.chat_state = "save_memory"
        return "What should I remember? Type or speak it now:"
    elif "show memory" in command or "my memory" in command or "what do you remember" in command:
        return get_all_memories()
    elif "clear memory" in command or "forget everything" in command:
        write_lines(MEMORY_FILE, [])
        return "All saved memories have been cleared."

    if command == "help":
        return get_help_text()
    elif command in ["hi", "hello", "hey", "salam", "assalam o alaikum"]:
        return f"Hello {user_name}! How can I help you today?"
    elif command in ["my name", "what is my name", "mera naam kya hai"]:
        return f"Your name is **{user_name}**!"
    elif "who are you" in command or "your name" in command:
        return "I am EYON, your Cloud Voice, Vision and AI personal assistant."
    elif "add task" in command or "new task" in command:
        st.session_state.chat_state = "add_task"
        return "Write or speak the task you want to add to your To-Do list:"
    elif "show task" in command or "my task" in command or "todo" in command or "to-do" in command:
        return get_tasks_text()
    elif "done task" in command or "complete task" in command:
        st.session_state.chat_state = "done_task"
        return get_tasks_text() + "\n\nType the **task number** to mark as Done:"
    elif "clear task" in command or "delete task" in command:
        write_lines(TASKS_FILE, [])
        return "All To-Do tasks have been cleared."
    elif "set timer" in command or (is_short and "timer" in words):
        return setup_countdown_timer(command)
    elif command.startswith(("send whatsapp", "send email", "send message", "whatsapp ", "email ", "message ")):
        return send_message_helper(command)
    elif command in ["time", "current time", "what time", "what is the time", "time now", "time kya hai", "kya time hai"]:
        return f"The current time is {now_pakistan().strftime('%I:%M %p')}."
    elif command in ["date", "today", "today date", "today's date", "what date", "what is the date", "what is today", "what day is today", "what day is it", "aaj ki date", "aaj kya din hai"]:
        return f"Today is {now_pakistan().strftime('%A, %d %B %Y')}."
    elif command.startswith(("open ", "play ", "search ", "youtube ", "google ", "wikipedia ")) or (
        is_short and any(w in words for w in ["youtube", "wikipedia", "google", "lagao", "tilawat", "video"])
    ):
        web_reply = search_and_open(command)
        if web_reply:
            return web_reply

    # Sirf personal memory sawalon ke liye memory file check karo, taake normal AI sawal block na hon
    personal_words = {"my", "mera", "meri", "mere", "remember", "yaad"}
    if is_short and any(w in words for w in personal_words):
        mem_reply = search_memory(command)
        if mem_reply:
            return mem_reply

    return ask_ai_brain(raw_text, force_deep=force_deep)

st.title("EYON - Personal AI Assistant")
st.caption("Cloud Voice, Vision & AI Assistant | Created by Muhammad Abdullah Razzaq")

quick_command = None

with st.sidebar:
    st.header("Controls")
    voice_enabled = st.toggle("Voice Reply ON", value=True)
    deep_thinking = st.toggle("Deep Thinking Mode", value=False, help="ON for hard math, coding & reasoning questions")

    if st.button("New Chat", use_container_width=True):
        st.session_state.messages = [
            {"role": "assistant", "content": f"Conversation cleared. How can I help you, {st.session_state.user_name}?"}
        ]
        st.session_state.chat_state = "normal"
        st.session_state.last_reply_audio = None
        st.rerun()

    st.divider()
    st.subheader("Smart Image / Screen Analyzer")
    uploaded_image = st.file_uploader("Upload Image or Screenshot", type=["png", "jpg", "jpeg"])
    if uploaded_image is not None:
        st.image(uploaded_image, width=180)
        if st.button("Analyze Image", use_container_width=True):
            quick_command = "analyze image and explain what is in it clearly"

    quick_buttons = {
        "Smart Memory": [("Save Memory", "save memory"), ("Show Memory", "show memory")],
        "To-Do Tasks": [("Add Task", "add task"), ("My Tasks", "show tasks")],
        "Quick Actions": [("Current Time", "time"), ("Timer (10s)", "set timer 10 seconds"), ("All Commands", "help")],
    }
    for section_name, buttons in quick_buttons.items():
        st.divider()
        st.subheader(section_name)
        for button_text, button_command in buttons:
            if st.button(button_text, use_container_width=True):
                quick_command = button_command

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if st.session_state.last_reply_audio is not None:
    st.audio(st.session_state.last_reply_audio, format="audio/mp3", autoplay=True)
    st.session_state.last_reply_audio = None

if st.session_state.timer_seconds > 0:
    secs = st.session_state.timer_seconds
    st.session_state.timer_seconds = 0
    timer_box = st.empty()
    for i in range(secs, 0, -1):
        timer_box.info(f"Time Remaining: {i} seconds")
        time.sleep(1)
    timer_box.success("Time's Up!")
    st.balloons()

audio_value = st.audio_input("Click mic to speak")
spoken_prompt = None

if audio_value is not None:
    audio_bytes = audio_value.getvalue()
    if audio_bytes != st.session_state.last_audio:
        st.session_state.last_audio = audio_bytes
        recognizer = sr.Recognizer()
        try:
            with sr.AudioFile(audio_value) as source:
                audio_data = recognizer.record(source)
                spoken_prompt = recognizer.recognize_google(audio_data)
        except sr.UnknownValueError:
            st.warning("Sorry, I couldn't hear you clearly. Please record again.")
        except sr.RequestError:
            st.error("Internet connection is required for voice recognition.")
        except Exception as e:
            st.error(f"Microphone error: {e}")

typed_prompt = st.chat_input("Ask EYON anything...")

final_input = typed_prompt or spoken_prompt or quick_command

if final_input:
    st.session_state.messages.append({"role": "user", "content": final_input})
    use_smart = deep_thinking or is_complex_question(final_input)
    spinner_text = "EYON is thinking deeply..." if use_smart else "EYON is answering..."
    with st.spinner(spinner_text):
        reply = generate_reply(final_input, uploaded_image, force_deep=deep_thinking)
    st.session_state.messages.append({"role": "assistant", "content": reply})
    st.session_state.last_reply_audio = make_voice_audio(reply, voice_enabled)
    st.rerun()