# Voice Assistant â free, local, no accounts, no API keys

Talk to an AI out loud, and it talks back. Everything runs on your own PC:
mic â **faster-whisper** (listens) â **Ollama** (thinks) â **Piper** (speaks).
No credits, no subscriptions, no data sent anywhere. Unlimited talking.

## System requirements

- Windows PC with a microphone and speakers
- About 1.5â2 GB of RAM while Ollama is running the `llama3.2:1b` model
- Ollama unloads the model after about 5 minutes idle, freeing the RAM; quit Ollama completely from the system tray icon to free it sooner

## Privacy

Everything runs on your own PC — no accounts, no API keys, no credits, and no audio or text is sent anywhere. Faster-whisper, Ollama and Piper all run locally, and the voice files live in `voices/` on your PC.

## Setup (once, on your Windows PC)

**1. Install Ollama** (the local AI brain)
- Download it from https://ollama.com/download, install, then in a terminal run:
  ```
  ollama pull llama3.2:1b
  ```
  That downloads a small, fast AI model (~1.3 GB, one time). Ollama keeps
  running in the background after that (look for its icon in the system
  tray on Windows); you can close the terminal.

**2. Install Python packages**
- In the project folder:
  ```
  pip install -r requirements.txt
  ```
  First run also downloads the tiny speech model (~75 MB, one time).

**3. Download the voice**
- Make a folder called `voices` inside the project folder.
- Download these two files into it (right-click â Save link as):
  - https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx
  - https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json
- Other free voices live in the same place if you want a different one â
  change `VOICE_PATH` at the top of `voice_assistant.py` to match.

**4. Run it**
```
python voice_assistant.py
```
Speak when it says "Listening...", pause, and it answers out loud.
Say "goodbye", "bye", "stop", "exit" or "quit" (or press Ctrl+C) to stop.

## Test the brain without a mic

```
python voice_assistant.py --text
```
Type your messages instead of talking. The replies print on screen.
Useful for checking that Ollama works before sorting out the microphone.

## Make it yours

At the top of `voice_assistant.py`:
- `ASSISTANT_NAME` â what it calls itself (default "Nova").
- `MODEL` â the Ollama model. `llama3.2:1b` is small and fast; if your PC
  handles it, try `qwen2.5:3b` for smarter answers
  (`ollama pull qwen2.5:3b` first).
- `SYSTEM_PROMPT` â its personality and how long its answers are.

## Troubleshooting

- **"Could not reach Ollama"** â Ollama isn't running. Run
  `ollama pull llama3.2:1b` again (it starts the server), then retry.
- **"Voice file not found"** â the two voice files aren't in `voices/`.
  Check the names match exactly, ending in `.onnx` and `.onnx.json`.
- **It hears nothing** â check the mic is the default input device in
  Windows Settings â Sound, and that no other app is using it.
- **Slow first answer** â the first run downloads models and loads them;
  after that, replies take a couple of seconds on CPU.

## How it works

1. `listen()` records from the mic until 1.2 seconds of silence.
2. `transcribe()` turns the recording into text with faster-whisper.
3. `ask_ollama()` sends the text (plus the last few messages for context)
   to the local Ollama model, which writes a short reply.
4. `speak()` turns the reply into speech with Piper and plays it.
5. The loop repeats until you say one of the exit words above.
