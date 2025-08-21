
import streamlit as st
from agent import ApplicantProfile, RunState
from browser import run_apply_flow
from pathlib import Path
import time, os

st.set_page_config(page_title="Job Application Copilot (MVP)", layout="wide")

if "state" not in st.session_state:
    st.session_state.state = None
if "screenshot_dir" not in st.session_state:
    st.session_state.screenshot_dir = None

st.title("🧭 Job Application Copilot — Streamlit MVP")

with st.sidebar:
    st.header("Applicant Profile")
    first = st.text_input("First Name", value=st.session_state.get("first",""))
    last = st.text_input("Last Name", value=st.session_state.get("last",""))
    email = st.text_input("Email", value=st.session_state.get("email",""))
    phone = st.text_input("Phone", value=st.session_state.get("phone",""))
    address = st.text_area("Address", value=st.session_state.get("address",""))
    linkedin = st.text_input("LinkedIn URL", value=st.session_state.get("linkedin",""))
    work_auth = st.text_input("Work Authorization", value=st.session_state.get("work_auth",""))
    salary = st.text_input("Salary Expectation", value=st.session_state.get("salary",""))

    resume_file = st.file_uploader("Resume (PDF/Doc)", type=["pdf","doc","docx"])
    cover_file = st.file_uploader("Cover Letter (optional)", type=["pdf","doc","docx"])

    st.session_state.update(dict(first=first,last=last,email=email,phone=phone,
                                 address=address,linkedin=linkedin,work_auth=work_auth,
                                 salary=salary))

url = st.text_input("Job URL", placeholder="https://...")
col_a, col_b, col_c = st.columns([1,1,2])
start_clicked = col_a.button("Start Run ▶")

log_box = st.container()
img_box = st.container()
hitl_box = st.container()

def persist_uploaded(fileobj, namehint):
    if not fileobj:
        return None
    updir = Path(".uploads")
    updir.mkdir(exist_ok=True)
    out = updir / f"{int(time.time())}_{namehint}"
    with open(out, "wb") as f:
        f.write(fileobj.read())
    return str(out)

if start_clicked and url:
    profile = ApplicantProfile(
        first_name=first, last_name=last, email=email, phone=phone,
        address=address, linkedin=linkedin, work_auth=work_auth,
        salary_expectation=salary
    )

    resume_path = persist_uploaded(resume_file, "resume")
    cover_path = persist_uploaded(cover_file, "cover") if cover_file else None

    state = RunState(url=url, profile=profile, resume_path=resume_path, cover_path=cover_path)
    st.session_state.state = state

    shot_dir = Path(".shots") / f"run_{int(time.time())}"
    shot_dir.mkdir(parents=True, exist_ok=True)
    st.session_state.screenshot_dir = str(shot_dir)

    with st.spinner("Running Playwright… (a Chromium window should pop up)"):
        run_apply_flow(state, st.session_state.screenshot_dir)

state = st.session_state.get("state")
if state:
    with log_box:
        st.subheader("Run Log")
        for ev in state.events[-200:]:
            ts = time.strftime('%H:%M:%S', time.localtime(ev.ts))
            st.write(f"**[{ts}] {ev.kind.upper()}** — {ev.message}")
            if ev.data:
                st.code(ev.data)

    with img_box:
        st.subheader("Screens")
        if st.session_state.screenshot_dir and os.path.isdir(st.session_state.screenshot_dir):
            pngs = sorted([p for p in os.listdir(st.session_state.screenshot_dir) if p.endswith(".png")])
            for p in pngs[-6:]:
                st.image(str(Path(st.session_state.screenshot_dir) / p), caption=p, use_column_width=True)

    if state.blocked == "captcha_detected":
        with hitl_box:
            st.warning("Captcha detected. Solve it in the visible browser, then click Continue.")
            if st.button("Continue ▶"):
                run_apply_flow(state, st.session_state.screenshot_dir)

    if state.blocked == "missing_fields":
        with hitl_box:
            st.warning("Missing required answers. Provide a few ad-hoc answers below (key=value) then Continue.")
            a1 = st.text_input("Ad-hoc Answer 1", key="adhoc1")
            a2 = st.text_input("Ad-hoc Answer 2", key="adhoc2")
            a3 = st.text_input("Ad-hoc Answer 3", key="adhoc3")

            def parse_kv(s):
                if "=" in s:
                    k,v = s.split("=",1)
                    return k.strip(), v.strip()
                return None

            if st.button("Continue ▶", key="continue_missing"):
                for s in [a1,a2,a3]:
                    kv = parse_kv(s) if s else None
                    if kv:
                        k,v = kv
                        state.answers[k] = v
                state.blocked = None
                run_apply_flow(state, st.session_state.screenshot_dir)

    if state.done:
        st.success("Run finished. You can start a new run or adjust profile and try another URL.")
