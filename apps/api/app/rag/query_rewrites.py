import re


def _fix_possessives(text: str) -> str:
    text = re.sub(r"(\w),s\b", r"\1's", text)
    text = re.sub(r"(\w)\s*,\s*s\b", r"\1's", text)
    return text


def _normalize_typos(text: str) -> str:
    typo_map = {
        "salyr": "salary",
        "salry": "salary",
        "sallary": "salary",
        "salery": "salary",
        "savng": "saving",
        "savngs": "savings",
        "savinng": "saving",
        "diffrence": "difference",
        "diference": "difference",
        "differance": "difference",
        "refrud": "refund",
        "refun": "refund",
        "refundd": "refund",
        "shping": "shipping",
        "shiping": "shipping",
        "shippng": "shipping",
        "cancle": "cancel",
        "cncel": "cancel",
        "cancell": "cancel",
        "plz": "please",
        "pls": "please",
        "accunt": "account",
        "acount": "account",
        "acccount": "account",
        "pament": "payment",
        "paymnt": "payment",
        "payement": "payment",
        "privecy": "privacy",
        "delivry": "delivery",
        "delvery": "delivery",
        "delivary": "delivery",
        "locatin": "location",
        "destinatin": "destination",
        "destnation": "destination",
        "destiantion": "destination",
        "favorit": "favorite",
        "favourite": "favorite",
        "favourit": "favorite",
        "favorate": "favorite",
        "travle": "travel",
        "travell": "travel",
        "expens": "expense",
        "pric": "price",
        "polcy": "policy",
        "polici": "policy",
        "whats": "what's",
        "hows": "how's",
        "wher": "where",
        "wich": "which",
        "perons": "person",
        "informtion": "information",
        "infomation": "information",
    }

    words = text.split()
    corrected_words = []
    for word in words:
        clean_word = word.lower().strip("?,.!")
        if clean_word in typo_map:
            replacement = typo_map[clean_word]
            trailing = ""
            for ch in reversed(word):
                if ch in "?,.!":
                    trailing = ch + trailing
                else:
                    break
            corrected_words.append(replacement + trailing)
        else:
            corrected_words.append(word)

    return " ".join(corrected_words)


def _extract_keywords(query: str) -> str:
    stop_words = {
        "what", "is", "the", "a", "an", "of", "for", "in", "on", "to", "do",
        "does", "did", "how", "much", "many", "which", "who", "where", "when",
        "why", "can", "could", "would", "should", "will", "are", "was", "were",
        "be", "been", "being", "have", "has", "had", "that", "this", "these",
        "those", "it", "its", "my", "your", "our", "their", "i", "you", "we",
        "they", "me", "him", "her", "us", "them", "if", "and", "or", "but",
        "about", "tell", "know", "need", "want", "get", "give", "take",
        "also", "just", "than", "there", "here", "with", "from", "by",
        "what's", "how's",
    }

    product_names = re.findall(r'NF-\w+[\s\w]*|NovaOS|NovaForge', query, re.IGNORECASE)

    words = re.findall(r'\b[\w\'-]+\b', query)
    keywords = []

    for word in words:
        if any(word.lower() in pn.lower() for pn in product_names):
            keywords.append(word)
        elif word.lower() not in stop_words and len(word) > 2:
            keywords.append(word.lower())

    return " ".join(keywords) if keywords else ""


def _simplify_query(query: str) -> str:
    simplified = query.strip().rstrip("?").strip()

    prefixes_to_remove = [
        r"^what is\b",
        r"^what are\b",
        r"^what's\b",
        r"^how much\b",
        r"^how long\b",
        r"^how do\b",
        r"^how can\b",
        r"^can I\b",
        r"^can you\b",
        r"^do you\b",
        r"^does\b",
        r"^is there\b",
        r"^are there\b",
        r"^tell me about\b",
        r"^tell me\b",
        r"^I want to know\b",
        r"^I need\b",
    ]

    for prefix in prefixes_to_remove:
        simplified = re.sub(prefix, "", simplified, flags=re.IGNORECASE).strip()

    return simplified if len(simplified) > 5 else ""
