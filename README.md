# Local Voice Assistant

[Python entry point](voice_assistant.py) · [Dependencies](requirements.txt)

A local speech-to-text, language-model and text-to-speech pipeline. Model and voice downloads require internet access during setup; operation is intended to use local models.

Talk to an AI out loud, and it talks back. Everything runs on your own PC:
mic → **faster-whisper** (listens) → **Ollama** (thinks) → **Piper** (speaks).
No paid API is required for the documented local configuration.

## System requirements

- Windows PC with a microphone and speakers
- The project estimates about 1.5–2 GB of RAM while Ollama is running the `llama3.2:1b` model
- Ollama unloads the model after about 5 minutes idle, freeing the RAM; quit Ollama completely from the system tray icon to free it sooner

## Privacy

The default configuration is intended to process audio and text on your own PC; model downloads require network access. Faster-whisper, Ollama and Piper all run locally, and the voice files live in `voices/` on your PC.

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
- Download these two files into it (right-click → Save link as):
  - https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx
  - https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json
- Other free voices live in the same place if you want a different one —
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
- `ASSISTANT_NAME` — what it calls itself (default "Nova").
- `MODEL` — the Ollama model. `llama3.2:1b` is small and fast; if your PC
  handles it, try `qwen2.5:3b` for smarter answers
  (`ollama pull qwen2.5:3b` first).
- `SYSTEM_PROMPT` — its personality and how long its answers are.

## Troubleshooting

- **"Could not reach Ollama"** — Ollama isn't running. Run
  `ollama pull llama3.2:1b` again (it starts the server), then retry.
- **"Voice file not found"** — the two voice files aren't in `voices/`.
  Check the names match exactly, ending in `.onnx` and `.onnx.json`.
- **It hears nothing** — check the mic is the default input device in
  Windows Settings → Sound, and that no other app is using it.
- **Slow first answer** — the first run downloads models and loads them;
  after that, replies take a couple of seconds on CPU.

## How it works

1. `listen()` records from the mic until 1.2 seconds of silence.
2. `transcribe()` turns the recording into text with faster-whisper.
3. `ask_ollama()` sends the text (plus the last few messages for context)
   to the local Ollama model, which writes a short reply.
4. `speak()` turns the reply into speech with Piper and plays it.
5. The loop repeats until you say one of the exit words above.

## Files

- `voice_assistant.py` — the whole assistant: listen, transcribe, ask Ollama, speak.
- `requirements.txt` — Python packages to install.
- `voices/` — the Piper voice files (`.onnx` + `.onnx.json`), downloaded in Setup step 3.


## Change the voice

Other free Piper voices are available at the same Hugging Face location as in Setup step 3 (https://huggingface.co/rhasspy/piper-voices). Download the `.onnx` and `.onnx.json` files for the voice you want into the `voices/` folder, then change `VOICE_PATH` at the top of `voice_assistant.py` to match the new file.


## How the mic listening works

When Nova is listening, it records from your default microphone in short chunks and watches how loud each chunk is:

- It stops about 1.2 seconds after you go quiet -- that pause is how it knows you finished speaking.
- It listens for up to 30 seconds at a time, then transcribes what it heard.
- If it only hears background noise and no speech, it ignores that round and keeps listening instead of bothering the model.
- It records in mono at 16,000 samples per second.

While it listens it prints `Listening... (speak, then pause)`, and after transcribing it prints what it heard as `You: ...`.

## How to change the Ollama model

Nova uses the model named in the `MODEL` setting at the top of `voice_assistant.py` (it starts out as `llama3.2:1b`). To use a different one:

1. Download the model first: `ollama pull <model name>` -- for example `ollama pull qwen2.5:3b`.
2. Open `voice_assistant.py` and change the `MODEL = "..."` line to that model's name.
3. Start the assistant again. It will use the new model from then on.

If the model you named has not been downloaded, the assistant prints a message telling you to download it with `ollama pull <model name>` and then stops when you first ask it something -- so download it first and retry.

## Troubleshooting: Ollama is not running

If the assistant cannot reach Ollama, it prints:

```text
Could not reach Ollama. Is it running?
```

and then stops. To fix it:

1. Run `ollama pull llama3.2:1b` in a terminal. That command also starts the Ollama server if it is not running.
2. Start the assistant again.

If instead it says `Ollama doesn't have the model '...'`, the server is running but that model has not been downloaded yet -- run `ollama pull <model name>` (with the name from the message) and try again.

## Troubleshooting: Piper voice not found

If the voice file is missing, the assistant prints:

```text
Voice file not found: voices/en_US-lessac-medium.onnx
```

and then stops. To fix it:

- Download the voice as described in Setup above: the `.onnx` file and its matching `.onnx.json` file both go in the `voices/` folder. Both files are needed.
- Or, if you only want to test the brain without any voice, run with `python voice_assistant.py --text` instead -- in text mode the voice file is not needed at all.

## How replies are kept short

Replies are spoken out loud, so the assistant is set up to answer briefly:

- Its instructions (the system prompt in `voice_assistant.py`) tell it to answer in 1 or 2 short sentences only, and never to use markdown, lists, bullet points, or symbols.
- Each reply is capped at about 120 tokens, so it cannot ramble on.
- If a reply is cut off mid-sentence, the assistant trims it back to the last complete sentence instead of speaking a half-finished line.
- If it does not know something, its instructions tell it to say so in one line.
