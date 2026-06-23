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

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .utils import save_analysis_to_db, generate_analysis_uuid
from .models import AnalysisTask
from shared.swagger import (
    envelope_response, ERROR_400, ERROR_403, ERROR_404, TAG_STATS,
)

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
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status

from shared.utils import get_task_or_404, check_usage_limit, record_usage
from shared.palettes import SEABORN_PALETTES
from shared.fonts import get_chinese_font_properties
from shared.palettes import SEABORN_PALETTES
from shared.fonts import get_chinese_font_properties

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

# plt.rcParams['font.sans-serif'] = ['RomanSong', 'SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
# plt.rcParams['axes.unicode_minus'] = False


plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'STSong', 'DejaVu Sans', 'Arial Unicode MS', 'sans-serif']
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['axes.unicode_minus'] = False


def calculate_significance(p_value):
    """根据 p 值返回统计显著性标记。

    p < 0.001 返回 '***'，p < 0.01 返回 '**'，
    p < 0.05 返回 '*'，否则返回 'ns'。
    """
    if p_value < 0.001:
        return "***"
    elif p_value < 0.01:
        return "**"
    elif p_value < 0.05:
        return "*"
    else:
        return "ns"


def perform_stat_test(data_list, test_method):
    """对两组数据执行统计检验，返回 p 值。

    支持独立样本 t 检验 ('T检验 (ttest_ind)') 和
    Mann-Whitney U 检验 ('秩和检验 (mannwhitneyu)')。
    数据不满足条件时返回 1.0。
    """
    if test_method == "T检验 (ttest_ind)":
        if len(data_list) != 2:
            return 1.0
        data1, data2 = data_list
        if len(data1) < 2 or len(data2) < 2:
            return 1.0
        _, p_value = stats.ttest_ind(data1, data2)
        return p_value
    elif test_method == "秩和检验 (mannwhitneyu)":
        if len(data_list) != 2:
            return 1.0
        data1, data2 = data_list
        if len(data1) < 1 or len(data2) < 1:
            return 1.0
        try:
            _, p_value = stats.mannwhitneyu(data1, data2, alternative='two-sided')
            return p_value
        except (ValueError, RuntimeError):
            return 1.0
    return 1.0


def lighten_color(color, amount=0.3):
    """将颜色变亮，用于柱状图填充色等场景。

    amount 控制变亮程度（0-1，默认 0.3）。
    返回变亮后的 RGB 元组。
    """
    c = mcolors.to_rgb(color)
    h, l, s = colorsys.rgb_to_hls(*c)
    l = min(1, l + amount)
    return colorsys.hls_to_rgb(h, l, s)


def parse_comparison_group(group_str):
    """解析 "A vs B" 格式的比较组字符串，返回 [A, B] 列表。"""
    return group_str.split(" vs ")


def generate_comparison_groups(unique_values):
    """根据唯一分组值生成所有两两比较组合，如 ['A vs B', 'A vs C']。"""
    if len(unique_values) < 2:
        return []
    return [f"{v1} vs {v2}" for v1, v2 in combinations(sorted(unique_values), 2)]


def sanitize_filename(filename):
    """清理文件名中的非法字符，替换为下划线。"""
    return re.sub(r'[/\\:*?"<>|（），,]', '_', filename)


