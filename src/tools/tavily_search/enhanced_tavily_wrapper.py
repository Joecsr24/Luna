#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
增强的Tavily搜索API包装器
添加了更好的错误处理、重试机制和SSL配置
"""

import json
import os
import ssl
import asyncio
from typing import Dict, List, Optional
import logging

import aiohttp
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from langchain_tavily._utilities import TAVILY_API_URL
from langchain_tavily.tavily_search import (
    TavilySearchAPIWrapper as OriginalTavilySearchAPIWrapper,
)

logger = logging.getLogger(__name__)

class RobustTavilySearchAPIWrapper(OriginalTavilySearchAPIWrapper):
    """
    增强的Tavily搜索API包装器
    
    功能:
    - 添加重试机制
    - 改进SSL配置
    - 更好的错误处理
    - 连接池优化
    """
    
    def __init__(self, tavily_api_key: Optional[str] = None, **kwargs):
        """
        初始化增强的Tavily搜索API包装器
        
        Args:
            tavily_api_key: Tavily API密钥，如果未提供则从环境变量获取
            **kwargs: 其他参数
        """
        # 如果没有提供API密钥，从环境变量获取
        if not tavily_api_key:
            tavily_api_key = os.getenv("TAVILY_API_KEY")
        
        # 调用父类初始化
        super().__init__(tavily_api_key=tavily_api_key, **kwargs)
        
        # 配置重试策略
        self.max_retries = 3
        self.retry_delay = 1.0
        
        # 配置超时
        self.timeout = 30
        
        # SSL配置
        self.verify_ssl = False  # 临时禁用SSL验证以解决连接问题
        
        # 初始化会话
        self._setup_session()
    
    def _setup_session(self):
        """
        设置带有重试机制的HTTP会话
        
        配置:
        - 重试策略：3次重试，指数退避
        - 连接池：最大10个连接
        - 超时设置：连接10秒，读取30秒
        """
        self.session = requests.Session()
        
        # 配置重试策略
        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST"]
        )
        
        # 配置HTTP适配器
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=10,
            pool_maxsize=10
        )
        
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # 设置SSL验证和超时
        self.session.verify = self.verify_ssl
        self.session.timeout = (10, 30)  # (连接超时, 读取超时)
    
    def raw_results(self, 
                   query: str,
                   max_results: Optional[int] = 5,
                   search_depth: Optional[str] = "advanced",
                   include_domains: Optional[List[str]] = None,
                   exclude_domains: Optional[List[str]] = None,
                   include_answer: Optional[bool] = False,
                   include_raw_content: Optional[bool] = False,
                   include_images: Optional[bool] = False,
                   include_image_descriptions: Optional[bool] = False) -> Dict:
        """
        获取Tavily搜索结果（同步版本）
        
        Args:
            query: 搜索查询
            max_results: 最大结果数量
            search_depth: 搜索深度
            include_domains: 包含的域名列表
            exclude_domains: 排除的域名列表
            include_answer: 是否包含答案
            include_raw_content: 是否包含原始内容
            include_images: 是否包含图片
            include_image_descriptions: 是否包含图片描述
            
        Returns:
            Dict: 搜索结果字典
            
        Raises:
            Exception: 当API调用失败时
        """
        if include_domains is None:
            include_domains = []
        if exclude_domains is None:
            exclude_domains = []
            
        params = {
            "api_key": self.tavily_api_key.get_secret_value(),
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "include_domains": include_domains,
            "exclude_domains": exclude_domains,
            "include_answer": include_answer,
            "include_raw_content": include_raw_content,
            "include_images": include_images,
            "include_image_descriptions": include_image_descriptions,
        }
        
        try:
            logger.info(f"正在搜索: {query}")
            response = self.session.post(
                f"{TAVILY_API_URL}/search",
                json=params,
                timeout=(10, 30)
            )
            
            logger.info(f"API响应状态: {response.status_code}")
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"搜索成功，返回 {len(result.get('results', []))} 个结果")
            return result
            
        except requests.exceptions.SSLError as e:
            logger.error(f"SSL连接错误: {e}")
            raise Exception(f"SSL连接失败，请检查网络配置: {e}")
        except requests.exceptions.ConnectionError as e:
            logger.error(f"连接错误: {e}")
            raise Exception(f"无法连接到Tavily API，请检查网络: {e}")
        except requests.exceptions.Timeout as e:
            logger.error(f"请求超时: {e}")
            raise Exception(f"请求超时，请稍后重试: {e}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP错误: {e}")
            if response.status_code == 401:
                raise Exception("API密钥无效，请检查TAVILY_API_KEY")
            elif response.status_code == 429:
                raise Exception("API调用频率超限，请稍后重试")
            else:
                raise Exception(f"API请求失败: {e}")
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}")
            logger.error(f"原始响应: {response.text[:500]}...")
            raise Exception(f"API返回了无效的JSON响应: {e}")
        except Exception as e:
            logger.error(f"未知错误: {e}")
            raise Exception(f"搜索失败: {e}")
    
    async def raw_results_async(self,
                               query: str,
                               max_results: Optional[int] = 5,
                               search_depth: Optional[str] = "advanced",
                               include_domains: Optional[List[str]] = None,
                               exclude_domains: Optional[List[str]] = None,
                               include_answer: Optional[bool] = False,
                               include_raw_content: Optional[bool] = False,
                               include_images: Optional[bool] = False,
                               include_image_descriptions: Optional[bool] = False) -> Dict:
        """
        获取Tavily搜索结果（异步版本）
        
        Args:
            query: 搜索查询
            max_results: 最大结果数量
            search_depth: 搜索深度
            include_domains: 包含的域名列表
            exclude_domains: 排除的域名列表
            include_answer: 是否包含答案
            include_raw_content: 是否包含原始内容
            include_images: 是否包含图片
            include_image_descriptions: 是否包含图片描述
            
        Returns:
            Dict: 搜索结果字典
            
        Raises:
            Exception: 当API调用失败时
        """
        if include_domains is None:
            include_domains = []
        if exclude_domains is None:
            exclude_domains = []
            
        params = {
            "api_key": self.tavily_api_key.get_secret_value(),
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "include_domains": include_domains,
            "exclude_domains": exclude_domains,
            "include_answer": include_answer,
            "include_raw_content": include_raw_content,
            "include_images": include_images,
            "include_image_descriptions": include_image_descriptions,
        }
        
        # 创建SSL上下文
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        
        # 配置连接器
        connector = aiohttp.TCPConnector(
            limit=10,
            limit_per_host=5,
            ttl_dns_cache=300,
            use_dns_cache=True,
            ssl=ssl_context
        )
        
        # 配置超时
        timeout = aiohttp.ClientTimeout(
            total=30,
            connect=10,
            sock_read=20
        )
        
        try:
            logger.info(f"正在异步搜索: {query}")
            
            async with aiohttp.ClientSession(
                connector=connector,
                timeout=timeout
            ) as session:
                async with session.post(
                    f"{TAVILY_API_URL}/search",
                    json=params
                ) as response:
                    logger.info(f"异步API响应状态: {response.status}")
                    
                    if response.status == 200:
                        text_data = await response.text()
                        try:
                            result = json.loads(text_data)
                            logger.info(f"异步搜索成功，返回 {len(result.get('results', []))} 个结果")
                            return result
                        except json.JSONDecodeError as e:
                            logger.error(f"JSON解析错误: {e}")
                            logger.error(f"原始响应: {text_data[:500]}...")
                            raise Exception(f"API返回了无效的JSON响应: {e}")
                    else:
                        error_text = await response.text()
                        logger.error(f"API请求失败: {response.status} - {error_text}")
                        
                        if response.status == 401:
                            raise Exception("API密钥无效，请检查TAVILY_API_KEY")
                        elif response.status == 429:
                            raise Exception("API调用频率超限，请稍后重试")
                        else:
                            raise Exception(f"API请求失败: {response.status} - {error_text}")
                            
        except aiohttp.ClientConnectorError as e:
            logger.error(f"异步连接错误: {e}")
            raise Exception(f"无法连接到Tavily API: {e}")
        except aiohttp.ServerTimeoutError as e:
            logger.error(f"异步服务器超时: {e}")
            raise Exception(f"服务器响应超时: {e}")
        except asyncio.TimeoutError as e:
            logger.error(f"异步超时错误: {e}")
            raise Exception(f"请求超时: {e}")
        except Exception as e:
            logger.error(f"异步搜索未知错误: {e}")
            raise Exception(f"异步搜索失败: {e}")
    
    def clean_results_with_images(self, raw_results: Dict[str, List[Dict]]) -> List[Dict]:
        """
        清理和格式化搜索结果
        
        Args:
            raw_results: 原始搜索结果
            
        Returns:
            List[Dict]: 清理后的结果列表
        """
        try:
            results = raw_results.get("results", [])
            images = raw_results.get("images", [])
            
            clean_results = []
            
            # 处理页面结果
            for result in results:
                clean_result = {
                    "type": "page",
                    "title": result.get("title", ""),
                    "url": result.get("url", ""),
                    "content": result.get("content", ""),
                    "score": result.get("score", 0.0),
                }
                
                if raw_content := result.get("raw_content"):
                    clean_result["raw_content"] = raw_content
                    
                clean_results.append(clean_result)
            
            # 处理图片结果
            for image in images:
                clean_result = {
                    "type": "image",
                    "image_url": image.get("url", ""),
                    "image_description": image.get("description", ""),
                }
                clean_results.append(clean_result)
            
            return clean_results
            
        except Exception as e:
            logger.error(f"清理结果时出错: {e}")
            return []