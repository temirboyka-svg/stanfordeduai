import re
from urllib.parse import parse_qsl, urlsplit


YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


def youtube_video_id(video_url):
    parts = urlsplit(video_url)
    hostname = (parts.hostname or "").lower()
    path_parts = [part for part in parts.path.split("/") if part]
    query = dict(parse_qsl(parts.query))

    if hostname == "youtu.be" and path_parts:
        video_id = path_parts[0]
    elif hostname in YOUTUBE_HOSTS:
        if parts.path == "/watch":
            video_id = query.get("v")
        elif (
            len(path_parts) > 1
            and path_parts[0] in {"embed", "shorts", "live"}
        ):
            video_id = path_parts[1]
        else:
            video_id = None
    else:
        video_id = None

    if video_id and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return video_id
    return None


def requires_video_completion(user, lesson):
    profile = getattr(user, "userprofile", None)
    return bool(
        profile
        and profile.role == "student"
        and youtube_video_id(lesson.video_url)
    )


def has_completed_lesson_video(user, lesson):
    from main.models import LessonVideoCompletion

    return LessonVideoCompletion.objects.filter(
        user=user,
        lesson=lesson,
    ).exists()
