# Browser-driven check of the whole product: signup -> add app -> configure test -> run -> live view -> report.
# Needs backend (ENGINE_MODE=real ALLOW_PRIVATE_TARGETS=true), tests/sample_site.py and the Vite dev server running. See ../README.md
import sys, time
from playwright.sync_api import sync_playwright
B="http://127.0.0.1:5173"
with sync_playwright() as p:
    br=p.chromium.launch(args=["--no-sandbox"]); pg=br.new_page(viewport={"width":1300,"height":900})
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e))); 
    pg.goto(B+"/signup")
    pg.get_by_label("Full name").fill("UI Tester"); pg.get_by_label("Email").fill("ui@example.com")
    pg.locator("input[name=password]").fill("Secret123"); pg.locator("input[name=confirm_password]").fill("Secret123")
    pg.locator("input[name=terms]").check(); pg.get_by_role("button",name="Create account").click()
    pg.wait_for_timeout(1500); print("after signup:",pg.url)
    pg.goto(B+"/applications/new")
    pg.get_by_label("Application name").fill("Sample Shop"); pg.get_by_label("Target URL").fill("http://127.0.0.1:8765")
    pg.get_by_role("button",name="Add Application").click() if pg.get_by_role("button",name="Add Application").count() else pg.locator("form button[type=submit]").click()
    pg.wait_for_timeout(1500); print("after app:",pg.url); pg.screenshot(path="./shots/app.png")
    pg.goto(B+"/tests/new"); pg.wait_for_timeout(1000)
    for step in range(8):
        pg.screenshot(path=f"./shots/wiz{step}.png")
        # step-specific
        if pg.locator("input[name=goal]").count():
            pg.locator("input[name=goal]").fill("Locate the contact page"); pg.get_by_role("button",name="Add goal").click()
            pg.locator("input[name=goal]").fill("Find the pricing page"); pg.get_by_role("button",name="Add goal").click()
        for cb in pg.locator("label.agent-pick__item input[type=checkbox]").all():
            if not cb.is_checked(): cb.check(force=True)
        sel=pg.get_by_role("radio")
        if sel.count() and not pg.locator("input[type=radio]:checked").count(): sel.first.check(force=True)
        sub=pg.locator("button:not(.stepper__btn)",has_text="Start the test")
        if sub.count(): sub.click(); break
        nxt=pg.locator("button:not(.stepper__btn)",has_text="Continue")
        if not nxt.count(): nxt=pg.locator("button:not(.stepper__btn)",has_text="Next")
        nxt.click(); pg.wait_for_timeout(500)
    pg.wait_for_timeout(2500); pg.screenshot(path="./shots/submitted.png"); print(pg.locator("main").inner_text()[:600])
    pg.goto(B+"/simulations"); pg.wait_for_timeout(1000)
    link=pg.locator("a[href^='/simulations/']").first; href=link.get_attribute("href"); print("sim",href)
    sid=href.split("/")[-1]
    pg.goto(B+f"/simulations/{sid}/live"); pg.wait_for_timeout(2500); pg.screenshot(path="./shots/live.png")
    for i in range(60):
        pg.wait_for_timeout(1500)
        if "completed" in pg.locator("main").inner_text()[:400].lower(): break
    pg.screenshot(path="./shots/live_done.png"); print(pg.locator("main").inner_text()[:500])
    pg.goto(B+f"/reports/report_{sid}"); pg.wait_for_timeout(2000); pg.screenshot(path="./shots/report.png",full_page=True)
    print(pg.locator("main").inner_text()[:1800]); print("PAGEERRORS",errs)
    br.close()
