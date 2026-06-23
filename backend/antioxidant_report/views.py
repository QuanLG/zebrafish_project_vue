import os
import io
import re
import json
import time
import zipfile
import tempfile
import base64
import shutil
from datetime import datetime
from io import BytesIO

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from PIL import Image
from scipy import stats

from django.conf import settings
from docxtpl import DocxTemplate, InlineImage
from docx.shared import Mm

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from shared.utils import get_task_or_404, check_usage_limit, record_usage
from shared.zip_utils import safe_extract_zip
from shared.swagger import (
    envelope_response, ERROR_400, ERROR_403, ERROR_404, ERROR_500, TAG_ANTIOXIDANT,
)

import logging
logger = logging.getLogger(__name__)

current_path = os.path.dirname(os.path.realpath(__file__))
try:
    from .oxidant_report_utils import (
        ZebraFishStatRunner,
        pretty_format,
        render_length,
        cal_sign_level,
        cal_sign_word,
        cal_sign_word_model,
        create_zip_from_folder,
        lighten_color,
        map_sign_level,
        merge_images,
        merge_zebrafish_images,
        p_reset,
        p_reset_dec,
    )
except ImportError as e:
    logger.warning(f"Could not import oxidant_report_utils: {e}")
    ZebraFishStatRunner = object

sns.set(font='SimHei', font_scale=1.3, style='ticks')


