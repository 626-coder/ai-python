# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List


class DataService(ABC):
    """
    数据服务抽象基类。

    用于定义：
    - 指标元数据检索
    - 维度成员获取
    - 指标取数
    - 维度值校验
    """

    @abstractmethod
    def search_metrics(self, indices: List[str]) -> List[Dict[str, Any]]:
        """搜索与指标名称匹配的指标元数据。"""

    @abstractmethod
    def get_dimension_members(
        self, metric_name: str, dimensions: List[str]
    ) -> Dict[str, List[str]]:
        """获取指定指标的维度成员列表。"""

    @abstractmethod
    def query_metric_data(
        self, extracted_dimension_values: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """根据解析出的维度值查询业务数据。"""

    @abstractmethod
    def validate_dimension_value(self, index_name: str, dimension: str, value: Any) -> bool:
        """验证维度值是否有效。"""

    @abstractmethod
    def get_valid_dimension_options(self, index_name: str, dimension: str) -> List[Any]:
        """获取某指标某维度的有效选项列表。"""


class MockDataService(DataService):
    """Mock 数据服务实现（用于本地开发/演示）。"""

    def __init__(self) -> None:
        # 假的系统维度数据
        self.SYSTEM_DIMENSIONS_DATA = {
            "销售收入": {
                "组织": ["环宇医疗"],
                "期间": ["2025年1月", "2025年4月"],
                "区域编号": ["o001", "o002", "o003", "o004", "o005", "o006"],
                "区域": ["华东", "华北", "华中", "华南", "西南", "西北"],
                "事业部编号": ["d001", "d002", "d003", "d004", "d005", "d006"],
                "事业部": ["一部", "二部", "三部", "四部", "五部", "六部"],
                "产品编号": ["p001", "p002", "p003", "p004", "p005", "p006"],
                "产品": ["监护", "超声", "血液", "生化", "康复", "耗材"],
                "渠道编号": ["c001", "c002", "c003", "c004"],
                "渠道": ["国内直销", "国内分销", "海外直销", "海外分销"],
            },
            "盈利能力": {
                "组织": ["环宇医疗"],
                "期间": ["2025年1月", "2025年4月"],
                "区域编号": ["o001", "o002", "o003", "o004", "o005", "o006"],
                "区域": ["华东", "华北", "华中", "华南", "西南", "西北"],
                "事业部编号": ["d001", "d002", "d003", "d004", "d005", "d006"],
                "事业部": ["一部", "二部", "三部", "四部", "五部", "六部"],
                "产品编号": ["p001", "p002", "p003", "p004", "p005", "p006"],
                "产品": ["监护", "超声", "血液", "生化", "康复", "耗材"],
                "渠道编号": ["c001", "c002", "c003", "c004"],
                "渠道": ["国内直销", "国内分销", "海外直销", "海外分销"],
            },
        }

        # 假的指标元数据
        self.METRICS_DATA = [
            {"code": "p001", "name": "销售收入", "dimensions": "组织、期间、区域、事业部、产品、渠道"},
            {"code": "p002", "name": "销售成本", "dimensions": "组织、期间、区域、事业部、产品、渠道"},
            {"code": "p003", "name": "销售费用", "dimensions": "组织、期间、区域、事业部、产品、渠道"},
            {"code": "p004", "name": "管理费用", "dimensions": "组织、期间、区域、事业部、产品、渠道"},
            {"code": "p005", "name": "财务费用", "dimensions": "组织、期间、区域、事业部、产品、渠道"},
            {"code": "p006", "name": "研发费用", "dimensions": "组织、期间、区域、事业部、产品、渠道"},
            {"code": "p007", "name": "毛利额", "dimensions": "组织、期间、区域、事业部、产品、渠道"},
            {"code": "p008", "name": "毛利率", "dimensions": "组织、期间、区域、事业部、产品、渠道"},
            {"code": "p009", "name": "盈利能力", "dimensions": "组织、期间"},
        ]

        # 假的业务数据（截取自原文件，保留中文字段）
        self.METRIC_DATA: List[Dict[str, Any]] = [
            {
                "组织": "环宇医疗",
                "期间": "2025年4月",
                "区域编号": "o002",
                "区域": "华东",
                "事业部编号": "d002",
                "事业部": "二部",
                "产品编号": "p002",
                "产品": "超声",
                "渠道编号": "c001",
                "渠道": "国内直销",
                "月度指标值-MTD": "7,481,440.00",
                "季度指标值-QTD": "22,444,320.00",
                "年度指标值-YTD": "82,295,840.00",
            },
            {
                "组织": "环宇医疗",
                "期间": "2025年4月",
                "区域编号": "o002",
                "区域": "华东",
                "事业部编号": "d002",
                "事业部": "二部",
                "产品编号": "p002",
                "产品": "超声",
                "渠道编号": "c002",
                "渠道": "国内分销",
                "月度指标值-MTD": "7,567,552.00",
                "季度指标值-QTD": "22,702,656.00",
                "年度指标值-YTD": "83,243,072.00",
            },
            {
                "组织": "环宇医疗",
                "期间": "2025年4月",
                "区域编号": "o002",
                "区域": "华东",
                "事业部编号": "d002",
                "事业部": "二部",
                "产品编号": "p002",
                "产品": "超声",
                "渠道编号": "c003",
                "渠道": "海外直销",
                "月度指标值-MTD": "7,569,760.00",
                "季度指标值-QTD": "22,709,280.00",
                "年度指标值-YTD": "83,267,360.00",
            },
            {
                "组织": "环宇医疗",
                "期间": "2025年4月",
                "区域编号": "o002",
                "区域": "华东",
                "事业部编号": "d002",
                "事业部": "二部",
                "产品编号": "p002",
                "产品": "超声",
                "渠道编号": "c004",
                "渠道": "海外分销",
                "月度指标值-MTD": "7,432,864.00",
                "季度指标值-QTD": "22,298,592.00",
                "年度指标值-YTD": "81,761,504.00",
            },
        ]

    def _calculate_similarity(self, query: str, metric_name: str) -> float:
        """计算查询词与指标名称的相似度（简化版）。"""
        query = query.lower()
        metric_name = metric_name.lower()

        if query == metric_name:
            return 1.0
        if query in metric_name or metric_name in query:
            return 0.8

        common_chars = set(query) & set(metric_name)
        if common_chars:
            return len(common_chars) / max(len(query), len(metric_name))
        return 0.0

    def search_metrics(self, indices: List[str]) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for index in indices:
            similarities = []
            for metric in self.METRICS_DATA:
                score = self._calculate_similarity(index, metric["name"])
                if score > 0:
                    similarities.append((metric, score))

            similarities.sort(key=lambda x: x[1], reverse=True)
            for metric, score in similarities[:5]:
                results.append(
                    {
                        "index_name": metric["name"],
                        "index_code": metric["code"],
                        "dimensions": metric["dimensions"],
                        "similarity_score": score,
                    }
                )
        return results

    def get_dimension_members(
        self, metric_name: str, dimensions: List[str]
    ) -> Dict[str, List[str]]:
        result: Dict[str, List[str]] = {}
        if metric_name in self.SYSTEM_DIMENSIONS_DATA:
            metric_data = self.SYSTEM_DIMENSIONS_DATA[metric_name]
            for dimension in dimensions:
                if dimension in metric_data:
                    result[dimension] = metric_data[dimension]
        return result

    def _execute_query(self, query_params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """执行单个查询（基于 Mock 数据过滤）。"""
        results: List[Dict[str, Any]] = []
        for record in self.METRIC_DATA:
            match = True
            for key, value in query_params.items():
                if key not in record:
                    continue
                if isinstance(value, list):
                    if record[key] not in value:
                        match = False
                        break
                else:
                    if record[key] != value:
                        match = False
                        break
            if match:
                results.append(record)
        return results

    def query_metric_data(
        self, extracted_dimension_values: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        metric_data: Dict[str, List[Dict[str, Any]]] = {}
        if extracted_dimension_values and isinstance(extracted_dimension_values, list):
            for item in extracted_dimension_values:
                if not isinstance(item, dict):
                    continue
                index_name = item.get("index", "")
                if not index_name:
                    continue
                parameters = item.get("parameter", [])
                if not parameters or not isinstance(parameters, list):
                    continue

                query_results: List[Dict[str, Any]] = []
                for param in parameters:
                    if isinstance(param, dict):
                        results = self._execute_query(param)
                        if results:
                            query_results.extend(results)
                metric_data[index_name] = query_results
        return metric_data

    def validate_dimension_value(self, index_name: str, dimension: str, value: Any) -> bool:
        if index_name not in self.SYSTEM_DIMENSIONS_DATA:
            return False
        metric_dims = self.SYSTEM_DIMENSIONS_DATA[index_name]
        if dimension not in metric_dims:
            return False
        valid_options = metric_dims[dimension]
        if isinstance(value, list):
            return all(v in valid_options for v in value)
        return value in valid_options

    def get_valid_dimension_options(self, index_name: str, dimension: str) -> List[Any]:
        if index_name in self.SYSTEM_DIMENSIONS_DATA:
            metric_dims = self.SYSTEM_DIMENSIONS_DATA[index_name]
            if dimension in metric_dims:
                return metric_dims[dimension]
        return []

    def get_metric_dimensions_by_code(self, index_code: str) -> str:
        """通过指标编码获取维度（mock DB）。"""
        for metric in self.METRICS_DATA:
            if metric.get("code") == index_code:
                return str(metric.get("dimensions", "")).strip()
        return ""


# 单例：默认使用 Mock 实现（后续可通过依赖注入替换为真实实现）
_data_service: DataService = MockDataService()


def get_data_service() -> DataService:
    """获取 DataService 单例。"""
    return _data_service

