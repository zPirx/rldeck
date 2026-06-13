import logging
logger = logging.getLogger(__name__)
# src/utils/video_utils.py

import numpy as np
import os
import traceback
import sys
from typing import List, Tuple, Optional, Dict, Any

try:
    import imageio
    IMAGEIO_AVAILABLE = True
except ImportError:
    imageio = None
    IMAGEIO_AVAILABLE = False

try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    # If tqdm is not available, create a dummy that just returns the iterator
    def tqdm(iterable, **kwargs):
        return iterable

def save_video(
    frames: List[np.ndarray],
    filepath: str,
    fps: int = 15,
    output_resolution: Optional[Tuple[int, int]] = None,
    macro_block_size: Optional[int] = 16,
    pixel_format: str = 'yuv420p',
    codec: str = 'libx264'
):
    """
    Saves a list of numpy array frames as a video file.
    """
    if not IMAGEIO_AVAILABLE or imageio is None:
        logger.error("Error [VideoSave]: imageio library not available. Cannot save video.")
        return
    if not frames:
        logger.warning(f"Warning [VideoSave]: No frames provided to save to {os.path.basename(filepath)}. Skipping.")
        return

    first_frame = frames[0]
    if not isinstance(first_frame, np.ndarray) or first_frame.ndim != 3 or first_frame.shape[2] != 3:
        logger.warning(f"Warning [VideoSave]: Invalid frame data for {os.path.basename(filepath)}. Skipping.")
        return

    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    writer_kwargs: Dict[str, Any] = {'fps': fps, 'codec': codec, 'pixelformat': pixel_format, 'format': 'FFMPEG'}
    if codec == 'libx264' and macro_block_size is not None:
        writer_kwargs['macro_block_size'] = macro_block_size

    if output_resolution and len(output_resolution) == 2:
        writer_kwargs['output_params'] = ['-vf', f'scale={output_resolution[0]}:{output_resolution[1]}:flags=neighbor']

    writer = None
    temp_dir = os.path.join(os.path.dirname(filepath), ".temp")
    os.makedirs(temp_dir, exist_ok=True)
    temp_filepath = os.path.join(temp_dir, os.path.basename(filepath))
    try:
        writer = imageio.get_writer(temp_filepath, **writer_kwargs)

        tqdm_kwargs = {
            "desc": f"Saving {os.path.basename(filepath)}",
            "leave": False,
            "unit": "fr",
            "disable": not TQDM_AVAILABLE,
            "file": sys.stdout
        }

        for frame_data in tqdm(frames, **tqdm_kwargs):
            if frame_data.dtype != np.uint8:
                frame_data = np.clip(frame_data, 0, 255).astype(np.uint8)
            writer.append_data(frame_data)

        # Close writer BEFORE renaming so the file lock is released
        writer.close()
        writer = None

        # Atomic rename to final filepath. Browser won't see it until it's fully ready!
        os.replace(temp_filepath, filepath)

    except KeyboardInterrupt:
        logger.warning("Video saving interrupted by user (Ctrl+C). Cleaning up.")
        if writer is not None:
            try:
                writer.close()
            except Exception:
                pass
            writer = None
    except FileNotFoundError:
        logger.error("Error [VideoSave]: FFmpeg executable not found. Ensure it is installed via 'sudo apt install ffmpeg'.")
    except Exception as e:
        logger.error(f"Error [VideoSave]: Unexpected error saving {os.path.basename(filepath)}: {e}", exc_info=True)
        traceback.print_exc(file=sys.stderr)
    finally:
        if writer is not None:
            writer.close()
        if os.path.exists(temp_filepath):
            try:
                os.remove(temp_filepath)
            except OSError:
                pass
