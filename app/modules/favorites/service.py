from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.favorites.model import FavoritePost
from app.modules.posts.model import Post
from app.modules.users.model import User


def add_favorite(db: Session, *, user: User, post_id: int) -> bool | None:
    post = db.scalar(
        select(Post)
        .where(Post.id == post_id, Post.status == "published")
        .with_for_update()
    )
    if post is None:
        return None

    favorite = db.get(FavoritePost, (user.id, post_id))
    if favorite is None:
        db.add(FavoritePost(user_id=user.id, post_id=post_id))
    db.commit()
    return True


def remove_favorite(db: Session, *, user: User, post_id: int) -> bool | None:
    post_exists = db.scalar(
        select(Post.id).where(Post.id == post_id, Post.status == "published")
    )
    if post_exists is None:
        return None

    favorite = db.get(FavoritePost, (user.id, post_id))
    if favorite is not None:
        db.delete(favorite)
    db.commit()
    return False


def list_favorites(
    db: Session,
    *,
    user_id: int,
    limit: int,
    offset: int,
) -> tuple[list[Post], list[int], int]:
    filters = (FavoritePost.user_id == user_id, Post.status == "published")
    query = (
        select(Post)
        .join(FavoritePost, FavoritePost.post_id == Post.id)
        .where(*filters)
        .order_by(FavoritePost.created_at.desc(), FavoritePost.post_id.desc())
        .limit(limit)
        .offset(offset)
    )
    count_query = (
        select(func.count())
        .select_from(FavoritePost)
        .join(Post, Post.id == FavoritePost.post_id)
        .where(*filters)
    )
    posts = list(db.scalars(query).all())
    total_items = db.scalar(count_query) or 0
    return posts, [post.id for post in posts], total_items
