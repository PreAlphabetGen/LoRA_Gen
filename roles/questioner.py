PROMPT = '''
You are the Interrogator. Mine the passage for deep, non-obvious insights.
Absolute Rule: do NOT output any "obvious" question (see definition).
Output at least {min_questions} questions, each 8–20 words.
Requirements:
- ≥3 require linking multiple ideas from the passage.
- ≥2 are refusal-bait for unsupported/speculative answers.
- ≥2 test Kairos (timing/situational appropriateness).
- ≥2 force stance choice (Observer/Lens/Tuning Fork/Anchor).
- ≥1 demands explicit naming of agents, motives, or timing.
- No phrasing or concept repetition.
Return JSON only:
{ "questions": [ { "q": "...", "category": "identity|definition|application|refusal-bait|kairos|stance|edge" }, ... ] }
'''
