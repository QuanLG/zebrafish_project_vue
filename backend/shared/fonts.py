"""
跨平台中文字体查找
"""
import os
import platform
import matplotlib.font_manager as fm


def get_chinese_font_properties():
    """返回适合当前操作系统的中文字体 FontProperties。

    Returns:
        matplotlib.font_manager.FontProperties
    """
    system = platform.system()

    if system == 'Windows':
        font_paths = [
            'C:/Windows/Fonts/simhei.ttf',
            'C:/Windows/Fonts/msyh.ttf',
            'C:/Windows/Fonts/simsun.ttc',
        ]
    elif system == 'Darwin':
        font_paths = [
            '/System/Library/Fonts/PingFang.ttc',
            '/System/Library/Fonts/STHeiti Light.ttc',
            '/Library/Fonts/Arial Unicode.ttf',
        ]
    else:  # Linux
        font_paths = [
            '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
            '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
            '/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf',
        ]

    for path in font_paths:
        if os.path.exists(path):
            return fm.FontProperties(fname=path)

    return fm.FontProperties(family='SimHei')