class BeautyZebraFishRunner(ZebraFishStatRunner):
    def make_conclusion(self, target='斑马鱼体内绿色荧光强度', proxy='ROS含量', effect_trend='减弱', no_effect_trend='增强',
                                     exp='斑马鱼氧化应激模型', con_pair=('显著降低斑马鱼体内ROS水平', '抗氧化')):
        # '与正常组相比，模型对照组中斑马鱼肝脏油红O染色加深（图1），且测得肝脏的相对脂肪含量为286.29±25.74%，与正常组（100.00±8.52%）相比极显著升高（p<0.001），说明酒精性脂肪肝斑马鱼模型构建成功（图2）。'
        model_str = '由图1和表4可知，与{}相比，模型对照组中{}{}，{}{}（{}），表明本次{}建立成功。'
        # 阳性对照组中斑马鱼肝脏油红O染色变浅，且测得肝脏的相对脂肪含量为203.83±14.14%，与模型对照组（286.29±25.74%）相比显著降低（p <0.01），说明本次斑马鱼体内脂肪代谢的实验有效。
        pos_str = '与{}相比，阳性对照组中{}{}，{}{}（{}），说明本次实验有效。'
        results_txt = ''
        ## 模型组结论, 当且仅当有模型组和空白组时提供
        if self.model is not None and self.neg_ctrl is not None:
            model_row = self.df[self.df['分组名'] == self.model[1]].iloc[0]
            d = map_sign_level(model_row.p)
            if model_row.p > 0.05:
                c = '无统计学差异变化'
            else:
                c = cal_sign_word_model(model_row.p)
            model_result = model_str.format(self.neg_ctrl[1], target, no_effect_trend, proxy, c, d, exp)
            results_txt += model_result

        ## 阳性对照组结论, 当且仅当有阳性对照组时提供
        if self.pos_ctrl is not None:
            pos_row = self.df[self.df['分组名'] == self.pos_ctrl[1]].iloc[0]
            base_row = self.df[self.df['分组名'] == self.baseline[1]].iloc[0]
            d = map_sign_level(pos_row.p)
            if pos_row.p > 0.05:
                c1 = '无统计学差异变化'
                if pos_row['mean'] > base_row['mean']:
                    c = '升高且' + c1
                    effect_trend = '增强'
                else:
                    c = '降低但' + c1
            else:
                c = cal_sign_word(pos_row.p)
            pos_result = pos_str.format(self.baseline[1], target, effect_trend, proxy, c, d)
            results_txt += pos_result

        if self.exp_type == 'gradient':
            # 与模型组相比，{10^4 CFU/mL} {1004259干酪乳杆菌}组{斑马鱼体内绿色荧光强度}{减弱}，{ROS含量}{极显著降低}（{P < 0.001}）。
            cell = '与{}相比，{} {}组{}{}，{}{}（{}）。'
            useful, not_useful = [], []
            agg_results = ['由图1和表4可知，']
            for i, row in self.df[self.df['组别'] == '实验组'].iterrows():
                # todo 后续需要根据入参进行调整effect_trend
                effect_trend = '减弱'
                base_row = self.df[self.df['分组名'] == self.baseline[1]].iloc[0]
                d = map_sign_level(row.p)
                if row.p > 0.05:
                    c1 = '无统计学差异变化'
                    if row['mean'] > base_row['mean']:
                        c = '升高且' + c1
                        effect_trend = '增强'
                    else:
                        c = '降低但' + c1
                    not_useful.append(row['分组名'].replace('$', ''))
                else:
                    c = cal_sign_word(row.p)
                    if row['mean'] > base_row['mean']:    # p值显著，但是是相反趋势
                        c = c.replace('降低', '升高')
                        effect_trend = '增强'
                    useful.append(row['分组名'].replace('$', ''))
                post_fix = row['样品类型'].split('（')[1].replace('）', '')  # 单位
                pre_fix = row['样品类型'].split('（')[0]
                try:
                    agg_results.append(
                        cell.format(self.baseline[1],row['分组名'].replace('$', '') + ' ' + post_fix, pre_fix, target,
                                    effect_trend, proxy, c, d))
                except:
                    cell = '与{}相比, {}组{}{}，{}{}（{}）。'
                    agg_results.append(
                        cell.format(self.baseline[1], row['分组名'].replace('$', '') + ' ' + post_fix, pre_fix, target,
                                    effect_trend, proxy, c, d))

            con = ''
            n = 1
            if len(useful) > 0:
                # for c in useful:
                #     con += '    ' + '（{}）'.format(n) + '{}在浓度为{} {}时，能够{}，具有潜在{}的作用。\n'.format(row['样品类型'].split('（')[0],
                #                                                   c, post_fix, con_pair[0], con_pair[1])
                con += '    ' + '（{}）'.format(n) + '{}在浓度为{} {}时，能够{}，具有潜在{}的作用。\n'.format(row['样品类型'].split('（')[0],
                                                     '、'.join(useful), post_fix, con_pair[0],con_pair[1])
                n += 1
            if len(not_useful) > 0:
                con += '    ' + '（{}）'.format(n) + '{}在浓度为{} {}时，不能{}，不具有潜在的{}的作用。\n'.format(row['样品类型'].split('（')[0],
                                                    '、'.join(not_useful), post_fix, con_pair[0], con_pair[1])
                n += 1
                # 4个空格用于换行之后首行缩进
        else:
            # 与模型组相比，样品1组斑马鱼体内绿色荧光强度减弱，ROS含量极显著降低（P < 0.001）。
            cell = '与{}相比，{}组{}{}，{}{}（{}）。'
            useful, not_useful = [], []
            agg_results = ['由图1和表4可知，']
            for i, row in self.df[self.df['组别'] == '实验组'].iterrows():
                # todo 后续需要根据入参进行调整effect_trend
                effect_trend = '减弱'
                base_row = self.df[self.df['分组名'] == self.baseline[1]].iloc[0]
                d = map_sign_level(row.p)
                if row.p > 0.05:
                    c1 = '无统计学差异变化'
                    if row['mean'] > base_row['mean']:
                        c = '升高且' + c1
                        effect_trend = '增强'
                    else:
                        c = '降低但' + c1
                    not_useful.append(row['分组名'].replace('$', ''))
                else:
                    c = cal_sign_word(row.p)
                    if row['mean'] > base_row['mean']:    # p值显著，但是是相反趋势
                        c = c.replace('降低', '升高')
                        effect_trend = '增强'
                    useful.append(row['分组名'].replace('$', ''))
                agg_results.append(
                    cell.format(self.baseline[1], row['分组名'].replace('$', ''), target, effect_trend, proxy, c, d))
            con = ''
            n = 1
            ## 多个物质时候，分开写
            if len(useful) > 0:
                for c in useful:
                    con += '    ' + '（{}）'.format(n) + '{}能够{}，具有潜在的{}的作用。\n'.format(c, con_pair[0], con_pair[1])
                    n += 1
            if len(not_useful) > 0:
                for c in not_useful:
                    con += '    ' + '（{}）'.format(n) + '{}不能{}，不具有潜在的{}的作用。\n'.format(c, con_pair[0], con_pair[1])  # 4个空格用于换行之后首行缩进
                    n += 1
        results_txt += '\n'
        results_txt += '    ' + ''.join(agg_results)  # 4个空格用于换行之后首行缩进
        return results_txt, con


