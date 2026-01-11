# Realistic Shadow Generator

A compositing tool that creates realistic-looking shadows from foreground subjects onto background images. Features both a **Python CLI/PyQt6 desktop app** and a **TypeScript web application**.

## Features

- **Directional Light Control**
  - Light angle (0-360 degrees)
  - Light elevation (0-90 degrees)
  - Adjustable intensity and softness

- **Contact Shadow**
  - Dark and sharp near the contact area
  - Quick fade-out with distance
  - Configurable darkness and sharpness

- **Soft Shadow Falloff**
  - Blur increases as shadow moves farther from contact
  - Opacity decreases with distance
  - Perspective-based shadow projection

- **Subject Silhouette Shadow**
  - Shadow matches the actual subject shape
  - No fake oval or generic drop-shadow
  - AI-powered background removal (rembg)

- **Bonus: Depth Map Support**
  - Optional depth map for shadow warping
  - More realistic shadow behavior on uneven surfaces

## Output Files

The tool generates three output images:

| File | Description |
|------|-------------|
| `composite.png` | Final composited image with subject and shadow |
| `shadow_only.png` | Debug view of just the shadow |
| `mask_debug.png` | Debug view of the extracted subject mask |

## Project Structure

```
.
├── python/                    # Python implementation
│   ├── shadow_generator/
│   │   ├── core.py           # Shadow generation algorithms
│   │   ├── cli.py            # Command-line interface
│   │   └── gui.py            # PyQt6 GUI
│   ├── requirements.txt
│   └── run_gui.py
├── webapp/                    # TypeScript web implementation
│   ├── src/
│   │   ├── main.ts           # Web app entry point
│   │   ├── shadow-engine.ts  # Shadow algorithms (browser)
│   │   └── styles.css        # UI styling
│   ├── index.html
│   └── package.json
├── output/                    # Generated outputs
│   ├── composite.png
│   ├── shadow_only.png
│   └── mask_debug.png
└── photos/                    # Sample images
```

---

## Python Version

### Installation

```bash
cd python
pip install -r requirements.txt
```

Dependencies:
- numpy, opencv-python, Pillow, scipy
- rembg (AI background removal)
- PyQt6 (GUI)
- click (CLI)

### CLI Usage

```bash
# Basic usage
python -m shadow_generator.cli generate foreground.png background.jpg

# With options
python -m shadow_generator.cli generate foreground.png background.jpg \
  --output results \
  --light-angle 225 \
  --light-elevation 35 \
  --intensity 0.8

# With depth map (advanced)
python -m shadow_generator.cli generate fg.png bg.jpg -d depth.png

# Extract mask only
python -m shadow_generator.cli extract photo.jpg -o mask.png
```

#### CLI Options

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--output` | `-o` | `output` | Output directory |
| `--depth-map` | `-d` | - | Optional depth map for warping |
| `--light-angle` | `-a` | `135` | Light direction (0-360 degrees) |
| `--light-elevation` | `-e` | `45` | Light height (0-90 degrees) |
| `--intensity` | `-i` | `0.7` | Shadow darkness (0-1) |
| `--softness` | `-s` | `1.0` | Shadow edge softness |
| `--contact-darkness` | - | `0.9` | Contact shadow darkness |
| `--contact-sharpness` | - | `0.8` | Contact shadow sharpness |
| `--falloff` | - | `1.0` | Shadow length multiplier |
| `--blur-growth` | - | `1.5` | Blur increase rate |
| `--pos-x` | - | `0` | Subject X position offset |
| `--pos-y` | - | `0` | Subject Y position offset |

### GUI Usage

```bash
# Launch PyQt6 GUI
python -m shadow_generator.cli gui

# Or directly
python run_gui.py
```

The GUI provides:
- Drag-and-drop image loading
- Real-time parameter adjustment with sliders
- Live preview of all outputs
- One-click export of all images

---

## Web Version (TypeScript)

### Installation

```bash
cd webapp
npm install
```

### Development

```bash
npm run dev
# Opens at http://localhost:3000
```

### Build for Production

```bash
npm run build
```

### Features

- Clean, minimal light-themed UI
- Browser-based background removal (@imgly/background-removal)
- Real-time parameter controls
- Tabbed preview for all outputs
- Download all images with one click

---

## Shadow Algorithm

The shadow generation uses a multi-layer approach:

### 1. Subject Extraction
Uses AI-powered background removal (rembg/u2net) to extract the subject mask from the foreground image.

### 2. Shadow Projection
```
For each row of the subject mask:
  1. Calculate height factor (0 at contact, 1 at top)
  2. Apply perspective offset based on light angle/elevation
  3. Attenuate shadow intensity with height
```

### 3. Contact Shadow
Sharp, dark shadow directly beneath the subject that represents the area where the subject touches the ground.

### 4. Distance-Based Blur
Multiple blur passes with increasing radii, blended based on distance from the contact point to simulate light diffusion.

### 5. Depth Map Warping (Optional)
If a depth map is provided, the shadow is warped based on surface normals to create more realistic shadows on uneven terrain.

### 6. Compositing
```
1. Apply shadow to background (darken)
2. Alpha-blend foreground subject on top
3. Output final composite
```

---

## Examples

### Basic Composite

```bash
# Light from upper-right (45 degrees), moderate elevation
python -m shadow_generator.cli generate person.jpg background.jpg \
  -a 45 -e 35 -i 0.8

# Harsh shadows (low elevation, high intensity)
python -m shadow_generator.cli generate object.png scene.jpg \
  -a 270 -e 15 -i 0.9 --contact-sharpness 0.95

# Soft shadows (high elevation, low intensity)
python -m shadow_generator.cli generate product.png studio.jpg \
  -a 135 -e 60 -i 0.5 --softness 1.5
```

---

## Sample Output

Using the provided test images:

- **Foreground**: Child portrait
- **Background**: City street with Lamborghini
- **Settings**: Light angle 45°, elevation 30°, intensity 0.8

The generated outputs demonstrate:
- Clean subject extraction (mask_debug.png)
- Realistic shadow direction and falloff (shadow_only.png)
- Natural composite blending (composite.png)

---

## Technical Notes

### Light Angle Convention
- 0° = Light from the right
- 90° = Light from above (in 2D projection)
- 180° = Light from the left
- 270° = Light from below

Shadow is cast in the opposite direction of light.

### Elevation
- 0° = Light at horizon (longest shadows)
- 90° = Light directly above (no shadow offset, only contact shadow)

### Performance
- Python version uses OpenCV and NumPy for efficient image processing
- Web version uses canvas API with optimized blur algorithms
- Background removal is the most expensive operation (~5-10 seconds)

---
