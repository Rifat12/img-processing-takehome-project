"""
Core shadow generation algorithms.
"""

import numpy as np
import cv2
from scipy import ndimage
from typing import Tuple, Optional
from dataclasses import dataclass
import math


@dataclass
class LightSettings:
    """Light configuration for shadow generation."""
    angle: float = 135.0      # 0-360 degrees (direction light comes FROM)
    elevation: float = 45.0   # 0-90 degrees (height of light source)
    intensity: float = 0.7    # Shadow darkness (0=invisible, 1=pure black)
    softness: float = 1.0     # Shadow edge softness multiplier


@dataclass
class ShadowSettings:
    """Shadow appearance configuration."""
    contact_darkness: float = 0.9    # Darkness at contact point (0-1)
    contact_sharpness: float = 0.8   # How sharp contact shadow is (0-1)
    falloff_distance: float = 1.0    # How far shadow extends (multiplier)
    blur_growth: float = 1.5         # How fast blur increases with distance
    opacity_decay: float = 0.6       # How fast opacity decreases with distance


def extract_subject_mask(image: np.ndarray) -> np.ndarray:
    """
    Extract subject from image using rembg.
    Returns: Binary mask (255 = subject, 0 = background)
    """
    from rembg import remove
    from PIL import Image
    
    # Convert to PIL for rembg
    if image.shape[2] == 4:
        pil_img = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGRA2RGBA))
    else:
        pil_img = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    
    # Remove background
    result = remove(pil_img)
    result_np = np.array(result)
    
    # Extract alpha channel as mask
    if result_np.shape[2] == 4:
        mask = result_np[:, :, 3]
    else:
        # Fallback: use simple thresholding
        gray = cv2.cvtColor(result_np, cv2.COLOR_RGB2GRAY)
        _, mask = cv2.threshold(gray, 10, 255, cv2.THRESH_BINARY)
    
    return mask


def calculate_shadow_offset(
    light_angle: float,
    light_elevation: float,
    shadow_length: float = 100.0
) -> Tuple[float, float]:
    """
    Calculate shadow offset based on light direction.
    
    Uses intuitive angle convention:
        0° = light from right, shadow goes left
        45° = light from upper-right, shadow goes lower-left
        90° = light from top, shadow goes down
        135° = light from upper-left, shadow goes lower-right
        180° = light from left, shadow goes right
        270° = light from bottom, shadow goes up
    
    Args:
        light_angle: Direction light comes FROM in degrees (0-360)
        light_elevation: Height of light (0=horizon/longest shadow, 90=directly above/no offset)
        shadow_length: Base length of shadow in pixels
    
    Returns:
        (offset_x, offset_y) tuple for image coordinates (Y increases downward)
    """
    # Convert to radians - light angle in standard math convention
    light_angle_rad = math.radians(light_angle)
    
    # Higher elevation = shorter shadow
    elevation_factor = math.cos(math.radians(light_elevation))
    
    # Shadow goes in OPPOSITE direction of light
    # In image coords: +X is right, +Y is down
    # Light from angle A means shadow goes toward angle (A + 180)
    offset_x = -math.cos(light_angle_rad) * shadow_length * elevation_factor
    offset_y = math.sin(light_angle_rad) * shadow_length * elevation_factor
    
    return offset_x, offset_y


def create_distance_map(mask: np.ndarray) -> np.ndarray:
    """
    Create a distance map from the mask edges.
    Returns normalized distance map (0 at edges, 1 far from edges).
    """
    # Find distance from mask edges (inside mask)
    dist_inside = ndimage.distance_transform_edt(mask > 0)
    
    # Normalize
    max_dist = max(dist_inside.max(), 1)
    return dist_inside / max_dist


