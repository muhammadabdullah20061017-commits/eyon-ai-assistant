# Project Title: EYON - Cloud Voice, Vision & Study AI Assistant
# Author: Muhammad Abdullah Razzaq
# Program: BS Data Science (UET Lahore, Faisalabad Campus)

import os
import io
import time
import datetime
import math
import webbrowser
import streamlit as st
import speech_recognition as sr
from gtts import gTTS

# Page setup
st.set_page_config(page_title="EYON AI Assistant", layout="centered")

NOTES_FILE = "eyon_notes.txt"
TASKS_FILE = "eyon_tasks.txt"
QUIZ_FILE = "study_notes.txt"
MEMORY_FILE = "eyon_memory.txt"

# Knowledge base dictionary for basic questions
knowledge_base = {
    "how are you": "I am functioning at 100% efficiency! How can I help you today?",
    "who made you": "I was created by Muhammad Abdullah Razzaq as a Python programming project.",
    "what is python": "Python is a simple, powerful programming language used for automation and data science.",
    "what is data science": "Data Science is the field of analyzing data to find useful patterns and insights.",
    "what is ai": "AI (Artificial Intelligence) means making computers smart enough to assist humans.",
    "thank you": "You are most welcome! Let me know if you need anything else.",
    "thanks": "Happy to help anytime!"
}

# Websites dictionary
websites = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "wikipedia": "https://www.wikipedia.org",
    "github": "https://github.com",
    "gmail": "https://mail.google.com"
}

# Contacts dictionary for WhatsApp and Email
contacts = {
    "abdullah": {"phone": "923098244867", "email": "muhammadabdullah20061017@gmail.com"},
    "ahmed": {"phone": "923017654321", "email": "ahmed@gmail.com"},
    "sister": {"phone": "923021112233", "email": "sister@gmail.com"}
}

# Session state variables
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Hello! Welcome to EYON AI Assistant. What is your name?"}
    ]
if "user_name" not in st.session_state:
    st.session_state.user_name = "Boss"
if "chat_state" not in st.session_state:
    st.session_state.chat_state = "ask_name"
if "last_audio" not in st.session_state:
    st.session_state.last_audio = None
if "last_reply_audio" not in st.session_state:
    st.session_state.last_reply_audio = None
if "timer_seconds" not in st.session_state:
    st.session_state.timer_seconds = 0
if "quiz_list" not in st.session_state:
    st.session_state.quiz_list = []
if "quiz_index" not in st.session_state:
    st.session_state.quiz_index = 0
if "quiz_score" not in st.session_state:
    st.session_state.quiz_score = 0


# Cloud Voice output function using gTTS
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


# Smart Image and Screenshot Analyzer using Gemini AI
def analyze_uploaded_image(uploaded_file, prompt):
    if uploaded_file is None:
        return "Please upload an image or screenshot from the sidebar first!"

    api_key = ""
    try:
        api_key = st.secrets["GEMINI_API_KEY"]
    except Exception:
        api_key = os.environ.get("GEMINI_API_KEY", "")

    if api_key == "":
        return "API Key not found! Please add `GEMINI_API_KEY` in Streamlit App Secrets."

    try:
        from google import genai
        from PIL import Image

        img = Image.open(uploaded_file)
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[img, prompt]
        )
        return response.text
    except Exception as e:
        return f"Could not analyze image: {e}"


# General AI brain to answer any question
def ask_ai_brain(question):
    api_key = ""
    try:
        api_key = st.secrets["GEMINI_API_KEY"]
    except Exception:
        api_key = os.environ.get("GEMINI_API_KEY", "")

    if api_key == "":
        return "Please add `GEMINI_API_KEY` in Streamlit App Secrets to ask general questions."

    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        prompt = "You are EYON, a smart personal AI assistant. Answer clearly in 2 to 3 short sentences: " + question
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )
        return response.text
    except Exception as e:
        return f"Sorry, AI could not answer right now: {e}"


