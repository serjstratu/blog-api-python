from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.favorites import service
from app.modules.favorites.schema import FavoritePostsResponse, FavoriteStatusResponse
from app.modules.posts.schema import PaginationMetadata
from app.modules.users.model import User


router = APIRouter(prefix="/favorites", tags=["Favorites"])


@router.get("", response_model=FavoritePostsResponse)
def get_favorites(
    user_id: int = Query(ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    posts, post_ids, total_items = service.list_favorites(
        db,
        user_id=user_id,
        limit=limit,
        offset=offset,
    )
    total_pages = (total_items + limit - 1) // limit
    return FavoritePostsResponse(
        post_ids=post_ids,
        data=posts,
        pagination=PaginationMetadata(
            current_page=offset // limit + 1,
            per_page=limit,
            total_items=total_items,
            total_pages=total_pages,
            has_next_page=offset + len(posts) < total_items,
            has_previous_page=offset > 0 and total_items > 0,
        ),
    )


@router.post("/{post_id}", response_model=FavoriteStatusResponse)
def add_favorite(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = service.add_favorite(db, user=current_user, post_id=post_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Published post not found")
    return FavoriteStatusResponse(post_id=post_id, is_favorite=result)


@router.delete("/{post_id}", response_model=FavoriteStatusResponse)
def remove_favorite(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = service.remove_favorite(db, user=current_user, post_id=post_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Published post not found")
    return FavoriteStatusResponse(post_id=post_id, is_favorite=result)
