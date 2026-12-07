import importlib.util
from pathlib import Path

from pulse_admin.templatetags import pulse_admin as tags

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("minify_css", ROOT / "scripts" / "minify_css.py")
minify_css = importlib.util.module_from_spec(spec)
spec.loader.exec_module(minify_css)


def test_minified_css_is_up_to_date():
    """pulse.min.css is what browsers load: regenerate it after editing pulse.css
    with `python scripts/minify_css.py`."""
    assert minify_css.main(["--check"]) == 0


def test_minifier_keeps_strings_and_drops_comments():
    css = '/* note */\n.a  >  .b ,\n.c {\n  content: " /* kept */ ";\n  margin : 0 ;\n}\n'
    assert minify_css.minify(css) == '.a > .b,.c{content:" /* kept */ ";margin :0}\n'


def test_asset_version_is_a_stable_content_hash():
    first = tags.asset_version()
    assert len(first) == 10 and first == tags.asset_version()
