"""Automatic titles, descriptions and hashtags for YouTube and TikTok.

Everything is built from the lesson itself (topic, kids' names, tags), so no
one writes captions by hand. Same lesson -> same text (crc32, not random).
"""
import json
import re
import zlib
from pathlib import Path

TOPIC_INFO = {
    "counting": {"skill": "counting numbers in order", "ages": "ages 3 to 6",
                 "tags": ["counting", "learntocount", "numbers", "preschoolmath"],
                 "hooks": ["Can you count along with us?", "Let us count together!"]},
    "addition": {"skill": "adding two numbers together", "ages": "ages 5 to 8",
                 "tags": ["addition", "mathforkids", "learntoadd", "kidsmath"],
                 "hooks": ["Can you add them up before the answer?", "Adding is easy with friends!"]},
    "subtraction": {"skill": "taking away to find what is left", "ages": "ages 5 to 8",
                    "tags": ["subtraction", "mathforkids", "takeaway", "kidsmath"],
                    "hooks": ["How many are left? Count with us!", "Taking away made simple!"]},
    "multiplication": {"skill": "multiplying with groups and times tables", "ages": "ages 6 to 10",
                       "tags": ["multiplication", "timestables", "mathforkids", "kidsmath"],
                       "hooks": ["Groups make counting fast!", "Times tables with friends!"]},
    "division": {"skill": "dividing by sharing fairly", "ages": "ages 6 to 10",
                 "tags": ["division", "sharing", "mathforkids", "kidsmath"],
                 "hooks": ["Fair shares for everyone!", "Can you share them fairly?"]},
    "plurals": {"skill": "plural words: one and many", "ages": "ages 4 to 8",
                "tags": ["plurals", "englishforkids", "learnenglish", "grammarforkids"],
                "hooks": ["One or many? You decide!", "Add an s to make more!"]},
    "sports": {"skill": "the names of sports and how we play them", "ages": "ages 3 to 8",
               "tags": ["sportsforkids", "kidsexercise", "learnsports", "activekids"],
               "hooks": ["Which sport is your favorite?", "Let us move and learn!"]},
    "teamscore": {"skill": "adding team goals together", "ages": "ages 5 to 8",
                  "tags": ["sportsmath", "addition", "teamwork", "mathforkids"],
                  "hooks": ["Add up the goals with us!", "Teams count together!"]},
    "fairplay": {"skill": "playing fair, taking turns and cheering for friends", "ages": "ages 4 to 9",
                 "tags": ["fairplay", "teamwork", "kindness", "sportsforkids"],
                 "hooks": ["Fair play makes everyone smile!", "Take turns and cheer!"]},
    "animalsounds": {"skill": "animal names and the sounds they make", "ages": "ages 2 to 6",
                     "tags": ["animalsounds", "animalsforkids", "farmanimals", "learnanimals"],
                     "hooks": ["What does the cow say? Sing along!", "Can you make the animal sounds?"]},
    "babyanimals": {"skill": "the names of baby animals", "ages": "ages 3 to 7",
                    "tags": ["babyanimals", "animalsforkids", "youngones", "learnanimals"],
                    "hooks": ["Do you know what a baby cow is called?", "Meet the baby animals!"]},
    "phonics": {"skill": "letter sounds and the first sound of words", "ages": "ages 3 to 6",
                "tags": ["phonics", "lettersounds", "learntoread", "alphabetforkids"],
                "hooks": ["What sound does this letter make?", "Let us sound out letters together!"]},
    "spelling": {"skill": "spelling short words one letter at a time", "ages": "ages 4 to 7",
                 "tags": ["spelling", "spellingforkids", "learntoread", "sightwords"],
                 "hooks": ["Can you spell it with us?", "Letter by letter, we spell it!"]},
    "planning": {"skill": "making a plan with first, next and last", "ages": "ages 4 to 8",
                 "tags": ["planning", "lifeskills", "problemsolving", "kidsthinking"],
                 "hooks": ["First, next, last: make a plan!", "Big jobs are easy with a plan!"]},
    "kindwords": {"skill": "kind words and good manners", "ages": "ages 3 to 7",
                  "tags": ["manners", "kindness", "peopleskills", "pleaseandthankyou"],
                  "hooks": ["Magic words that make friends smile!", "Please and thank you with us!"]},
    "findingout": {"skill": "asking questions and checking answers", "ages": "ages 5 to 9",
                   "tags": ["research", "askingquestions", "thinkingskills", "curiouskids"],
                   "hooks": ["Ask, look, check: find any answer!", "Be a curious kid with us!"]},
    "leadership": {"skill": "the habits of a good leader", "ages": "ages 5 to 10",
                   "tags": ["leadership", "leadershipforkids", "teamwork", "lifeskills"],
                   "hooks": ["Be a good leader with us!", "Four habits of a great leader!"]},
    "reporting": {"skill": "telling a report with who, what and where", "ages": "ages 5 to 9",
                  "tags": ["reporting", "storytelling", "speakingskills", "kidscommunication"],
                  "hooks": ["Who, what, where? Tell a report!", "Practice speaking with us!"]},
}
COMMON_TAGS = ["kidslearning", "educationalvideos", "cartoonsforkids", "kidssongs", "learningforkids"]
FALLBACK = {"skill": "learning something new", "ages": "ages 3 to 10",
            "tags": ["kidseducation"], "hooks": ["Learn with us!"]}


