import os
import re
import json
import zipfile
import tempfile
import base64
import logging
from io import BytesIO
from datetime import datetime
from itertools import combinations
import time

logger = logging.getLogger(__name__)

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import colorsys
import seaborn as sns
from scipy import stats
import cv2
from PIL import Image
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from shared.utils import get_task_or_404, check_usage_limit, record_usage
from shared.zip_utils import safe_extract_zip, create_zip_from_folder
from shared.swagger import (
    envelope_response, ERROR_400, ERROR_403, ERROR_404, TAG_ROS,
)

from .models import RosAnalysisTask

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


# ==================== UTILITY FUNCTIONS - KEEP INTACT ====================

def analysis_iod(img_array, threshold_value):
    INCIDENT = 255
    BLACK = 0
    if img_array.dtype == np.uint16:
        x = np.round(np.mean(img_array, axis=-1) // 255)
    else:
        x = np.round(np.mean(img_array, axis=-1))
    x = x[300:-200, ]
    invert = 255 - x

    cal = -np.log10((invert - BLACK) / (INCIDENT - BLACK))
    cal = np.round(cal, 4)
    binary = cal >= threshold_value
    final_mask = binary

    if final_mask.sum() == 0:
        iod = 0
    else:
        iod = (-np.log10((invert - BLACK) / (INCIDENT - BLACK)))[final_mask].mean() * (final_mask).sum()
    area = final_mask.sum()
    raw_value = invert[final_mask].sum()

    colored_image = plt.cm.gray(invert / 255.0)
    colored_image[binary] = [1, 0, 0, 1]
    plot = None
    return iod, area, plot, colored_image, raw_value


def auto_analyze_image(video_path, selected_image_frame, threshold_value):
    try:
        cap = cv2.VideoCapture(video_path)
        cap.set(cv2.CAP_PROP_POS_FRAMES, selected_image_frame)
        ret, frame = cap.read()
        if ret:
            img_array = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        else:
            img_array = None
        cap.release()
        if img_array is not None:
            pic_res = analysis_iod(img_array, threshold_value)
            return img_array, pic_res
    except Exception as e:
        logger.error(f"分析图片时出错: {e}")
        return None, None


def get_video_info(video_path):
    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        logger.error(f"错误：无法打开视频文件 {video_path}")
        return None

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration = total_frames / fps if fps > 0 else 0

    offset = int(fps * 20)
    frame_num = 0
    target_frame_num = None
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if frame is not None:
            if frame_num >= offset:
                target_frame_num = frame_num
                break
            frame_num += 1
    cap.release()

    return {
        "total_frames": total_frames,
        "fps": round(fps, 2),
        "duration": round(duration, 2),
        'target_frame_num': target_frame_num
    }


from concurrent.futures import ThreadPoolExecutor, as_completed
import cv2
import numpy as np


def analysis_iod_simple(img_array, threshold_value):
    INCIDENT = 255
    BLACK = 0
    if img_array.dtype == np.uint16:
        x = np.round(np.mean(img_array, axis=-1) // 255)
    else:
        x = np.round(np.mean(img_array, axis=-1))
    x = x[300:-200, ]
    invert = 255 - x

    cal = -np.log10((invert - BLACK) / (INCIDENT - BLACK))
    cal = np.round(cal, 4)
    cal = np.nan_to_num(cal, nan=0.0, posinf=0.0, neginf=0.0)
    binary = cal >= threshold_value
    final_mask = binary

    if final_mask.sum() > 0:
        iod = (-np.log10((invert - BLACK) / (INCIDENT - BLACK)))[final_mask].mean() * final_mask.sum()
    else:
        iod = 0
    area = final_mask.sum()
    raw_value = invert[final_mask].sum()

    rows, cols = np.where(final_mask)
    brightest_row = int(np.median(rows))
    brightest_col = int(np.median(cols))
    x_clip = img_array[300:-200, ][brightest_row-500:brightest_row+500, brightest_col-1500:brightest_col+1500]
    return iod, area, raw_value, x_clip


def process_single_frame_thread(frame_num, frame, threshold_value):
    try:
        frame_rgb = frame[..., ::-1]
        iod_value, area, raw_value, x_clip = analysis_iod_simple(frame_rgb, threshold_value)
        if np.isscalar(iod_value) and not np.isnan(iod_value):
            return {
                "frame_num": frame_num,
                "iod_value": float(iod_value),
                "area": int(area),
                "intensity": int(raw_value),
                "frame": frame,
                "frame_clip": x_clip
            }
        return None
    except Exception:
        return None


def get_max_frame_threaded(video_path, threshold_value, max_workers=8):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return None, 0, 0, 0, None, None

    frame_dict = {}
    frame_count = 0

    fps = cap.get(cv2.CAP_PROP_FPS)
    offset = int(fps * 20)
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, offset)
        ret, frame = cap.read()
        cap.release()
    except Exception:
        return None, 0, 0, 0, None, None
    best = process_single_frame_thread(offset, frame, threshold_value)

    if not best:
        return None, 0, 0, 0, None, None

    return (
        best["frame_num"],
        best["iod_value"],
        best["area"],
        best["intensity"],
        best["frame"],
        best["frame_clip"]
    )


def process_single_video(video_path, video_name, folder_name, out_folder, batch_threshold):
    try:
        frame_num, iod_value, area, intensity, frame, frame_clip = get_max_frame_threaded(
            video_path, batch_threshold, max_workers=8
        )

        if frame_num is None:
            return {
                "视频": video_name,
                "分组": folder_name,
                "最大帧": None,
                "IOD值": 0,
                "面积": 0,
                "强度": 0,
                "阈值": batch_threshold,
                "状态": "失败",
                "错误信息": "无法获取视频帧"
            }
        if frame is not None:
            save_path = os.path.join(out_folder, f"iod_{os.path.splitext(video_name)[0]}.tif")
            save_path_clip = os.path.join(out_folder, f"iod_{os.path.splitext(video_name)[0]}_clip.tif")
            os.makedirs(out_folder, exist_ok=True)
            try:
                _, buffer = cv2.imencode('.tif', frame)
                if buffer is not None:
                    with open(save_path, 'wb') as f:
                        f.write(buffer)
            except Exception as e:
                logger.warning(f"警告：写入图片 {save_path} 失败: {e}")

            if frame_clip is not None:
                try:
                    _, buffer_clip = cv2.imencode('.tif', frame_clip)
                    if buffer_clip is not None:
                        with open(save_path_clip, 'wb') as f:
                            f.write(buffer_clip)
                except Exception as e:
                    print(f"警告：写入图片 {save_path_clip} 失败: {e}")
            else:
                logger.warning(f"警告：frame_clip 为 None，跳过写入 {save_path_clip}")

        return {
            "视频": video_name,
            "分组": folder_name,
            "最大帧": frame_num,
            "IOD值": round(iod_value, 4),
            "面积": int(area),
            "强度": int(intensity),
            "阈值": batch_threshold,
            "状态": "成功"
        }
    except Exception as e:
        logger.exception(f"处理视频 {video_name} 时出错: {str(e)}")
        return {
            "视频": video_name,
            "分组": folder_name,
            "最大帧": None,
            "IOD值": 0,
            "面积": 0,
            "强度": 0,
            "阈值": batch_threshold,
            "状态": "异常",
            "错误信息": str(e)
        }


def process_folder(folder_name, extract_dir, out_dir, batch_threshold, folder_workers):
    folder_path = os.path.join(extract_dir, folder_name)
    out_folder = os.path.join(out_dir, folder_name)
    os.makedirs(out_folder, exist_ok=True)

    videos = [v for v in os.listdir(folder_path) if v.lower().endswith(('.mp4', '.avi', '.mkv', '.mov'))]
    folder_results = []
    with ThreadPoolExecutor(max_workers=folder_workers) as executor:
        future_to_video = {
            executor.submit(process_single_video,
                          os.path.join(folder_path, video),
                          video, folder_name, out_folder, batch_threshold): video
            for video in videos
        }

        for future in as_completed(future_to_video):
            video_name = future_to_video[future]
            try:
                result = future.result()
                folder_results.append(result)
            except Exception as e:
                folder_results.append({
                    "视频": video_name,
                    "分组": folder_name,
                    "最大帧": None,
                    "IOD值": 0,
                    "面积": 0,
                    "强度": 0,
                    "阈值": batch_threshold,
                    "状态": "异常",
                    "错误信息": str(e)
                })

    return folder_results


# ==================== DRF API VIEWS ====================

class RosUploadView(APIView):
    """ROS IOD ZIP 文件上传接口"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='上传 ZIP 文件 — 上传包含视频文件的 ZIP 压缩包，自动解压并识别分组文件夹',
        manual_parameters=[
            openapi.Parameter('zip_file', openapi.IN_FORM, type=openapi.TYPE_FILE,
                              required=True, description='ZIP 压缩包（内含按分组命名的子文件夹）'),
        ],
        consumes=['multipart/form-data'],
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
                'folders': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING),
                                          description='分组文件夹列表'),
                'extract_dir': openapi.Schema(type=openapi.TYPE_STRING, description='解压目录路径'),
            })),
            400: ERROR_400,
        },
        tags=[TAG_ROS],
    )
    def post(self, request):
        if request.FILES.get('zip_file'):
            temp_dir = settings.TEMP_DIR
            zip_file = request.FILES['zip_file']
            zip_path = os.path.join(temp_dir, "uploaded.zip")
            try:
                with open(zip_path, "wb") as f:
                    f.write(zip_file.read())
                local_time = time.localtime()
                timestamp = time.strftime("%Y%m%d_%H%M%S", local_time)
                extract_dir = os.path.join(temp_dir, f"extracted_{timestamp}")
                os.makedirs(extract_dir, exist_ok=True)

                safe_extract_zip(zip_path, extract_dir)

                if os.listdir(extract_dir):
                    extract_dir = os.path.join(extract_dir, os.listdir(extract_dir)[0])
                folders = [f for f in os.listdir(extract_dir) if os.path.isdir(os.path.join(extract_dir, f))]

                session_key = request.session.session_key or ''
                if not session_key:
                    request.session.save()
                    session_key = request.session.session_key

                user = request.user if request.user.is_authenticated else None
                task = RosAnalysisTask.objects.create(
                    user=user,
                    session_key=session_key,
                    extract_dir=extract_dir,
                    folders=folders,
                    status='uploaded'
                )

                return Response({
                    'code': 200,
                    'message': 'File uploaded successfully',
                    'data': {
                        'task_id': str(task.id),
                        'folders': folders,
                        'extract_dir': extract_dir
                    }
                })
            except Exception as e:
                return Response({
                    'code': 400,
                    'message': str(e),
                    'data': None
                }, status=400)
        return Response({
            'code': 400,
            'message': 'No file provided',
            'data': None
        }, status=400)


class RosFoldersView(APIView):
    """选择文件夹并获取视频列表接口"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='选择文件夹并获取视频列表 — 从已解压的文件中选择要分析的文件夹',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id', 'folders'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'folders': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING),
                                      description='要分析的文件夹名称列表'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'folders': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                'all_videos': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING),
                                             description='所有视频文件路径'),
            })),
            400: ERROR_400,
        },
        tags=[TAG_ROS],
    )
    def post(self, request):
        try:
            task_id = request.data.get('task_id')
            selected_folders = request.data.get('folders', [])

            if not task_id:
                return Response({
                    'code': 400,
                    'message': 'No task_id provided',
                    'data': None
                }, status=400)

            if not selected_folders:
                return Response({
                    'code': 400,
                    'message': 'No folders selected',
                    'data': None
                }, status=400)

            task = get_task_or_404(RosAnalysisTask, task_id, request)
            extract_dir = task.extract_dir
            all_videos = []

            real_extract = os.path.realpath(extract_dir)
            for folder in selected_folders:
                folder_path = os.path.realpath(os.path.join(extract_dir, folder))
                if not folder_path.startswith(real_extract + os.sep) and folder_path != real_extract:
                    continue
                if os.path.isdir(folder_path):
                    all_videos.extend([os.path.join(folder_path, f) for f in os.listdir(folder_path) if f.endswith('.mp4')])

            return Response({
                'code': 200,
                'message': 'Folders selected successfully',
                'data': {
                    'folders': selected_folders,
                    'all_videos': all_videos
                }
            })
        except Exception as e:
            return Response({
                'code': 400,
                'message': str(e),
                'data': None
            }, status=400)