def draw_single_subplot(ax, selected_field, df, group_column, selected_comparison_groups,
                        test_method, colors, chart_type, line_width, low_alpha, point_size,
                        group_spacing, bar_width, show_title, show_legend, show_grid, is_single=False):
    """在给定 axes 上绘制单个统计子图。

    支持柱状图、柱状图叠加点图、散点图三种类型，自动绘制
    误差线和统计显著性标记。

    Returns:
        dict: 包含 field, group_means, group_se, group_labels,
              p_values, unique_groups 的统计信息字典。
    """
    unique_groups_in_comparison = []
    for group_str in selected_comparison_groups:
        g1, g2 = parse_comparison_group(group_str)
        if g1 not in unique_groups_in_comparison:
            unique_groups_in_comparison.append(g1)
        if g2 not in unique_groups_in_comparison:
            unique_groups_in_comparison.append(g2)
    unique_groups_in_comparison = sorted(unique_groups_in_comparison)

    group_means = []
    group_stds = []
    group_se = []
    group_n = []
    group_labels = []
    group_maxs = []

    for group in unique_groups_in_comparison:
        group_data = df[df[group_column] == group][selected_field].values
        group_means.append(np.mean(group_data) if len(group_data) > 0 else 0)
        group_stds.append(np.std(group_data, ddof=1) if len(group_data) > 0 else 0)
        group_maxs.append(max(group_data) if len(group_data) > 0 else 0)
        se = np.std(group_data, ddof=1) / np.sqrt(len(group_data)) if len(group_data) > 0 else 0
        group_se.append(se)
        group_n.append(len(group_data))
        group_labels.append(group)

    p_values = []
    for group_str in selected_comparison_groups:
        g1, g2 = parse_comparison_group(group_str)
        data1 = df[df[group_column] == g1][selected_field].values
        data2 = df[df[group_column] == g2][selected_field].values
        p = perform_stat_test([data1, data2], test_method)
        p_values.append(p)

    _colors = colors[:len(unique_groups_in_comparison)]
    face_colors = [lighten_color(c, 0) for c in _colors]
    face_colors_rgba = [(*color, low_alpha) for color in face_colors]
    face_colors_hex = [mcolors.to_hex(c, keep_alpha=True) for c in face_colors_rgba]

    if "柱状图" in chart_type:
        x = np.arange(len(unique_groups_in_comparison)) * group_spacing

        bars = ax.bar(x, group_means, bar_width,
                      color=face_colors_hex,
                      edgecolor=_colors,
                      linewidth=line_width,
                      label=group_labels)

        for i, (xi, yi, ei) in enumerate(zip(x, group_means, group_se)):
            ax.plot([xi, xi], [yi, yi + ei], color=_colors[i], linewidth=line_width)
            ax.plot([xi - 0.1, xi + 0.1], [yi + ei, yi + ei], color=_colors[i], linewidth=line_width)

        ax.set_xticks(x)
        ax.set_xticklabels(group_labels, rotation=30, ha='center')

        if len(p_values) > 0 and len(selected_comparison_groups) > 0:
            if '点图' not in chart_type:
                max_height = max(group_means) + max(group_se) * 1.1 if group_means else 1
            else:
                max_height = max(group_maxs) * 1.1 if group_maxs else 1

            bar_height = max_height * 0.98
            current_height = max_height * 0.07

            for i, p in enumerate(p_values):
                if i < len(selected_comparison_groups):
                    sig = calculate_significance(p)
                    g1, g2 = parse_comparison_group(selected_comparison_groups[i])
                    if g1 in group_labels and g2 in group_labels:
                        idx1 = group_labels.index(g1)
                        idx2 = group_labels.index(g2)
                        x1 = x[idx1]
                        x2 = x[idx2]

                        y_line = current_height
                        ax.plot([x1, x1], [y_line + bar_height * 0.98, y_line + bar_height],
                                color='black', linewidth=1.5)
                        ax.plot([x2, x2], [y_line + bar_height * 0.98, y_line + bar_height],
                                color='black', linewidth=1.5)
                        ax.plot([x1, x2], [y_line + bar_height, y_line + bar_height],
                                color='black', linewidth=1)

                        ax.text((x1 + x2) / 2, y_line + bar_height * 1.001, sig,
                                ha='center', va='bottom', fontsize=12, fontweight='bold')

                        current_height += bar_height * 0.1

            ax.set_ylim(0, (max_height + current_height) * 1.01)

        if '点图' in chart_type:
            for i, (group, mean_val, std_val) in enumerate(zip(group_labels, group_means, group_stds)):
                group_data = df[df[group_column] == group][selected_field].values
                x_jitter = np.random.normal(x[i], 0.03 * group_spacing, len(group_data))
                ax.scatter(x_jitter, group_data,
                          color=face_colors_hex[i],
                          s=point_size,
                          alpha=1,
                          edgecolors=face_colors_hex[i])

    elif chart_type == "散点图":
        x = np.arange(len(unique_groups_in_comparison)) * group_spacing
        all_data_values = []

        for i, (group, mean_val, std_val) in enumerate(zip(group_labels, group_means, group_stds)):
            group_data = df[df[group_column] == group][selected_field].values
            x_jitter = np.random.normal(x[i], 0.05 * group_spacing, len(group_data))
            ax.scatter(x_jitter, group_data,
                      color=colors[i % len(colors)],
                      alpha=0.6, s=50, label=group, edgecolors='white')
            ax.errorbar(x[i], mean_val, yerr=std_val, fmt='_',
                       color='black', markersize=20, capsize=5, linewidth=2)
            all_data_values.extend(group_data)

        ax.set_xticks(x)
        ax.set_xticklabels(group_labels, rotation=30, ha='center')

        if all_data_values:
            ax.set_ylim(0, max(all_data_values) * 1.3)

    if show_title:
        ax.set_title(selected_field, fontsize=16, fontweight='bold', pad=10)

    ax.set_ylabel(selected_field, fontsize=14)

    if show_legend:
        ax.legend(loc='upper right', framealpha=0.9, fontsize=8)

    if show_grid:
        ax.yaxis.grid(True, alpha=0.3, linestyle='-')
        ax.xaxis.grid(False)

    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    return {
        'field': selected_field,
        'group_means': group_means,
        'group_se': group_se,
        'group_labels': group_labels,
        'p_values': p_values,
        'unique_groups': unique_groups_in_comparison
    }


