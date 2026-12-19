"""The /api/videos catalog must only list ISL clips that are really bundled and credited."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.videos import load_catalog
from app.main import app

client = TestClient(app)
PUBLIC_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public"


def test_catalog_lists_bundled_videos_with_licence():
    res = client.get("/api/videos/catalog")
    assert res.status_code == 200
    videos = res.json()
    assert len(videos) == 27
    assert sum(len(v["recordings"]) for v in videos) == 46
    for v in videos:
        assert v["license"] == "CC BY 4.0"
        assert "doi.org/10.17632/" in v["source_attribution"]
        assert v["phrases"], f"{v['id']} is not linked to any phrase"
        for rec in v["recordings"]:
            assert rec["video_url"] == f"/videos/isl/{rec['id']}.mp4"
            assert rec["poster_url"] == f"/videos/isl/{rec['id']}.jpg"
    # nothing from the old placeholder catalog
    assert not any("demonstration" in r["video_url"] for v in videos for r in v["recordings"])


@pytest.mark.skipif(not (PUBLIC_DIR / "videos" / "isl").is_dir(), reason="frontend video folder not present")
def test_every_listed_recording_exists_on_disk():
    missing = [
        url
        for v in load_catalog().videos
        for rec in v.recordings
        for url in (rec.video_url, rec.poster_url)
        if not (PUBLIC_DIR / url.lstrip("/")).is_file()
    ]
    assert missing == []


def test_category_filter_by_situation_and_place():
    restaurant = {v["id"] for v in client.get("/api/videos/catalog", params={"category": "restaurant"}).json()}
    assert {"hungry", "bring_water", "pour_water", "food_tasty"} <= restaurant
    railway = {v["id"] for v in client.get("/api/videos/catalog", params={"category": "railway"}).json()}
    assert "train_leave" in railway and "ticket_cost" in railway
    assert client.get("/api/videos/catalog", params={"category": "nowhere"}).json() == []


def test_search_in_english_telugu_hindi():
    def ids(q):
        return {v["id"] for v in client.get("/api/videos/search", params={"q": q}).json()}
    assert "i_need_water" in ids("water")
    assert "i_need_water" in ids("నీళ్లు")
    assert "i_need_water" in ids("पानी")
    assert ids("train leave") == {"train_leave"}
    assert ids("zzzz") == set()
    assert client.get("/api/videos/search", params={"q": ""}).status_code == 422


def test_sources_endpoint():
    res = client.get("/api/videos/sources")
    assert res.status_code == 200
    body = res.json()
    assert set(body["sources"]) == {"isl_csltr", "islvt"}
    assert all(s["license"] == "CC BY 4.0" for s in body["sources"].values())
    assert "audio removed" in body["changes_note"]