def doc_write(task):
    ## template test
    doc = DocxTemplate(current_path + "/oxidant_assets/抗氧化报告2026.docx")
    # 从JSON字符串还原DataFrame
    clean_df_data = task.df_iod_data
    if clean_df_data:
        df_iod = pd.read_json(clean_df_data)
    else:
        df_iod = pd.DataFrame()
    # edited_df_type是list of dict，需转为DataFrame供模板iterrows()使用
    edited_df_type_raw = task.form_values.get('edited_df_type', [])
    edited_df_type = pd.DataFrame(edited_df_type_raw) if edited_df_type_raw else pd.DataFrame()

    form_vals = task.form_values.get('form_values', {})

    context = {
            'exp_id': form_vals.get('exp_id', ''),
            'exp_client': form_vals.get('exp_client', ''),
            'exp_project': form_vals.get('exp_project', ''),
            'sample_name': form_vals.get('sample_name', ''),
            'sample_id': form_vals.get('sample_id', ''),
            'sample_status': form_vals.get('sample_status', ''),
            'sample_num': form_vals.get('sample_num', ''),
            'sample_date': form_vals.get('sample_date', ''),
            'test_date': form_vals.get('test_date', ''),
            'test_dose': form_vals.get('test_dose', ''),
            'edited_df_type': edited_df_type,
            'conclusion': task.con_txt,
            'decision': task.result_txt,
            'image1': InlineImage(doc, task.extract_dir + '/final_merged.png', width=Mm(160)),
            'df': df_iod,
            }
    doc.render(context, autoescape=True)
    output_path = os.path.join(task.extract_dir, "oxidant_report.docx")
    doc.save(output_path)


def last_img_scale(last_img_path):
    """
    最后一个图片添加刻度尺
    """
    try:
        # 打开图片
        img = Image.open(last_img_path)
        last_img = np.array(img)
        img_height, img_width = last_img.shape[:2]

        dpi = 96   # 原始dpi
        scale_length = 438   # 200um 等于438个像素点
        fig_width = img_width / dpi
        fig_height = img_height / dpi
        fig = plt.figure(figsize=(fig_width, fig_height), dpi=dpi)
        last_ax = fig.add_axes([0, 0, 1, 1])
        last_ax.axis('off')

        last_ax.imshow(last_img, extent=[0, img_width, img_height, 0])

        scale_x = img_width - scale_length - 100
        scale_y = img_height - 100
        last_ax.plot([scale_x, scale_x + scale_length], [scale_y, scale_y],
                    color='white', linewidth=5)
        last_ax.plot([scale_x-5, scale_x-5], [scale_y - 10, scale_y + 10],
                    color='white', linewidth=5)
        last_ax.plot([scale_x + scale_length+5, scale_x + scale_length+5],
                    [scale_y - 10, scale_y + 10], color='white', linewidth=5)
        last_ax.text(scale_x + scale_length/2, scale_y - 12, "200 μm",
                    color='white', fontsize=50, ha='center', va='bottom')

        plt.savefig(last_img_path, dpi=dpi)
        plt.close(fig)
        return None

    except Exception as e:
        logger.error(f"打刻度尺时出错: {e}")
        return None


