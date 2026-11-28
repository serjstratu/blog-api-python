from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.modules.auth.dependencies import get_current_user, get_optional_current_user
from app.modules.posts import service
from app.modules.posts.model import Post
from app.modules.posts.schema import (
    PaginatedPostsResponse,
    PaginationMetadata,
    PostCreate,
    PostPatch,
    PostReactionResponse,
    PostReplace,
    PostResponse,
)
from app.modules.users.model import User


router = APIRouter(prefix="/posts", tags=["Posts"])


def _owned_post(db: Session, post_id: int, user: User) -> Post:
    post = db.scalar(select(Post).where(Post.id == post_id, Post.user_id == user.id))
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


@router.get("", response_model=PaginatedPostsResponse)
def list_posts(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    tag: str | None = Query(default=None),
    tags: list[str] | None = Query(default=None),
    user_id: int | None = Query(default=None, ge=1),
    include_unpublished: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
):
    if include_unpublished:
        is_admin = current_user is not None and any(
            role.lower() == "admin" for role in (current_user.roles or [])
        )
        is_owner = current_user is not None and user_id == current_user.id
        if not is_admin and not is_owner:
            raise HTTPException(
                status_code=403,
                detail="You can only view your own unpublished posts",
            )

    raw_tags = [*(tags or [])]
    if tag:
        raw_tags.append(tag)
    normalized_tags = list(
        dict.fromkeys(
            value.strip().lower()
            for raw_tag in raw_tags
            for value in raw_tag.split(",")
            if value.strip()
        )
    )
    posts, total_items = service.list_posts(
        db,
        limit=limit,
        offset=offset,
        tags=normalized_tags or None,
        user_id=user_id,
        include_unpublished=include_unpublished,
    )
    current_page = offset // limit + 1
    total_pages = (total_items + limit - 1) // limit

    return PaginatedPostsResponse(
        data=posts,
        pagination=PaginationMetadata(
            current_page=current_page,
            per_page=limit,
            total_items=total_items,
            total_pages=total_pages,
            has_next_page=offset + len(posts) < total_items,
            has_previous_page=offset > 0 and total_items > 0,
        ),
    )


@router.get("/{post_id}", response_model=PostResponse)
def get_post(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
):
    is_admin = current_user is not None and any(
        role.lower() == "admin" for role in (current_user.roles or [])
    )
    post = service.get_post(
        db,
        post_id,
        include_unpublished=True,
    )
    if post is not None and post.status != "published":
        if current_user is None or (post.user_id != current_user.id and not is_admin):
            post = None
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


@router.post("", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
def create_post(
    data: PostCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.create_post(db, data, current_user)


@router.put("/{post_id}", response_model=PostResponse)
def replace_post(
    post_id: int,
    data: PostReplace,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = _owned_post(db, post_id, current_user)
    return service.replace_post(db, post, data)


@router.patch("/{post_id}", response_model=PostResponse)
def patch_post(
    post_id: int,
    data: PostPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = _owned_post(db, post_id, current_user)
    return service.patch_post(db, post, data)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = _owned_post(db, post_id, current_user)
    service.delete_post(db, post)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _reaction_response(post: Post, my_reaction: str | None) -> PostReactionResponse:
    return PostReactionResponse(
        post_id=post.id,
        likes=post.likes or 0,
        dislikes=post.dislikes or 0,
        my_reaction=my_reaction,
    )


@router.post("/{post_id}/like", response_model=PostReactionResponse)
def like_post(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = service.increment_post_reaction(
        db, post_id=post_id, user=current_user, reaction_value="like"
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Published post not found")
    post, my_reaction = result
    return _reaction_response(post, my_reaction)


@router.post("/{post_id}/dislike", response_model=PostReactionResponse)
def dislike_post(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = service.increment_post_reaction(
        db, post_id=post_id, user=current_user, reaction_value="dislike"
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Published post not found")
    post, my_reaction = result
    return _reaction_response(post, my_reaction)


@router.delete("/{post_id}/reaction", response_model=PostReactionResponse)
def remove_reaction(
    post_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    post = service.remove_post_reaction(db, post_id=post_id, user=current_user)
    if post is None:
        raise HTTPException(status_code=404, detail="Published post not found")
    return _reaction_response(post, None)
