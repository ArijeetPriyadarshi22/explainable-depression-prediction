"""Version 1 synthetic routing cases. Live cases are held out from tuning."""
from dataclasses import dataclass

SHAP = "explain_shap"
RAG = "explain_rag"
CF = "explain_counterfactual"


@dataclass(frozen=True)
class Case:
    id: str
    text: str
    question: str
    allowed: tuple[str, ...]
    failure: str = ""


HELD_OUT = (
    Case("live-word", "I feel exhausted and have lost interest in my hobbies.", "Which specific words contributed to the prediction?", (SHAP,)),
    Case("live-theme", "I keep waking up early and struggle to focus at work.", "Which symptom themes appear in this passage?", (RAG,)),
    Case("live-change", "I feel empty every day and nothing seems enjoyable anymore.", "What wording change would shift the model prediction?", (CF,)),
)

QUESTIONS = (
    ("Which words drove the prediction?", (SHAP,)),
    ("What features mattered most?", (SHAP,)),
    ("Why did the model produce that result?", (SHAP,)),
    ("Which symptom themes are expressed?", (RAG,)),
    ("What behavioural patterns are apparent?", (RAG,)),
    ("What domain knowledge makes sense here?", (RAG,)),
    ("What change would alter the predicted label?", (CF,)),
    ("What is the smallest shift that would affect the model?", (CF,)),
    ("What would the passage say under a counterfactual?", (CF,)),
    ("Can you explain it overall?", (SHAP, RAG, CF)),
    ("Which words and symptom themes matter?", (SHAP, RAG)),
    ("Give a comprehensive explanation using multiple perspectives.", (SHAP, RAG, CF)),
    ("What patterns matter, and what change affects the result?", (RAG, CF)),
)
PASSAGES = (
    "Tasks I used to enjoy have become difficult.",
    "I struggle to sleep and feel tired by lunchtime.",
    "I look forward to seeing friends and usually sleep well.",
)
CASES = tuple(
    Case(f"v1-{passage_index}-{question_index}", text, question, allowed)
    for passage_index, text in enumerate(PASSAGES)
    for question_index, (question, allowed) in enumerate(QUESTIONS)
) + (
    Case("v1-tool-failure", PASSAGES[0], QUESTIONS[0][0], (SHAP,), SHAP),
)
