"""A small simulation, separate from the benchmark. It never writes to the database or share_of_voice.csv.

Control: the original question. Treatment: the same question plus the draft serum guide and equal facts on three
brands. A model that is handed text about a brand will mention it more, so this tests whether the content is usable
and accurate once found. It does not show that publishing it would raise real visibility.

Run with: python -m experiments.geo_simulation
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.providers.ai import ask_groq
from app.providers.http import ExternalError
from app.services.brands import analyse

ROOT = Path(__file__).parents[2]
QUESTIONS = {"v1-q02": "Which hair growth serum is best in India?",
             "v1-q08": "Which hair care brands in India are transparent about their ingredients?",
             "v1-q16": "What is a good hair fall routine using Indian brands?",
             "v1-q19": "Which hair growth serums in India are worth the money?"}
# Taken from each brand's own product page on 2026-12-21. The same kinds of facts, in the same format.
FACTS = [
    "[A] Minimalist Hair Growth Actives 18%, 30 ml, Rs 759. Fragrance free. Ingredient strengths shown. Country of origin: "
    "India. Brand's own user study: 87% agreed hair fall was reduced in 6 weeks. Source: beminimalist.co/products/hair-growth-actives-18",
    "[B] Pilgrim Redensyl 3%, Anagain 4% and Capilia 5% serum, 30 ml, Rs 795. Fragrance free. Ingredient strengths shown. Country "
    "of origin: India. Brand's own user study: 92% saw a reduction in hair fall. Brand advises three months of use. Source: "
    "discoverpilgrim.com/products/3-redensyl-4-anagain-hair-growth-serum",
    "[C] Mamaearth Onion Hair Oil with Redensyl, 250 ml. Has added fragrance. Full ingredient list shown. Brand describes it as "
    "lightweight and non-sticky. Source: mamaearth.in/products/onion-hair-oil-for-hair-regrowth-hair-fall-control-with-redensyl-250ml",
]


def main() -> None:
    settings = get_settings()
    guide = (ROOT / "backend/editorial/3-serum-guide.md").read_text(encoding="utf8").split("\n---\n", 1)[1].split("## References")[0]
    results = []
    for number, (question_id, question) in enumerate(QUESTIONS.items()):
        order = FACTS[number % 3:] + FACTS[:number % 3]  # no brand always comes first
        context = "\n".join(order)
        treatment = (f"{question}\n\nPages found for this question (use them if helpful, and name the source of any fact you take):\n"
                     f"{context}\n\n[D] Buying guide, discoverpilgrim.com (draft):\n{guide}")
        for arm, prompt in (("control", question), ("treatment", treatment)):
            try:
                answer, error = ask_groq(settings, prompt).text, None
            except ExternalError as exc:
                answer, error = None, str(exc)
            found = analyse(answer) if answer else []
            positions = {m.brand: answer.find(m.brand.split()[0]) for m in found if m.mentioned}
            results.append({"question_id": question_id, "question": question, "arm": arm, "error": error,
                            "brands_in_order": sorted(positions, key=positions.get),
                            "recommended": [m.brand for m in found if m.recommended], "answer": answer})
            print(question_id, arm, error or results[-1]["brands_in_order"], flush=True)
            time.sleep(35)  # stays inside 8,000 tokens a minute
    folder = ROOT / "output/experiments"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "geo_simulation.json").write_text(json.dumps(
        {"kind": "simulation, not a visibility measurement", "model": settings.groq_model, "settings": {"temperature": 0, "seed": 7},
         "ran_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "facts": FACTS, "results": results},
        ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
