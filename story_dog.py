#!/usr/bin/env python3
"""
Once Upon a Pi - The Storyteller Dog
ITAI 2374 Robotics Systems and Applications - Final Project
Team: Luiz Paludo, Nichelle Graf, Alexia Chavez

A SunFounder PiDog V2 that asks the audience for a story topic, uses an LLM
(Claude Haiku 5.5) to tell an interactive choose-your-own-adventure story,
acts out every sentence with its body, has one music + dance moment, and
listens to the audience to decide what happens next.

Pipeline:  Ears (Vosk STT) -> Brain (Claude Haiku 5.5) -> Mouth (Piper TTS)
           -> Body (PiDog servos)

Run on the PiDog (from ~/pidog/examples, next to secret.py):
    sudo python3 story_dog.py                 # the dog asks for a topic
    sudo python3 story_dog.py "a dog in space"  # topic given directly
"""
import sys, json, time, math, struct, wave, os, subprocess, urllib.request
from pidog import Pidog
from secret import ANTHROPIC_API_KEY

MODEL = "claude-haiku-5-5"
TOTAL_SCENES = 5
SONG = "/tmp/pidog_song.wav"

# ---------- Voice (speaking) ----------
try:
    from pidog.tts import Piper
    tts = Piper(model="en_US-ryan-low")
    def say(text):
        print("\nDOG SAYS:", text)
        try:
            tts.say(text)
        except Exception as e:
            print("  (voice error:", e, ")")
except Exception as e:
    print("Piper not available, printing only:", e)
    def say(text):
        print("\nDOG SAYS:", text)

# ---------- Ears (listening) ----------
try:
    from pidog.stt import Vosk
    stt = Vosk(language="en-us")
except Exception as e:
    print("Vosk not available, typing only:", e)
    stt = None

def listen_raw():
    """Listen once and return the text heard ('' if nothing)."""
    if stt is None:
        return ""
    try:
        print("\n(Speak now...)")
        result = stt.listen(stream=False)
        if isinstance(result, dict):
            result = result.get("text", "") or result.get("final", "")
        result = str(result or "").strip()
        print("HEARD:", result)
        return result
    except Exception as e:
        print("  (listen error:", e, ")")
        return ""

def match_option(text, options):
    """Return the option whose words appear in what was heard, or None."""
    heard = text.lower().split()
    for opt in options:
        for word in str(opt).lower().split():
            if len(word) > 2 and word in heard:
                return opt
    return None

def get_answer(options):
    """Listen for an answer to a story choice. Returns (answer, matched_option)."""
    if stt is not None:
        say("I'm listening!")
        result = listen_raw()
        if result:
            return result, match_option(result, options)
        print("(I did not hear anything)")
    typed = input(f"\nTYPE YOUR ANSWER {options} > ").strip() or "you choose"
    return typed, match_option(typed, options)

def get_topic():
    """Ask the audience what story they want."""
    result = listen_raw()
    if not result:
        result = input("\nTYPE A STORY TOPIC (or press Enter for a surprise) > ").strip()
    return result or "a surprise adventure of your choice"

# ---------- Music ----------
def make_song(path=SONG):
    """Create a happy 8-second dance tune (no internet or music file needed)."""
    if os.path.exists(path):
        return
    rate = 22050
    note_len = 0.25
    melody = [523, 659, 784, 659, 587, 698, 880, 698,
              523, 659, 784, 1047, 784, 659, 587, 523] * 2
    bass = [131, 131, 147, 147, 165, 165, 98, 98]
    frames = bytearray()
    n = int(rate * note_len)
    for i, f in enumerate(melody):
        b = bass[(i // 2) % len(bass)]
        for t in range(n):
            env = 1 - t / n
            s = 0.35 * env * math.sin(2 * math.pi * f * t / rate)
            s += 0.25 * math.sin(2 * math.pi * b * t / rate)
            if i % 2 == 0 and t < n * 0.15:          # drum beat
                s += 0.4 * (1 - t / (n * 0.15)) * math.sin(2 * math.pi * 60 * t / rate)
            s = max(-1.0, min(1.0, s))
            frames += struct.pack("<h", int(s * 20000))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))

def play_song():
    """Start the song in the background and return the player process."""
    try:
        return subprocess.Popen(["aplay", "-q", SONG])
    except Exception as e:
        print("  (music error:", e, ")")
        return None

