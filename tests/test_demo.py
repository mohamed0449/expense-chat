"""In the public demo, visitors must not see each other's expenses."""

from streamlit.testing.v1 import AppTest

import demo
import storage


def open_page(visitor: str = "") -> AppTest:
    page = AppTest.from_file("../chat.py")
    if visitor:
        page.query_params["visitor"] = visitor
    page.run()
    assert not page.exception
    return page


def test_every_visitor_gets_a_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(demo, "DEMO", True)
    monkeypatch.setattr(storage, "DATA", tmp_path)
    first, second = open_page(), open_page()
    ids = [page.session_state["visitor"] for page in (first, second)]
    assert ids[0] != ids[1] and "Public demo" in first.info[0].value
    assert open_page(ids[0]).session_state["visitor"] == ids[0]     # after a refresh
    assert open_page("../../etc").session_state["visitor"] != "../../etc"


def test_the_normal_app_has_no_demo_parts(monkeypatch, tmp_path):
    monkeypatch.setattr(demo, "DEMO", False)
    monkeypatch.setattr(storage, "DATA", tmp_path)
    assert "visitor" not in open_page().session_state and storage.data_folder() == tmp_path
