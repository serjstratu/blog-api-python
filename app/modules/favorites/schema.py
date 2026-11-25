from pydantic import BaseModel, ConfigDict
from app.modules.posts.schema import PaginationMetadata, PostResponse, to_camel


class FavoriteStatusResponse(BaseModel):
    post_id: int
    is_favorite: bool

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class FavoritePostsResponse(BaseModel):
    post_ids: list[int]
    data: list[PostResponse]
    pagination: PaginationMetadata

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