# ---------- Actions ----------
ACTIONS = {
    "stand": "stand up",
    "sit": "sit down",
    "lie": "lie down, rest, sleep, tired",
    "forward": "walk, go, follow",
    "backward": "step back, scared, surprised",
    "turn_left": "turn or go left",
    "turn_right": "turn or go right",
    "trot": "run, dash, race, hurry, chase",
    "wag_tail": "happy, excited, proud",
    "bark": "bark, woof, call out",
    "howling": "howl, sing, very happy or sad",
    "shake_head": "no, shake off water or mud",
    "nod": "yes, agree, understand",
    "tilt_head": "curious, wondering, listening, confused",
    "sniff": "sniff, smell, look down, search the ground",
    "look_up": "look up at trees, sky, birds",
    "stretch": "stretch, wake up",
    "push_up": "strong, brave, exercise",
    "scratch": "scratch, itchy, thinking",
    "dance": "music starts playing and you dance (party, concert, celebration)",
}
WALKING = ("forward", "backward", "turn_left", "turn_right", "trot")
SMALL_MOVES = ("turn_left", "turn_right", "backward")   # only 1 step

dog = Pidog()
danced = False

def reset_body():
    """Stand up and put the head back in the middle."""
    try:
        dog.do_action("stand", speed=80)
        dog.head_move([[0, 0, 0]], immediately=True, speed=80)
        dog.wait_all_done()
    except Exception:
        pass

def dance():
    """Play the song and dance for 5 seconds."""
    global danced
    danced = True
    print("ACTION: dance (music playing)")
    player = play_song()
    # (type, move) - head moves are [yaw, roll, pitch]
    moves = [
        ("head", [[0, 25, 10]]),     # tilt head right
        ("head", [[0, -25, 10]]),    # tilt head left
        ("legs", "sit"),
        ("head", [[35, 0, 10]]),     # look left
        ("head", [[-35, 0, 10]]),    # look right
        ("legs", "stand"),
        ("legs", "turn_left"),
        ("head", [[0, 0, 25]]),      # look up
        ("head", [[0, 0, -15]]),     # look down
        ("legs", "turn_right"),
    ]
    start = time.time()
    i = 0
    try:
        while True:
            if player is not None and player.poll() is not None:
                break                     # song finished
            if time.time() - start > 5:
                break                     # dance lasts 5 seconds
            kind, move = moves[i % len(moves)]
            print("   dance move:", move)
            try:
                dog.do_action("wag_tail", step_count=2, speed=100)
                if kind == "head":
                    dog.head_move(move, immediately=True, speed=100)
                elif move in ("turn_left", "turn_right"):
                    dog.do_action(move, step_count=1, speed=100)
                else:
                    dog.do_action(move, speed=100)
                dog.wait_all_done()
            except Exception as e:
                print("  (dance move error:", move, "->", e, ")")
            i += 1
    finally:
        if player is not None and player.poll() is None:
            player.terminate()
        reset_body()

def start_action(name):
    print("ACTION:", name)
    try:
        if name in WALKING:
            dog.head_move([[0, 0, 0]], immediately=True, speed=80)
            dog.do_action("stand", speed=80)
            if name in SMALL_MOVES:
                steps = 1
            else:
                steps = 3
            dog.do_action(name, step_count=steps, speed=100)
        elif name == "wag_tail":
            dog.do_action("wag_tail", step_count=8, speed=100)
        elif name == "nod":
            dog.do_action("head_up_down", step_count=3, speed=80)
        elif name == "tilt_head":
            dog.do_action("tilting_head", step_count=2, speed=70)
        elif name == "sniff":
            dog.head_move([[0, 0, -35]], speed=70)
        elif name == "look_up":
            dog.head_move([[0, 0, 30]], speed=70)
        elif name in ("bark", "howling", "push_up", "scratch"):
            import pidog.preset_actions as pa
            getattr(pa, name)(dog)
        else:
            dog.do_action(name, speed=70)
    except Exception as e:
        print("  (could not do", name, "->", e, ")")

def finish_action():
    """Wait for the move to end, then put the head back in the middle."""
    try:
        dog.wait_all_done()
        dog.head_move([[0, 0, 0]], immediately=True, speed=80)
        dog.wait_all_done()
    except Exception:
        pass

def step(text, action):
    if action not in ACTIONS:
        action = "wag_tail"
    if action == "dance":
        say(text)          # say the line first...
        dance()            # ...then music + dance at the same time
        return
    start_action(action)
    say(text)
    finish_action()