def create_shadow_projection(
    mask: np.ndarray,
    light: LightSettings,
    settings: ShadowSettings,
    image_height: int
) -> np.ndarray:
    """
    Create a perspective-projected shadow from the mask.
    The shadow stretches away from the subject based on light direction.
    """
    h, w = mask.shape
    
    # Calculate base shadow offset
    base_length = image_height * 0.5 * settings.falloff_distance
    offset_x, offset_y = calculate_shadow_offset(
        light.angle, light.elevation, base_length
    )
    
    # Create transformation for shadow skew/perspective
    # Higher parts of subject cast shadows further away
    shadow = np.zeros_like(mask, dtype=np.float32)
    
    # Find the bottom of the subject (contact area)
    mask_coords = np.where(mask > 0)
    if len(mask_coords[0]) == 0:
        return shadow
    
    bottom_y = mask_coords[0].max()
    top_y = mask_coords[0].min()
    subject_height = bottom_y - top_y
    
    if subject_height == 0:
        return shadow
    
    # Create shadow by processing each row of the mask
    # Rows closer to bottom (contact) have less offset, rows at top have more
    for y in range(h):
        row = mask[y, :]
        if row.max() == 0:
            continue
        
        # Calculate how far from contact point (0=contact, 1=top of subject)
        if y <= bottom_y:
            height_factor = (bottom_y - y) / subject_height
        else:
            height_factor = 0
        
        # Scale offset based on height (perspective projection)
        row_offset_x = int(offset_x * height_factor)
        row_offset_y = int(offset_y * height_factor)
        
        # Target row in shadow
        target_y = y + row_offset_y
        if 0 <= target_y < h:
            # Shift the row
            if row_offset_x >= 0:
                shifted = np.zeros_like(row, dtype=np.float32)
                if row_offset_x < w:
                    shifted[row_offset_x:] = row[:-row_offset_x] if row_offset_x > 0 else row
            else:
                shifted = np.zeros_like(row, dtype=np.float32)
                if -row_offset_x < w:
                    shifted[:row_offset_x] = row[-row_offset_x:]
            
            # Add to shadow with height-based attenuation
            attenuation = 1.0 - (height_factor * settings.opacity_decay)
            shadow[target_y, :] = np.maximum(shadow[target_y, :], shifted * attenuation)
    
    return shadow


