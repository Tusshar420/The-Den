"""Friendly names for the feature names the Dens send (`projects` -> "Projects").

Same names as modules/den_usage/module.py LABELS, plus the few the usage upload adds.
An unknown name still shows, tidied: `course_studio` -> "Course studio".
"""

LABELS = {
    "home": "Den Home", "projects": "Projects", "clients": "Clients", "contacts": "Contacts",
    "team": "Team", "crm": "CRM", "crmx": "CRM records", "recipes": "Recipes & schedules",
    "review": "Review runs", "activity": "Activity", "email": "Email", "notes": "Notes",
    "connections": "Connections", "devices": "Smart devices", "briefing": "Morning briefing",
    "calendar": "Calendar", "usage": "Token usage", "accounts": "AI accounts", "providers": "AI providers",
    "routing": "Routing", "voice": "Voice", "settings": "Settings", "bin": "Recycle bin",
    "messages": "Message center", "about": "About", "setup": "Setup guide", "guides": "Guides & tours",
    "updates": "Updates", "analytics": "Analytics",
    "app_open": "Opened The Den", "inbox": "Inbox", "todo": "To-do",
}


def label(feature: str) -> str:
    if feature in LABELS:
        return LABELS[feature]
    text = feature.replace("_", " ").replace("-", " ").strip()
    return (text[:1].upper() + text[1:]) if text else feature
