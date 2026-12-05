from dataclasses import dataclass
from io import BytesIO
from typing import BinaryIO

import av
from PIL import Image


@dataclass(frozen=True)
class VideoInfo:
    width: int
    height: int
    duration: int
    thumbnail: bytes
    thumbnail_width: int
    thumbnail_height: int


def probe_video(file: BinaryIO) -> VideoInfo:
    position = file.tell()
    file.seek(0)
    try:
        with av.open(file, mode="r") as container:
            stream = container.streams.video[0]
            frame = next(container.decode(stream))
            if container.duration is not None:
                duration = container.duration / av.time_base
            elif stream.duration is not None and stream.time_base is not None:
                duration = float(stream.duration * stream.time_base)
            else:
                raise ValueError("video duration is missing")

            image = frame.to_image().convert("RGB")
            image.thumbnail((720, 720), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="JPEG", quality=85)

            return VideoInfo(
                width=frame.width,
                height=frame.height,
                duration=max(1, round(duration)),
                thumbnail=output.getvalue(),
                thumbnail_width=image.width,
                thumbnail_height=image.height,
            )
    finally:
        file.seek(position)