class RosAnalyzeSingleView(APIView):
    """单个视频分析接口"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='单个视频分析 — 对指定视频的特定帧进行 IOD 分析，返回原图与分析叠加图',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id', 'video'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'video': openapi.Schema(type=openapi.TYPE_STRING, description='视频文件完整路径'),
            'threshold': openapi.Schema(type=openapi.TYPE_NUMBER, description='IOD阈值', default=0.07),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'main_chart': openapi.Schema(type=openapi.TYPE_STRING, description='分析结果图 base64'),
                'video_info': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'total_frames': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'fps': openapi.Schema(type=openapi.TYPE_NUMBER),
                    'duration': openapi.Schema(type=openapi.TYPE_NUMBER),
                    'target_frame_num': openapi.Schema(type=openapi.TYPE_INTEGER),
                }),
                'analysis_frame': openapi.Schema(type=openapi.TYPE_INTEGER),
                'threshold': openapi.Schema(type=openapi.TYPE_NUMBER),
            })),
            400: ERROR_400,
        },
        tags=[TAG_ROS],
    )
    def post(self, request):
        try:
            task_id = request.data.get('task_id')
            selected_video = request.data.get('video', '')
            current_threshold = request.data.get('threshold', 0.07)

            if not task_id:
                return Response({
                    'code': 400,
                    'message': 'No task_id provided',
                    'data': None
                }, status=400)

            if not selected_video:
                return Response({
                    'code': 400,
                    'message': 'No video selected',
                    'data': None
                }, status=400)

            task = get_task_or_404(RosAnalysisTask, task_id, request)
            extract_dir = task.extract_dir
            # 路径穿越保护：确保 selected_video 在 extract_dir 内
            real_video = os.path.realpath(selected_video)
            real_extract = os.path.realpath(extract_dir)
            if not real_video.startswith(real_extract + os.sep) and real_video != real_extract:
                return Response({
                    'code': 400,
                    'message': 'Invalid video path',
                    'data': None
                }, status=400)
            video_info = get_video_info(selected_video)
            if not video_info:
                return Response({
                    'code': 400,
                    'message': 'Failed to get video info',
                    'data': None
                }, status=400)

            target_frame_num = video_info['target_frame_num']
            selected_image_frame = target_frame_num

            img_array, pic_res = auto_analyze_image(selected_video, selected_image_frame, current_threshold)

            if img_array is None:
                return Response({
                    'code': 400,
                    'message': 'Failed to analyze image',
                    'data': None
                }, status=400)

            fig_total, axes_total = plt.subplots(2, 1, figsize=(9, 6))
            fig_total.subplots_adjust(hspace=0.3, wspace=0.3)
            axes_total = axes_total.flatten()
            axes_total[0].imshow(img_array)
            axes_total[1].imshow(pic_res[3])
            buf = BytesIO()
            fig_total.savefig(buf, format='png', dpi=300, bbox_inches='tight', facecolor='white')
            buf.seek(0)
            main_chart_data = base64.b64encode(buf.read()).decode()
            buf.close()
            plt.close(fig_total)

            return Response({
                'code': 200,
                'message': 'Video analyzed successfully',
                'data': {
                    'main_chart': main_chart_data,
                    'video_info': video_info,
                    'analysis_frame': selected_image_frame,
                    'threshold': current_threshold
                }
            })
        except Exception as e:
            logger.exception(f'Error in ROS analysis: {str(e)}')
            return Response({
                'code': 400,
                'message': '分析失败，请稍后重试',
                'data': None
            }, status=400)


class RosAnalyzeBatchView(APIView):
    """批量视频分析接口"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='批量视频分析 — 并发处理所有选中的视频文件，生成 IOD 统计结果 Excel',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'threshold': openapi.Schema(type=openapi.TYPE_NUMBER, description='IOD阈值', default=0.07),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'message': openapi.Schema(type=openapi.TYPE_STRING),
                'total_videos': openapi.Schema(type=openapi.TYPE_INTEGER, description='总视频数'),
                'completed_folders': openapi.Schema(type=openapi.TYPE_INTEGER, description='已完成的文件夹数'),
                'success_count': openapi.Schema(type=openapi.TYPE_INTEGER, description='成功分析的视频数'),
            })),
            400: ERROR_400,
            403: ERROR_403,
        },
        tags=[TAG_ROS],
    )
    def post(self, request):
        try:
            # 匿名用户使用次数检查
            allowed, limit_msg = check_usage_limit('ros_iod', request)
            if not allowed:
                return Response({'code': 403, 'message': limit_msg}, status=status.HTTP_403_FORBIDDEN)

            task_id = request.data.get('task_id')
            batch_threshold = request.data.get('threshold', 0.07)

            if not task_id:
                return Response({
                    'code': 400,
                    'message': 'No task_id provided',
                    'data': None
                }, status=400)

            task = get_task_or_404(RosAnalysisTask, task_id, request)
            task.status = 'processing'
            task.save()

            extract_dir = task.extract_dir
            folders = task.folders
            # 路径穿越保护：验证 folders 均在 extract_dir 内
            real_extract = os.path.realpath(extract_dir)
            valid_folders = []
            for f in folders:
                fp = os.path.realpath(os.path.join(extract_dir, f))
                if fp.startswith(real_extract + os.sep) or fp == real_extract:
                    valid_folders.append(f)
                else:
                    logger.warning(f"跳过可疑文件夹路径: {f}")
            folders = valid_folders
            out_dir = os.path.join(extract_dir, "output")
            os.makedirs(out_dir, exist_ok=True)

            total_videos = 0
            for f in folders:
                fp = os.path.join(extract_dir, f)
                vs = [v for v in os.listdir(fp) if v.lower().endswith(('.mp4', '.avi', '.mkv', '.mov'))]
                total_videos += len(vs)

            folder_workers = 2 if len(folders) > 1 else 1

            results = []
            with ThreadPoolExecutor(max_workers=folder_workers) as executor:
                future_to_folder = {
                    executor.submit(process_folder, folder, extract_dir, out_dir,
                                  batch_threshold, 4): folder
                    for folder in folders
                }

                completed_folders = 0
                success_count = 0
                for future in as_completed(future_to_folder):
                    folder_name = future_to_folder[future]
                    try:
                        folder_results = future.result()
                        results.extend(folder_results)
                        completed_folders += 1
                        success_count += sum(1 for r in folder_results if r.get("状态") == "成功")
                    except Exception as e:
                        logger.exception(f"文件夹 '{folder_name}' 处理失败: {e}")

            df = pd.DataFrame(results)
            df.to_excel(os.path.join(out_dir, "iod_results.xlsx"), index=False)

            task.results_dir = out_dir
            task.total_videos = total_videos
            task.success_count = success_count
            task.status = 'completed'
            task.save()

            # 记录匿名用户使用
            record_usage('ros_iod', request)

            return Response({
                'code': 200,
                'message': 'Batch analysis completed',
                'data': {
                    'message': f"处理完成，结果已保存到 {out_dir}",
                    'total_videos': total_videos,
                    'completed_folders': completed_folders,
                    'success_count': success_count
                }
            })
        except Exception as e:
            logger.exception(f'Error in ROS analysis: {str(e)}')
            return Response({
                'code': 400,
                'message': '分析失败，请稍后重试',
                'data': None
            }, status=400)