# Smart Memory functions
def save_memory_item(text):
    clean = text.strip()
    if clean == "":
        return "Nothing to remember."
    with open(MEMORY_FILE, "a", encoding="utf-8") as file:
        file.write(clean + "\n")
    return f"Got it! I will remember: **{clean}**"


def get_all_memories():
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            items = [line.strip() for line in file.readlines() if line.strip() != ""]
        if len(items) == 0:
            return "My memory is empty. Type 'remember ...' to save something!"
        output = "Here is what I remember:\n"
        for i, item in enumerate(items, start=1):
            output += f"  {i}. {item}\n"
        return output.strip()
    except FileNotFoundError:
        return "My memory is empty. Type 'remember ...' to save something!"


def search_memory(question):
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            items = [line.strip() for line in file.readlines() if line.strip() != ""]
    except FileNotFoundError:
        return None

    ignore_words = {
        "what", "is", "my", "the", "a", "an", "who", "when", "where",
        "tell", "me", "about", "do", "you", "remember", "kya", "hai", "mera", "meri", "kab"
    }
    q_words = [w for w in question.split() if w not in ignore_words]
    if len(q_words) == 0:
        return None

    best_match = None
    best_score = 0
    for item in items:
        item_lower = item.lower()
        score = 0
        for w in q_words:
            if w in item_lower:
                score += 1
        if score > best_score:
            best_score = score
            best_match = item

    if best_match is not None and best_score > 0:
        return f"From my memory: **{best_match}**"
    return None


# Send WhatsApp or Email message using browser links
def send_message_helper(command):
    person = None
    for name in contacts:
        if name in command:
            person = name
            break

    if person is None:
        return "Contact not found! Add name in contacts list (e.g. Abdullah, Ahmed, Sister)."

    msg = "Hello!"
    for marker in ["that ", "message ", f"{person} "]:
        if marker in command:
            parts = command.split(marker, 1)
            if parts[1].strip() != "":
                msg = parts[1].strip()
                break

    clean_msg = msg.replace(" ", "%20")

    if "email" in command or "mail" in command:
        email_id = contacts[person]["email"]
        gmail_url = f"https://mail.google.com/mail/?view=cm&fs=1&to={email_id}&su=Message%20from%20EYON&body={clean_msg}"
        return f"Click below to open Gmail for **{person.title()}** with message '{msg}':\n\n[Open Gmail Compose]({gmail_url})"
    else:
        phone_no = contacts[person]["phone"]
        wa_url = f"https://web.whatsapp.com/send?phone={phone_no}&text={clean_msg}"
        return f"Click below to open WhatsApp for **{person.title()}** with message '{msg}':\n\n[Open WhatsApp Web]({wa_url})"


# Live screen countdown timer setup
def setup_countdown_timer(command):
    words = command.split()
    word_numbers = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "fifteen": 15, "twenty": 20, "thirty": 30
    }
    amount = None

    for w in words:
        if w.isdigit():
            amount = int(w)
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


# Greeting based on current hour
def get_greeting(name):
    hour = datetime.datetime.now().hour
    if hour < 12:
        greeting = "Good Morning"
    elif hour < 18:
        greeting = "Good Afternoon"
    else:
        greeting = "Good Evening"
    return f"{greeting}, {name}! Type a command or click the mic below to speak."


# Read saved notes
def get_notes_text():
    try:
        with open(NOTES_FILE, "r", encoding="utf-8") as file:
            notes = [line.strip() for line in file.readlines() if line.strip() != ""]
        if len(notes) == 0:
            return "Your notebook is currently empty."
        output = "Your Saved Notes:\n"
        for index, note in enumerate(notes, start=1):
            output += f"  {index}. {note}\n"
        return output.strip()
    except FileNotFoundError:
        return "You haven't saved any notes yet. Type 'save note' to add one!"