class AntioxidantUploadView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='上传 ZIP 文件 — 上传 ROS IOD 分析结果 ZIP，自动识别分组信息',
        manual_parameters=[
            openapi.Parameter('zip_file', openapi.IN_FORM, type=openapi.TYPE_FILE,
                              required=True, description='ZIP 压缩包（含 iod_results.xlsx 和分组子文件夹）'),
        ],
        consumes=['multipart/form-data'],
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'task_id': openapi.Schema(type=openapi.TYPE_STRING),
                'folders': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                'group_info': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                'iod_results': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                'sample_mode': openapi.Schema(type=openapi.TYPE_STRING, description='单物质梯度浓度实验/非单物质梯度浓度实验'),
            })),
            400: ERROR_400,
            500: ERROR_500,
        },
        tags=[TAG_ANTIOXIDANT],
    )
    def post(self, request):
        if request.FILES.get('zip_file'):
            zip_file = request.FILES['zip_file']
            try:
                temp_dir = settings.TEMP_DIR
                os.makedirs(temp_dir, exist_ok=True)

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                extract_dir = os.path.join(temp_dir, f"extracted_{timestamp}")
                os.makedirs(extract_dir, exist_ok=True)

                zip_path = os.path.join(temp_dir, f"uploaded_{timestamp}.zip")
                with open(zip_path, 'wb') as f:
                    for chunk in zip_file.chunks():
                        f.write(chunk)

                safe_extract_zip(zip_path, extract_dir)

                # 自动进入唯一子目录（兼容带外层包装的 ZIP），
                # 但如果顶层已有 iod_results.xlsx 则不再进入
                top_items = os.listdir(extract_dir)
                top_dirs = [d for d in top_items if os.path.isdir(os.path.join(extract_dir, d))]
                has_iod = 'iod_results.xlsx' in top_items
                if not has_iod and len(top_dirs) == 1 and len(top_items) == 1:
                    extract_dir = os.path.join(extract_dir, top_dirs[0])

                folders = [f for f in os.listdir(extract_dir) if os.path.isdir(os.path.join(extract_dir, f))]

                df_iod = pd.read_excel(os.path.join(extract_dir, 'iod_results.xlsx'))

                group_info = pd.DataFrame()
                group_info['文件夹名'] = df_iod['分组'].unique().astype(str)

                group_to_sample_type = {}
                for i in group_info['文件夹名'].unique():
                    if '正常' in i or 'bc' in i.lower() or 'control' in i.lower() or 'normal' in i.lower():
                        group_to_sample_type[i] = '正常对照组'
                    elif '模型' in i:
                        group_to_sample_type[i] = '模型对照组'
                    elif '阳性' in i:
                        group_to_sample_type[i] = '阳性对照组'
                    else:
                        group_to_sample_type[i] = '实验组'

                group_info['分组名'] = group_info['文件夹名']
                group_info['组别'] = group_info['文件夹名'].map(group_to_sample_type)
                group_info['样品类型'] = group_info['文件夹名'].map(group_to_sample_type)

                order_lst = ['正常对照组', '模型对照组', '溶剂对照组', '阳性对照组', '实验组']
                group_info['组别'] = pd.Categorical(group_info['组别'], categories=order_lst, ordered=True)
                group_info = group_info.sort_values(by=['组别', '文件夹名'], ascending=[True, True]).reset_index(drop=True)

                # 只保留成功分析的数据，并选择需要的列
                df_iod = df_iod[df_iod['状态'] == '成功'].copy()
                df_iod['use'] = True
                df_iod['file'] = df_iod['视频'].apply(os.path.basename)

                # 将df_iod的分组映射为组别
                df_iod['组别'] = df_iod['分组'].map(group_to_sample_type)
                # 按照group_info中的组别顺序排序
                df_iod['组别'] = pd.Categorical(df_iod['组别'], categories=order_lst, ordered=True)
                df_iod = df_iod.sort_values(by=['组别', '分组', 'file']).reset_index(drop=True)

                # 选择并重命名需要的列
                df_iod = df_iod[['分组', 'IOD值', 'use', 'file']].copy()

                sample_mode = '单物质梯度浓度实验' if (
                    group_info[group_info['组别'] == '实验组']['样品类型'].unique().shape[0] == 1 and
                    group_info[group_info['组别'] == '实验组']['分组名'].unique().shape[0] > 1
                ) else '非单物质梯度浓度实验'

                # Create AntioxidantTask
                from .models import AntioxidantTask
                session_key = request.session.session_key or ''
                if not session_key:
                    request.session.save()
                    session_key = request.session.session_key
                task = AntioxidantTask.objects.create(
                    user=request.user if request.user.is_authenticated else None,
                    session_key=session_key,
                    extract_dir=extract_dir,
                    folders=folders,
                    df_iod_data=df_iod.to_json(),
                    group_info_data=group_info.to_json(),
                    status='uploaded'
                )

                return Response({
                    'code': 200,
                    'message': 'File uploaded successfully',
                    'data': {
                        'task_id': str(task.id),
                        'folders': folders,
                        'group_info': group_info.to_dict('records'),
                        'iod_results': df_iod.to_dict('records'),
                        'sample_mode': sample_mode
                    }
                })
            except Exception as e:
                logger.exception(f'Antioxidant error: {str(e)}')
                return Response({
                    'code': 500,
                    'message': '处理失败，请稍后重试',
                    'data': {}
                })
        return Response({
            'code': 400,
            'message': 'No file provided',
            'data': {}
        })