class RosDownloadView(APIView):
    """下载分析结果接口"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='下载分析结果 — 将分析结果文件夹打包为 ZIP 并返回 base64 编码',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'filename': openapi.Schema(type=openapi.TYPE_STRING, description='ZIP文件名'),
                'data': openapi.Schema(type=openapi.TYPE_STRING, description='ZIP文件 base64'),
            })),
            400: ERROR_400,
        },
        tags=[TAG_ROS],
    )
    def post(self, request):
        try:
            task_id = request.data.get('task_id')
            if not task_id:
                return Response({
                    'code': 400,
                    'message': 'No task_id provided',
                    'data': None
                }, status=400)

            task = get_task_or_404(RosAnalysisTask, task_id, request)
            results_dir = task.results_dir

            if not results_dir:
                return Response({
                    'code': 400,
                    'message': 'No results available',
                    'data': None
                }, status=400)

            zip_bytes = create_zip_from_folder(results_dir)
            zip_data = zip_bytes.getvalue()
            filename = "ROS_IOD结果.zip"
            zip_base64 = base64.b64encode(zip_data).decode('utf-8')

            return Response({
                'code': 200,
                'message': 'Download prepared',
                'data': {
                    'filename': filename,
                    'data': zip_base64
                }
            })
        except Exception as e:
            logger.exception(f'Error in ROS analysis: {str(e)}')
            return Response({
                'code': 400,
                'message': '分析失败，请稍后重试',
                'data': None
            }, status=400)
