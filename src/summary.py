"""Major summary: the answer to a short input such as "AI?" or "AI전공".

The summary has three parts, in a fixed order:
  1. Completion credits and required courses  - extracted by Python (regular expressions)
     from the official PDFs, so the numbers cannot be misread by the LLM.
  2. Courses offered this semester             - a table built by Python directly from the
     개설강좌일람표 (code, name, credits, professor, time/room).
  3. Registration rules                         - the LLM summarizes a fixed set of retrieved
     guidance passages into short bullet points with page citations (one LLM call).
Only part 3 uses the LLM; parts 1 and 2 are copied from the sources.
"""

import re

from src.config import STUDENT_PROFILE, TARGET_SEMESTER
from src.llm import chat
from src.prompts import RULES_SUMMARY_PROMPT

DEGREE_ROWS = [("석사", "석사과정"), ("박사", "박사과정"), ("석ㆍ박사통합", "석·박사통합과정")]
RULE_QUERIES = ["학기당 이수학점 수강 신청 학점 10학점 이내", "수강신청 일정 희망과목담기 1차 2차",
                "수강취소 2과목 이내", "논문연구 이수 한 학기에 1강좌", "재이수 C+ 이하"]


def _join_lines(text):
    """Undo PDF line wrapping inside Korean words ("박사과정\n에서" -> "박사과정에서")."""
    text = re.sub(r"(?<=[가-힣])\n(?=[가-힣])", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _pages(documents, source_id):
    return next(d for d in documents if d["id"] == source_id)


def completion_credits(documents):
    """Parse the '영역별 수료학점' table: one line per degree, e.g.
    '석사 18학점 이상 6학점 24학점이상' -> major 18, thesis research 6, total 24."""
    doc = _pages(documents, "curriculum")
    for page_no, text in enumerate(doc["pages"], start=1):
        if "영역별 수료학점" not in text:
            continue
        rows = []
        for key, label in DEGREE_ROWS:
            m = re.search(rf"^{re.escape(key)}\s+(\d+)학점\s*이상\s+(\d+)학점\s+(\d+)학점\s*이상", text, re.M)
            if m:
                rows.append({"degree": label, "major": m.group(1), "thesis": m.group(2), "total": m.group(3)})
        note = re.search(r"※\s*(일반선택은[^\n]+)", text)
        return {"rows": rows, "note": note.group(1).strip() if note else None,
                "source": doc["title"], "page": page_no, "url": doc["url"]}
    return None


def required_courses(documents, major):
    """Required non-credit courses (e.g. 연구윤리및연구관리(RD7300601)) and any
    major-specific requirement sentence, from the semester guidance."""
    doc = _pages(documents, "semester_guidance")
    courses, major_note, page_found = [], None, None
    for page_no, text in enumerate(doc["pages"], start=1):
        for m in re.finditer(r"§\s*([^\n(]+)\(([A-Z]{2}\d{7})\)\s*이수\n(.*?)(?=\n§|\n\d+\.\s|\Z)", text, re.S):
            block = m.group(3)
            target = re.search(r"이수대상\s*:\s*([^\n]+(?:\n(?![-ü§])[^\n]+)?)", block)
            grading = re.search(r"평가방법\s*:\s*([^\n]+)", block)
            courses.append({"name": m.group(1).strip(), "code": m.group(2),
                            "target": _join_lines(target.group(1)) if target else "",
                            "grading": grading.group(1).strip() if grading else "",
                            "prereq_note": "미이수시 논문연구 수강신청 제한" if "미이수시 논문연구" in block else "",
                            "page": page_no})
            page_found = page_found or page_no
        m = re.search(rf"§\s*({re.escape(major)}의 경우.*?)(?=\n구분|\n§|\n\d+\.\s|\Z)", text, re.S)
        if m and not major_note:
            note = _join_lines(m.group(1))
            major_note = {"text": note, "page": page_no, "deleted": "필수 요건 삭제" in note}
    return {"courses": courses, "major_note": major_note, "source": doc["title"], "url": doc["url"]}


def offered_courses(catalog, major):
    rows = catalog.for_major(major)
    thesis = [r for r in rows if r["name"] == "논문연구"]
    others = [r for r in rows if r["name"] != "논문연구"]
    return {"courses": others, "thesis_sections": thesis,
            "source_file": rows[0]["source_file"] if rows else None}


def rules_context(index):
    seen, chunks = set(), []
    for q in RULE_QUERIES:
        for hit in index.search(q, top_k=2):
            cid = hit["chunk_id"]
            if cid.startswith("semester_guidance") and cid not in seen:
                seen.add(cid)
                chunks.append(index.read_chunk(cid))
    return chunks[:5]


def build_major_summary(major, documents, index, catalog, usage, trace):
    """Return the three-part summary as Markdown."""
    degree = STUDENT_PROFILE["degree"]
    out = [f"## {major} 학사 요약 ({TARGET_SEMESTER}, {degree} 기준)", ""]

    # ---- Part 1: completion credits and required courses (Python)
    out += ["### 1. 수료학점과 필수 이수 요건", ""]
    credits = completion_credits(documents)
    if credits and credits["rows"]:
        out += ["| 과정 | 전공 | 논문연구 | 수료학점 |", "|---|---|---|---|"]
        for r in credits["rows"]:
            mark = " ← 본인 과정" if r["degree"].startswith(degree[:2]) else ""
            out.append(f"| {r['degree']}{mark} | {r['major']}학점 이상 | {r['thesis']}학점 | "
                       f"**{r['total']}학점 이상** |")
        if credits["note"]:
            out.append(f"\n- {credits['note']}")
        out.append(f"\n[출처: {credits['source']} p.{credits['page']}]")
    else:
        out.append("- 수료학점 표를 공식 자료에서 확인할 수 없습니다.")

    req = required_courses(documents, major)
    if req["courses"]:
        out += ["", "**필수 이수 교과목** (학점 없이 졸업요건에 포함)"]
        for c in req["courses"]:
            extra = "; ".join(x for x in (c["target"] and f"대상: {c['target']}", c["grading"] and f"평가: {c['grading']}",
                                          c["prereq_note"]) if x)
            out.append(f"- {c['name']} ({c['code']}): {extra} [출처: {req['source']} p.{c['page']}]")
    if req["major_note"]:
        n = req["major_note"]
        status = " → 문서에 '필수 요건 삭제'로 표시되어 있어 현재는 필수가 아닙니다." if n["deleted"] else ""
        out.append(f"- {major} 관련: “{n['text']}”{status} [출처: {req['source']} p.{n['page']}]")
    trace["tool_calls"].append({"tool": "summary_part1", "args": {"major": major},
                                "hits": [f"curriculum-p{credits['page']}" if credits else None]})

    # ---- Part 2: offered courses (Python, from the course catalogue)
    out += ["", f"### 2. {TARGET_SEMESTER} 개설 과목", ""]
    offered = offered_courses(catalog, major)
    if offered["courses"] or offered["thesis_sections"]:
        out += ["| 교과목 번호 | 교과목명 | 학점 | 교수 | 시간 / 강의실 |", "|---|---|---|---|---|"]
        for c in offered["courses"]:
            out.append(f"| {c['code']} | {c['name']} | {c['credits']} | {c['professor']} | {c['time_room']} |")
        if offered["thesis_sections"]:
            t = offered["thesis_sections"]
            profs = ", ".join(r["professor"] for r in t)
            out.append(f"| {t[0]['code']} | 논문연구 ({len(t)}개 분반) | {t[0]['credits']} | 지도교수별 분반: {profs} | "
                       "지도교수 분반으로 신청 |")
        out.append(f"\n[출처: {TARGET_SEMESTER} 대학원 개설강좌일람표 ({offered['source_file']}), "
                   "학생지원시스템 대학원수강편람]")
    else:
        out.append(f"- {major}의 {TARGET_SEMESTER} 개설강좌일람표가 아직 등록되지 않아 개설 과목을 확인할 수 없습니다.")
    trace["tool_calls"].append({"tool": "summary_part2", "args": {"major": major},
                                "hits": [f"{len(offered['courses'])} courses, {len(offered['thesis_sections'])} 논문연구"]})

    # ---- Part 3: registration rules (LLM summarizes fixed guidance passages)
    out += ["", "### 3. 수강신청 규칙", ""]
    chunks = rules_context(index)
    trace["retrieved_chunks"].extend(c["chunk_id"] for c in chunks)
    context = "\n\n".join(f"[{c['source']} p.{c['page']}]\n{c['text']}" for c in chunks)
    try:
        response = chat([
            {"role": "system", "content": RULES_SUMMARY_PROMPT},
            {"role": "user", "content": f"학생: {degree}, 대상 학기: {TARGET_SEMESTER}\n\n공식 자료:\n{context}"},
        ], usage, temperature=0, max_completion_tokens=1200)
        out.append((response.choices[0].message.content or "").strip())
    except Exception as error:  # noqa: BLE001 - parts 1 and 2 are still useful without part 3
        # Includes DailyLimitReached: the quota only affects this part, so the student still gets parts 1-2.
        trace["error"] = f"{type(error).__name__}: {str(error)[:200]}"
        pages = sorted({c["page"] for c in chunks})
        out.append("- 현재 AI 요약을 생성할 수 없어 규칙 요약을 표시하지 못했습니다. "
                   f"학기 학사 안내 p.{', '.join(map(str, pages))}를 참고하세요.")

    out += ["", "**공식 자료**", f"- {credits['source'] if credits else '교육과정'}: {credits['url'] if credits else ''}",
            f"- {req['source']}: {req['url']}"]
    return "\n".join(out)