class AntioxidantConfigView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='保存实验配置 — 保存实验基本信息、样品类型等配置',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'form_values': openapi.Schema(type=openapi.TYPE_OBJECT, description='表单值'),
            'edited_df_type': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT),
                                             description='编辑后的样品类型'),
            'edited_df_info': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT),
                                             description='编辑后的分组信息'),
        }),
        responses={
            200: envelope_response(description='配置保存成功'),
            400: ERROR_400,
            500: ERROR_500,
        },
        tags=[TAG_ANTIOXIDANT],
    )
    def post(self, request):
        try:
            data = request.data
            task_id = data.get('task_id')
            form_values = data.get('form_values', {})
            edited_df_type = data.get('edited_df_type', [])
            edited_df_info = data.get('edited_df_info', [])

            from .models import AntioxidantTask
            task = get_task_or_404(AntioxidantTask, task_id, request)
            task.form_values = {
                'form_values': form_values,
                'edited_df_type': edited_df_type,
                'edited_df_info': edited_df_info
            }
            task.status = 'configured'
            task.save()

            return Response({
                'code': 200,
                'message': '配置保存成功',
                'data': {}
            })
        except Exception as e:
            logger.exception(f'Antioxidant error: {str(e)}')
            return Response({
                'code': 500,
                'message': '处理失败，请稍后重试',
                'data': {}
            })


class AntioxidantFilterView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='更新样本筛选 — 标记/取消标记样本是否纳入统计分析',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id', 'use_flags'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'use_flags': openapi.Schema(type=openapi.TYPE_OBJECT, description='索引到布尔值的映射'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'iod_results': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
            })),
            400: ERROR_400,
            500: ERROR_500,
        },
        tags=[TAG_ANTIOXIDANT],
    )
    def post(self, request):
        try:
            data = request.data
            task_id = data.get('task_id')
            use_flags = data.get('use_flags', {})

            from .models import AntioxidantTask
            task = get_task_or_404(AntioxidantTask, task_id, request)
            if not task.df_iod_data:
                return Response({
                    'code': 400,
                    'message': 'No data in task',
                    'data': {}
                })

            df_iod = pd.read_json(task.df_iod_data)

            if df_iod.empty:
                return Response({
                    'code': 400,
                    'message': 'DataFrame is empty',
                    'data': {}
                })

            # 重置索引以确保从0开始的连续整数索引
            df_iod = df_iod.reset_index(drop=True)

            # 确保 use 字段是布尔类型
            df_iod['use'] = df_iod['use'].astype(bool)

            # 更新 use 字段
            updated_count = 0
            for idx, use_value in use_flags.items():
                idx_int = int(idx)
                if idx_int in df_iod.index:
                    df_iod.loc[idx_int, 'use'] = bool(use_value)
                    updated_count += 1

            # 保存更新后的数据
            task.df_iod_data = df_iod.to_json()
            task.save()

            # 返回更新后的数据用于前端同步
            iod_results_with_use = df_iod[['分组', 'IOD值', 'use', 'file']].to_dict('records')

            return Response({
                'code': 200,
                'message': f'Filter updated successfully ({updated_count} samples)',
                'data': {
                    'iod_results': iod_results_with_use
                }
            })
        except Exception as e:
            logger.exception(f'Antioxidant error: {str(e)}')
            return Response({
                'code': 500,
                'message': '处理失败，请稍后重试',
                'data': {}
            })


