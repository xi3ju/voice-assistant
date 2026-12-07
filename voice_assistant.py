"""Local voice assistant — 100% free, no accounts, no API keys, no credits.

How it works (everything runs on your own PC):
    🎤  mic  →  faster-whisper (listens, turns speech into text)
    🧠  text →  Ollama (a small AI model running locally, thinks of a reply)
    🔊  reply → Piper (turns the reply into speech, plays it out loud)

Setup (once, on your Windows PC — see README.md for the full steps):
    1. Install Ollama from https://ollama.com/download, then run:
           ollama pull llama3.2:1b
    2. pip install -r requirements.txt
    3. Download the voice (see README.md) into the voices/ folder.
    4. python voice_assistant.py

Text-only test mode (no mic or speakers needed):
    python voice_assistant.py --text
"""

import argparse
import queue
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd

# ---------------------------------------------------------------------------
# Settings — change these to make it yours
# ---------------------------------------------------------------------------
ASSISTANT_NAME = "Nova"          # what it calls itself
MODEL = "llama3.2:1b"            # the Ollama model (small + fast on CPU)
VOICE_PATH = Path(__file__).parent / "voices" / "en_US-lessac-medium.onnx"
SAMPLE_RATE = 16000              # Whisper wants 16 kHz mono audio
SILENCE_SECONDS = 1.2            # stop listening after this much silence
MAX_LISTEN_SECONDS = 30          # give up listening after this long
EXIT_WORDS = {"goodbye", "bye", "stop", "exit", "quit"}

SYSTEM_PROMPT = (
    f"You are {ASSISTANT_NAME}, a friendly voice assistant. "
    "Answer in 1 or 2 short sentences only — your answers are spoken out loud, "
    "so never use markdown, lists, bullet points, or symbols. "
    "Be warm, direct, and plain. If you don't know something, say so in one line."
)


# ---------------------------------------------------------------------------
# 1. Listening — record from the mic until the user stops talking
# ---------------------------------------------------------------------------
def listen() -> np.ndarray | None:
    """Record until ~1.2s of silence, then return the audio (16 kHz, mono).

    Returns None when nothing was actually said (just background noise).
    """
    chunks: queue.Queue[np.ndarray] = queue.Queue()

    def callback(indata, frames, time_info, status):
        chunks.put(indata.copy())

    print("🎤  Listening... (speak, then pause)")
    audio_parts: list[np.ndarray] = []
    heard_speech = False
    silence_started: float | None = None
    started = time.time()

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                        dtype="float32", callback=callback):
        while time.time() - started < MAX_LISTEN_SECONDS:
            try:
                chunk = chunks.get(timeout=0.1)
            except queue.Empty:
                continue
            audio_parts.append(chunk)
            # Loudness of this chunk (0.0 = silent). Normal speech is ~0.02+.
            loudness = float(np.sqrt(np.mean(chunk ** 2)))
            if loudness > 0.01:
                heard_speech = True
                silence_started = None
            elif heard_speech:
                if silence_started is None:
                    silence_started = time.time()
                elif time.time() - silence_started >= SILENCE_SECONDS:
                    break  # user finished speaking

    if not audio_parts or not heard_speech:
        return None
    return np.concatenate(audio_parts).flatten()


# ---------------------------------------------------------------------------
# 2. Understanding — speech to text, on your PC
# ---------------------------------------------------------------------------
def transcribe(audio: np.ndarray, model) -> str:
    """Turn recorded audio into text using faster-whisper (tiny model)."""
    segments, _ = model.transcribe(audio, beam_size=1, language="en",
                                   vad_filter=True)
    return " ".join(seg.text for seg in segments).strip()


def _trim_to_sentence(text: str) -> str:
    """If a reply was cut off mid-sentence by the token cap, keep only
    complete sentences so the spoken answer doesn't end halfway through.
    If the text already ends cleanly, or has no earlier sentence end,
    return it unchanged."""
    if text and text[-1] not in ".!?":
        cut = max(text.rfind(". "), text.rfind("! "), text.rfind("? "))
        if cut >= 10:  # keep at least a short sentence; ignores "Dr. " etc.
            return text[: cut + 1].strip()
    return text


