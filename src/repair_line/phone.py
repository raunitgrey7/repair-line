"""Simulated phones. A real one (Twilio, Exotel) would offer the same four methods."""

import shutil
import subprocess

from rich.console import Console

console = Console()


class ScriptedPhone:
    """A customer who follows a script from the mock data. Used for runs and tests."""

    def __init__(self, script: dict, show: bool = False, speak: bool = False):
        self.answers = script.get("answers", True)
        self.keys = list(script.get("keys", []))
        self.says = list(script.get("says", []))
        self.show, self.speak = show, speak

    def pick_up(self) -> bool:
        if self.show and not self.answers:
            console.print("  [yellow]customer[/] does not answer")
        return self.answers

    def say(self, text: str, language: str) -> None:
        if self.show:
            console.print(f"  [cyan]agent[/]    {text}")
        if self.speak:
            speak(text, language)

    def read_key(self) -> str | None:
        key = self.keys.pop(0) if self.keys else None
        if self.show:
            console.print(f"  [yellow]customer[/] presses {key or 'nothing'}")
        return key

    def listen(self) -> str | None:
        said = self.says.pop(0) if self.says else None
        if self.show:
            console.print(f"  [yellow]customer[/] {said or '(silence)'}")
        return said


class KeyboardPhone(ScriptedPhone):
    """You are the customer: type the key and the replies."""

    def __init__(self, speak: bool = False):
        super().__init__({}, show=True, speak=speak)

    def pick_up(self) -> bool:
        return console.input("  Pick up the phone? \\[y/n] ").strip().lower() != "n"

    def read_key(self) -> str | None:
        return console.input("  [yellow]press a key:[/] ").strip() or None

    def listen(self) -> str | None:
        return console.input("  [yellow]you say:[/] ").strip() or None


def speak(text: str, language: str) -> None:
    """Read a line aloud with the voices that macOS brings along. Does nothing elsewhere."""
    if shutil.which("say"):
        voice = "Lekha" if language == "hi" else "Rishi"
        subprocess.run(["say", "-v", voice, text], check=False)