class AntioxidantStatsView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='执行统计分析 — 计算各组统计指标（均值、SEM、P值），生成对比图',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'palette': openapi.Schema(type=openapi.TYPE_STRING, description='调色板名称', default='default_color'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'stats_df': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT),
                                           description='统计结果表'),
                'plot': openapi.Schema(type=openapi.TYPE_STRING, description='统计图 base64'),
                'result': openapi.Schema(type=openapi.TYPE_STRING, description='统计结论文本'),
                'con': openapi.Schema(type=openapi.TYPE_STRING, description='结论总结'),
                'iod_results': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
            })),
            400: ERROR_400,
            403: ERROR_403,
            500: ERROR_500,
        },
        tags=[TAG_ANTIOXIDANT],
    )
    def post(self, request):
        try:
            # 匿名用户使用次数检查
            allowed, limit_msg = check_usage_limit('antioxidant_report', request)
            if not allowed:
                return Response({'code': 403, 'message': limit_msg}, status=status.HTTP_403_FORBIDDEN)

            data = request.data
            task_id = data.get('task_id')
            palette_name = data.get('palette', 'default_color')

            from .models import AntioxidantTask
            task = get_task_or_404(AntioxidantTask, task_id, request)

            if not task.df_iod_data or not task.group_info_data:
                return Response({
                    'code': 400,
                    'message': 'No data in task',
                    'data': {}
                })

            df_iod = pd.read_json(task.df_iod_data)
            group_info = pd.read_json(task.group_info_data)

            # 重置索引以确保一致性
            df_iod = df_iod.reset_index(drop=True)

            # 确保 use 字段是布尔类型
            df_iod['use'] = df_iod['use'].astype(bool)

            filtered_df = df_iod[df_iod['use'] == True].copy()
            if filtered_df.empty:
                return Response({
                    'code': 400,
                    'message': 'No samples selected',
                    'data': {}
                })

            group_info['文件夹名'] = group_info['文件夹名'].astype(str)
            group_info['分组名'] = group_info['分组名'].astype(str)

            merged_df = group_info.merge(filtered_df, left_on='文件夹名', right_on='分组', how='left').drop(['分组'], axis=1)
            zf = BeautyZebraFishRunner(group_info, merged_df.copy(),'IOD值')
            zf.make_stats()

            SEABORN_PALETTES = {
                'default_color': sns.color_palette(['#FF0000', '#0000FF', '#AD07E3', '#008000', '#CE0665', '#0F99B2', '#C5944E', '#FF6000']),
                "Set1": sns.color_palette("Set1"),
                "Set2": sns.color_palette("Set2"),
                "tab10": sns.color_palette("tab10"),
                "Paired": sns.color_palette("Paired"),
                "husl": sns.color_palette("husl"),
            }
            colors = SEABORN_PALETTES.get(palette_name, SEABORN_PALETTES['default_color'])
            zf.make_plot('ROS相对含量（%）', slim=True, palette=colors)

            plot_path = os.path.join(task.extract_dir, 'iod_diff_zebrafish.png')
            # zf.plot 是 numpy 数组，使用 PIL 保存
            from PIL import Image
            img = Image.fromarray(zf.plot)
            img.save(plot_path)

            plot_data = None
            with open(plot_path, 'rb') as f:
                plot_data = base64.b64encode(f.read()).decode()

            clean_raw = []
            for i, row in zf.df.iterrows():
                clean_raw.append({
                    '组别': row['组别'],
                    '分组名': row['分组名'],
                    '斑马鱼体内ROS含量(%)': '{:.3f}±{:.3f}'.format(row['mean'], row['sem']),
                    'P值': "{:.4f}".format(row.p) if not row.p == 1 else 1,
                    '样品类型': row['样品类型']
                })
            clean_df = pd.DataFrame(clean_raw)

            if '（' in clean_df[clean_df['组别'] == '实验组']['样品类型'].values[0]:
                post_fix = [v.split('（')[1].replace('）', '') for v in clean_df[clean_df['组别'] == '实验组']['样品类型'].values]
                pre_fix = [v.split('（')[0] + '组' for v in clean_df[clean_df['组别'] == '实验组']['样品类型'].values]
                new_name = list(zip(post_fix, pre_fix))
                new_name = [' '.join(n) for n in new_name]
                clean_df.loc[clean_df['组别'] == '实验组', '分组名'] = clean_df[clean_df['组别'] == '实验组']['分组名'] + ' ' + new_name
            clean_df = clean_df.drop(columns='样品类型')

            result, con = zf.make_conclusion()

            # 返回包含 use 状态的 iod_results 用于前端筛选
            iod_results_with_use = df_iod[['分组', 'IOD值', 'use', 'file']].to_dict('records')

            task.status = 'stats_done'
            task.save()

            return Response({
                'code': 200,
                'message': 'Statistics completed',
                'data': {
                    'stats_df': clean_df.to_dict('records'),
                    'plot': plot_data,
                    'result': result,
                    'con': con,
                    'iod_results': iod_results_with_use
                }
            })
        except Exception as e:
            logger.exception(f'Antioxidant error: {str(e)}')
            return Response({
                'code': 500,
                'message': '处理失败，请稍后重试',
                'data': {}
            })


