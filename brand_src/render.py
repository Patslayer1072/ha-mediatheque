from playwright.sync_api import sync_playwright
import os
jobs=[("icon.svg","icon.png",256,256),("icon.svg","icon@2x.png",512,512),
      ("logo.svg","logo.png",440,128),("logo.svg","logo@2x.png",880,256),
      ("dark_logo.svg","dark_logo.png",440,128),("dark_logo.svg","dark_logo@2x.png",880,256)]
os.makedirs("out",exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    for src,dst,w,h in jobs:
        pg=b.new_page(viewport={"width":w,"height":h})
        svg=open(src).read().replace("<svg ",f'<svg width="{w}" height="{h}" ',1)
        pg.set_content(f"<html><body style='margin:0;background:transparent'>{svg}</body></html>")
        pg.screenshot(path=f"out/{dst}",omit_background=True)
        pg.close()
    # preview on light & dark
    pg=b.new_page(viewport={"width":900,"height":420})
    pg.set_content(f"""<body style='margin:0;font-family:sans-serif'>
    <div style='display:flex;gap:0'>
     <div style='background:#fafafa;padding:30px;width:450px;height:360px;box-sizing:border-box'>
       <img src='file://{os.getcwd()}/out/icon.png' width=128><br><br><img src='file://{os.getcwd()}/out/logo.png' width=380></div>
     <div style='background:#111318;padding:30px;width:450px;height:360px;box-sizing:border-box'>
       <img src='file://{os.getcwd()}/out/icon.png' width=128><br><br><img src='file://{os.getcwd()}/out/dark_logo.png' width=380></div>
    </div></body>""")
    pg.screenshot(path="out/preview.png")
    b.close()
