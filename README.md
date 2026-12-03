# Once Upon a Pi – The Storyteller Dog

An interactive storytelling robot dog built on the **SunFounder PiDog V2**.
The dog asks the audience what story they want to hear, invents the story in real time with a large language model (**Claude Haiku 5.5**), acts out every sentence with its body, and lets the audience decide what happens next by voice.

**Course:** ITAI 2374 – Robotics Systems and Applications (Final Project)
**Team:** Luiz Paludo, Nichelle Graf, Alexia Chavez

---

## Problem

Most robot toys repeat the same pre-programmed tricks, so children lose interest quickly. We wanted to find out whether a small, low-cost robot dog could become an **interactive storyteller**: one that makes up a new story every time, acts it out with its body, and lets the audience decide what happens next.

## What it does

1. The dog greets the audience and asks: *"What kind of story would you like to hear today?"*
2. It listens to the answer (speech-to-text).
3. Scene 1 opens by describing the story world: what the dog **sees**, **smells** and **hears**.
4. Every sentence comes with a matching movement (walk, trot, sniff, tilt head, sit, bark, howl…).
5. At the end of each scene, the dog asks a two-option question (for example *"the cave or the castle?"*) and listens for the answer.
6. Each story has one **music moment**: the dog plays a song and dances for 5 seconds.
7. After 5 scenes, the story ends happily and the dog sits and wags its tail.

## System architecture

```
 Microphone ──► EARS: Vosk (speech-to-text, offline on the Pi)
                    │ text
                    ▼
              BRAIN: Claude Haiku 5.5 (Anthropic API)
                    │ JSON: steps[{say, action}], question, options
          ┌─────────┴─────────┐
          ▼                   ▼
 MOUTH: Piper TTS       BODY: PiDog servos
 (voice, offline)       (action name → movement)
          │                   │
          └──── speaker ──────┘  + 5 s dance song generated in Python
```

## Hardware

| Part | Role |
|---|---|
| SunFounder PiDog V2 + Raspberry Pi | Runs the Python program |
| Robot HAT V5 | Drives servos, speaker and sensors |
| 12 servos | 8 legs, 3 head (yaw, roll, pitch), 1 tail |
| Microphone | Hears the topic and the audience's choices |
| Speaker | Dog's voice and dance music |
| Battery + Wi-Fi | Untethered operation; Wi-Fi reaches the LLM API |

## Files

| File | Description |
|---|---|
| `story_dog.py` | Main program |
| `secret_example.py` | Template for your API key (copy to `secret.py`) |
| `requirements.txt` | Software requirements |
| `.gitignore` | Keeps `secret.py` and other private files out of Git |

## Setup

1. Assemble and calibrate the PiDog, and install SunFounder's software (`robot-hat`, `vilib`, `pidog`) following the official PiDog documentation. Make sure the speaker and microphone work (`sudo bash i2samp.sh` in the `pidog` folder if audio does not work).
2. Copy `story_dog.py` to the PiDog, into `~/pidog/examples`.
3. Create your key file next to it:
   ```bash
   cd ~/pidog/examples
   cp secret_example.py secret.py
   nano secret.py      # paste your Anthropic API key
   ```
4. Run:
   ```bash
   sudo python3 story_dog.py
   ```
   Or give a topic directly:
   ```bash
   sudo python3 story_dog.py "a dog who becomes a waiter in a restaurant"
   ```

The first run downloads the Piper voice model and the Vosk speech model (needs internet).

## Configuration

At the top of `story_dog.py`:

| Setting | Default | Meaning |
|---|---|---|
| `MODEL` | `claude-haiku-5-5` | LLM used to write the story |
| `TOTAL_SCENES` | `5` | Number of scenes per story |
| Dance length | 5 s | In `dance()` (`time.time() - start > 5`) |

## How it works (short)

- **Prompting:** a system prompt defines the rules: first person, friendly for all ages, 5 scenes, short sentences (≤ 12 words), one action per sentence from an allowed list, a different two-option question each scene, one music moment, and JSON-only replies.
- **Memory:** the full conversation is sent on every call, so the story stays connected.
- **Listening:** Vosk transcribes the answer; the program looks for either option's keywords in what it heard. If nothing is heard, the answer can be typed.
- **Movement:** each action name maps to a PiDog command. Moves start, then the dog speaks while moving, and the head returns to center afterward. Turns and backward steps are 1 step; running uses the fast `trot` gait.
- **Music:** an 8-second tune (sine waves + drum beat) is synthesized in Python and played with `aplay` while the dog dances.
- **Robustness:** up to 4000 output tokens per reply (the model may think before answering), automatic retry on an empty reply, and safe fallbacks if any move, voice or listening step fails.

## Safety notes

- **Never commit `secret.py`** or any API key. `.gitignore` already excludes it. If a key is ever exposed, delete it in the Anthropic Console and create a new one.
- Run the robot on the floor with space around it; it walks and turns during stories.
- Stories are generated by AI. The prompt keeps them friendly for all ages, but an adult should supervise demos with children.

## Results

- The PiDog runs a complete interactive story from start to finish: topic by voice → 5 scenes, each spoken and acted out → audience choices by voice → one music-and-dance moment → ending.
- Each scene combines speech (Piper TTS) with servo actions (walk, trot, sniff, head tilt, sit, bark, howl and more).
- The LLM returns structured JSON (steps, question, options), so the code always knows what to say and which action to run.

## Data notes

This project does **not** use a dataset. All story text is generated live by the LLM. The offline Vosk speech model and the Piper voice are downloaded automatically on the first run (internet needed once). No audio or personal data is stored by the program.

## What I learned

- How to connect an LLM to real hardware: turning free text into **structured JSON** that a robot can act on safely.
- Why conversation history matters: sending the full story each time keeps the plot consistent.
- Practical robotics problems: servo timing, audio drivers on the Robot HAT, noisy microphones and battery life.
- Designing for children: short sentences, simple choices and adult supervision during demos.

## Known limitations

- Speech recognition can mishear words in noisy rooms (the keyword match and typing backup help).
- Bluetooth speakers were not supported in our setup (audio routing under `sudo`), so the built-in speaker is used.
- Requires internet for the LLM.

## Next steps

- Run speech-to-text and a small LLM fully offline on the Pi, so no internet is needed.
- Use the PiDog camera to react to the audience (for example, wag the tail when someone smiles).
- Save favorite stories so children can replay them.
- Add more languages (Portuguese and Spanish).

## Credits

- SunFounder PiDog platform and Python libraries
- Anthropic Claude Haiku 5.5 (story generation)
- Vosk (speech-to-text) and Piper (text-to-speech), used through SunFounder's voice assistant modules
