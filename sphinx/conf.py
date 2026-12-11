from importlib.metadata import version as installed_version


project = "cliha"
copyright = "2026, Pavel Kulyov"
author = "Pavel Kulyov"
# The version of the installed package, which pyproject.toml defines.
release = version = installed_version("cliha")

extensions = []
templates_path = ["_templates"]
exclude_patterns = []

html_theme = "alabaster"
html_theme_options = {
    # The default is 940px, which leaves about 80 characters per line. This
    # must be a plain length: the theme also uses it as the breakpoint below
    # which it switches to the single-column layout.
    "page_width": "1200px",
    # Sphinx caps the text column at 800px; let it take the rest of the page.
    "body_max_width": "none",
    # The logo in the sidebar, with the name and the version under it.
    "logo": "cliha-logo.svg",
    "logo_name": f"{project} {release}",
}
html_static_path = ["_static"]
html_favicon = "_static/cliha-icon.svg"
