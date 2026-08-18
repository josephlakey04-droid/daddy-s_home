#!/usr/bin/env python3
"""
Daddy's Home — a tiny Jarvis.

Listens to your microphone in short chunks. When it hears a phrase
like "daddy's home" (a few natural variations are matched), it opens
VS Code, Sublime Text, and Chrome windows for GitHub, Gmail, and
Spotify — then tiles all five windows across the screen so none of
them overlap.

Uses sounddevice for audio capture instead of pyaudio, since pyaudio
needs a compiled portaudio library that this Mac can't build without
Homebrew.

Stop it any time with Ctrl+C.

NOTE: positioning VS Code and Sublime Text's windows uses macOS's
accessibility API. The first time you run this, you may need to
approve it: System Preferences > Security & Privacy > Privacy >
Accessibility > add Terminal (or python3) and check the box.
"""

import subprocess
import sys
import time

try:
    import sounddevice as sd
    import numpy as np
    import speech_recognition as sr
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("Install with: pip3 install sounddevice numpy SpeechRecognition")
    sys.exit(1)

# Phrases that count as a match (all lowercase, no punctuation)
TRIGGER_PHRASES = [
    "daddy's home",
    "daddys home",
    "daddy is home",
]

SAMPLE_RATE = 16000
CHUNK_SECONDS = 4
VOICE_NAME = "Daniel"  # run `say -v ?` in Terminal to see all options

CHROME_URLS = {
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "spotify": "https://open.spotify.com",
}


def say(message: str):
    """Use macOS's built-in text-to-speech for a Jarvis-like reply."""
    subprocess.run(["say", "-v", VOICE_NAME, message])


def run_applescript(script: str):
    subprocess.run(["osascript", "-e", script])


def open_apps():
    print("Opening VS Code, Sublime Text, and Chrome tabs...")
    subprocess.run(["open", "-a", "Visual Studio Code"])
    subprocess.run(["open", "-a", "Sublime Text"])
    for url in CHROME_URLS.values():
        subprocess.run(["open", "-na", "Google Chrome", "--args", "--new-window", url])
        time.sleep(0.8)  # stagger so Chrome doesn't merge launches

    # Give everything a moment to actually finish launching before we
    # try to move windows around.
    time.sleep(3)


def get_screen_bounds():
    """Returns (x, y, width, height) of the main screen's usable area."""
    script = 'tell application "Finder" to get bounds of window of desktop'
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    parts = [int(p.strip()) for p in result.stdout.strip().split(",")]
    x1, y1, x2, y2 = parts
    return x1, y1, (x2 - x1), (y2 - y1)


def tile_windows():
    print("Arranging windows so nothing overlaps...")
    x0, y0, width, height = get_screen_bounds()

    col_w = width // 3
    row_h = height // 2

    # Grid slots: (x, y, w, h)
    slot_vscode = (x0, y0, col_w, row_h)
    slot_sublime = (x0 + col_w, y0, col_w, row_h)
    slot_github = (x0 + 2 * col_w, y0, col_w, row_h)
    slot_gmail = (x0, y0 + row_h, col_w, row_h)
    slot_spotify = (x0 + col_w, y0 + row_h, col_w, row_h)

    def bounds_str(slot):
        x, y, w, h = slot
        return f"{x}, {y}, {x + w}, {y + h}"

    # Position VS Code and Sublime Text via System Events (accessibility API)
    editor_script = f'''
    tell application "System Events"
        tell process "Code"
            set position of window 1 to {{{slot_vscode[0]}, {slot_vscode[1]}}}
            set size of window 1 to {{{slot_vscode[2]}, {slot_vscode[3]}}}
        end tell
        tell process "Sublime Text"
            set position of window 1 to {{{slot_sublime[0]}, {slot_sublime[1]}}}
            set size of window 1 to {{{slot_sublime[2]}, {slot_sublime[3]}}}
        end tell
    end tell
    '''
    run_applescript(editor_script)

    # Position Chrome windows by matching each window's URL, since Chrome's
    # window order doesn't reliably match the order we opened them in.
    chrome_script = f'''
    tell application "Google Chrome"
        repeat with w in windows
            set u to URL of active tab of w
            if u contains "github.com" then
                set bounds of w to {{{bounds_str(slot_github)}}}
            else if u contains "mail.google.com" then
                set bounds of w to {{{bounds_str(slot_gmail)}}}
            else if u contains "spotify.com" then
                set bounds of w to {{{bounds_str(slot_spotify)}}}
            end if
        end repeat
    end tell
    '''
    run_applescript(chrome_script)


def trigger_routine():
    print("🎯 Trigger heard — opening your workspace...")
    open_apps()
    tile_windows()
    say("Welcome home, boss. Your workspace is ready.")


def matches_trigger(text: str) -> bool:
    text = text.lower().strip()
    return any(phrase in text for phrase in TRIGGER_PHRASES)


def record_chunk():
    """Record a few seconds of audio and return it as an sr.AudioData object."""
    audio = sd.rec(
        int(CHUNK_SECONDS * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="int16",
    )
    sd.wait()
    return sr.AudioData(audio.tobytes(), SAMPLE_RATE, 2)


def main():
    recognizer = sr.Recognizer()

    print('Listening for "Daddy\'s home"... (Ctrl+C to stop)')
    say("Standing by.")

    while True:
        try:
            audio_data = record_chunk()

            try:
                text = recognizer.recognize_google(audio_data)
                print(f"Heard: {text}")
                if matches_trigger(text):
                    trigger_routine()
            except sr.UnknownValueError:
                # Didn't catch clear speech — just keep listening
                pass
            except sr.RequestError as e:
                print(f"Speech recognition service error: {e}")
                time.sleep(2)

        except KeyboardInterrupt:
            print("\nShutting down. See you next time.")
            say("Going to sleep now.")
            break


if __name__ == "__main__":
    main()