class AntioxidantConclusionView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='保存结论 — 保存用户编辑后的实验结论和判定文本',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
            'con_txt': openapi.Schema(type=openapi.TYPE_STRING, description='结论文本'),
            'result_txt': openapi.Schema(type=openapi.TYPE_STRING, description='判定文本'),
        }),
        responses={
            200: envelope_response(description='结论保存成功'),
            500: ERROR_500,
        },
        tags=[TAG_ANTIOXIDANT],
    )
    def post(self, request):
        try:
            data = request.data
            task_id = data.get('task_id')
            con_txt = data.get('con_txt', '')
            result_txt = data.get('result_txt', '')

            from .models import AntioxidantTask
            task = get_task_or_404(AntioxidantTask, task_id, request)
            task.con_txt = con_txt
            task.result_txt = result_txt
            task.save()

            return Response({
                'code': 200,
                'message': '结论保存成功',
                'data': {}
            })
        except Exception as e:
            logger.exception(f'Antioxidant error: {str(e)}')
            return Response({
                'code': 500,
                'message': '处理失败，请稍后重试',
                'data': {}
            })


class AntioxidantGenerateView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='生成报告 — 合并斑马鱼图片，生成 Word 文档报告',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'merged_image': openapi.Schema(type=openapi.TYPE_STRING, description='合并后的斑马鱼图片 base64'),
            })),
            400: ERROR_400,
            403: ERROR_403,
            500: ERROR_500,
        },
        tags=[TAG_ANTIOXIDANT],
    )
    def post(self, request):
        try:
            # 匿名用户使用次数检查
            allowed, limit_msg = check_usage_limit('antioxidant_report', request)
            if not allowed:
                return Response({'code': 403, 'message': limit_msg}, status=status.HTTP_403_FORBIDDEN)

            data = request.data
            task_id = data.get('task_id')

            from .models import AntioxidantTask
            task = get_task_or_404(AntioxidantTask, task_id, request)
            extract_dir = task.extract_dir

            #   # 按分组计算IOD值的平均值
            filtered_df = pd.read_json(task.df_iod_data or '{}')
            if filtered_df is None:
                return Response({
                    'code': 400,
                    'message': 'No data available',
                    'data': {}
                })
            df_tmp = filtered_df[filtered_df.use].copy()
            group_means = df_tmp.groupby('分组')['IOD值'].mean()
            # 找出每个分组中IOD值与均值差值最小的视频
            df_mean = {}
            for group, mean_val in group_means.items():
                group_df = df_tmp[df_tmp['分组'] == group]
                # 计算每个视频与均值的绝对差值
                group_df = group_df.copy()
                group_df['差值'] = abs(group_df['IOD值'] - mean_val)
                # 找出差值最小的视频
                min_idx = group_df['差值'].idxmin()
                df_mean[group] = group_df.loc[min_idx, 'file']

            last_img_scale_done = False
            groups = df_tmp['分组'].unique()
            images_array = {}
            last_group = groups[-1]

            for group in groups:
                folder_path = os.path.join(extract_dir, group)

                if not os.path.exists(folder_path):
                    continue

                if group == last_group and not last_img_scale_done:
                    # 等于最后一张图，读取进来打标尺，再输出
                    clip_path = os.path.join(folder_path,'iod_'+df_mean[group].replace('.mp4','_clip.tif'))
                    last_img_scale(clip_path)
                    last_img_scale_done = True

                clip_file = os.path.join(folder_path,'iod_'+df_mean[group].replace('.mp4','_clip.tif'))

                if os.path.exists(clip_file):
                    img = Image.open(clip_file)
                    images_array[group] = np.array(img)

            n_images = len(images_array)
            if n_images == 0:
                return Response({
                    'code': 400,
                    'message': 'No images found',
                    'data': {}
                })

            group_options = task.folders or []
            images_array_order = {k: images_array[k] for k in group_options if k in images_array}

            fig_plot = merge_zebrafish_images(n_images, images_array_order, group_options, extract_dir)

            if fig_plot is not None:
                fig_plot = merge_images(extract_dir)
            # 将 numpy 数组转换为 base64 图片
            if isinstance(fig_plot, np.ndarray):
                img = Image.fromarray(fig_plot)
                buffer = BytesIO()
                img.save(buffer, format='PNG')
                img_base64 = base64.b64encode(buffer.getvalue()).decode()
            else:
                img_base64 = None

            try:
                doc_write(task)
            except Exception as e:
                logger.exception(f"生成文档失败: {str(e)}")
                return Response({
                    'code': 500,
                    'message': '生成文档失败，请稍后重试',
                    'data': {}
                })

            task.status = 'completed'
            task.save()

            # 记录匿名用户使用（Generate 是最终消费点）
            record_usage('antioxidant_report', request)

            return Response({
                'code': 200,
                'message': 'Report generated successfully',
                'data': {
                    'merged_image': img_base64
                }
            })
        except Exception as e:
            logger.exception(f'Antioxidant error: {str(e)}')
            return Response({
                'code': 500,
                'message': '处理失败，请稍后重试',
                'data': {}
            })


