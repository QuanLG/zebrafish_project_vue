"""
共享调色板定义 — matplotlib/seaborn 色板
"""
import seaborn as sns

SEABORN_PALETTES = {
    'default_color': sns.color_palette(['#FF0000', '#0000FF', '#AD07E3', '#008000', '#CE0665', '#0F99B2', '#C5944E', '#FF6000']),
    "gray_black": sns.color_palette(["#333333", "#666666", "#999999", "#CCCCCC"]),
    "Greys": sns.color_palette("Greys"),
    "Greys_r": sns.color_palette("Greys_r"),
    "Set1": sns.color_palette("Set1"),
    "Set2": sns.color_palette("Set2"),
    "Set3": sns.color_palette("Set3"),
    "deep": sns.color_palette("deep"),
    "muted": sns.color_palette("muted"),
    "pastel": sns.color_palette("pastel"),
    "bright": sns.color_palette("bright"),
    "colorblind": sns.color_palette("colorblind"),
    "tab10": sns.color_palette("tab10"),
    "Paired": sns.color_palette("Paired"),
    "husl": sns.color_palette("husl"),
    "Spectral": sns.color_palette("Spectral"),
    "coolwarm": sns.color_palette("coolwarm"),
    "RdBu": sns.color_palette("RdBu"),
    "viridis": sns.color_palette("viridis"),
    "plasma": sns.color_palette("plasma"),
}
