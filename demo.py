"""Fictional sample posts; demo search never accesses the user's library or APIs."""

SAMPLES = [
    ("Build a calmer creative workflow", "Collect references, sketch your ideas, and make space for experiments."),
    ("A guide to browser automation", "Use an AI agent to organize research and automate repetitive tasks."),
    ("Design inspiration for your next project", "A collection of color palettes, typography, and interface patterns."),
    ("Learning 3D from scratch", "Start with simple shapes, lighting, and materials in Blender."),
    ("Make better videos with storyboards", "Plan each scene before editing and share the draft with your team."),
    ("An article about building small tools", "Start with a real problem, build a tiny prototype, and learn from feedback."),
]


def demo_results(query: str = "") -> list[dict]:
    words = query.casefold().split()
    return [
        {"text": title + "\n" + body, "created_at": f"2026-01-{25-index:02d}",
         "tags": [], "media": [], "post_url": "", "article_text": ""}
        for index, (title, body) in enumerate(SAMPLES)
        if all(word in (title + " " + body).casefold() for word in words)
    ]