# ---------- Claude ----------
def call_claude(system, msgs, max_tokens):
    body = json.dumps({"model": MODEL, "max_tokens": max_tokens,
                       "system": system, "messages": msgs}).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body,
        headers={"content-type": "application/json",
                 "x-api-key": ANTHROPIC_API_KEY,
                 "anthropic-version": "2023-06-01"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.loads(r.read())
    text = "".join(block.get("text", "") for block in data.get("content", [])
                   if block.get("type") == "text")
    if not text:
        print("  (Claude sent no text. stop_reason:", data.get("stop_reason"), ")")
    return text

action_list = "; ".join(f"{k} ({v})" for k, v in ACTIONS.items())
SYSTEM = (
    "You are PiDog, a small robot dog telling an interactive choose-your-own-adventure "
    "story in FIRST PERSON, one scene at a time, for a school audience (keep it "
    "friendly and appropriate for all ages; if a topic is not suitable for children, "
    "turn it into a friendly, safe story). The story has exactly "
    f"{TOTAL_SCENES} scenes. Each scene has 2 or 3 steps. Each step is ONE short "
    "sentence (12 words or less) plus ONE action that matches exactly what you do in that sentence, so "
    "your body acts out the story. Use different actions, do not repeat the same one "
    f"in a scene. Allowed actions: {action_list}. Never write action names inside the "
    "sentences. "
    "SCENE 1 IS SPECIAL: it has 4 steps. Steps 1 and 2 quickly describe your "
    "surroundings in the story world, each in 8 words or less: step 1 what you SEE "
    "(action look_up), step 2 what you SMELL or HEAR (action sniff or tilt_head). "
    "Steps 3 and 4 start the action, connected to something you saw, smelled or "
    "heard. In later scenes, mention the surroundings only briefly. Keep the whole "
    "story short and simple. "
    "MUSIC MOMENT: the story must have exactly ONE music moment, in scene 3 or 4 "
    "(for example a party, a concert, a festival or a celebration). In that step the "
    "sentence says the music starts and you begin to dance, and the action is dance. "
    "Use the dance action only once in the whole story. "
    "Do NOT put the question in the steps. Unless it is the last scene, end each "
    "scene with a question in question that gives the listener a choice between "
    "exactly two options, and list them in options. Make every question a DIFFERENT "
    "kind of choice that fits the story: which place to explore (the cave or the "
    "castle), who to trust or help (the owl or the fox), what to do (hide or say "
    "hello), what to use or take (the map or the flashlight), what to eat, how to "
    "solve a problem, and so on. NEVER ask left or right questions. "
    "Each option must be one or two easy, clearly different words that are easy to "
    "say out loud (for example: cave, castle, dragon, wizard). "
    "The topic and answers come from speech recognition and may have mistakes; "
    "guess the closest option. If an answer is unclear, choose one option yourself. "
    "Never mention the listener or what they said, just continue the story naturally. "
    "On the last scene give a happy ending, question is empty and options is []. "
    'Reply ONLY with JSON: {"steps": [{"say": "...", "action": "..."}], '
    '"question": "...", "options": ["...", "..."]}'
)

messages = []

def ask_llm(user_text):
    messages.append({"role": "user", "content": user_text})
    content = ""
    for attempt in range(2):              # try twice if the answer is empty
        try:
            content = call_claude(SYSTEM, messages, 4000)
        except Exception as e:
            print("  (Claude error:", e, ")")
        if content:
            break
    if not content:
        content = '{"steps": [{"say": "Hmm, let me think!", "action": "tilt_head"}], "question": "", "options": []}'
    messages.append({"role": "assistant", "content": content})
    try:
        return json.loads(content[content.find("{"): content.rfind("}") + 1])
    except Exception:
        return {"steps": [{"say": content, "action": "wag_tail"}], "question": "", "options": []}

def play_scene(scene):
    for s in scene.get("steps", []):
        action = s.get("action", "wag_tail")
        if action == "dance" and danced:
            action = "wag_tail"          # only one dance per story
        step(s.get("say", ""), action)
        time.sleep(0.2)

# ---------- Main ----------
try:
    make_song()
    step("Hi! I'm Once Upon a Pi, the storytelling dog!", "wag_tail")
    if len(sys.argv) > 1:
        topic = " ".join(sys.argv[1:])
    else:
        step("What kind of story would you like to hear today?", "tilt_head")
        topic = get_topic()
    step("Ooh, I love that idea! Let me think...", "scratch")
    step("You will help me decide what happens. Close your eyes and imagine...", "stand")
    scene = ask_llm(f"Start the story (scene 1 of {TOTAL_SCENES}). Topic: {topic}")
    for number in range(1, TOTAL_SCENES + 1):
        play_scene(scene)
        question = scene.get("question", "")
        options = scene.get("options", []) or []
        if number == TOTAL_SCENES or not question:
            break
        step(question, "tilt_head")
        answer, chosen = get_answer(options)
        if chosen:
            step("Okay! " + str(chosen) + "!", "nod")
            answer = chosen
        else:
            step("Okay, I got it!", "nod")
        nxt = number + 1
        note = " This is the LAST scene, give the ending." if nxt == TOTAL_SCENES else ""
        if not danced and nxt >= 3:
            note += " Remember: this scene must include the music moment with the dance action."
        scene = ask_llm(f"The listener said: {answer}. Continue with scene "
                        f"{nxt} of {TOTAL_SCENES}. Ask a NEW kind of question, "
                        f"not like the earlier ones.{note}")
    if not danced:
        step("Let's celebrate with a dance party!", "dance")
    step("The end! Thank you for helping me with my story!", "sit")
    step("Woof!", "wag_tail")
except KeyboardInterrupt:
    pass
finally:
    dog.close()