class StatsUploadView(APIView):
    """Excel 文件上传接口。"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='上传 Excel 文件 — 读取 .xlsx 文件，识别数值字段用于后续统计分析',
        manual_parameters=[
            openapi.Parameter('excel_file', openapi.IN_FORM, type=openapi.TYPE_FILE,
                              required=True, description='Excel 文件（.xlsx）'),
        ],
        consumes=['multipart/form-data'],
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
                'columns': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                'numeric_columns': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                'shape': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'rows': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'cols': openapi.Schema(type=openapi.TYPE_INTEGER),
                }),
                'original_df': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
            })),
            400: ERROR_400,
        },
        tags=[TAG_STATS],
    )
    def post(self, request):
        if request.FILES.get('excel_file'):
            excel_file = request.FILES['excel_file']
            try:
                df = pd.read_excel(excel_file)
                df['use'] = True
                numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
                all_columns = df.columns.tolist()

                original_df = df.drop(columns=['use']).to_dict(orient='records')

                # Create AnalysisTask
                session_key = request.session.session_key or ''
                if not session_key:
                    request.session.save()
                    session_key = request.session.session_key

                user = request.user if request.user.is_authenticated else None

                task = AnalysisTask.objects.create(
                    user=user,
                    session_key=session_key,
                    data_json=df.to_json(),
                    numeric_columns=numeric_columns,
                    all_columns=all_columns
                )

                return Response({
                    'code': 200,
                    'message': 'File uploaded successfully',
                    'data': {
                        'task_id': str(task.id),
                        'columns': all_columns,
                        'numeric_columns': numeric_columns,
                        'shape': {'rows': len(df), 'cols': len(df.columns)},
                        'original_df': original_df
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


class StatsSampleDataView(APIView):
    """获取样本数据接口（支持分页）。"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='获取样本数据 — 分页返回上传的 Excel 数据',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'page': openapi.Schema(type=openapi.TYPE_INTEGER, description='页码，默认1'),
            'page_size': openapi.Schema(type=openapi.TYPE_INTEGER, description='每页数量，默认10'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'columns': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                'data': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                'use_flags': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_INTEGER)),
                'total_pages': openapi.Schema(type=openapi.TYPE_INTEGER),
                'total_items': openapi.Schema(type=openapi.TYPE_INTEGER),
                'current_page': openapi.Schema(type=openapi.TYPE_INTEGER),
                'page_size': openapi.Schema(type=openapi.TYPE_INTEGER),
            })),
            400: ERROR_400,
            404: ERROR_404,
        },
        tags=[TAG_STATS],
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

            task = get_task_or_404(AnalysisTask, task_id, request)
            df = pd.read_json(task.data_json)
            df_display = df.drop(columns=['use']).to_dict(orient='records')
            columns = df.drop(columns=['use']).columns.tolist()
            use_flags = df['use'].astype(int).tolist()

            # 分页处理
            page = int(request.data.get('page', 1))
            page_size = int(request.data.get('page_size', 10))

            total_items = len(df_display)
            total_pages = (total_items + page_size - 1) // page_size

            start_idx = (page - 1) * page_size
            end_idx = start_idx + page_size

            paginated_data = df_display[start_idx:end_idx]
            paginated_use_flags = use_flags[start_idx:end_idx]

            return Response({
                'code': 200,
                'message': 'Sample data retrieved successfully',
                'data': {
                    'columns': columns,
                    'data': paginated_data,
                    'use_flags': paginated_use_flags,
                    'total_pages': total_pages,
                    'total_items': total_items,
                    'current_page': page,
                    'page_size': page_size
                }
            })
        except AnalysisTask.DoesNotExist:
            return Response({
                'code': 404,
                'message': 'Task not found',
                'data': None
            }, status=404)
        except Exception as e:
            return Response({
                'code': 400,
                'message': str(e),
                'data': None
            }, status=400)