# Read To-Do tasks
def get_tasks_text():
    try:
        with open(TASKS_FILE, "r", encoding="utf-8") as file:
            tasks = [line.strip() for line in file.readlines() if line.strip() != ""]
        if len(tasks) == 0:
            return "Your To-Do list is empty. Type 'add task' to add a task!"
        output = "Your To-Do Tasks:\n"
        for index, task in enumerate(tasks, start=1):
            output += f"  {index}. {task}\n"
        return output.strip()
    except FileNotFoundError:
        return "Your To-Do list is empty. Type 'add task' to add a task!"


# Start quiz from saved study notes
def start_study_quiz():
    try:
        with open(QUIZ_FILE, "r", encoding="utf-8") as file:
            questions = []
            for line in file.readlines():
                if ":" in line:
                    parts = line.split(":", 1)
                    q = parts[0].strip()
                    a = parts[1].strip()
                    if q != "" and a != "":
                        questions.append((q, a))
        if len(questions) == 0:
            return "No study notes found! Click **Add Quiz Notes** in the sidebar first."
        st.session_state.quiz_list = questions
        st.session_state.quiz_index = 0
        st.session_state.quiz_score = 0
        st.session_state.chat_state = "taking_quiz"
        return f"Quiz Started! Total Questions: {len(questions)}\n\n**Q1:** {questions[0][0]}"
    except FileNotFoundError:
        return "No study notes found! Click **Add Quiz Notes** in the sidebar first."


# Help menu text
def get_help_text():
    return (
        "Here is everything I can do:\n"
        "- **Ask Any Question** -> Ask EYON anything (AI-powered answers)\n"
        "- **Upload Image/Screenshot** -> Analyze photos, notes, or errors with AI\n"
        "- **remember [fact] / show memory / clear memory** -> Smart AI memory\n"
        "- **add quiz notes / start quiz** -> Paste paper notes & take a live quiz\n"
        "- **add task / show tasks / done task / clear tasks** -> To-Do task manager\n"
        "- **set timer 10 seconds** -> Live countdown timer on screen\n"
        "- **send whatsapp / email to [name] [message]** -> Quick messaging links\n"
        "- **calculate** -> Math solver (e.g. 10+5 or sqrt 25)\n"
        "- **YouTube / Wikipedia / Google Search**\n"
        "- **save note / show notes / clear notes**\n"
        "- **time / date** -> Check current time and date"
    )


# Basic math calculator
def solve_math(command):
    expr = command.replace("**", " POW ")
    for symbol in ["+", "-", "*", "/"]:
        expr = expr.replace(symbol, f" {symbol} ")
    expr = expr.replace("POW", "**")
    parts = expr.split()

    try:
        if len(parts) == 2 and parts[0] == "sqrt":
            num = float(parts[1])
            if num < 0:
                return "Cannot find square root of a negative number."
            return f"Square root of {num} = {round(math.sqrt(num), 2)}"
        elif len(parts) == 3:
            num1 = float(parts[0])
            op = parts[1]
            num2 = float(parts[2])
            if op == "+":
                return f"Result = {num1 + num2}"
            elif op == "-":
                return f"Result = {num1 - num2}"
            elif op == "*":
                return f"Result = {num1 * num2}"
            elif op == "/":
                if num2 == 0:
                    return "Error! Division by zero is not allowed."
                return f"Result = {round(num1 / num2, 2)}"
            elif op == "**":
                return f"{num1} raised to power {num2} = {math.pow(num1, num2)}"
            else:
                return "Invalid operator. Use +, -, *, /, **, or sqrt."
        else:
            return "Invalid format! Try like: 10 + 5, 10+5, 2**3, or sqrt 25"
    except ValueError:
        return "Invalid numbers! Please enter numbers only."