# ---------------------------------------------------------------------------
# 3. Thinking — ask the local Ollama model
# ---------------------------------------------------------------------------
def ask_ollama(messages: list[dict]) -> str:
    """Send the conversation to Ollama and return its reply."""
    import ollama

    try:
        response = ollama.chat(
            model=MODEL,
            messages=messages,
            options={"temperature": 0.7, "num_predict": 120},
        )
    except Exception as exc:
        if getattr(exc, "status_code", None) == 404 or "not found" in str(exc).lower():
            print(f"\n❌  Ollama doesn't have the model '{MODEL}'.")
            print("    Download it with:")
            print(f"        ollama pull {MODEL}")
        else:
            print("\n❌  Could not reach Ollama. Is it running?")
            print("    Run this in a terminal, then try again:")
            print("        ollama pull " + MODEL)
            print("    (That command also starts Ollama if it is not running.)")
        raise SystemExit(1) from exc
    reply = response["message"]["content"].strip()
    if getattr(response, "done_reason", None) == "length":
        reply = _trim_to_sentence(reply)
    return reply


# ---------------------------------------------------------------------------
# 4. Speaking — text to speech, on your PC
# ---------------------------------------------------------------------------
_AUDIO_WARNED = False  # only warn once if the speakers can't be used


def speak(text: str, voice) -> None:
    """Turn text into speech with Piper and play it through the speakers.

    If the speakers can't be used (none plugged in, device busy), the
    reply still shows as text instead of crashing.
    """
    global _AUDIO_WARNED
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        with wave.open(wav_path, "wb") as wav_file:
            voice.synthesize_wav(text, wav_file)

        with wave.open(wav_path, "rb") as wav_file:
            rate = wav_file.getframerate()
            frames = wav_file.readframes(wav_file.getnframes())
        audio = np.frombuffer(frames, dtype=np.int16)
        try:
            sd.play(audio, rate)
            sd.wait()
        except sd.PortAudioError:
            if not _AUDIO_WARNED:
                print("⚠️  Couldn't play audio (no speakers / device busy) —")
                print("    replies will only show as text.")
                _AUDIO_WARNED = True
    finally:
        Path(wav_path).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="Free local voice assistant")
    parser.add_argument("--text", action="store_true",
                        help="text-only mode: type instead of talking "
                             "(good for testing without a mic)")
    args = parser.parse_args()

    print(f"✨  {ASSISTANT_NAME} — free local voice assistant")
    print("    Say 'goodbye' to stop.\n")

    # Load the heavy pieces once, up front, so the loop itself stays fast.
    from faster_whisper import WhisperModel
    try:
        from piper_tts import PiperVoice  # piper-tts 2.x (also works in 1.9+)
    except ImportError:
        from piper import PiperVoice  # older piper-tts

    print("Loading speech-to-text model (first run downloads it once)...")
    whisper = WhisperModel("tiny", device="cpu", compute_type="int8")

    if not args.text:
        voice_json = VOICE_PATH.with_suffix(".onnx.json")
        if not VOICE_PATH.exists() or not voice_json.exists():
            print(f"❌  Voice file not found: {VOICE_PATH}")
            print("    Download it as described in README.md, or run with --text")
            print("    to test the brain without any voice.")
            raise SystemExit(1)
        print("Loading voice...")
        voice = PiperVoice.load(str(VOICE_PATH))
    else:
        voice = None

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    greeting = f"Hello! I'm {ASSISTANT_NAME}. Talk to me — I'm listening."
    print(f"{ASSISTANT_NAME}: {greeting}")
    if voice is not None:
        speak(greeting, voice)

    while True:
        try:
            if args.text:
                user_text = input("\nYou: ").strip()
            else:
                audio = listen()
                if audio is None:
                    continue  # only noise — keep listening
                user_text = transcribe(audio, whisper)
                if not user_text:
                    continue
                print(f"\nYou: {user_text}")
        except (KeyboardInterrupt, EOFError):
            # Ctrl+C, or Ctrl+D / Ctrl+Z closing the input
            print("\nGoodbye!")
            break
        except sd.PortAudioError:
            print("\n❌  Couldn't open the microphone. Check it's plugged in,")
            print("    set as the default input, and not used by another app.")
            break

        if not user_text:
            continue  # empty line — ignore it, don't bother the model

        if user_text.lower().strip(" .!?,") in EXIT_WORDS:
            farewell = "Goodbye! Talk to you soon."
            print(f"{ASSISTANT_NAME}: {farewell}")
            if voice is not None:
                speak(farewell, voice)
            break

        messages.append({"role": "user", "content": user_text})
        reply = ask_ollama(messages)
        messages.append({"role": "assistant", "content": reply})
        # Keep only the last 10 messages so the model stays fast.
        messages = [messages[0]] + messages[-10:]

        print(f"{ASSISTANT_NAME}: {reply}")
        if voice is not None:
            speak(reply, voice)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nGoodbye!")
        sys.exit(0)
