from app import autofill

PROFILE = {
    "first_name": "Alex",
    "last_name": "Rivera",
    "full_name": "Alex Rivera",
    "email": "alex.rivera@example.com",
    "phone": "+1-555-0100",
    "linkedin": "https://www.linkedin.com/in/alex-rivera-example",
    "github": "https://github.com/alex-rivera-example",
    "location": "Austin, TX",
}


def field(**overrides):
    data = {
        "tag": "input",
        "type": "text",
        "name": "",
        "id": "",
        "placeholder": "",
        "aria": "",
        "ac": "",
        "label": "",
    }
    data.update(overrides)
    return data


def test_pick_email_by_type():
    picked = autofill.pick_value(field(type="email"), PROFILE, "", {})
    assert picked == ("email", PROFILE["email"])


def test_pick_first_and_last_name():
    first = autofill.pick_value(field(label="First Name"), PROFILE, "", {})
    last = autofill.pick_value(field(label="Last Name"), PROFILE, "", {})
    assert first == ("first name", "Alex")
    assert last == ("last name", "Rivera")


def test_explicit_answer_wins():
    answers = {"visa": "No, I do not need sponsorship"}
    picked = autofill.pick_value(
        field(label="Will you require visa sponsorship?"), PROFILE, "", answers
    )
    assert picked == ("answer: visa", "No, I do not need sponsorship")


def test_cover_note_in_textarea():
    picked = autofill.pick_value(
        field(tag="textarea", label="Cover letter"), PROFILE, "Hello there", {}
    )
    assert picked == ("cover note", "Hello there")


def test_unknown_field_returns_none():
    picked = autofill.pick_value(
        field(label="How many years of Rust experience?"), PROFILE, "", {}
    )
    assert picked is None


def test_build_profile_splits_full_name():
    master = {"contact": {"name": "Alex Rivera", **{k: v for k, v in PROFILE.items() if k not in ("first_name", "last_name", "full_name")}}}
    profile = autofill.build_profile(master)
    assert profile["first_name"] == "Alex"
    assert profile["last_name"] == "Rivera"
    assert profile["full_name"] == "Alex Rivera"
