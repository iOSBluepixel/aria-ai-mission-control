import re

def _parse_file_blocks(text):
    files = []
    pattern = re.compile(
        r'---\s*FILE:\s*(.+?)\s*---\s*([\s\S]*?)(?=---\s*(?:FILE:|END FILE)|$)',
        re.IGNORECASE
    )
    for match in pattern.finditer(text):
        path = match.group(1).strip()
        content = match.group(2).strip()
        files.append((path, content))
    return files

text = """--- FILE: app/models.py ---
# SQLAlchemy models
# Module: Database Models
# Project: Simulated ERP System
# TODO: Implementation by agent
--- END FILE ---"""

print(f"Text to parse:\n{text}")
parsed = _parse_file_blocks(text)
print(f"Parsed: {parsed}")
