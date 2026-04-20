from lg_control import apps


def test_fubo_is_in_catalog():
    m = apps.meta_for("com.fubo.mobile")
    assert m.name == "FuboTV"
    assert m.color.startswith("#") and len(m.color) == 7


def test_peacock_is_in_catalog():
    m = apps.meta_for("com.peacock.tv")
    assert m.name == "Peacock"


def test_alias_lookup_for_youtube():
    m = apps.meta_for("com.google.app.youtube", title="YouTube on TV")
    assert m.name == "YouTube"


def test_unknown_app_gets_monogram_and_color():
    m = apps.meta_for("com.fake.bespoke", title="Bespoke Streaming")
    assert m.name == "Bespoke Streaming"
    assert m.monogram == "BS"
    assert m.color.startswith("#")


def test_parse_launch_points_filters_dupes_and_bad_rows():
    payload = {"launchPoints": [
        {"id": "netflix", "title": "Netflix"},
        {"id": "netflix", "title": "Netflix"},
        "not-a-dict",
        {"id": "", "title": "empty"},
        {"id": "com.custom.app", "title": "Custom"},
    ]}
    out = apps.parse_launch_points(payload)
    ids = [m.app_id for m in out]
    assert ids == ["netflix", "com.custom.app"]


def test_merge_with_curated_keeps_installed_first():
    installed = apps.parse_launch_points(
        {"launchPoints": [{"id": "netflix", "title": "Netflix"}]}
    )
    merged = apps.merge_with_curated(installed)
    assert merged[0].app_id == "netflix"
    # Plus curated items that are not netflix
    assert any(m.app_id == "com.fubo.mobile" for m in merged)