def _info(lesson):
    return TOPIC_INFO.get(lesson.get("topic"), FALLBACK)


STOPWORDS = {"a", "an", "the", "and", "or", "with", "of", "for", "to", "in", "on", "at", "by", "from",
             "is", "are", "it", "its", "this", "that", "let", "lets", "let's", "us", "our", "we", "you",
             "your", "my", "me", "how", "what", "can", "do", "does", "part"}


def title_keywords(title, n=3):
    """The first `n` keywords of a video title: the words of the main title (before any '|', '(' or ':'),
    skipping filler words like 'the' and 'and' and bare numbers (a hashtag cannot be only digits). Example: 'Baby Animals Names | Song for Kids' ->
    ['Baby', 'Animals', 'Names']."""
    main = re.split(r"\s[|\-\u2013\u2014]\s|[(:]", title)[0]
    out = []
    for raw in re.findall(r"[A-Za-z0-9']+", main):
        w = raw.strip("'")
        if (w and not w.isdigit() and w.lower() not in STOPWORDS
                and w.lower() not in {x.lower() for x in out}):
            out.append(w)
        if len(out) == n:
            break
    return out


def keyword_tags(title, n=3):
    return ["#" + re.sub(r"[^a-z0-9]", "", w.lower()) for w in title_keywords(title, n)]


def hashtags(lesson, n):
    """The title's first three keywords always come first, then the topic and common tags."""
    seen, out = set(), []
    for tag in keyword_tags(lesson["title"]) + ["#" + t for t in _info(lesson)["tags"] + COMMON_TAGS]:
        if tag not in seen and len(tag) > 1:
            seen.add(tag)
            out.append(tag)
    return out[:n]


def kid_names(lesson):
    names = []
    for sc in lesson["scenes"]:
        for kid in sc.get("kids", []):
            if kid.get("name") and kid["name"] not in names:
                names.append(kid["name"])
    return names


def youtube(lesson):
    info = _info(lesson)
    names = " and ".join(kid_names(lesson)) or "our friends"
    tags = hashtags(lesson, 8)  # YouTube ignores hashtags if there are more than 15
    keywords = " ".join(title_keywords(lesson["title"]))  # first three title keywords open the description
    opening = f"{keywords}: {lesson.get('description', '')}".strip() if keywords else lesson.get("description", "")
    description = "\n".join([
        opening,
        "",
        "In this video:",
        f"• {names} practice {info['skill']}",
        f"• Short, gentle sentences made for kids {info['ages']}",
        "• Everyday things kids can count, add and share",
        "",
        "A new lesson every day. Subscribe so you never miss one!",
        "",
        " ".join(tags),
        "",
        "For parents: no violence or scary content. The voice is computer-generated.",
    ])
    search_tags = list(lesson.get("tags", [])) + [t[1:] for t in tags]
    return {"title": lesson["title"][:100], "description": description,
            "tags": list(dict.fromkeys(search_tags))}


def tiktok(lesson):
    info = _info(lesson)
    short_title = lesson["title"].split("|")[0].strip()
    hook = info["hooks"][zlib.crc32(lesson["title"].encode()) % len(info["hooks"])]
    caption = f"{short_title}! {hook}\n\n" + " ".join(hashtags(lesson, 5))
    return {"caption": caption[:2200], "is_aigc": True}  # voice is AI-generated: label it


def write_metadata(lesson, out_dir):
    out = Path(out_dir)
    (out / "meta.json").write_text(json.dumps(youtube(lesson), indent=2, ensure_ascii=False))
    (out / "tiktok.json").write_text(json.dumps(tiktok(lesson), indent=2, ensure_ascii=False))
