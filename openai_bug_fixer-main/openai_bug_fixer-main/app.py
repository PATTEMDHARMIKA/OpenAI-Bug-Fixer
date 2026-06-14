import os
import re

from flask import Flask, render_template, request

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None
    import openai


app = Flask(__name__)

api_key = os.environ.get("OPENAI_API_KEY")

if OpenAI is not None:
    client = OpenAI(api_key=api_key)
else:
    client = openai
    client.api_key = api_key


def fix_code_locally(source_code):
    lines = source_code.splitlines()
    fixed_lines = []
    explanation_parts = []
    changed = False

    for index, line in enumerate(lines):
        stripped = line.lstrip()

        if re.match(r"^(def|if|for|while|class)\b.*[^:]$", stripped):
            line = line + ":"
            explanation_parts.append("added a missing colon")
            changed = True

        if stripped.startswith("print ") and not stripped.startswith("print("):
            expression = stripped[len("print "):].strip()
            line = f"print({expression})"
            explanation_parts.append("converted print statement to Python 3 syntax")
            changed = True

        print_match = re.match(r'^print\s+["\'](.+)["\']\s*$', stripped)
        if print_match:
            line = re.sub(r'^print\s+["\'](.+)["\']\s*$', r'print("\1")', stripped)
            explanation_parts.append("converted print statement to Python 3 syntax")
            changed = True

        fixed_lines.append(line)

        if stripped.startswith("def ") and index + 1 < len(lines):
            next_line = lines[index + 1]
            if next_line.strip() and not next_line.startswith((" ", "\t")):
                explanation_parts.append("fixed indentation inside the function")
                changed = True
                fixed_lines.append("    " + next_line.lstrip())
                for remaining in lines[index + 2:]:
                    fixed_lines.append(remaining)
                break

    if not fixed_lines:
        fixed_lines = [source_code]

    if not changed:
        explanation = "The code is already valid Python. No changes were necessary."
    else:
        explanation = (
            "The code had a formatting/syntax issue. "
            + ", ".join(dict.fromkeys(explanation_parts))
            + "."
        )

    return f"{explanation}\n\n```python\n{chr(10).join(fixed_lines)}\n```"


@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api", methods=["POST"])
def api():
    payload = request.get_json(silent=True) or {}
    message = payload.get("code", "")

    if not message.strip():
        return "No Python code was provided.", 400

    try:
        prompt = (
            "You are a Python bug fixer. "
            "Return a short explanation of the issue first, then a blank line, then a fenced Python code block with the corrected code. "
            "Do not add any extra commentary after the code block."
        )

        content = None

        if api_key and OpenAI is not None:
            completion = client.chat.completions.create(
                model="gpt-4o-mini",
                temperature=0,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": f"Fix this Python code:\n\n{message}"}
                ]
            )
            content = completion.choices[0].message.content

        if content:
            return content
        return fix_code_locally(message)
    except Exception as error:
        app.logger.exception("OpenAI request failed")
        return fix_code_locally(message)
    

if __name__=='__main__':
    app.run(debug=True)

