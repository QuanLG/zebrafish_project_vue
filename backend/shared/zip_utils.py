"""
共享 ZIP 工具函数 — 安全 ZIP 解压与打包
"""
import os
import io
import zipfile
import logging

logger = logging.getLogger(__name__)


def safe_extract_zip(zip_path, extract_dir):
    """安全解压 ZIP 文件，内置路径穿越保护和 GBK 编码支持。

    Args:
        zip_path: ZIP 文件路径
        extract_dir: 目标解压目录

    Returns:
        list: 解压出的文件路径列表
    """
    extracted_files = []
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        for file_info in zip_ref.filelist:
            original_filename = file_info.filename
            try:
                if isinstance(original_filename, bytes):
                    decoded = original_filename.encode('cp437').decode('gbk')
                else:
                    decoded = original_filename.encode('cp437').decode('gbk')
            except (UnicodeDecodeError, UnicodeEncodeError):
                decoded = original_filename

            full_path = os.path.join(extract_dir, decoded)
            # 路径穿越保护
            real_extract = os.path.realpath(extract_dir)
            real_path = os.path.realpath(full_path)
            if not real_path.startswith(real_extract + os.sep) and real_path != real_extract:
                logger.warning(f"跳过可疑 ZIP 条目: {original_filename}")
                continue

            if file_info.is_dir():
                os.makedirs(full_path, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, 'wb') as f:
                    f.write(zip_ref.read(file_info.filename))
            extracted_files.append(full_path)
    return extracted_files


def create_zip_from_folder(folder_path):
    """将文件夹打包为 ZIP，返回 BytesIO 对象。

    Args:
        folder_path: 源文件夹路径

    Returns:
        io.BytesIO: ZIP 文件内存缓冲区
    """
    zip_bytes = io.BytesIO()
    with zipfile.ZipFile(zip_bytes, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, folder_path)
                zipf.write(file_path, arcname)
    zip_bytes.seek(0)
    return zip_bytes
