from pathlib import Path
from datetime import datetime
import shutil

root = Path.cwd()
css_path = root / "assets/marketplace-mega-menu.css"
js_path = root / "assets/marketplace-mega-menu.js"

assert css_path.exists(), "Mega-menu CSS missing"
assert js_path.exists(), "Mega-menu JS missing"

css = css_path.read_text()
js = js_path.read_text()

marker = "/* NAVIGATION HARDENING V1 */"

if marker in css:
    raise SystemExit("Hardening CSS already installed.")

# Verify the expected JS before touching anything.
required = [
    "function showPage(id)",
    "function resetMobile()",
    "mobile.showModal();",
    "mobile?.addEventListener('click'",
    "document.addEventListener('pointerdown'",
]

for text in required:
    if text not in js:
        raise SystemExit(f"Unexpected JS structure: {text}")

backup = root.parent / (
    "navigation-hardening-backup-"
    + datetime.now().strftime("%Y%m%d-%H%M%S")
)
backup.mkdir()

shutil.copy2(css_path, backup / css_path.name)
shutil.copy2(js_path, backup / js_path.name)

# Improve mobile accessibility.
js = js.replace(
    "mobile.showModal();",
    """mobile.showModal();
      toggle.setAttribute('aria-expanded', 'true');""",
    1
)

js = js.replace(
    """mobile?.addEventListener('close', () => {
      toggle?.focus();
    }, { signal });""",
    """mobile?.addEventListener('close', () => {
      toggle?.setAttribute('aria-expanded', 'false');
      toggle?.focus();
    }, { signal });""",
    1
)

# Prevent page navigation clicks from leaving an open dialog.
js = js.replace(
    """mobile?.addEventListener('click', event => {
      if (event.target.closest('.botanical-mobile__close')) {""",
    """mobile?.addEventListener('click', event => {
      const destination = event.target.closest('a[href]');
      if (destination && !destination.hasAttribute('target')) {
        mobile.close();
        return;
      }

      if (event.target.closest('.botanical-mobile__close')) {""",
    1
)

css += """

/* NAVIGATION HARDENING V1 */

/* Keep the desktop dropdown inside the available viewport. */
.header__dropdown-panel.botanical-mega {
  box-sizing: border-box;
  max-width: min(1200px, calc(100vw - 32px));
  max-height: min(75vh, 760px);
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
}

/* Flexible columns: preserve the merchant-selected count,
   but allow individual groups to shrink gracefully. */
.botanical-mega__links {
  min-width: 0;
}

.botanical-mega__group,
.botanical-mega__children,
.botanical-mega__content,
.botanical-mega__inner {
  min-width: 0;
}

.botanical-mega__heading,
.botanical-mega__children a {
  overflow-wrap: anywhere;
}

/* Keep imagery proportional without stretching cards. */
.botanical-mega__thumbnail img,
.botanical-mega__feature img,
.botanical-mobile__feature img,
.botanical-mobile__collection-grid img {
  display: block;
  max-width: 100%;
}

/* Hidden mobile pages must actually stay hidden. */
.botanical-mobile__page[hidden],
.botanical-mobile__back[hidden] {
  display: none !important;
}

/* Make the mobile menu scrollable on shorter screens. */
.botanical-mobile {
  box-sizing: border-box;
  max-height: 100dvh;
  overscroll-behavior: contain;
}

.botanical-mobile__shell {
  box-sizing: border-box;
  max-height: 100dvh;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.botanical-mobile__item a,
.botanical-mobile__item button {
  overflow-wrap: anywhere;
}

/* Responsive desktop/tablet layouts. */
@media (min-width: 750px) and (max-width: 1100px) {
  .botanical-mega__links {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .botanical-mega__feature {
    max-width: 100%;
  }
}

@media (max-width: 749px) {
  .botanical-mega {
    max-width: 100%;
  }

  .botanical-mobile__page {
    min-width: 0;
  }
}
"""

css_path.write_text(css)
js_path.write_text(js)

print("Navigation hardening installed.")
print("Backup:", backup)
print("Changed: CSS + mega-menu JS")
print("Header schema and Liquid snippets untouched.")
