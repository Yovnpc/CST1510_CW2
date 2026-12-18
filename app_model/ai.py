"""
ai.py - Week 12: ask an AI model questions about your own data.

Groq (free tier) and OpenAI both use the `openai` library, so the code is the same.
Only the settings below change.
"""

from openai import OpenAI, OpenAIError

# ---- Settings ------------------------------------------------------------------
AI_PROVIDER = "groq"            # "groq" or "openai"
AI_SETTINGS = {
    "groq":   {"base_url": "https://api.groq.com/openai/v1", "model": "openai/gpt-oss-120b"},
    "openai": {"base_url": None,                              "model": "gpt-4o-mini"},
}
# Model names change over time. If you get a "model not found" error, look at the
# provider's current model list and paste a current name into "model" above.

SYSTEM_PROMPT = (
    "You are a careful data assistant inside a small app. You are given a summary "
    "of the app's dataset. Answer using only that summary. If the summary does not "  # Instruct the AI to answer from the supplied summary only.
    "contain the answer, say so instead of guessing. Keep answers short."
)


def build_data_summary(df, sample_rows=5):
    """Turn a DataFrame into a short piece of text the AI can read.

    We send a SUMMARY, not the whole table: it is cheaper and faster,
    and it keeps the rest of your data private.
    """
    lines = [f"The dataset has {len(df)} rows and these columns: {', '.join(df.columns)}."]


    numbers = df.select_dtypes("number").drop(columns=["row_id"], errors="ignore")# Summarise numeric data without including the internal row ID.
    if not numbers.empty:
        lines.append("Numeric columns (count, mean, min, max):")
        lines.append(numbers.describe().loc[["count", "mean", "min", "max"]].round(2).to_string())

    for column in df.select_dtypes(exclude="number").columns:
        if 1 < df[column].nunique() <= 20:                       # a short list of categories
            counts = df[column].value_counts().head(10)
            lines.append(f"Rows per {column}: " + ", ".join(f"{k}: {v}" for k, v in counts.items()))

    # Send sample earthquake magnitudes and locations.
    lines.append(f"First {sample_rows} earthquakes:")
    lines.append(df[["magnitude", "location"]].head(sample_rows).to_string(index=False))
    # Include the locations of the minimum and maximum magnitude records.
    lines.append("Minimum and maximum magnitude records:")
    lines.append(df.loc[
        [df["magnitude"].idxmin(), df["magnitude"].idxmax()],
        ["magnitude", "location"]
    ].to_string(index=False))
    return "\n".join(lines)



def make_client(api_key):
    """Create the AI client for the provider chosen above."""
    settings = AI_SETTINGS[AI_PROVIDER]
    return OpenAI(api_key=api_key, base_url=settings["base_url"])


def ask_ai(question, df, api_key=None, history=None, client=None):
    """Ask one question about the data. Returns the answer as text.

    history: the earlier chat, a list of {"role": ..., "content": ...} dictionaries.
    client:  can be passed in for testing, so no real network call is made.
    """
    if client is None:
        if not api_key:
            return "No API key found. See the Ask AI page for how to add one."
        client = make_client(api_key)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": build_data_summary(df)}, # Combine the AI instructions and dataset summary.
    ]
    messages += history or [] # Includes earlier messages for follow-ups
    messages.append({"role": "user", "content": question})

    try:
        response = client.chat.completions.create(     # Requests a response from the AI model.
            model=AI_SETTINGS[AI_PROVIDER]["model"],
            messages=messages,
            temperature=0.2,
            max_completion_tokens=1024
        )
    except OpenAIError as error:
        return f"The AI service returned an error: {error}"
    return response.choices[0].message.content