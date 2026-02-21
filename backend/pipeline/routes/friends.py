from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.db.models import Friendship, UserProfile
from backend.extensions import db

friends_bp = Blueprint("friends", __name__)


def _serialize_user(profile: UserProfile) -> dict:
    vs_top: list[str] = []
    if profile.vibe_weights:
        sorted_vibes = sorted(profile.vibe_weights.items(), key=lambda x: x[1], reverse=True)
        vs_top = [v for v, _ in sorted_vibes[:3]]
    elif profile.embedding:
        from backend.services.vector_service import get_vector_service
        vs_top = get_vector_service().top_vibes(profile.embedding, n=3)
    return {
        "user_id": profile.user_id,
        "display_name": profile.display_name or profile.user_id,
        "top_vibes": vs_top,
    }


@friends_bp.post("/users/setup")
def setup_user():
    """Create or update a user's display name."""
    payload = request.get_json(silent=True) or {}
    user_id = (payload.get("user_id") or "").strip()
    display_name = (payload.get("display_name") or "").strip()

    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    if not display_name:
        return jsonify({"error": "display_name is required"}), 400

    profile = db.session.query(UserProfile).filter_by(user_id=user_id).one_or_none()
    if profile is None:
        profile = UserProfile(user_id=user_id, display_name=display_name)
        db.session.add(profile)
    else:
        profile.display_name = display_name
    db.session.commit()

    return jsonify(_serialize_user(profile)), 200


@friends_bp.get("/users/search")
def search_users():
    """Search users by display_name or user_id. Excludes the requesting user."""
    q = (request.args.get("q") or "").strip()
    exclude = (request.args.get("exclude_user_id") or "").strip()

    if not q:
        return jsonify({"results": []}), 200

    like = f"%{q}%"
    query = db.session.query(UserProfile).filter(
        db.or_(
            UserProfile.display_name.ilike(like),
            UserProfile.user_id.ilike(like),
        )
    )
    if exclude:
        query = query.filter(UserProfile.user_id != exclude)

    profiles = query.limit(20).all()
    return jsonify({"results": [_serialize_user(p) for p in profiles]}), 200


@friends_bp.post("/friends/add")
def add_friend():
    """Add a mutual friendship between two users."""
    payload = request.get_json(silent=True) or {}
    user_id = (payload.get("user_id") or "").strip()
    friend_id = (payload.get("friend_id") or "").strip()

    if not user_id or not friend_id:
        return jsonify({"error": "user_id and friend_id are required"}), 400
    if user_id == friend_id:
        return jsonify({"error": "cannot friend yourself"}), 400

    # Ensure both users exist
    for uid in (user_id, friend_id):
        if not db.session.query(UserProfile).filter_by(user_id=uid).one_or_none():
            return jsonify({"error": f"user '{uid}' not found"}), 404

    # Insert both directions (ignore if already exists)
    for a, b in ((user_id, friend_id), (friend_id, user_id)):
        exists = db.session.query(Friendship).filter_by(user_id=a, friend_id=b).one_or_none()
        if not exists:
            db.session.add(Friendship(user_id=a, friend_id=b))

    db.session.commit()
    return jsonify({"status": "friends"}), 200


@friends_bp.delete("/friends/remove")
def remove_friend():
    """Remove a mutual friendship."""
    payload = request.get_json(silent=True) or {}
    user_id = (payload.get("user_id") or "").strip()
    friend_id = (payload.get("friend_id") or "").strip()

    if not user_id or not friend_id:
        return jsonify({"error": "user_id and friend_id are required"}), 400

    db.session.query(Friendship).filter(
        db.or_(
            db.and_(Friendship.user_id == user_id, Friendship.friend_id == friend_id),
            db.and_(Friendship.user_id == friend_id, Friendship.friend_id == user_id),
        )
    ).delete()
    db.session.commit()
    return jsonify({"status": "removed"}), 200


@friends_bp.get("/friends/<user_id>")
def list_friends(user_id: str):
    """Return all friends for a user."""
    rows = db.session.query(Friendship).filter_by(user_id=user_id).all()
    friend_ids = [r.friend_id for r in rows]

    profiles = (
        db.session.query(UserProfile).filter(UserProfile.user_id.in_(friend_ids)).all()
        if friend_ids
        else []
    )
    return jsonify({"user_id": user_id, "friends": [_serialize_user(p) for p in profiles]}), 200
