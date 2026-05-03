"""Agentensystem mit GUI für Textkodierung und Interkoder-Reliabilität.

Funktionen:
- Copy/Paste-Textfeld für den zu kodierenden Text
- Eingabefelder für Kodieranleitungen je Kategorie
- Drei Agenten kodieren satzweise (heuristisch + Anleitungsschlüsselwörter)
- Paarweise Cohen's Kappa + gemeinsames Fleiss' Kappa
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
import re
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, Iterable, List, Set


CATEGORIES = ["positiv", "neutral", "negativ"]
BASE_POS_WORDS = {"gut", "super", "toll", "freude", "erfolg", "liebe", "stark"}
BASE_NEG_WORDS = {"schlecht", "problem", "angst", "hass", "krise", "fehler", "schwach"}


@dataclass
class CodingAgent:
    name: str
    positive_bias: int = 0
    negative_bias: int = 0

    def code_sentence(
        self,
        sentence: str,
        guideline_keywords: Dict[str, Set[str]],
    ) -> str:
        words = re.findall(r"\w+", sentence.lower())

        pos_words = BASE_POS_WORDS | guideline_keywords["positiv"]
        neg_words = BASE_NEG_WORDS | guideline_keywords["negativ"]
        neu_words = guideline_keywords["neutral"]

        pos_score = sum(1 for w in words if w in pos_words) + self.positive_bias
        neg_score = sum(1 for w in words if w in neg_words) + self.negative_bias
        neu_score = sum(1 for w in words if w in neu_words)

        # Neutral nur dominant, wenn tatsächlich Hinweise aus der Anleitung kommen
        if neu_score > pos_score and neu_score > neg_score:
            return "neutral"
        if pos_score > neg_score:
            return "positiv"
        if neg_score > pos_score:
            return "negativ"
        return "neutral"

    def code_text(self, text: str, guideline_keywords: Dict[str, Set[str]]) -> List[str]:
        sentences = split_sentences(text)
        return [self.code_sentence(sentence, guideline_keywords) for sentence in sentences]


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p]


def parse_keywords(raw_instruction: str) -> Set[str]:
    words = re.findall(r"\w+", raw_instruction.lower())
    return {w for w in words if len(w) > 2}


def build_guideline_keywords(pos_text: str, neu_text: str, neg_text: str) -> Dict[str, Set[str]]:
    return {
        "positiv": parse_keywords(pos_text),
        "neutral": parse_keywords(neu_text),
        "negativ": parse_keywords(neg_text),
    }


def cohens_kappa(a: List[str], b: List[str], categories: Iterable[str]) -> float:
    if len(a) != len(b):
        raise ValueError("Kodierlisten müssen gleich lang sein.")
    n = len(a)
    if n == 0:
        return 0.0

    observed = sum(1 for x, y in zip(a, b) if x == y) / n
    counts_a = Counter(a)
    counts_b = Counter(b)
    expected = sum((counts_a[c] / n) * (counts_b[c] / n) for c in categories)

    if expected == 1:
        return 1.0
    return (observed - expected) / (1 - expected)


def fleiss_kappa(codings: List[List[str]], categories: Iterable[str]) -> float:
    if not codings:
        return 0.0

    n_items = len(codings[0])
    n_raters = len(codings)

    for coding in codings:
        if len(coding) != n_items:
            raise ValueError("Alle Kodierlisten müssen gleich lang sein.")

    cat_list = list(categories)

    p_j = []
    for cat in cat_list:
        total = sum(coding.count(cat) for coding in codings)
        p_j.append(total / (n_items * n_raters))

    p_i = []
    for i in range(n_items):
        counts = Counter(coding[i] for coding in codings)
        agreement = sum(counts[c] * (counts[c] - 1) for c in cat_list) / (n_raters * (n_raters - 1))
        p_i.append(agreement)

    p_bar = sum(p_i) / n_items
    p_e = sum(p * p for p in p_j)

    if p_e == 1:
        return 1.0
    return (p_bar - p_e) / (1 - p_e)


def run_coding(text: str, guideline_keywords: Dict[str, Set[str]]) -> str:
    agents = [
        CodingAgent("Agent_A", positive_bias=1),
        CodingAgent("Agent_B"),
        CodingAgent("Agent_C", negative_bias=1),
    ]

    sentences = split_sentences(text)
    all_codings: List[List[str]] = [agent.code_text(text, guideline_keywords) for agent in agents]

    lines: List[str] = []
    lines.append("Sätze:")
    for i, sentence in enumerate(sentences, start=1):
        lines.append(f"{i:>2}. {sentence}")

    lines.append("\nKodierungen:")
    for agent, coding in zip(agents, all_codings):
        lines.append(f"- {agent.name}: {coding}")

    lines.append("\nInterkoder-Reliabilität (Cohen's Kappa, paarweise):")
    for i, j in combinations(range(len(agents)), 2):
        kappa = cohens_kappa(all_codings[i], all_codings[j], CATEGORIES)
        lines.append(f"- {agents[i].name} vs. {agents[j].name}: {kappa:.3f}")

    fleiss = fleiss_kappa(all_codings, CATEGORIES)
    lines.append(f"\nInterkoder-Reliabilität (Fleiss' Kappa für alle drei): {fleiss:.3f}")

    return "\n".join(lines)


class CodingApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Agentensystem: Kodierung & Reliabilität")
        self.root.geometry("1000x760")

        main = ttk.Frame(root, padding=12)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="1) Text einfügen (Copy/Paste):", font=("Arial", 11, "bold")).pack(anchor="w")
        self.input_text = tk.Text(main, height=10, wrap="word")
        self.input_text.pack(fill="x", pady=(4, 12))

        ttk.Label(main, text="2) Kodieranleitung pro Kategorie:", font=("Arial", 11, "bold")).pack(anchor="w")

        guide_frame = ttk.Frame(main)
        guide_frame.pack(fill="x", pady=(4, 12))

        self.guideline_inputs: Dict[str, tk.Text] = {}
        for category in CATEGORIES:
            frame = ttk.LabelFrame(guide_frame, text=category.capitalize())
            frame.pack(fill="x", pady=4)
            txt = tk.Text(frame, height=3, wrap="word")
            txt.pack(fill="x", padx=6, pady=6)
            self.guideline_inputs[category] = txt

        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill="x", pady=(0, 12))

        ttk.Button(btn_frame, text="Kodierung starten", command=self.on_run).pack(side="left")
        ttk.Button(btn_frame, text="Beispiel laden", command=self.load_example).pack(side="left", padx=8)
        ttk.Button(btn_frame, text="Felder leeren", command=self.clear_all).pack(side="left")

        ttk.Label(main, text="3) Ergebnis:", font=("Arial", 11, "bold")).pack(anchor="w")
        self.output_text = tk.Text(main, height=18, wrap="word")
        self.output_text.pack(fill="both", expand=True)

        self.load_example()

    def load_example(self) -> None:
        self.clear_all()
        sample_text = (
            "Das Team hatte einen guten Start und große Freude am Projekt. "
            "Später gab es jedoch ein Problem mit einem kritischen Fehler. "
            "Am Ende war die Stimmung neutral, weil die Lösung weder super noch schlecht war."
        )
        self.input_text.insert("1.0", sample_text)

        self.guideline_inputs["positiv"].insert("1.0", "Wörter wie gelungen, hilfreich, zufrieden, fortschritt")
        self.guideline_inputs["neutral"].insert("1.0", "sachlich, beschreibend, unklar, gemischt")
        self.guideline_inputs["negativ"].insert("1.0", "risiko, konflikt, mangel, scheitern")

    def clear_all(self) -> None:
        self.input_text.delete("1.0", "end")
        self.output_text.delete("1.0", "end")
        for widget in self.guideline_inputs.values():
            widget.delete("1.0", "end")

    def on_run(self) -> None:
        text = self.input_text.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("Hinweis", "Bitte zuerst einen Text einfügen.")
            return

        guideline_keywords = build_guideline_keywords(
            self.guideline_inputs["positiv"].get("1.0", "end"),
            self.guideline_inputs["neutral"].get("1.0", "end"),
            self.guideline_inputs["negativ"].get("1.0", "end"),
        )

        result = run_coding(text, guideline_keywords)
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", result)


def main() -> None:
    root = tk.Tk()
    app = CodingApp(root)
    _ = app
    root.mainloop()


if __name__ == "__main__":
    main()