# Search on YouTube, Wikipedia, or Google
def search_and_open(command):
    words = command.split()
    if words and words[0] in ["search", "open", "play", "show"]:
        words.pop(0)

    filler_words = {
        "mughay", "mujhe", "me", "please", "on", "in", "ma", "mein",
        "par", "pe", "se", "sa", "ki", "ka", "ke", "dikhao", "lagao",
        "chalao", "karo", "youtube", "wikipedia", "google"
    }
    clean_words = [w for w in words if w not in filler_words]
    topic = " ".join(clean_words).strip()
    query = topic.replace(" ", "+")

    if "youtube" in command or command.startswith("play ") or "lagao" in command or "tilawat" in command or "video" in command:
        if topic == "":
            return "Click to open YouTube: [Open YouTube](https://www.youtube.com)"
        url = f"https://www.youtube.com/results?search_query={query}"
        return f"Results for **'{topic}'** on YouTube: [Open YouTube Search]({url})"

    elif "wikipedia" in command:
        if topic == "":
            return "Click to open Wikipedia: [Open Wikipedia](https://www.wikipedia.org)"
        url = f"https://en.wikipedia.org/wiki/Special:Search?search={query}"
        return f"Results for **'{topic}'** on Wikipedia: [Open Wikipedia Search]({url})"

    elif "google" in command or command.startswith("search "):
        if topic == "":
            return "Click to open Google: [Open Google](https://www.google.com)"
        url = f"https://www.google.com/search?q={query}"
        return f"Results for **'{topic}'** on Google: [Open Google Search]({url})"

    for site_name, url in websites.items():
        if site_name in command:
            return f"Click to open {site_name.capitalize()}: [Open {site_name.capitalize()}]({url})"

    return None


