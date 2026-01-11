"""
Command-line interface for the Realistic Shadow Generator.
"""

import click
import cv2
import numpy as np
from pathlib import Path
from typing import Optional

from .core import (
    LightSettings, ShadowSettings, extract_subject_mask,
    generate_shadow, composite_image
)


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """🌑 Realistic Shadow Generator CLI
    
    A tool for creating realistic shadow composites from foreground and background images.
    """
    pass


@cli.command()
@click.argument("foreground", type=click.Path(exists=True))
@click.argument("background", type=click.Path(exists=True))
@click.option("--output", "-o", default="output", help="Output directory")
@click.option("--depth-map", "-d", type=click.Path(exists=True), help="Optional depth map")
@click.option("--light-angle", "-a", default=135.0, help="Light angle (0-360)")
@click.option("--light-elevation", "-e", default=45.0, help="Light elevation (0-90)")
@click.option("--intensity", "-i", default=0.7, help="Shadow intensity (0-1)")
@click.option("--softness", "-s", default=1.0, help="Shadow softness multiplier")
@click.option("--contact-darkness", default=0.9, help="Contact shadow darkness")
@click.option("--contact-sharpness", default=0.8, help="Contact shadow sharpness")
@click.option("--falloff", default=1.0, help="Shadow falloff distance multiplier")
@click.option("--blur-growth", default=1.5, help="Blur growth with distance")
@click.option("--pos-x", default=0, type=int, help="Subject X position offset")
@click.option("--pos-y", default=0, type=int, help="Subject Y position offset")
def generate(
    foreground: str,
    background: str,
    output: str,
    depth_map: Optional[str],
    light_angle: float,
    light_elevation: float,
    intensity: float,
    softness: float,
    contact_darkness: float,
    contact_sharpness: float,
    falloff: float,
    blur_growth: float,
    pos_x: int,
    pos_y: int
):
    """Generate a shadow composite from foreground and background images.
    
    \b
    Examples:
        shadow-gen generate foreground.png background.jpg
        shadow-gen generate fg.png bg.jpg -a 225 -e 30 -i 0.8
        shadow-gen generate fg.png bg.jpg -d depth.png --output results
    """
    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("[*] Realistic Shadow Generator")
    print("=" * 40)
    
    # Load images
    print(f"[+] Loading foreground: {foreground}")
    fg_image = cv2.imread(foreground, cv2.IMREAD_UNCHANGED)
    if fg_image is None:
        raise click.ClickException(f"Failed to load foreground image: {foreground}")
    
    print(f"[+] Loading background: {background}")
    bg_image = cv2.imread(background)
    if bg_image is None:
        raise click.ClickException(f"Failed to load background image: {background}")
    
    # Load depth map if provided
    depth = None
    if depth_map:
        print(f"[+] Loading depth map: {depth_map}")
        depth = cv2.imread(depth_map, cv2.IMREAD_GRAYSCALE)
        if depth is None:
            print("[!] Warning: Failed to load depth map, continuing without it")
    
    # Create settings
    light = LightSettings(
        angle=light_angle,
        elevation=light_elevation,
        intensity=intensity,
        softness=softness
    )
    
    settings = ShadowSettings(
        contact_darkness=contact_darkness,
        contact_sharpness=contact_sharpness,
        falloff_distance=falloff,
        blur_growth=blur_growth
    )
    
    print("\n[LIGHT] Settings:")
    print(f"   Angle: {light.angle} deg")
    print(f"   Elevation: {light.elevation} deg")
    print(f"   Intensity: {light.intensity}")
    print(f"   Softness: {light.softness}")
    
    print("\n[SHADOW] Settings:")
    print(f"   Contact Darkness: {settings.contact_darkness}")
    print(f"   Contact Sharpness: {settings.contact_sharpness}")
    print(f"   Falloff Distance: {settings.falloff_distance}")
    print(f"   Blur Growth: {settings.blur_growth}")
    
    # Step 1: Extract subject mask
    print("\n[*] Extracting subject mask...")
    mask = extract_subject_mask(fg_image)
    print("    Done.")
    
    # Resize mask and depth to match if needed
    if depth is not None:
        depth = cv2.resize(depth, (mask.shape[1], mask.shape[0]))
    
    # Step 2: Generate shadow
    print("[*] Generating shadow...")
    shadow, contact_shadow = generate_shadow(mask, light, settings, depth)
    print("    Done.")
    
    # Step 3: Create composite
    print("[*] Creating composite...")
    
    # Resize foreground and mask to fit background
    bg_h, bg_w = bg_image.shape[:2]
    fg_h, fg_w = fg_image.shape[:2]
    
    # Scale foreground to fit background nicely
    scale = min(bg_w / fg_w, bg_h / fg_h) * 0.8
    new_w = int(fg_w * scale)
    new_h = int(fg_h * scale)
    
    fg_resized = cv2.resize(fg_image, (new_w, new_h))
    mask_resized = cv2.resize(mask, (new_w, new_h))
    shadow_resized = cv2.resize(shadow, (new_w, new_h))
    
    # Center position
    center_x = (bg_w - new_w) // 2 + pos_x
    center_y = (bg_h - new_h) // 2 + pos_y
    
    composite = composite_image(
        fg_resized, bg_image, mask_resized, shadow_resized,
        position=(center_x, center_y)
    )
    print("    Done.")
    
    # Save outputs
    print("\n[SAVE] Outputs...")
    
    composite_path = output_dir / "composite.png"
    cv2.imwrite(str(composite_path), composite)
    print(f"   [OK] {composite_path}")
    
    shadow_path = output_dir / "shadow_only.png"
    cv2.imwrite(str(shadow_path), shadow_resized.astype(np.uint8))
    print(f"   [OK] {shadow_path}")
    
    mask_path = output_dir / "mask_debug.png"
    cv2.imwrite(str(mask_path), mask_resized)
    print(f"   [OK] {mask_path}")
    
    print("\n[DONE] All outputs saved to: " + str(output_dir))


@cli.command()
@click.argument("image", type=click.Path(exists=True))
@click.option("--output", "-o", default="mask.png", help="Output mask file")
def extract(image: str, output: str):
    """Extract subject mask from an image.
    
    \b
    Example:
        shadow-gen extract photo.jpg -o mask.png
    """
    print(f"[+] Loading image: {image}")
    img = cv2.imread(image, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise click.ClickException(f"Failed to load image: {image}")
    
    print("[*] Extracting subject...")
    mask = extract_subject_mask(img)
    print("    Done.")
    
    cv2.imwrite(output, mask)
    print(f"[OK] Mask saved to: {output}")


@cli.command()
def gui():
    """Launch the graphical user interface."""
    print("[*] Launching GUI...")
    from .gui import run_gui
    run_gui()


if __name__ == "__main__":
    cli()