class StatsComparisonGroupsView(APIView):
    """获取分组比较组合接口。"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='获取分组比较组合 — 根据分组列生成所有两两比较组合',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id', 'group_column'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'group_column': openapi.Schema(type=openapi.TYPE_STRING, description='分组列名'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'unique_groups': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                'comparison_groups': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING),
                                                    description='如 ["A vs B", "A vs C"]'),
            })),
            400: ERROR_400,
            404: ERROR_404,
        },
        tags=[TAG_STATS],
    )
    def post(self, request):
        try:
            task_id = request.data.get('task_id')
            group_column = request.data.get('group_column')

            if not task_id:
                return Response({
                    'code': 400,
                    'message': 'No task_id provided',
                    'data': None
                }, status=400)

            if not group_column:
                return Response({
                    'code': 400,
                    'message': 'No group_column provided',
                    'data': None
                }, status=400)

            task = get_task_or_404(AnalysisTask, task_id, request)
            df = pd.read_json(task.data_json)
            df[group_column] = [str(g) for g in list(df[group_column])]
            unique_groups = df[group_column].dropna().unique().tolist()
            unique_groups = [str(g) for g in unique_groups if g != '']
            unique_groups.sort()

            comparison_groups = generate_comparison_groups(unique_groups)
            return Response({
                'code': 200,
                'message': 'Comparison groups retrieved successfully',
                'data': {
                    'unique_groups': unique_groups,
                    'comparison_groups': comparison_groups
                }
            })
        except AnalysisTask.DoesNotExist:
            return Response({
                'code': 404,
                'message': 'Task not found',
                'data': None
            }, status=404)
        except Exception as e:
            return Response({
                'code': 400,
                'message': str(e),
                'data': None
            }, status=400)


class StatsUpdateFilterView(APIView):
    """更新样本筛选状态接口。"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='更新样本筛选状态 — 标记/取消标记样本行是否用于分析',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'use_flags': openapi.Schema(type=openapi.TYPE_OBJECT, description='行索引到布尔值的映射 {"0": true, "1": false}'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'valid_count': openapi.Schema(type=openapi.TYPE_INTEGER, description='有效数据行数'),
            })),
            400: ERROR_400,
            404: ERROR_404,
        },
        tags=[TAG_STATS],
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

            task = get_task_or_404(AnalysisTask, task_id, request)
            df = pd.read_json(task.data_json)
            use_flags = request.data.get('use_flags', {})

            for idx, use_value in use_flags.items():
                df.loc[int(idx), 'use'] = bool(use_value)

            # Save back to task
            task.data_json = df.to_json()
            task.save()

            valid_count = df['use'].sum()
            return Response({
                'code': 200,
                'message': 'Filter updated successfully',
                'data': {
                    'valid_count': int(valid_count)
                }
            })
        except AnalysisTask.DoesNotExist:
            return Response({
                'code': 404,
                'message': 'Task not found',
                'data': None
            }, status=404)
        except Exception as e:
            return Response({
                'code': 400,
                'message': str(e),
                'data': None
            }, status=400)


