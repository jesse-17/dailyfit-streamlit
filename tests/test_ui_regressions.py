from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def test_login_uses_native_card_not_orphan_html_wrapper():
    source = APP.read_text(encoding="utf-8")
    login = source.split("def render_login():", 1)[1].split("def render_header(", 1)[0]
    assert "with st.container(border=True)" in login
    assert 'st.markdown(\'<div class="df-auth-panel">\'' not in login
    assert "</div></div>" not in login


def test_classic_dashboard_and_all_primary_features_are_present():
    source = APP.read_text(encoding="utf-8")
    for feature in [
        "def render_dashboard(", "def render_schedule(", "def render_diet(",
        "def render_progress(", "def render_friends(", "def render_shorts(",
        "def render_trainer(", "def render_account(", "def render_support(",
        "def render_motivation(",
    ]:
        assert feature in source
    assert '"rest": {"label": "Rest day"' in source
    assert "YOUR DAILYFIT" in source


def test_shorts_video_uses_direct_widget_without_split_html_wrapper():
    source = APP.read_text(encoding="utf-8")
    assert 'st.video(short["media_data"]' in source
    assert 'st.markdown(\'<div class="df-short-wrap">\'' not in source
