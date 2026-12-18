import os
import sys
import json
import queue
import pyttsx3
import sounddevice as sd
from vosk import Model, KaldiRecognizer

# 1. Text-to-Speech Engine Setup
import subprocess
import threading

def _speak_thread(text):
    """Speaks using Windows Native Speech Synthesizer or pyttsx3 in an isolated thread."""
    clean_text = text.replace("'", "").replace('"', "")
    
    # Try Windows Native Speech first (bypasses any sounddevice audio locks)
    if sys.platform == "win32":
        try:
            ps_code = f"Add-Type -AssemblyName System.Speech; $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; $synth.Speak('{clean_text}')"
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_code],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except Exception:
            pass

    # Fallback to pyttsx3 (for Linux / Jetson Nano later)
    try:
        engine = pyttsx3.init()
        engine.setProperty('rate', 160)
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print(f"[TTS Warning]: {e}")

def speak(text):
    """Speaks out text through speakers without blocking the microphone loop."""
    print(f"\n[ROBOT VOICE] >> \"{text}\"")
    # Launch in a background thread so audio output does not freeze microphone input
    threading.Thread(target=_speak_thread, args=(text,), daemon=True).start()

# 2. Check for the Vosk Model Folder
MODEL_PATH = "model"

if not os.path.exists(MODEL_PATH):
    print("="*60)
    print("ERROR: Vosk voice model not found!")
    print("Please download: https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip")
    print("Extract it and rename the folder to 'model' inside this project directory.")
    print("="*60)
    sys.exit(1)

print("\n[INIT] Loading offline speech model from 'model/'...")
model = Model(MODEL_PATH)
recognizer = KaldiRecognizer(model, 16000)

# Queue to hold incoming audio chunks from microphone
audio_queue = queue.Queue()

def audio_callback(indata, frames, time_info, status):
    """Callback function called by sounddevice for each audio buffer."""
    if status:
        print(f"Audio status: {status}", file=sys.stderr)
    audio_queue.put(bytes(indata))

def parse_voice_command(text):
    """
    Parses spoken text into structured robot commands.
    Returns: action string, or None
    """
    text = text.lower()
    
    # 1. Personal Greeting for Jarvis & VSSA
    if any(k in text for k in ["hello jarvis", "hey jarvis", "hi jarvis", "jarvis hello"]):
        return "GREETING", "Hello Vssa! All systems are online. How can I assist you with sorting today?"

    elif text.strip() == "jarvis":
        return "GREETING", "Yes Vssa, I am listening."

    # 2. Emergency Stop
    elif any(k in text for k in ["stop", "emergency", "halt"]):
        return "EMERGENCY_STOP", "Emergency stop triggered! Halting arm motion."

    # 3. Automated Sort Cycle
    elif any(k in text for k in ["sort", "start", "scan", "segregate"]):
        return "SORT", "Sorting cycle initiated, Vssa. Scanning camera for items."

    # 4. Manual Overrides for 4 Bins
    elif "metal" in text:
        return "MANUAL_METAL", "Manual override acknowledged. Sorting item to the metal bin."

    elif "plastic" in text:
        return "MANUAL_PLASTIC", "Manual override acknowledged. Sorting item to the plastic bin."

    elif "paper" in text or "book" in text:
        return "MANUAL_PAPER", "Manual override acknowledged. Sorting item to the paper bin."

    elif "waste" in text or "electronic" in text or "circuit" in text:
        return "MANUAL_EWASTE", "Manual override acknowledged. Sorting item to the e-waste bin."

    # 5. Return Home
    elif any(k in text for k in ["home", "reset"]):
        return "HOME", "Resetting arm to home position."

    # 6. System Status
    elif "status" in text:
        return "STATUS", "All systems are operational and ready for segregation, Vssa."

    return None, None

def main():
    print("=" * 60)
    print("       JARVIS - Waste Segregation Voice Assistant")
    print("=" * 60)
    print("Available Voice Commands:")
    print("  - 'Hello Jarvis'     -> Jarvis greets you back ('Hello Abi!')")
    print("  - 'Sort' / 'Start'   -> Starts camera scan and arm cycle")
    print("  - 'Metal'            -> Manual sort to Metal bin")
    print("  - 'Plastic'          -> Manual sort to Plastic bin")
    print("  - 'Stop'             -> Emergency stop")
    print("  - 'Home' / 'Reset'   -> Returns arm to rest position")
    print("  - 'Status'           -> System health check")
    print("=" * 60)
    print("\nListening to your microphone... (Press Ctrl+C to stop)\n")

    speak("Jarvis is online. Hello Vssa, all systems are operational.")

    # Start audio stream from default microphone: 16kHz, 1 channel (mono), 16-bit
    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16',
                           channels=1, callback=audio_callback):
        while True:
            data = audio_queue.get()
            if recognizer.AcceptWaveform(data):
                result = json.loads(recognizer.Result())
                spoken_text = result.get("text", "").strip()

                if spoken_text:
                    print(f"\n[MIC HEARD] : \"{spoken_text}\"")
                    action, response_msg = parse_voice_command(spoken_text)

                    if action:
                        print(f"[ACTION DISPATCHED] : >>> {action} <<<")
                        speak(response_msg)
                        # In the final integrated pipeline, this calls send_to_arm()
                    else:
                        print("[INFO] No recognized command in phrase.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nVoice Control deactivated. Exiting cleanly.")