class StatsGenerateChartView(APIView):
    """生成多指标统计图表接口。"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='生成多指标统计图表 — 按配置生成组合图和单字段图，返回 base64 编码的 PNG 图片',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id', 'config'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'config': openapi.Schema(type=openapi.TYPE_OBJECT, required=[
                'group_column', 'selected_fields', 'selected_comparison_groups'], properties={
                'group_column': openapi.Schema(type=openapi.TYPE_STRING, description='分组列名'),
                'selected_fields': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                  items=openapi.Schema(type=openapi.TYPE_STRING),
                                                  description='选择的数值字段列表'),
                'selected_comparison_groups': openapi.Schema(type=openapi.TYPE_ARRAY,
                                                             items=openapi.Schema(type=openapi.TYPE_STRING),
                                                             description='比较组列表'),
                'test_method': openapi.Schema(type=openapi.TYPE_STRING, description='检验方法',
                                              default='T检验 (ttest_ind)'),
                'chart_type': openapi.Schema(type=openapi.TYPE_STRING, description='图表类型', default='柱状图'),
                'selected_palette': openapi.Schema(type=openapi.TYPE_STRING, description='调色板名称',
                                                   default='default_color'),
                'fig_width': openapi.Schema(type=openapi.TYPE_NUMBER, description='图宽', default=5),
                'fig_height': openapi.Schema(type=openapi.TYPE_NUMBER, description='图高', default=4),
                'group_spacing': openapi.Schema(type=openapi.TYPE_NUMBER, default=1.0),
                'bar_width': openapi.Schema(type=openapi.TYPE_NUMBER, default=0.6),
                'line_width': openapi.Schema(type=openapi.TYPE_NUMBER, default=2.5),
                'low_alpha': openapi.Schema(type=openapi.TYPE_NUMBER, default=0.4),
                'point_size': openapi.Schema(type=openapi.TYPE_NUMBER, default=10),
                'show_title': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=True),
                'show_legend': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=True),
                'show_grid': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=True),
            }),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'main_chart': openapi.Schema(type=openapi.TYPE_STRING, description='组合图 base64'),
                'individual_charts': openapi.Schema(type=openapi.TYPE_OBJECT, description='各字段独立图 base64'),
                'all_stats': openapi.Schema(type=openapi.TYPE_OBJECT, description='统计数据'),
                'field_count': openapi.Schema(type=openapi.TYPE_INTEGER),
                'analysis_uuid': openapi.Schema(type=openapi.TYPE_STRING),
            })),
            400: ERROR_400,
            403: ERROR_403,
            404: ERROR_404,
        },
        tags=[TAG_STATS],
    )
    def post(self, request):
        try:
            # 匿名用户使用次数检查
            allowed, limit_msg = check_usage_limit('multi_stats', request)
            if not allowed:
                return Response({'code': 403, 'message': limit_msg}, status=status.HTTP_403_FORBIDDEN)

            task_id = request.data.get('task_id')
            if not task_id:
                return Response({
                    'code': 400,
                    'message': 'No task_id provided',
                    'data': None
                }, status=400)

            task = get_task_or_404(AnalysisTask, task_id, request)
            df = pd.read_json(task.data_json)
            df_filtered = df[df['use'] == True].reset_index(drop=True)

            # 检查过滤后的数据是否为空
            if len(df_filtered) == 0:
                return Response({
                    'code': 400,
                    'message': '没有有效的数据行，请检查样本筛选设置',
                    'data': None
                }, status=400)

            config = request.data.get('config', {})
            group_column = config.get('group_column')
            selected_fields = config.get('selected_fields', [])
            selected_comparison_groups = config.get('selected_comparison_groups', [])
            test_method = config.get('test_method', 'T检验 (ttest_ind)')
            chart_type = config.get('chart_type', '柱状图')
            palette_name = config.get('selected_palette', 'default_color')
            fig_width = config.get('fig_width', 5)
            fig_height = config.get('fig_height', 4)
            group_spacing = config.get('group_spacing', 1.0)
            bar_width = config.get('bar_width', 0.6)
            line_width = config.get('line_width', 2.5)
            low_alpha = config.get('low_alpha', 0.4)
            point_size = config.get('point_size', 10)
            show_title = config.get('show_title', True)
            show_legend = config.get('show_legend', True)
            show_grid = config.get('show_grid', True)

            # 验证必要参数
            if not group_column:
                return Response({
                    'code': 400,
                    'message': '未选择分组字段',
                    'data': None
                }, status=400)
            if not selected_fields:
                return Response({
                    'code': 400,
                    'message': '未选择数值字段',
                    'data': None
                }, status=400)
            if not selected_comparison_groups:
                return Response({
                    'code': 400,
                    'message': '未选择比较组',
                    'data': None
                }, status=400)

            colors = SEABORN_PALETTES.get(palette_name, SEABORN_PALETTES['default_color'])

            n_fields = len(selected_fields)
            n_cols = 3
            n_rows = (n_fields + n_cols - 1) // n_cols

            fig, axes = plt.subplots(n_rows, n_cols, figsize=(fig_width * n_cols, fig_height * n_rows))
            fig.subplots_adjust(hspace=0.3, wspace=0.3)

            if n_fields == 1:
                axes = np.array([axes])
            elif n_rows == 1:
                axes = axes.reshape(1, -1)

            axes = axes.flatten()

            all_stats = {}
            subplot_figs = {}

            for idx, selected_field in enumerate(selected_fields):
                ax = axes[idx]
                all_stats[selected_field] = {}

                for group_str in selected_comparison_groups:
                    group1, group2 = parse_comparison_group(group_str)
                    group1_data = df_filtered[df_filtered[group_column] == group1][selected_field].values
                    group2_data = df_filtered[df_filtered[group_column] == group2][selected_field].values

                    g1_mean = np.mean(group1_data) if len(group1_data) > 0 else 0
                    g2_mean = np.mean(group2_data) if len(group2_data) > 0 else 0

                    g1_sem = float(np.std(group1_data, ddof=1) / np.sqrt(len(group1_data))) if len(group1_data) > 0 else 0
                    g2_sem = float(np.std(group2_data, ddof=1) / np.sqrt(len(group2_data))) if len(group2_data) > 0 else 0
                    p_value = perform_stat_test([group1_data, group2_data], test_method)
                    all_stats[selected_field][group_str] = {
                        group1: {'mean': float(g1_mean), 'sem': g1_sem, 'n': len(group1_data)},
                        group2: {'mean': float(g2_mean), 'sem': g2_sem, 'n': len(group2_data)},
                        'p_value': p_value,
                        'significance': calculate_significance(p_value)
                    }

                draw_single_subplot(
                    ax, selected_field, df_filtered, group_column, selected_comparison_groups,
                    test_method, colors, chart_type, line_width, low_alpha, point_size,
                    group_spacing, bar_width, show_title, show_legend and idx == 0, show_grid
                )

                fig_single, ax_single = plt.subplots(figsize=(fig_width, fig_height))
                draw_single_subplot(
                    ax_single, selected_field, df_filtered, group_column, selected_comparison_groups,
                    test_method, colors, chart_type, line_width, low_alpha, point_size,
                    group_spacing, bar_width, show_title, show_legend, show_grid,
                    is_single=True
                )
                plt.tight_layout()
                subplot_figs[selected_field] = fig_single

            for idx in range(n_fields, len(axes)):
                axes[idx].set_visible(False)

            plt.tight_layout()

            buf = BytesIO()
            fig.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='white')
            buf.seek(0)
            main_chart_data = base64.b64encode(buf.read()).decode()
            buf.close()

            individual_charts = {}
            for field_name, fig_single in subplot_figs.items():
                buf_single = BytesIO()
                fig_single.savefig(buf_single, format='png', dpi=150, bbox_inches='tight', facecolor='white')
                buf_single.seek(0)
                individual_charts[field_name] = base64.b64encode(buf_single.read()).decode()
                buf_single.close()

            for fig_single in subplot_figs.values():
                plt.close(fig_single)
            plt.close(fig)

            # 保存分析结果到数据库
            analysis_uuid = generate_analysis_uuid()
            try:
                analysis_result = save_analysis_to_db(config, all_stats, analysis_uuid)
                logger.info(f"分析结果已保存，UUID: {analysis_uuid}")
            except Exception as e:
                logger.error(f"保存分析结果失败: {str(e)}")
                # 继续执行，不影响用户界面

            # 记录匿名用户使用
            record_usage('multi_stats', request)

            return Response({
                'code': 200,
                'message': 'Charts generated successfully',
                'data': {
                    'main_chart': main_chart_data,
                    'individual_charts': individual_charts,
                    'all_stats': all_stats,
                    'field_count': n_fields,
                    'analysis_uuid': analysis_uuid
                }
            })
        except AnalysisTask.DoesNotExist:
            return Response({
                'code': 404,
                'message': 'Task not found',
                'data': None
            }, status=404)
        except Exception as e:
            logger.exception(f"Error in StatsGenerateChartView: {str(e)}")
            return Response({
                'code': 400,
                'message': '图表生成失败，请稍后重试',
                'data': None
            }, status=400)


class StatsDownloadChartsView(APIView):
    """下载图表接口。"""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='下载图表 — 重新生成图表并打包为 ZIP，返回 base64 编码',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id', 'config'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'format': openapi.Schema(type=openapi.TYPE_STRING, description='图片格式', default='png'),
            'dpi': openapi.Schema(type=openapi.TYPE_INTEGER, description='分辨率', default=300),
            'config': openapi.Schema(type=openapi.TYPE_OBJECT, description='图表配置（同生成图表接口）'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'filename': openapi.Schema(type=openapi.TYPE_STRING, description='ZIP文件名'),
                'data': openapi.Schema(type=openapi.TYPE_STRING, description='ZIP文件 base64'),
            })),
            400: ERROR_400,
            404: ERROR_404,
        },
        tags=[TAG_STATS],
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

            download_format = request.data.get('format', 'png').lower()
            dpi_value = request.data.get('dpi', 300)

            task = get_task_or_404(AnalysisTask, task_id, request)
            df = pd.read_json(task.data_json)
            df_filtered = df[df['use'] == True].reset_index(drop=True)

            config = request.data.get('config', {})
            group_column = config.get('group_column')
            selected_fields = config.get('selected_fields', [])
            selected_comparison_groups = config.get('selected_comparison_groups', [])
            test_method = config.get('test_method', 'T检验 (ttest_ind)')
            chart_type = config.get('chart_type', '柱状图')
            palette_name = config.get('selected_palette', 'default_color')
            fig_width = config.get('fig_width', 5)
            fig_height = config.get('fig_height', 4)
            group_spacing = config.get('group_spacing', 1.0)
            bar_width = config.get('bar_width', 0.6)
            line_width = config.get('line_width', 2.5)
            low_alpha = config.get('low_alpha', 0.4)
            point_size = config.get('point_size', 10)
            show_title = config.get('show_title', True)
            show_legend = config.get('show_legend', True)
            show_grid = config.get('show_grid', True)

            colors = SEABORN_PALETTES.get(palette_name, SEABORN_PALETTES['default_color'])

            n_fields = len(selected_fields)
            n_cols = 3
            n_rows = (n_fields + n_cols - 1) // n_cols

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            with tempfile.TemporaryDirectory() as tmpdir:
                output_folder = os.path.join(tmpdir, f"多指标分析结果_{timestamp}")
                os.makedirs(output_folder)

                fig_total, axes_total = plt.subplots(n_rows, n_cols, figsize=(fig_width * n_cols, fig_height * n_rows))
                fig_total.subplots_adjust(hspace=0.3, wspace=0.3)

                if n_fields == 1:
                    axes_total = np.array([axes_total])
                elif n_rows == 1:
                    axes_total = axes_total.reshape(1, -1)
                axes_total = axes_total.flatten()

                for idx, selected_field in enumerate(selected_fields):
                    ax = axes_total[idx]
                    draw_single_subplot(
                        ax, selected_field, df_filtered, group_column, selected_comparison_groups,
                        test_method, colors, chart_type, line_width, low_alpha, point_size,
                        group_spacing, bar_width, show_title, show_legend and idx == 0, show_grid
                    )

                    fig_single, ax_single = plt.subplots(figsize=(fig_width, fig_height))
                    draw_single_subplot(
                        ax_single, selected_field, df_filtered, group_column, selected_comparison_groups,
                        test_method, colors, chart_type, line_width, low_alpha, point_size,
                        group_spacing, bar_width, show_title, show_legend, show_grid, is_single=True
                    )
                    plt.tight_layout()

                    safe_name = sanitize_filename(selected_field)
                    subplot_path = os.path.join(output_folder, f"{idx + 1:02d}_{safe_name}.{download_format}")
                    fig_single.savefig(subplot_path, format=download_format, dpi=dpi_value, bbox_inches='tight', facecolor='white')
                    plt.close(fig_single)

                for idx in range(n_fields, len(axes_total)):
                    axes_total[idx].set_visible(False)

                plt.tight_layout()
                total_path = os.path.join(output_folder, f"00_总图_{chart_type}.{download_format}")
                fig_total.savefig(total_path, format=download_format, dpi=dpi_value, bbox_inches='tight', facecolor='white')
                plt.close(fig_total)

                zip_path = f"{output_folder}.zip"
                with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                    for root, _, files in os.walk(output_folder):
                        for file in files:
                            file_path = os.path.join(root, file)
                            zipf.write(file_path, os.path.relpath(file_path, output_folder))

                with open(zip_path, 'rb') as f:
                    zip_data = f.read()

                filename = f"多指标分析结果_{timestamp}.zip"
                zip_base64 = base64.b64encode(zip_data).decode('utf-8')
                return Response({
                    'code': 200,
                    'message': 'Charts prepared for download',
                    'data': {
                        'filename': filename,
                        'data': zip_base64
                    }
                })

        except AnalysisTask.DoesNotExist:
            return Response({
                'code': 404,
                'message': 'Task not found',
                'data': None
            }, status=404)
        except Exception as e:
            logger.exception(f"Error in StatsGenerateChartView: {str(e)}")
            return Response({
                'code': 400,
                'message': '图表生成失败，请稍后重试',
                'data': None
            }, status=400)