# Main reply function
def generate_reply(raw_text, uploaded_image=None):
    command = raw_text.lower().strip().rstrip("?!.")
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

    # Save memory state
    if chat_state == "save_memory":
        st.session_state.chat_state = "normal"
        return save_memory_item(raw_text)

    # Save study notes for quiz
    if chat_state == "save_quiz_notes":
        st.session_state.chat_state = "normal"
        lines = raw_text.strip().split("\n")
        saved_count = 0
        with open(QUIZ_FILE, "w", encoding="utf-8") as file:
            for line in lines:
                if ":" in line:
                    parts = line.split(":", 1)
                    q = parts[0].strip()
                    a = parts[1].strip()
                    if q != "" and a != "":
                        file.write(f"{q} : {a}\n")
                        saved_count += 1
        if saved_count == 0:
            return "No valid lines found! Please paste notes in `Question : Answer` format."
        return f"Saved {saved_count} questions from your notes! Type **'start quiz'** to begin your test."

    # Taking quiz state
    if chat_state == "taking_quiz":
        questions = st.session_state.quiz_list
        idx = st.session_state.quiz_index
        correct_ans = questions[idx][1].lower()
        user_ans = command

        if user_ans != "" and (user_ans in correct_ans or correct_ans in user_ans):
            st.session_state.quiz_score += 1
            feedback = "Correct!"
        else:
            feedback = f"Wrong! Correct answer: **{questions[idx][1]}**"

        idx += 1
        if idx < len(questions):
            st.session_state.quiz_index = idx
            next_q = questions[idx][0]
            return f"{feedback}\n\n**Q{idx + 1}:** {next_q}"
        else:
            st.session_state.chat_state = "normal"
            total = len(questions)
            score = st.session_state.quiz_score
            return f"{feedback}\n\nQuiz Finished! Your Final Score: **{score} / {total}**"

    # Save personal note
    if chat_state == "save_note":
        st.session_state.chat_state = "normal"
        if raw_text.strip() == "":
            return "Empty note cancelled."
        timestamp = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")
        with open(NOTES_FILE, "a", encoding="utf-8") as file:
            file.write(f"[{timestamp}] {raw_text.strip()}\n")
        return "Saved! Your note is safely stored in my memory."

    if chat_state == "clear_notes":
        st.session_state.chat_state = "normal"
        if command == "yes":
            with open(NOTES_FILE, "w", encoding="utf-8") as file:
                file.write("")
            return "All notes have been cleared."
        return "Cancelled. Your notes are safe."

    # Add To-Do task
    if chat_state == "add_task":
        st.session_state.chat_state = "normal"
        if raw_text.strip() == "":
            return "Empty task cancelled."
        with open(TASKS_FILE, "a", encoding="utf-8") as file:
            file.write(f"[ ] {raw_text.strip()}\n")
        return f"Task added: **{raw_text.strip()}**"

    # Mark To-Do task as Done
    if chat_state == "done_task":
        st.session_state.chat_state = "normal"
        if not command.isdigit():
            return "Please enter a valid task number."
        task_num = int(command) - 1
        try:
            with open(TASKS_FILE, "r", encoding="utf-8") as file:
                tasks = [line.strip() for line in file.readlines() if line.strip() != ""]
            if 0 <= task_num < len(tasks):
                tasks[task_num] = tasks[task_num].replace("[ ]", "[Done]", 1)
                with open(TASKS_FILE, "w", encoding="utf-8") as file:
                    for t in tasks:
                        file.write(t + "\n")
                return f"Marked task {task_num + 1} as Done!"
            return "Task number not found."
        except FileNotFoundError:
            return "No tasks found."

    if chat_state == "calc":
        st.session_state.chat_state = "normal"
        return solve_math(command)

    # Smart Image / Screenshot Analyzer check
    image_keywords = [
        "image", "photo", "pic", "picture", "screenshot", "screen",
        "analyze", "explain", "read", "solve", "error", "diagram",
        "tasveer", "samjhao", "parho", "dekho", "what is this"
    ]
    if "analyze image" in command or (uploaded_image is not None and any(w in command for w in image_keywords)):
        return analyze_uploaded_image(uploaded_image, raw_text)

    # Smart Memory commands
    if command.startswith("remember "):
        fact = raw_text.strip()[9:].strip()
        return save_memory_item(fact)
    elif command.startswith("yaad rakho "):
        fact = raw_text.strip()[11:].strip()
        return save_memory_item(fact)
    elif command in ["remember", "save memory", "add memory"]:
        st.session_state.chat_state = "save_memory"
        return "What should I remember? Type or speak it now:"
    elif "show memory" in command or "my memory" in command or "what do you remember" in command:
        return get_all_memories()
    elif "clear memory" in command or "forget everything" in command:
        with open(MEMORY_FILE, "w", encoding="utf-8") as file:
            file.write("")
        return "All saved memories have been cleared."

    # Normal command checks
    if command == "help":
        return get_help_text()
    elif command in ["hi", "hello", "hey", "salam", "assalam o alaikum"]:
        return f"Hello {user_name}! How can I help you today?"
    elif "who are you" in command or "your name" in command:
        return "I am EYON, your Cloud Voice, Vision and Study personal assistant."
    elif "add quiz" in command or "quiz notes" in command or "study notes" in command or "paper notes" in command:
        st.session_state.chat_state = "save_quiz_notes"
        return (
            "Paste your test/paper notes below in **Question : Answer** format (one per line):\n\n"
            "Example:\n"
            "What is Python : Programming language\n"
            "CPU stands for : Central Processing Unit"
        )
    elif "start quiz" in command or "quiz me" in command or "take quiz" in command or "test me" in command:
        return start_study_quiz()
    elif "add task" in command or "new task" in command:
        st.session_state.chat_state = "add_task"
        return "Write or speak the task you want to add to your To-Do list:"
    elif "show task" in command or "my task" in command or "todo" in command or "to-do" in command:
        return get_tasks_text()
    elif "done task" in command or "complete task" in command:
        st.session_state.chat_state = "done_task"
        return get_tasks_text() + "\n\nType the **task number** to mark as Done:"
    elif "clear task" in command or "delete task" in command:
        with open(TASKS_FILE, "w", encoding="utf-8") as file:
            file.write("")
        return "All To-Do tasks have been cleared."
    elif "timer" in command:
        return setup_countdown_timer(command)
    elif "whatsapp" in command or "email" in command or "message" in command:
        return send_message_helper(command)
    elif "time" in command:
        return f"The current time is {datetime.datetime.now().strftime('%I:%M %p')}."
    elif "date" in command or "day" in command or "today" in command:
        return f"Today is {datetime.datetime.now().strftime('%A, %d %B %Y')}."
    elif "calculate" in command or "calculator" in command or "math" in command:
        st.session_state.chat_state = "calc"
        return "Enter calculation, for example 12 + 8 or sqrt 64:"
    elif any(word in command for word in ["youtube", "wikipedia", "google", "search", "open", "play", "lagao", "tilawat", "video"]):
        web_reply = search_and_open(command)
        if web_reply:
            return web_reply
    elif "save note" in command or "add note" in command:
        st.session_state.chat_state = "save_note"
        return "Write or speak the note you want to save:"
    elif "show note" in command or "read note" in command or "my note" in command:
        return get_notes_text()
    elif "clear note" in command or "delete note" in command:
        st.session_state.chat_state = "clear_notes"
        return "Are you sure you want to delete all notes? Type yes or no."

    if command in knowledge_base:
        return knowledge_base[command]
    for question, answer in knowledge_base.items():
        if question in command:
            return answer

    # Search Smart Memory before asking general AI
    mem_reply = search_memory(command)
    if mem_reply:
        return mem_reply

    return ask_ai_brain(raw_text)


