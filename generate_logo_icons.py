import os
import subprocess
from PIL import Image

STATIC_DIR = r"d:\new_registro_elettronico\static"
ICONS_DIR = os.path.join(STATIC_DIR, "icons")
os.makedirs(ICONS_DIR, exist_ok=True)

# Official FontAwesome 6 Graduation Cap Path
FA_PATH = "M320 32c-8.1 0-16.1 1.4-23.7 4.1L15.8 137.4C6.3 140.9 0 149.9 0 160s6.3 19.1 15.8 22.6l57.9 20.9C57.3 229.3 48 259.8 48 291.9l0 28.1c0 28.4-10.8 57.7-22.3 80.8c-6.5 13-13.9 25.8-22.5 37.6C0 442.7-.9 448.3 .9 453.4s6 8.9 11.2 10.2l64 16c4.2 1.1 8.7 .3 12.4-2s6.3-6.1 7.1-10.4c8.6-42.8 4.3-81.2-2.1-108.7C90.3 344.3 86 329.8 80 316.5l0-24.6c0-30.2 10.2-58.7 27.9-81.5c12.9-15.5 29.6-28 49.2-35.7l157-61.7c8.2-3.2 17.5 .8 20.7 9s-.8 17.5-9 20.7l-157 61.7c-12.4 4.9-23.3 12.4-32.2 21.6l159.6 57.6c7.6 2.7 15.6 4.1 23.7 4.1s16.1-1.4 23.7-4.1L624.2 182.6c9.5-3.4 15.8-12.5 15.8-22.6s-6.3-19.1-15.8-22.6L343.7 36.1C336.1 33.4 328.1 32 320 32zM128 408c0 35.3 86 72 192 72s192-36.7 192-72L496.7 262.6 354.5 314c-11.1 4-22.8 6-34.5 6s-23.5-2-34.5-6L143.3 262.6 128 408z"

# 1. Standard Logo SVG (Clean rounded squircle with exact FontAwesome graduation cap)
svg_standard = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#3b82f6"/>
      <stop offset="100%" stop-color="#1d4ed8"/>
    </linearGradient>
  </defs>
  
  <!-- Background Squircle (Exact 29% radius match) -->
  <rect width="512" height="512" rx="148" ry="148" fill="url(#bgGrad)"/>
  
  <!-- Official FontAwesome 6 Graduation Cap Icon -->
  <g transform="translate(108, 138) scale(0.46)" fill="#ffffff">
    <path d="{FA_PATH}"/>
  </g>
</svg>
"""

# 2. Maskable Icon SVG (Full bleed for Android adaptive icons)
svg_maskable = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#3b82f6"/>
      <stop offset="100%" stop-color="#1d4ed8"/>
    </linearGradient>
  </defs>
  
  <!-- Full Bleed Background -->
  <rect width="512" height="512" fill="url(#bgGrad)"/>
  
  <!-- Centered inside safe zone -->
  <g transform="translate(136, 160) scale(0.375)" fill="#ffffff">
    <path d="{FA_PATH}"/>
  </g>
</svg>
"""

# Save SVGs
svg_path = os.path.join(ICONS_DIR, "logo.svg")
with open(svg_path, "w", encoding="utf-8") as f:
    f.write(svg_standard)

svg_maskable_path = os.path.join(ICONS_DIR, "logo-maskable.svg")
with open(svg_maskable_path, "w", encoding="utf-8") as f:
    f.write(svg_maskable)

# HTML render pages for headless Chrome
html_standard = f"""<!DOCTYPE html>
<html>
<head>
<style>
  html, body {{ margin:0; padding:0; width:512px; height:512px; overflow:hidden; background:transparent; }}
</style>
</head>
<body>
{svg_standard}
</body>
</html>"""

html_maskable = f"""<!DOCTYPE html>
<html>
<head>
<style>
  html, body {{ margin:0; padding:0; width:512px; height:512px; overflow:hidden; background:transparent; }}
</style>
</head>
<body>
{svg_maskable}
</body>
</html>"""

temp_html_std = os.path.join(ICONS_DIR, "_temp_render_std.html")
temp_html_mask = os.path.join(ICONS_DIR, "_temp_render_mask.html")

with open(temp_html_std, "w", encoding="utf-8") as f:
    f.write(html_standard)

with open(temp_html_mask, "w", encoding="utf-8") as f:
    f.write(html_maskable)

chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
if not os.path.exists(chrome_path):
    chrome_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

raw_std_png = os.path.join(ICONS_DIR, "_raw_std.png")
raw_mask_png = os.path.join(ICONS_DIR, "_raw_mask.png")

# Render Standard 512x512 (with 2x scale for ultra crisp rendering)
cmd1 = [
    chrome_path,
    "--headless=new",
    "--disable-gpu",
    "--force-device-scale-factor=2",
    "--window-size=512,512",
    f"--screenshot={raw_std_png}",
    temp_html_std
]
subprocess.run(cmd1, check=True)

# Render Maskable 512x512
cmd2 = [
    chrome_path,
    "--headless=new",
    "--disable-gpu",
    "--force-device-scale-factor=2",
    "--window-size=512,512",
    f"--screenshot={raw_mask_png}",
    temp_html_mask
]
subprocess.run(cmd2, check=True)

# Process with PIL
img_std = Image.open(raw_std_png).convert("RGBA").resize((512, 512), Image.Resampling.LANCZOS)
img_mask = Image.open(raw_mask_png).convert("RGBA").resize((512, 512), Image.Resampling.LANCZOS)

# 1. 512x512 icons
img_std.save(os.path.join(ICONS_DIR, "icon-512.png"), "PNG")
img_std.save(os.path.join(ICONS_DIR, "logo.png"), "PNG")
img_std.save(os.path.join(ICONS_DIR, "mia_icona.png"), "PNG")
img_mask.save(os.path.join(ICONS_DIR, "icon-512-maskable.png"), "PNG")

# 2. 192x192 icons
img_192 = img_std.resize((192, 192), Image.Resampling.LANCZOS)
img_192.save(os.path.join(ICONS_DIR, "icon-192.png"), "PNG")

img_mask_192 = img_mask.resize((192, 192), Image.Resampling.LANCZOS)
img_mask_192.save(os.path.join(ICONS_DIR, "icon-192-maskable.png"), "PNG")

# 3. Apple touch icon 180x180
img_180 = img_std.resize((180, 180), Image.Resampling.LANCZOS)
img_180.save(os.path.join(ICONS_DIR, "apple-touch-icon.png"), "PNG")

# 4. Favicon PNGs
img_32 = img_std.resize((32, 32), Image.Resampling.LANCZOS)
img_32.save(os.path.join(ICONS_DIR, "favicon-32x32.png"), "PNG")

img_16 = img_std.resize((16, 16), Image.Resampling.LANCZOS)
img_16.save(os.path.join(ICONS_DIR, "favicon-16x16.png"), "PNG")

# 5. Favicon ICO (Multi-resolution)
img_std.save(os.path.join(STATIC_DIR, "favicon.ico"), format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
img_std.save(os.path.join(ICONS_DIR, "favicon.ico"), format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])

# Cleanup
for f in [temp_html_std, temp_html_mask, raw_std_png, raw_mask_png]:
    if os.path.exists(f):
        os.remove(f)

print("Exact FontAwesome 6 logo and all icon variants created successfully!")
