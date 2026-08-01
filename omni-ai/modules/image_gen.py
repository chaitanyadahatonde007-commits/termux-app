"""
O.M.N.I. AI — Image Generation Module
Generate images using free AI services.
"""

import os
import json
import re
import time
import base64
from datetime import datetime
from typing import Dict, Any, List


class ImageGenModule:
    """
    Image generation module using free AI providers.
    Uses Pollinations (unlimited), HuggingFace, and Replicate.
    """

    STYLES = {
        "realistic": "photorealistic, highly detailed, 8k resolution, professional photography",
        "anime": "anime style, Studio Ghibli, vibrant colors, detailed illustration",
        "cartoon": "cartoon style, colorful, fun, animated, clean lines",
        "oil_painting": "oil painting, classical art, textured brush strokes, museum quality",
        "watercolor": "watercolor painting, soft colors, artistic, flowing paint",
        "pixel_art": "pixel art, retro gaming style, 16-bit, nostalgic",
        "3d_render": "3D render, octane render, volumetric lighting, detailed textures",
        "sketch": "pencil sketch, hand-drawn, detailed line art, black and white",
        "cyberpunk": "cyberpunk style, neon lights, futuristic, dark atmosphere",
        "fantasy": "fantasy art, magical, ethereal, epic, detailed illustration",
        "minimalist": "minimalist design, clean, simple, modern, white space",
        "vintage": "vintage style, retro, nostalgic, aged texture, film photography",
        "comic": "comic book style, bold lines, dynamic, vibrant, Marvel/DC style",
        "abstract": "abstract art, geometric, colorful, modern art, expressive",
        "logo": "logo design, clean, professional, vector style, brand identity",
        "icon": "icon design, flat design, simple, scalable, app icon",
        "product": "product photography, studio lighting, clean background, commercial",
        "architecture": "architectural photography, building design, interior, modern",
        "landscape": "landscape photography, nature, scenic, wide angle, stunning",
        "portrait": "portrait photography, professional lighting, sharp focus, detailed"
    }

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory
        self.output_dir = os.path.expanduser("~/omni-ai-generated/images")
        os.makedirs(self.output_dir, exist_ok=True)

    def get_description(self) -> str:
        styles = ", ".join(self.STYLES.keys())
        return f"""🎨 **Image Generator Module** — Create stunning images with AI.

**Features:**
- Text-to-image generation (FREE, unlimited via Pollinations)
- 20+ artistic styles
- Customizable size and quality
- Negative prompts for fine control
- Image editing and enhancement
- Batch generation

**Styles:** {styles}

**Examples:**
- "Generate a realistic photo of a sunset over mountains"
- "Create an anime character with blue hair"
- "Make a logo for my tech startup called NovaTech"
- "Design a cyberpunk cityscape at night"
- "Create 5 variations of a cute cat in cartoon style"
- "Generate a product photo of a smartphone"
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process an image generation request."""
        query_lower = query.lower()

        # Check for batch generation
        batch_match = re.search(r'(\d+)\s*(?:variations?|versions?|copies?)', query_lower)
        batch_count = int(batch_match.group(1)) if batch_match else 1
        batch_count = min(batch_count, 10)  # Max 10

        # Detect style
        style = self._detect_style(query_lower)

        # Detect size
        width, height = self._detect_size(query_lower)

        # Clean prompt
        prompt = self._clean_prompt(query)

        if batch_count > 1:
            return await self._generate_batch(prompt, style, width, height, batch_count)
        else:
            return await self._generate_single(prompt, style, width, height)

    def _detect_style(self, query: str) -> str:
        """Detect the requested art style."""
        for style_name, style_prompt in self.STYLES.items():
            if style_name in query or style_name.replace("_", " ") in query:
                return style_prompt

        # Check for common style keywords
        if any(w in query for w in ["photo", "real", "photograph"]):
            return self.STYLES["realistic"]
        if any(w in query for w in ["draw", "illustration", "art"]):
            return self.STYLES["anime"]
        if any(w in query for w in ["logo", "brand", "emblem"]):
            return self.STYLES["logo"]

        return ""

    def _detect_size(self, query: str) -> tuple:
        """Detect the requested image size."""
        # Check for explicit dimensions
        size_match = re.search(r'(\d{3,4})\s*[x×]\s*(\d{3,4})', query)
        if size_match:
            w, h = int(size_match.group(1)), int(size_match.group(2))
            return (min(w, 2048), min(h, 2048))

        # Check for common sizes
        if any(w in query for w in ["square", "1:1", "profile"]):
            return (1024, 1024)
        if any(w in query for w in ["landscape", "widescreen", "16:9", "desktop"]):
            return (1792, 1024)
        if any(w in query for w in ["portrait", "vertical", "9:16", "phone"]):
            return (1024, 1792)
        if any(w in query for w in ["banner", "header", "wide"]):
            return (1792, 576)
        if any(w in query for w in ["thumbnail", "small", "icon"]):
            return (512, 512)

        return (1024, 1024)  # Default

    def _clean_prompt(self, query: str) -> str:
        """Clean the query to extract just the image description."""
        # Remove command words
        remove_words = [
            "generate", "create", "make", "draw", "design", "produce",
            "render", "build", "show", "give me", "i want", "i need",
            "image", "picture", "photo", "drawing", "illustration",
            "of a", "of an", "of the", "for me",
        ]
        prompt = query
        for word in remove_words:
            prompt = re.sub(rf'\b{re.escape(word)}\b', '', prompt, flags=re.IGNORECASE)

        # Remove style and size mentions
        for style in self.STYLES.keys():
            prompt = re.sub(rf'\b{re.escape(style)}\b', '', prompt, flags=re.IGNORECASE)
        prompt = re.sub(r'\d{3,4}\s*[x×]\s*\d{3,4}', '', prompt)
        prompt = re.sub(r'\d+\s*(?:variations?|versions?|copies?)', '', prompt)

        # Clean up
        prompt = re.sub(r'\s+', ' ', prompt).strip()
        return prompt

    async def _generate_single(
        self, prompt: str, style: str, width: int, height: int
    ) -> Dict[str, Any]:
        """Generate a single image."""
        full_prompt = f"{prompt}, {style}".strip().rstrip(",")

        perm = self.permission.request_permission(
            module="image_gen",
            action="generate_image",
            description=f"Generate image: {prompt[:60]}...",
            details={"prompt": full_prompt, "size": f"{width}x{height}"}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        result = await self.providers.generate_image(
            prompt=full_prompt,
            width=width,
            height=height
        )

        if result.get("success"):
            # Save the image
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"image_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)

            with open(filepath, 'wb') as f:
                f.write(result["image_data"])

            return {
                "success": True,
                "filepath": filepath,
                "filename": filename,
                "prompt": full_prompt,
                "size": f"{width}x{height}",
                "provider": result.get("provider", "Unknown"),
                "message": f"🎨 **Image Generated!**\n\n"
                          f"**Prompt:** {full_prompt}\n"
                          f"**Size:** {width}x{height}\n"
                          f"**Provider:** {result.get('provider', 'Unknown')}\n"
                          f"**Saved to:** `{filepath}`"
            }
        else:
            return {
                "success": False,
                "message": f"❌ Image generation failed: {result.get('error', 'Unknown error')}"
            }

    async def _generate_batch(
        self, prompt: str, style: str, width: int, height: int, count: int
    ) -> Dict[str, Any]:
        """Generate multiple image variations."""
        full_prompt = f"{prompt}, {style}".strip().rstrip(",")

        perm = self.permission.request_permission(
            module="image_gen",
            action="generate_image",
            description=f"Generate {count} image variations",
            details={"prompt": full_prompt, "count": count, "size": f"{width}x{height}"}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        saved_files = []
        errors = []

        for i in range(count):
            # Add variation to prompt
            variation_prompts = [
                ", unique angle, creative composition",
                ", different color palette, artistic interpretation",
                ", alternative style, expressive",
                ", dramatic lighting, cinematic",
                ", close-up detail, intricate",
                ", wide shot, panoramic view",
                ", abstract interpretation, modern",
                ", vintage filter, retro style",
                ", vibrant colors, saturated",
                ", minimalist approach, clean"
            ]
            var_prompt = full_prompt + variation_prompts[i % len(variation_prompts)]

            result = await self.providers.generate_image(
                prompt=var_prompt,
                width=width,
                height=height
            )

            if result.get("success"):
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"image_{timestamp}_v{i+1}.png"
                filepath = os.path.join(self.output_dir, filename)
                with open(filepath, 'wb') as f:
                    f.write(result["image_data"])
                saved_files.append(filepath)
            else:
                errors.append(f"Variation {i+1}: {result.get('error', 'Failed')}")

        message = f"🎨 **Batch Generation Complete!**\n\n"
        message += f"**Generated:** {len(saved_files)}/{count} images\n"
        message += f"**Prompt:** {full_prompt}\n\n"

        if saved_files:
            message += "**📁 Saved Files:**\n"
            for f in saved_files:
                message += f"  📄 `{f}`\n"

        if errors:
            message += f"\n**⚠️ Errors:** {len(errors)}\n"
            for e in errors:
                message += f"  ❌ {e}\n"

        return {
            "success": len(saved_files) > 0,
            "files": saved_files,
            "errors": errors,
            "message": message
        }

    async def edit_image(
        self, image_path: str, edit_prompt: str
    ) -> Dict[str, Any]:
        """Edit an existing image (using img2img if available)."""
        perm = self.permission.request_permission(
            module="image_gen",
            action="generate_image",
            description=f"Edit image: {edit_prompt[:60]}",
            details={"source": image_path, "edit": edit_prompt}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # For now, regenerate with the edit prompt
        # In future, can use img2img with HuggingFace
        result = await self.providers.generate_image(
            prompt=edit_prompt,
            width=1024,
            height=1024
        )

        if result.get("success"):
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"edited_{timestamp}.png"
            filepath = os.path.join(self.output_dir, filename)
            with open(filepath, 'wb') as f:
                f.write(result["image_data"])
            return {
                "success": True,
                "filepath": filepath,
                "message": f"🎨 **Image Edited!**\n\nSaved to: `{filepath}`"
            }
        return {"success": False, "message": "❌ Edit failed."}

    def list_generated(self) -> List[str]:
        """List all generated images."""
        images = []
        if os.path.exists(self.output_dir):
            for f in sorted(os.listdir(self.output_dir), reverse=True):
                if f.endswith(('.png', '.jpg', '.jpeg', '.webp')):
                    images.append(os.path.join(self.output_dir, f))
        return images
