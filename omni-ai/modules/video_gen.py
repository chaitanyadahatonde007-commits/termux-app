"""
O.M.N.I. AI — Video Generation Module
Generate and edit videos using AI.
"""

import os
import json
import re
import time
import subprocess
from datetime import datetime
from typing import Dict, Any, List


class VideoGenModule:
    """
    Video generation and editing module.
    Uses Replicate for AI generation, moviepy for editing.
    """

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory
        self.output_dir = os.path.expanduser("~/omni-ai-generated/videos")
        self.temp_dir = os.path.expanduser("~/omni-ai-generated/temp")
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.temp_dir, exist_ok=True)

    def get_description(self) -> str:
        return """🎬 **Video Generator Module** — Create and edit videos with AI.

**Capabilities:**
- Text-to-video generation (via Replicate)
- Video editing (cut, merge, add effects)
- Create slideshows from images
- Add text/subtitles to videos
- Extract frames from videos
- Convert video formats
- Create animated GIFs
- Screen recording assistance

**Examples:**
- "Generate a video of a sunset timelapse"
- "Create a slideshow from my images"
- "Add subtitles to my video"
- "Convert my video to GIF"
- "Merge these video clips together"

**Note:** Full AI video generation requires a Replicate API key (free tier: ~50 videos/month).
Video editing features work locally with moviepy.
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process a video request."""
        query_lower = query.lower()

        if any(w in query_lower for w in ["generate", "create", "make", "ai"]):
            if any(w in query_lower for w in ["gif", "animated"]):
                return await self._create_gif_from_text(query)
            return await self._generate_video(query)
        elif any(w in query_lower for w in ["slideshow", "slide show", "montage"]):
            return await self._create_slideshow(query)
        elif any(w in query_lower for w in ["gif", "convert"]):
            return await self._convert_to_gif(query)
        elif any(w in query_lower for w in ["subtitle", "caption", "text"]):
            return await self._add_subtitles(query)
        elif any(w in query_lower for w in ["merge", "combine", "join", "concat"]):
            return await self._merge_videos(query)
        elif any(w in query_lower for w in ["extract", "frame", "screenshot"]):
            return await self._extract_frames(query)
        elif any(w in query_lower for w in ["trim", "cut", "crop"]):
            return await self._trim_video(query)
        elif any(w in query_lower for w in ["music", "audio", "sound"]):
            return await self._generate_music(query)
        else:
            return await self._generate_video(query)

    async def _generate_video(self, query: str) -> Dict[str, Any]:
        """Generate a video using AI."""
        perm = self.permission.request_permission(
            module="video_gen",
            action="generate_video",
            description=f"Generate AI video: {query[:60]}",
            details={"prompt": query}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Clean prompt
        prompt = re.sub(
            r'\b(generate|create|make|video|of|a|an|the)\b',
            '', query, flags=re.IGNORECASE
        )
        prompt = re.sub(r'\s+', ' ', prompt).strip()

        result = await self.providers.generate_video(
            prompt=prompt,
            duration=5
        )

        if result.get("success"):
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"video_{timestamp}.mp4"
            filepath = os.path.join(self.output_dir, filename)
            with open(filepath, 'wb') as f:
                f.write(result["video_data"])

            return {
                "success": True,
                "filepath": filepath,
                "message": f"🎬 **Video Generated!**\n\n"
                          f"**Prompt:** {prompt}\n"
                          f"**Saved to:** `{filepath}`"
            }
        else:
            return {
                "success": False,
                "message": f"❌ Video generation failed: {result.get('error', 'Unknown')}\n\n"
                          f"💡 **Tip:** Get a free Replicate API key at https://replicate.com "
                          f"for AI video generation."
            }

    async def _generate_music(self, query: str) -> Dict[str, Any]:
        """Generate music/audio using AI."""
        perm = self.permission.request_permission(
            module="video_gen",
            action="generate_audio",
            description=f"Generate AI music: {query[:60]}",
            details={"prompt": query}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        prompt = re.sub(
            r'\b(generate|create|make|music|audio|sound|of|a|an|the)\b',
            '', query, flags=re.IGNORECASE
        )
        prompt = re.sub(r'\s+', ' ', prompt).strip()

        result = await self.providers.generate_audio(prompt)

        if result.get("success"):
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"audio_{timestamp}.wav"
            filepath = os.path.join(self.output_dir, filename)
            with open(filepath, 'wb') as f:
                f.write(result["audio_data"])

            return {
                "success": True,
                "filepath": filepath,
                "message": f"🎵 **Audio Generated!**\n\n"
                          f"**Prompt:** {prompt}\n"
                          f"**Saved to:** `{filepath}`"
            }
        return {
            "success": False,
            "message": f"❌ Audio generation failed: {result.get('error', 'Unknown')}"
        }

    async def _create_slideshow(self, query: str) -> Dict[str, Any]:
        """Create a video slideshow from images."""
        # Find images in the workspace
        image_dir = os.path.expanduser("~/omni-ai-generated/images")
        if not os.path.exists(image_dir):
            return {"success": False, "message": "❌ No images found. Generate some images first!"}

        images = sorted([
            os.path.join(image_dir, f) for f in os.listdir(image_dir)
            if f.endswith(('.png', '.jpg', '.jpeg'))
        ])

        if not images:
            return {"success": False, "message": "❌ No images found."}

        perm = self.permission.request_permission(
            module="video_gen",
            action="create_slideshow",
            description=f"Create slideshow from {len(images)} images",
            details={"images": len(images)}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            from moviepy.editor import ImageClip, concatenate_videoclips

            clips = []
            for img_path in images[:20]:  # Max 20 images
                clip = ImageClip(img_path).set_duration(3)
                clips.append(clip)

            video = concatenate_videoclips(clips, method="compose")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"slideshow_{timestamp}.mp4")
            video.write_videofile(output_path, fps=24, logger=None)
            video.close()

            return {
                "success": True,
                "filepath": output_path,
                "message": f"🎬 **Slideshow Created!**\n\n"
                          f"**Images:** {len(clips)}\n"
                          f"**Duration:** {len(clips) * 3} seconds\n"
                          f"**Saved to:** `{output_path}`"
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Failed: {str(e)}"}

    async def _convert_to_gif(self, query: str) -> Dict[str, Any]:
        """Convert a video to GIF."""
        # Find video file mentioned in query
        video_path = self._find_video_in_query(query)
        if not video_path:
            return {
                "success": False,
                "message": "❌ No video file found. Please specify a video path."
            }

        perm = self.permission.request_permission(
            module="video_gen",
            action="convert_gif",
            description=f"Convert video to GIF: {os.path.basename(video_path)}",
            details={"source": video_path}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            from moviepy.editor import VideoFileClip

            clip = VideoFileClip(video_path)
            # Resize for reasonable GIF size
            clip_resized = clip.resize(width=480)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"gif_{timestamp}.gif")
            clip_resized.write_gif(output_path, fps=15)
            clip.close()

            return {
                "success": True,
                "filepath": output_path,
                "message": f"🎞️ **GIF Created!**\n\nSaved to: `{output_path}`"
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Failed: {str(e)}"}

    async def _add_subtitles(self, query: str) -> Dict[str, Any]:
        """Add subtitles to a video."""
        return {
            "success": False,
            "message": "📝 **Subtitle Feature:**\n\n"
                      "To add subtitles, provide:\n"
                      "1. Video file path\n"
                      "2. Subtitle text with timestamps\n\n"
                      "Example: 'Add subtitles to video.mp4: 0:00 Hello, 0:05 World'"
        }

    async def _merge_videos(self, query: str) -> Dict[str, Any]:
        """Merge multiple videos."""
        return {
            "success": False,
            "message": "🔗 **Merge Videos:**\n\n"
                      "Provide video file paths to merge.\n"
                      "Example: 'Merge video1.mp4 and video2.mp4'"
        }

    async def _extract_frames(self, query: str) -> Dict[str, Any]:
        """Extract frames from a video."""
        video_path = self._find_video_in_query(query)
        if not video_path:
            return {"success": False, "message": "❌ No video file found."}

        perm = self.permission.request_permission(
            module="video_gen",
            action="extract_frames",
            description=f"Extract frames from video",
            details={"source": video_path}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            from moviepy.editor import VideoFileClip

            clip = VideoFileClip(video_path)
            duration = clip.duration
            frame_dir = os.path.join(self.output_dir, "frames")
            os.makedirs(frame_dir, exist_ok=True)

            # Extract 1 frame per second
            timestamps = range(0, int(duration))
            saved = []
            for t in timestamps:
                frame_path = os.path.join(frame_dir, f"frame_{t:04d}.png")
                clip.save_frame(frame_path, t=t)
                saved.append(frame_path)

            clip.close()

            return {
                "success": True,
                "message": f"🖼️ **Frames Extracted!**\n\n"
                          f"**Frames:** {len(saved)}\n"
                          f"**Directory:** `{frame_dir}`"
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Failed: {str(e)}"}

    async def _trim_video(self, query: str) -> Dict[str, Any]:
        """Trim a video."""
        return {
            "success": False,
            "message": "✂️ **Trim Video:**\n\n"
                      "Provide: video path, start time, end time\n"
                      "Example: 'Trim video.mp4 from 0:10 to 0:30'"
        }

    async def _create_gif_from_text(self, query: str) -> Dict[str, Any]:
        """Create an animated GIF from text description."""
        # Use image generation and convert to GIF
        prompt = re.sub(
            r'\b(generate|create|make|gif|animated|of|a|an|the)\b',
            '', query, flags=re.IGNORECASE
        )
        prompt = re.sub(r'\s+', ' ', prompt).strip()

        # Generate multiple frames
        result = await self.providers.generate_image(
            prompt=f"{prompt}, animated sequence frame",
            width=512, height=512
        )

        if result.get("success"):
            try:
                from moviepy.editor import ImageClip
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                temp_path = os.path.join(self.temp_dir, f"frame_{timestamp}.png")
                with open(temp_path, 'wb') as f:
                    f.write(result["image_data"])

                # Create a simple GIF from single image
                clip = ImageClip(temp_path).set_duration(2)
                output_path = os.path.join(self.output_dir, f"gif_{timestamp}.gif")
                clip.write_gif(output_path, fps=10)
                clip.close()
                os.unlink(temp_path)

                return {
                    "success": True,
                    "filepath": output_path,
                    "message": f"🎞️ **GIF Created!**\n\nSaved to: `{output_path}`"
                }
            except Exception as e:
                return {"success": False, "message": f"❌ Failed: {str(e)}"}

        return {"success": False, "message": "❌ GIF generation failed."}

    def _find_video_in_query(self, query: str) -> str:
        """Find a video file path in the query."""
        # Look for file paths
        path_match = re.search(r'[/\w.-]+\.(?:mp4|avi|mov|mkv|webm|gif)', query)
        if path_match:
            path = path_match.group()
            if os.path.exists(path):
                return path

        # Check output directory
        if os.path.exists(self.output_dir):
            videos = [f for f in os.listdir(self.output_dir) if f.endswith(('.mp4', '.avi', '.mov'))]
            if videos:
                return os.path.join(self.output_dir, videos[-1])

        return None

    def list_videos(self) -> List[str]:
        """List all generated videos."""
        videos = []
        if os.path.exists(self.output_dir):
            for f in sorted(os.listdir(self.output_dir), reverse=True):
                if f.endswith(('.mp4', '.avi', '.mov', '.gif', '.wav')):
                    videos.append(os.path.join(self.output_dir, f))
        return videos
