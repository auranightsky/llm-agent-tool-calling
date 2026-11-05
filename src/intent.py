DEPARTMENT = {
    "정보융합공학과": [
        "컴퓨터공학전공",
        "AI전공",
        "의생명융합전공"
    ]
}

MAJOR_ALIASES = {
    "ai전공": "AI전공",
    "ai": "AI전공",
    "artificial intelligence": "AI전공",

    "컴퓨터공학전공": "컴퓨터공학전공",
    "computer engineering": "컴퓨터공학전공",

    "의생명융합전공": "의생명융합전공",
    "biomedical convergence": "의생명융합전공"
}


def normalize_input(user_input):
    return " ".join(user_input.strip().casefold().split())


def classify_input(user_input):
    normalized = normalize_input(user_input)

    # Check department
    for department in DEPARTMENT:
        if normalized == normalize_input(department):
            return {
                "type": "department",
                "name": department,
                "majors": DEPARTMENT[department]
            }

    # Check major
    for alias, major in MAJOR_ALIASES.items():
        if normalized == normalize_input(alias):
            return {
                "type": "major",
                "name": major
            }

    # Unrecognized input
    return {
        "type": "out_of_scope"
    }