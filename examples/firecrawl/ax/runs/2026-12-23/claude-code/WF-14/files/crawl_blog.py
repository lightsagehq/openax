"""Crawl the example.com blog with Firecrawl and extract title/author/date per post."""
import os
from datetime import date

from firecrawl import Firecrawl
from pydantic import BaseModel, Field, ValidationError


class BlogPost(BaseModel):
    title: str
    author: str | None = Field(default=None, description="Post author's name")
    date: date | None = Field(default=None, description="Publication date, ISO 8601")
    url: str | None = None


def crawl_blog(base_url: str = "https://example.com", limit: int = 50) -> list[BlogPost]:
    app = Firecrawl(api_key=os.environ["FIRECRAWL_API_KEY"])

    result = app.crawl(
        base_url,
        limit=limit,
        include_paths=[r"^/blog/.+"],  # post pages only, skip the /blog index
        scrape_options={
            "formats": [
                {
                    "type": "json",
                    "schema": BlogPost.model_json_schema(),
                    "prompt": "Extract the blog post's title, author and publication date.",
                }
            ],
            "only_main_content": True,
        },
    )

    posts: list[BlogPost] = []
    for doc in result.data:
        extracted = getattr(doc, "json", None)
        if not extracted:
            continue
        try:
            post = BlogPost.model_validate(extracted)
        except ValidationError as e:
            print(f"Skipping malformed extraction: {e}")
            continue
        post.url = post.url or (doc.metadata.source_url if doc.metadata else None)
        posts.append(post)
    return posts


if __name__ == "__main__":
    for p in crawl_blog():
        print(p.model_dump_json())