class AntioxidantDownloadView(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description='下载结果 — 将完整结果文件夹打包为 ZIP 返回 base64',
        request_body=openapi.Schema(type=openapi.TYPE_OBJECT, required=['task_id'], properties={
            'task_id': openapi.Schema(type=openapi.TYPE_STRING, description='分析任务UUID'),
        }),
        responses={
            200: envelope_response(openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'filename': openapi.Schema(type=openapi.TYPE_STRING, description='ZIP文件名'),
                'data': openapi.Schema(type=openapi.TYPE_STRING, description='ZIP文件 base64'),
            })),
            500: ERROR_500,
        },
        tags=[TAG_ANTIOXIDANT],
    )
    def post(self, request):
        try:
            data = request.data
            task_id = data.get('task_id')

            from .models import AntioxidantTask
            task = get_task_or_404(AntioxidantTask, task_id, request)
            extract_dir = task.extract_dir

            zip_bytes = create_zip_from_folder(extract_dir)
            zip_base64 = base64.b64encode(zip_bytes.getvalue()).decode()

            return Response({
                'code': 200,
                'message': 'Download ready',
                'data': {
                    'filename': 'oxidant_results.zip',
                    'data': zip_base64
                }
            })
        except Exception as e:
            logger.exception(f'Antioxidant error: {str(e)}')
            return Response({
                'code': 500,
                'message': '处理失败，请稍后重试',
                'data': {}
            })
