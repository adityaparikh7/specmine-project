"""Does a spec commit visibly credit an AI coding agent, and which one?

Three signals, strongest first:
  author   the commit author is an agent's bot account (copilot-swe-agent[bot],
           claude[bot], ...), or an Aider commit (author name ends with "(aider)")
  trailer  a "Co-authored-by: Name <email>" line whose EMAIL belongs to an agent
  marker   a "Generated with ..." line that names an agent

The rules match logins, emails and "Generated with" lines, never a plain name:
a person called Claude with a personal email is a person, not an agent.

Every commit ends up in one credit_group:
  agent        a coding agent (counted as agent credit)
  app_builder  Caffeine, which generates whole small apps (reported both ways)
  review_bot   CodeRabbit, Gemini Code Assist ... (never counted, never human)
  automation   dependabot, renovate, github-actions ... (never counted, never human)
  none         no signal at all

The lists below are a starting point. 03_agent_credit.py prints the bot logins and
trailer emails it did NOT recognise (tables/agent_unmatched_signals.csv), so a
missing agent can be added here and the test file extended.
"""
import re

# Bot accounts of coding agents (lower-case GitHub logins).
AGENT_LOGINS = {
    "copilot-swe-agent[bot]": "Copilot",
    "copilot": "Copilot",
    "google-labs-jules[bot]": "Jules",
    "claude[bot]": "Claude",
    "devin-ai-integration[bot]": "Devin",
    "cursor[bot]": "Cursor",
    "cursoragent": "Cursor",
    "openhands-agent": "OpenHands",
    "amazon-q-developer[bot]": "Amazon Q",
    # found in the data by 03_agent_credit.py (tables/agent_unmatched_signals.csv)
    "claude": "Claude",
    "codex": "Codex",
    "codex-scheduled-tasks[bot]": "Codex",
    "d-sorgcodexagent[bot]": "Codex",
    "d-sorgclaudeagent[bot]": "Claude",
    "jessica-claude[bot]": "Claude",
    "opencode-agent[bot]": "OpenCode",
    "kilo-code-bot[bot]": "Kilo Code",
    "lovable-dev[bot]": "Lovable",
}

APP_BUILDERS = {"Caffeine", "Lovable"}

REVIEW_BOT_LOGINS = {
    "coderabbitai[bot]", "gemini-code-assist[bot]", "sourcery-ai[bot]",
    "qodo-merge-pro[bot]", "codacy-production[bot]", "greptile-apps[bot]",
}

AUTOMATION_LOGINS = {
    "dependabot[bot]", "dependabot-preview[bot]", "renovate[bot]",
    "github-actions[bot]", "pre-commit-ci[bot]", "release-please[bot]",
}

# Co-authored-by EMAIL patterns -> agent.
_EMAIL_PATTERNS = [
    (r"^noreply@anthropic\.com$", "Claude"),
    (r"^cursoragent@cursor\.com$", "Cursor"),
    (r"(^\d+\+)?copilot@users\.noreply\.github\.com$|^copilot@github\.com$|copilot-swe-agent", "Copilot"),
    (r"^(noreply|codex)@openai\.com$", "Codex"),
    (r"devin-ai-integration|^devin@", "Devin"),
    (r"@aider\.chat$", "Aider"),
    (r"google-labs-jules", "Jules"),
    (r"^amp@ampcode\.com$", "Amp"),
    (r"@opencode\.ai$", "OpenCode"),
    (r"@(codeium|windsurf)\.com$", "Windsurf"),
    (r"@kiro\.dev$", "Kiro"),
    (r"@cline\.bot$", "Cline"),
    (r"@all-hands\.dev$|openhands", "OpenHands"),
    (r"@trae\.ai$", "Trae"),
    (r"^junie@jetbrains\.com$", "Junie"),
    (r"@caffeine\.ai$", "Caffeine"),
]
AGENT_EMAILS = [(re.compile(p, re.I), agent) for p, agent in _EMAIL_PATTERNS]

# Words on a "Generated with ..." line -> agent.
_TEXT_PATTERNS = [
    (r"\bclaude\b", "Claude"),
    (r"\bcursor\b", "Cursor"),
    (r"\bcodex\b", "Codex"),
    (r"\bcopilot\b", "Copilot"),
    (r"\bdevin\b", "Devin"),
    (r"\bjules\b", "Jules"),
    (r"\bgemini\b", "Gemini"),
    (r"\bwindsurf\b", "Windsurf"),
    (r"\bopencode\b", "OpenCode"),
    (r"\baider\b", "Aider"),
    (r"\bkiro\b", "Kiro"),
    (r"\bcline\b|\broo code\b", "Cline"),
    (r"\bjunie\b", "Junie"),
    (r"\bv0\b", "v0"),
    (r"\baugment\b", "Augment"),
    (r"\bamazon q\b", "Amazon Q"),
    (r"\bopenhands\b", "OpenHands"),
    (r"\btrae\b", "Trae"),
    (r"\bcaffeine\b", "Caffeine"),
]
AGENT_TEXT = [(re.compile(p, re.I), agent) for p, agent in _TEXT_PATTERNS]

TRAILER = re.compile(r"^\s*co-authored-by:\s*(?P<name>.*?)\s*<(?P<email>[^>]*)>", re.I | re.M)
MARKER = re.compile(r"^.*\bgenerated (?:with|by)\b.*$", re.I | re.M)


def _text(value):
    """None / NaN / non-text becomes an empty string."""
    return value if isinstance(value, str) else ""


def agent_from_login(login):
    return AGENT_LOGINS.get(_text(login).strip().lower())


def agent_from_aider_name(name):
    """Aider marks its commits by adding "(aider)" to the author name."""
    return "Aider" if re.search(r"\(aider\)\s*$", _text(name), re.I) else None


def agent_from_email(email):
    email = _text(email).strip()
    for pattern, agent in AGENT_EMAILS:
        if pattern.search(email):
            return agent
    return None


def agent_from_text(line):
    for pattern, agent in AGENT_TEXT:
        if pattern.search(_text(line)):
            return agent
    return None


def trailer_emails(message):
    """Every email in a Co-authored-by trailer of the message."""
    return [m.group("email") for m in TRAILER.finditer(_text(message))]


def trailer_agent(message):
    """The first agent named by a Co-authored-by trailer, or None."""
    for email in trailer_emails(message):
        agent = agent_from_email(email)
        if agent:
            return agent
    return None


def marker_agent(message):
    """The first agent named by a "Generated with ..." line, or None."""
    for match in MARKER.finditer(_text(message)):
        agent = agent_from_text(match.group(0))
        if agent:
            return agent
    return None


def find_credit(author_login, author_name, message):
    """(agent, via) for the strongest signal, or (None, None)."""
    agent = agent_from_login(author_login) or agent_from_aider_name(author_name)
    if agent:
        return agent, "author"
    agent = trailer_agent(message)
    if agent:
        return agent, "trailer"
    agent = marker_agent(message)
    if agent:
        return agent, "marker"
    return None, None


def classify(author_login, author_name, message):
    """(agent, via, credit_group) for one commit."""
    login = _text(author_login).strip().lower()
    if login in REVIEW_BOT_LOGINS:
        return None, None, "review_bot"
    if login in AUTOMATION_LOGINS:
        return None, None, "automation"
    agent, via = find_credit(author_login, author_name, message)
    if agent is None:
        return None, None, "none"
    return agent, via, ("app_builder" if agent in APP_BUILDERS else "agent")