def create_contact_shadow(
    mask: np.ndarray,
    settings: ShadowSettings
) -> np.ndarray:
    """
    Create a sharp, dark contact shadow at the base of the subject.
    """
    h, w = mask.shape
    
    # Find the bottom edge of the mask
    mask_binary = (mask > 127).astype(np.uint8)
    
    # Erode to get inner area, then subtract to get edge
    kernel_size = max(3, int(h * 0.01))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
    
    # Get bottom portion of mask
    mask_coords = np.where(mask_binary > 0)
    if len(mask_coords[0]) == 0:
        return np.zeros_like(mask, dtype=np.float32)
    
    bottom_y = mask_coords[0].max()
    contact_height = max(int(h * 0.05), 10)
    
    # Create contact zone mask
    contact_zone = np.zeros_like(mask, dtype=np.float32)
    contact_start = max(0, bottom_y - contact_height)
    
    for y in range(contact_start, min(h, bottom_y + contact_height // 2)):
        if y < h:
            row = mask_binary[min(y, bottom_y), :]
            # Fade based on distance from bottom
            if y <= bottom_y:
                fade = (y - contact_start) / contact_height
            else:
                fade = 1.0 - (y - bottom_y) / (contact_height // 2)
            fade = max(0, min(1, fade))
            contact_zone[y, :] = row.astype(np.float32) * fade * 255
    
    # Small blur for contact shadow (should be sharp)
    blur_size = max(3, int(h * 0.005 * (1 - settings.contact_sharpness) + 3))
    if blur_size % 2 == 0:
        blur_size += 1
    contact_zone = cv2.GaussianBlur(contact_zone, (blur_size, blur_size), 0)
    
    return contact_zone * settings.contact_darkness


def apply_distance_based_blur(
    shadow: np.ndarray,
    mask: np.ndarray,
    settings: ShadowSettings,
    light: LightSettings
) -> np.ndarray:
    """
    Apply progressive blur that increases with distance from contact point.
    """
    h, w = shadow.shape
    
    # Find contact point (bottom of mask)
    mask_coords = np.where(mask > 0)
    if len(mask_coords[0]) == 0:
        return shadow
    
    bottom_y = mask_coords[0].max()
    
    # Create multiple blur levels
    result = np.zeros_like(shadow, dtype=np.float32)
    num_layers = 8
    
    for i in range(num_layers):
        # Calculate blur for this layer
        layer_dist = i / num_layers
        blur_amount = int(3 + layer_dist * h * 0.1 * settings.blur_growth * light.softness)
        if blur_amount % 2 == 0:
            blur_amount += 1
        blur_amount = min(blur_amount, 151)  # Cap blur size
        
        # Blur the shadow
        blurred = cv2.GaussianBlur(shadow, (blur_amount, blur_amount), 0)
        
        # Create mask for this distance range
        dist_start = int(layer_dist * h * 0.3)
        dist_end = int((layer_dist + 1.5 / num_layers) * h * 0.5)
        
        layer_mask = np.zeros((h, w), dtype=np.float32)
        for y in range(h):
            dist_from_contact = y - bottom_y
            if dist_start <= dist_from_contact <= dist_end:
                # Smooth transition
                if dist_from_contact < (dist_start + dist_end) / 2:
                    alpha = (dist_from_contact - dist_start) / max(1, (dist_end - dist_start) / 2)
                else:
                    alpha = 1.0 - (dist_from_contact - (dist_start + dist_end) / 2) / max(1, (dist_end - dist_start) / 2)
                alpha = max(0, min(1, alpha))
                layer_mask[y, :] = alpha
        
        result = np.maximum(result, blurred * layer_mask)
    
    # Add base layer for overall coverage
    base_blur = int(5 + h * 0.02 * light.softness)
    if base_blur % 2 == 0:
        base_blur += 1
    base_blurred = cv2.GaussianBlur(shadow, (base_blur, base_blur), 0)
    result = np.maximum(result, base_blurred * 0.5)
    
    return result


def apply_depth_warp(
    shadow: np.ndarray,
    depth_map: np.ndarray,
    light: LightSettings
) -> np.ndarray:
    """
    Warp shadow based on depth map for realistic surface interaction.
    """
    h, w = shadow.shape
    
    # Normalize depth map
    depth_normalized = depth_map.astype(np.float32) / 255.0
    
    # Calculate gradient of depth (surface normals approximation)
    grad_x = cv2.Sobel(depth_normalized, cv2.CV_32F, 1, 0, ksize=5)
    grad_y = cv2.Sobel(depth_normalized, cv2.CV_32F, 0, 1, ksize=5)
    
    # Light direction vector
    light_rad = math.radians(light.angle)
    light_x = math.cos(light_rad)
    light_y = -math.sin(light_rad)
    
    # Calculate displacement based on depth and light
    warp_strength = 20.0
    disp_x = (grad_x * light_x * warp_strength).astype(np.float32)
    disp_y = (grad_y * light_y * warp_strength).astype(np.float32)
    
    # Create remap coordinates
    x_coords, y_coords = np.meshgrid(np.arange(w), np.arange(h))
    map_x = (x_coords + disp_x).astype(np.float32)
    map_y = (y_coords + disp_y).astype(np.float32)
    
    # Remap shadow
    warped = cv2.remap(shadow, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    
    # Modulate shadow intensity based on depth (higher = lighter shadow)
    intensity_mod = 1.0 - depth_normalized * 0.3
    warped = warped * intensity_mod
    
    return warped


def generate_shadow(
    mask: np.ndarray,
    light: LightSettings,
    settings: ShadowSettings,
    depth_map: Optional[np.ndarray] = None
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generate a complete realistic shadow from a subject mask.
    
    Returns:
        (shadow_image, contact_shadow) - both as float32 arrays (0-255)
    """
    h, w = mask.shape
    
    # 1. Create projected shadow
    projected_shadow = create_shadow_projection(mask, light, settings, h)
    
    # 2. Apply distance-based blur
    blurred_shadow = apply_distance_based_blur(projected_shadow, mask, settings, light)
    
    # 3. Create contact shadow
    contact_shadow = create_contact_shadow(mask, settings)
    
    # 4. Combine shadows
    combined = np.maximum(blurred_shadow, contact_shadow)
    
    # 5. Apply depth warp if depth map provided
    if depth_map is not None:
        combined = apply_depth_warp(combined, depth_map, light)
    
    # 6. Apply intensity
    combined = combined * light.intensity
    
    # Normalize
    if combined.max() > 0:
        combined = (combined / combined.max()) * 255
    
    return combined.astype(np.float32), contact_shadow.astype(np.float32)


def composite_image(
    foreground: np.ndarray,
    background: np.ndarray,
    mask: np.ndarray,
    shadow: np.ndarray,
    position: Tuple[int, int] = (0, 0)
) -> np.ndarray:
    """
    Composite foreground onto background with shadow.
    
    Args:
        foreground: BGRA or BGR foreground image
        background: BGR background image  
        mask: Subject mask (255=subject)
        shadow: Shadow intensity map
        position: (x, y) position to place foreground
    
    Returns:
        Composited BGR image
    """
    h_bg, w_bg = background.shape[:2]
    h_fg, w_fg = foreground.shape[:2]
    
    # Create output
    result = background.copy()
    
    # Normalize shadow to 0-1
    shadow_norm = shadow.astype(np.float32) / 255.0
    shadow_norm = np.clip(shadow_norm, 0, 1)
    
    # Apply shadow to background (darken)
    # Position shadow
    x, y = position
    sh, sw = shadow.shape
    
    # Calculate valid region
    x1_bg = max(0, x)
    y1_bg = max(0, y)
    x2_bg = min(w_bg, x + sw)
    y2_bg = min(h_bg, y + sh)
    
    x1_sh = max(0, -x)
    y1_sh = max(0, -y)
    x2_sh = x1_sh + (x2_bg - x1_bg)
    y2_sh = y1_sh + (y2_bg - y1_bg)
    
    if x2_bg > x1_bg and y2_bg > y1_bg:
        # Get shadow region
        shadow_region = shadow_norm[y1_sh:y2_sh, x1_sh:x2_sh]
        
        # Darken background where shadow exists
        for c in range(3):
            bg_channel = result[y1_bg:y2_bg, x1_bg:x2_bg, c].astype(np.float32)
            result[y1_bg:y2_bg, x1_bg:x2_bg, c] = (bg_channel * (1 - shadow_region * 0.7)).astype(np.uint8)
    
    # Composite foreground
    # Calculate valid region for foreground
    x1_bg = max(0, x)
    y1_bg = max(0, y)
    x2_bg = min(w_bg, x + w_fg)
    y2_bg = min(h_bg, y + h_fg)
    
    x1_fg = max(0, -x)
    y1_fg = max(0, -y)
    x2_fg = x1_fg + (x2_bg - x1_bg)
    y2_fg = y1_fg + (y2_bg - y1_bg)
    
    if x2_bg > x1_bg and y2_bg > y1_bg:
        # Get mask region
        mask_region = mask[y1_fg:y2_fg, x1_fg:x2_fg].astype(np.float32) / 255.0
        mask_region = mask_region[:, :, np.newaxis]
        
        # Get foreground region
        fg_region = foreground[y1_fg:y2_fg, x1_fg:x2_fg, :3].astype(np.float32)
        bg_region = result[y1_bg:y2_bg, x1_bg:x2_bg].astype(np.float32)
        
        # Alpha composite
        composited = fg_region * mask_region + bg_region * (1 - mask_region)
        result[y1_bg:y2_bg, x1_bg:x2_bg] = composited.astype(np.uint8)
    
    return result