# Streamlit web interface
st.title("EYON - Personal AI Assistant")
st.caption("Cloud Voice, Vision & Study Assistant | Created by Muhammad Abdullah Razzaq")

quick_command = None

# Sidebar controls and quick buttons
with st.sidebar:
    st.header("Controls")
    voice_enabled = st.toggle("Voice Reply ON", value=True)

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

    st.divider()
    st.subheader("Smart Memory")
    if st.button("Save Memory", use_container_width=True):
        quick_command = "save memory"
    if st.button("Show Memory", use_container_width=True):
        quick_command = "show memory"

    st.divider()
    st.subheader("Study & Tasks")
    if st.button("Add Quiz Notes", use_container_width=True):
        quick_command = "add quiz notes"
    if st.button("Start Quiz", use_container_width=True):
        quick_command = "start quiz"
    if st.button("Add Task", use_container_width=True):
        quick_command = "add task"
    if st.button("My Tasks", use_container_width=True):
        quick_command = "show tasks"

    st.divider()
    st.subheader("Quick Actions")
    if st.button("Current Time", use_container_width=True):
        quick_command = "time"
    if st.button("Timer (10s)", use_container_width=True):
        quick_command = "set timer 10 seconds"
    if st.button("Calculator", use_container_width=True):
        quick_command = "calculate"
    if st.button("My Notes", use_container_width=True):
        quick_command = "show notes"
    if st.button("All Commands", use_container_width=True):
        quick_command = "help"

# Show chat messages
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Play cloud voice reply in browser
if st.session_state.last_reply_audio is not None:
    st.audio(st.session_state.last_reply_audio, format="audio/mp3", autoplay=True)
    st.session_state.last_reply_audio = None

# Run live countdown timer on screen if triggered
if st.session_state.timer_seconds > 0:
    secs = st.session_state.timer_seconds
    st.session_state.timer_seconds = 0
    timer_box = st.empty()
    for i in range(secs, 0, -1):
        timer_box.info(f"Time Remaining: {i} seconds")
        time.sleep(1)
    timer_box.success("Time's Up!")
    st.balloons()

# Voice input widget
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

# Text chat input box
typed_prompt = st.chat_input("Ask EYON anything...")

# Pick whichever input the user gave
final_input = typed_prompt or spoken_prompt or quick_command

if final_input:
    st.session_state.messages.append({"role": "user", "content": final_input})
    reply = generate_reply(final_input, uploaded_image)
    st.session_state.messages.append({"role": "assistant", "content": reply})
    st.session_state.last_reply_audio = make_voice_audio(reply, voice_enabled)
    st.rerun()