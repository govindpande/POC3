from __future__ import annotations
from typing import Optional
from playwright.sync_api import sync_playwright, Page
from pathlib import Path
import time, re

COMMON_FIELD_KEYS = {
    'first_name': ['first name','given name','firstname','first'],
    'last_name': ['last name','surname','family name','lastname','last'],
    'email': ['email','e-mail'],
    'phone': ['phone','mobile','telephone'],
    'address': ['address','street'],
    'linkedin': ['linkedin','linkedin url','linkedin profile'],
    'work_auth': ['work authorization','work eligibility','work permit','legally authorized'],
    'salary_expectation': ['salary','compensation','pay expectation','expected salary','desired salary'],
    'resume': ['resume','cv'],
    'cover_letter': ['cover letter'],
}

def _match_key(label_text: str) -> Optional[str]:
    lt = (label_text or '').lower().strip()
    for key, synonyms in COMMON_FIELD_KEYS.items():
        for s in synonyms:
            if s in lt:
                return key
    return None

def _safe_fill_by_label(page: Page, label: str, value: str) -> bool:
    try:
        locator = page.get_by_label(label, exact=False)
        locator.first.fill(value, timeout=1500)
        return True
    except Exception:
        try:
            locator = page.get_by_placeholder(label, exact=False)
            locator.first.fill(value, timeout=1500)
            return True
        except Exception:
            return False

def _detect_captcha(page: Page) -> bool:
    try:
        for f in page.frames:
            url = f.url or ''
            if ('recaptcha' in url) or ('hcaptcha' in url):
                return True
        if page.locator("iframe[src*='recaptcha'], iframe[src*='hcaptcha']").count() > 0:
            return True
    except Exception:
        pass
    return False

def _take_screenshot(page: Page, out_path: str) -> str:
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=out_path, full_page=True)
    return out_path

def run_apply_flow(state, screenshot_dir: str) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        try:
            state.log('nav', f'Opening {state.url}')
            page.goto(state.url, wait_until='domcontentloaded', timeout=60000)
            time.sleep(1)
            _take_screenshot(page, f"{screenshot_dir}/step_0.png")

            if _detect_captcha(page):
                state.blocked = 'captcha_detected'
                state.log('hitl', 'Captcha detected. Please solve it in the visible browser, then click Continue in the app.')
                return

            labels = page.locator('label').all_text_contents()
            for lbl in labels:
                key = _match_key(lbl)
                if not key:
                    continue
                val = getattr(state.profile, key, None) or state.answers.get(key)
                if val:
                    _safe_fill_by_label(page, lbl, val)

            for key in ['email','phone','linkedin']:
                val = getattr(state.profile, key, '') or state.answers.get(key)
                if not val:
                    continue
                sel = f"input[name*='{key}'], input[id*='{key}']"
                try:
                    if page.locator(sel).count() > 0:
                        page.locator(sel).first.fill(val, timeout=1500)
                except Exception:
                    pass

            _take_screenshot(page, f"{screenshot_dir}/step_1_filled.png")

            if state.resume_path:
                uploaded = False
                try:
                    fis = page.locator("input[type='file']")
                    if fis.count() > 0:
                        fis.first.set_input_files(state.resume_path)
                        uploaded = True
                except Exception:
                    pass
                if not uploaded:
                    try:
                        with page.expect_file_chooser(timeout=1500) as fc_info:
                            btns = page.get_by_role('button').filter(has_text=re.compile('upload|resume|cv', re.I))
                            if btns.count() > 0:
                                btns.first.click()
                            else:
                                page.locator('text=/upload/i').first.click(timeout=1500)
                        fc = fc_info.value
                        fc.set_files(state.resume_path)
                        uploaded = True
                    except Exception:
                        pass
                if uploaded:
                    state.log('upload', f"Uploaded resume '{state.resume_path}'")
                    _take_screenshot(page, f"{screenshot_dir}/step_2_upload.png")

            try:
                req = page.locator("[aria-required='true'], input[required], select[required], textarea[required]")
                if req.count() > 0:
                    state.blocked = 'missing_fields'
                    state.log('hitl', 'Missing required answers. Provide values and click Continue.')
                    return
            except Exception:
                pass

            submitted = False
            try:
                btn = page.get_by_role('button', name=re.compile('submit|apply|continue|next', re.I))
                if btn.count() > 0:
                    btn.first.click(timeout=2000)
                    submitted = True
            except Exception:
                pass

            if submitted:
                state.log('submit', 'Clicked submit/apply/continue')
                time.sleep(2)
                _take_screenshot(page, f"{screenshot_dir}/step_3_submit.png")
            else:
                state.log('info', 'No obvious submit button found. Submit manually if needed.')
                _take_screenshot(page, f"{screenshot_dir}/step_3_no_submit.png")

            state.done = True
            state.blocked = None
            state.log('done', 'Run finished (success or manual submission).')

        finally:
            time.sleep(2)
            # browser.close()