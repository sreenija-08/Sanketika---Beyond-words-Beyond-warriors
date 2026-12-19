"""Catalog of the real ISL sentence videos bundled with the frontend.

The data comes from app/data/isl_video_catalog.json, which is exported from
frontend/src/data/scenarioPhrases.js (`npm run export:isl-catalog` in frontend/).
Every clip is a re-encoded recording from an openly licensed (CC BY 4.0) ISL dataset;
the video files themselves are served by the frontend from /videos/isl/.
"""
import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, Query, status
from pydantic import BaseModel

router = APIRouter(prefix="/videos", tags=["ISL Video Guides"])

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "isl_video_catalog.json"


class VideoSource(BaseModel):
    short: str
    title: str
    authors: str
    signers: str
    license: str
    licenseUrl: str
    url: str
    year: int


class VideoRecording(BaseModel):
    id: str
    video_url: str
    poster_url: str


class VideoPhrase(BaseModel):
    id: str
    en: str
    te: str
    hi: str
    situation: str
    places: List[str]


class IslVideoItem(BaseModel):
    id: str
    signed_sentence: str
    gloss: Optional[str] = None
    source: str
    source_attribution: str
    license: str
    recordings: List[VideoRecording]
    phrases: List[VideoPhrase]


class IslVideoCatalog(BaseModel):
    changes_note: str
    translations_note: str
    situations: Dict[str, str]
    sources: Dict[str, VideoSource]
    videos: List[IslVideoItem]


@lru_cache(maxsize=1)
def load_catalog() -> IslVideoCatalog:
    raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    sources = {key: VideoSource(**value) for key, value in raw["sources"].items()}
    videos = []
    for item in raw["videos"]:
        src = sources[item["source"]]
        videos.append(IslVideoItem(
            **item,
            source_attribution=f"{src.title}, {src.authors}, {src.year}. {src.url}",
            license=src.license,
        ))
    return IslVideoCatalog(
        changes_note=raw["changes_note"],
        translations_note=raw["translations_note"],
        situations=raw["situations"],
        sources=sources,
        videos=videos,
    )


def _matches_category(item: IslVideoItem, category: str) -> bool:
    key = category.lower().strip()
    return any(p.situation == key or key in p.places for p in item.phrases)


@router.get(
    "/catalog",
    response_model=List[IslVideoItem],
    status_code=status.HTTP_200_OK,
    summary="List the bundled ISL sentence videos",
)
def get_video_catalog(
    category: Optional[str] = Query(
        None, description="Optional situation (e.g. hospital, restaurant) or place (e.g. railway, bank) filter"
    )
):
    """Returns every bundled ISL video with its dataset label, recordings, source and linked phrases."""
    videos = load_catalog().videos
    if category:
        return [v for v in videos if _matches_category(v, category)]
    return videos


@router.get(
    "/sources",
    response_model=IslVideoCatalog,
    status_code=status.HTTP_200_OK,
    summary="Full ISL video catalog with sources, licence and notes",
)
def get_video_sources():
    return load_catalog()


@router.get(
    "/search",
    response_model=List[IslVideoItem],
    status_code=status.HTTP_200_OK,
    summary="Search ISL videos by keyword",
)
def search_videos(
    q: str = Query(..., min_length=1, description="Keyword in English, Telugu or Hindi")
):
    words = [w for w in q.lower().split() if w]
    results = []
    for v in load_catalog().videos:
        text = " ".join(
            [v.signed_sentence, v.gloss or ""]
            + [f"{p.en} {p.te} {p.hi} {p.situation} {' '.join(p.places)}" for p in v.phrases]
        ).lower()
        if all(w in text for w in words):
            results.append(v)
    return results
