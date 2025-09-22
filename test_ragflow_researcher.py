#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试脚本：验证RAGFlow接口调用和researcher_node节点运行

功能：
1. 测试RAGFlow /api/v1/retrieval接口的直接调用
2. 测试researcher_node节点的完整运行流程
3. 打印详细的输入输出和state信息

使用方法：
python test_ragflow_researcher.py
"""

import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from typing import Dict, Any

import requests
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langgraph.types import Command

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config.configuration import Configuration
from src.graph.nodes import researcher_node
from src.graph.types import State
from src.prompts.planner_model import Plan, Step, StepType
from src.rag.builder import build_retriever
from src.rag.retriever import Resource

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('test_ragflow_researcher.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


def load_environment():
    """
    加载环境变量配置
    
    Returns:
        dict: 包含RAGFlow配置的字典
    """
    load_dotenv()
    
    ragflow_config = {
        'api_url': os.getenv('RAGFLOW_API_URL', 'http://127.0.0.1:80'),
        'api_key': os.getenv('RAGFLOW_API_KEY'),
        'retrieval_size': int(os.getenv('RAGFLOW_RETRIEVAL_SIZE', '10'))
    }
    
    logger.info(f"RAGFlow配置: {ragflow_config}")
    return ragflow_config


def get_ragflow_resources(ragflow_config: dict, query: str = None) -> Dict[str, Any]:
    """
    获取RAGFlow的资源列表（数据集）
    
    Args:
        ragflow_config: RAGFlow配置信息
        query: 可选的查询参数，用于过滤资源
        
    Returns:
        dict: 包含资源列表的响应结果
    """
    logger.info("=" * 60)
    logger.info("开始获取RAGFlow资源列表")
    logger.info("=" * 60)
    
    url = f"{ragflow_config['api_url']}/api/v1/datasets"
    headers = {
        'Authorization': f"Bearer {ragflow_config['api_key']}",
        'Content-Type': 'application/json'
    }
    
    params = {}
    if query:
        params['name'] = query
    
    logger.info(f"请求URL: {url}")
    logger.info(f"请求头: {headers}")
    logger.info(f"请求参数: {params}")
    
    try:
        response = requests.get(url, headers=headers, params=params, timeout=30)
        logger.info(f"响应状态码: {response.status_code}")
        logger.info(f"响应头: {dict(response.headers)}")
        
        if response.status_code == 200:
            result = response.json()
            logger.info(f"资源获取成功！")
            logger.info(f"响应数据: {json.dumps(result, ensure_ascii=False, indent=2)}")
            
            # 提取数据集ID列表
            datasets = result.get('data', [])
            dataset_ids = [dataset.get('id') for dataset in datasets if dataset.get('id')]
            logger.info(f"可用数据集数量: {len(datasets)}")
            logger.info(f"数据集ID列表: {dataset_ids}")
            
            return {'success': True, 'data': result, 'dataset_ids': dataset_ids}
        else:
            error_msg = f"资源获取失败，状态码: {response.status_code}, 响应: {response.text}"
            logger.error(error_msg)
            return {'success': False, 'error': error_msg, 'dataset_ids': []}
            
    except Exception as e:
        error_msg = f"资源获取异常: {str(e)}"
        logger.error(error_msg)
        return {'success': False, 'error': error_msg, 'dataset_ids': []}


def test_ragflow_api_direct(query: str, ragflow_config: dict, dataset_ids: list = None) -> Dict[str, Any]:
    """
    直接测试RAGFlow /api/v1/retrieval接口
    
    Args:
        query: 查询字符串
        ragflow_config: RAGFlow配置信息
        dataset_ids: 数据集ID列表，如果为None则使用空列表
        
    Returns:
        dict: API响应结果
    """
    logger.info("=" * 60)
    logger.info("开始测试RAGFlow API直接调用")
    logger.info("=" * 60)
    
    url = f"{ragflow_config['api_url']}/api/v1/retrieval"
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {ragflow_config['api_key']}"
    }
    
    # 构建请求数据
    if dataset_ids is None:
        dataset_ids = []
    
    data = {
        'question': query,
        'dataset_ids': dataset_ids,  # 使用获取到的数据集ID列表
        'documents': [],  # 可以指定特定的文档，空数组表示搜索所有
        'top_k': ragflow_config['retrieval_size'],
        'similarity_threshold': 0.2,
        'vector_similarity_weight': 0.3,
        'top_k_per_chunk': 1024
    }
    
    logger.info(f"使用数据集ID: {dataset_ids}")
    
    logger.info(f"请求URL: {url}")
    logger.info(f"请求头: {headers}")
    logger.info(f"请求数据: {json.dumps(data, ensure_ascii=False, indent=2)}")
    
    try:
        response = requests.post(url, headers=headers, json=data, timeout=30)
        logger.info(f"响应状态码: {response.status_code}")
        logger.info(f"响应头: {dict(response.headers)}")
        
        if response.status_code == 200:
            result = response.json()
            logger.info(f"API调用成功！")
            logger.info(f"响应数据: {json.dumps(result, ensure_ascii=False, indent=2)}")
            return {'success': True, 'data': result}
        else:
            error_msg = f"API调用失败，状态码: {response.status_code}, 响应: {response.text}"
            logger.error(error_msg)
            return {'success': False, 'error': error_msg}
            
    except Exception as e:
        error_msg = f"API调用异常: {str(e)}"
        logger.error(error_msg)
        return {'success': False, 'error': error_msg}


def test_retriever_builder(query: str = None) -> Dict[str, Any]:
    """
    测试检索器构建功能
    
    Args:
        query: 可选的查询参数，用于过滤资源
    
    Returns:
        dict: 测试结果
    """
    logger.info("=" * 60)
    logger.info("开始测试检索器构建")
    logger.info("=" * 60)
    
    try:
        # 构建检索器
        retriever = build_retriever()
        
        if retriever is None:
            error_msg = "检索器构建失败，返回None"
            logger.error(error_msg)
            return {'success': False, 'error': error_msg, 'resources': []}
        
        logger.info(f"检索器构建成功！类型: {type(retriever)}")
        logger.info(f"检索器提供者: {retriever.__class__.__name__}")
        
        # 获取资源列表（传入查询参数）
        try:
            resources = retriever.list_resources(query)
            logger.info(f"资源列表获取成功！资源数量: {len(resources)}")
            logger.info(f"使用查询参数: {query}")
            
            # 打印资源详情
            for i, resource in enumerate(resources):
                logger.info(f"资源 {i+1}:")
                logger.info(f"  URI: {resource.uri}")
                logger.info(f"  标题: {resource.title}")
                logger.info(f"  描述: {resource.description}")
            
            # 如果获取到资源，进行实际的检索测试
            retrieval_result = None
            if resources and len(resources) > 0:
                test_query = "什么是大模型微调"
                logger.info(f"使用查询'{test_query}'进行检索测试")
                try:
                    retrieval_result = retriever.retrieve(test_query)
                    logger.info(f"检索成功，获得{len(retrieval_result)}个结果")
                    
                    # 打印检索结果摘要
                    for i, result in enumerate(retrieval_result[:3]):  # 只打印前3个结果
                        logger.info(f"检索结果 {i+1}:")
                        logger.info(f"  内容摘要: {result.content[:200]}...")
                        logger.info(f"  元数据: {result.metadata}")
                        
                except Exception as e:
                    logger.error(f"检索测试失败: {e}")
            
            result = {
                'success': True, 
                'retriever_type': retriever.__class__.__name__,
                'resources': [{
                    'uri': r.uri,
                    'title': r.title, 
                    'description': r.description
                } for r in resources]
            }
            
            # 添加检索测试结果
            if retrieval_result is not None:
                result['retrieval_test'] = {
                    'success': True,
                    'results_count': len(retrieval_result),
                    'results': [{
                        'content': r.content[:200] + "..." if len(r.content) > 200 else r.content,
                        'metadata': r.metadata
                    } for r in retrieval_result[:3]]  # 只保存前3个结果的摘要
                }
            
            return result
            
        except Exception as e:
            error_msg = f"获取资源列表失败: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return {'success': False, 'error': error_msg, 'resources': []}
            
    except Exception as e:
        error_msg = f"检索器构建异常: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg, 'resources': []}


def create_test_state(query: str, resources: list = None) -> State:
    """
    创建测试用的State对象
    
    Args:
        query: 查询字符串
        resources: 资源列表
        
    Returns:
        State: 测试状态对象
    """
    # 创建测试计划
    test_step = Step(
        need_search=True,
        title="研究大模型微调技术",
        description="深入研究大模型微调的原理、方法和应用场景",
        step_type=StepType.RESEARCH,
        execution_res=None
    )
    
    test_plan = Plan(
        locale="zh-CN",
        has_enough_context=False,
        title="大模型微调研究",
        thought="需要全面了解大模型微调的技术细节和实际应用",
        steps=[test_step]
    )
    
    # 创建State
    state = State(
        messages=[HumanMessage(content=query, name="user")],
        research_topic=query,
        current_plan=test_plan,
        locale="zh-CN",
        observations=[],
        plan_iterations=1,
        resources=resources or []
    )
    
    return state


def create_test_config() -> dict:
    """
    创建测试用的配置对象
    
    Returns:
        dict: 配置字典
    """
    config = {
        'configurable': {
            'max_search_results': 5,
            'resources': []
        }
    }
    return config


def print_state_info(state: State, title: str):
    """
    打印State信息
    
    Args:
        state: State对象
        title: 打印标题
    """
    logger.info(f"\n{'='*20} {title} {'='*20}")
    logger.info(f"研究主题: {state.get('research_topic', 'N/A')}")
    logger.info(f"语言环境: {state.get('locale', 'N/A')}")
    logger.info(f"计划迭代次数: {state.get('plan_iterations', 'N/A')}")
    
    current_plan = state.get('current_plan')
    if current_plan:
        logger.info(f"当前计划标题: {current_plan.title}")
        logger.info(f"当前计划思路: {current_plan.thought}")
        logger.info(f"计划步骤数: {len(current_plan.steps)}")
        for i, step in enumerate(current_plan.steps):
            logger.info(f"  步骤{i+1}: {step.title}")
            logger.info(f"  描述: {step.description}")
            logger.info(f"  执行结果: {'已完成' if step.execution_res else '未执行'}")
    
    resources = state.get('resources', [])
    logger.info(f"资源数量: {len(resources)}")
    for i, resource in enumerate(resources):
        # 处理字典格式的资源
        if isinstance(resource, dict):
            title_str = resource.get('title', 'Unknown')
            description = resource.get('description', 'No description')
            logger.info(f"  资源{i+1}: {title_str} - {description}")
        else:
            # 处理Resource对象
            logger.info(f"  资源{i+1}: {resource.title} - {resource.description}")
    
    messages = state.get('messages', [])
    logger.info(f"消息数量: {len(messages)}")
    for i, msg in enumerate(messages):
        logger.info(f"  消息{i+1}: [{msg.name if hasattr(msg, 'name') else 'unknown'}] {msg.content[:100]}...")
    
    observations = state.get('observations', [])
    logger.info(f"观察记录数量: {len(observations)}")
    
    logger.info("=" * (42 + len(title)))


async def test_researcher_node(query: str, resources: list = None) -> Dict[str, Any]:
    """
    测试researcher_node节点运行
    
    Args:
        query: 查询字符串
        resources: 资源列表
        
    Returns:
        dict: 测试结果
    """
    logger.info("=" * 60)
    logger.info("开始测试researcher_node节点")
    logger.info("=" * 60)
    
    try:
        # 将字典格式的资源转换为Resource对象
        resource_objects = []
        if resources:
            for resource_dict in resources:
                if isinstance(resource_dict, dict):
                    resource_obj = Resource(
                        uri=resource_dict.get('uri', ''),
                        title=resource_dict.get('title', 'Unknown'),
                        description=resource_dict.get('description', 'No description')
                    )
                    resource_objects.append(resource_obj)
                else:
                    resource_objects.append(resource_dict)
        
        # 创建测试状态和配置
        state = create_test_state(query, resource_objects)
        config = create_test_config()
        
        # 打印输入状态
        print_state_info(state, "输入State信息")
        
        logger.info(f"\n输入配置: {json.dumps(config, ensure_ascii=False, indent=2)}")
        
        # 执行researcher_node
        logger.info("\n开始执行researcher_node...")
        start_time = datetime.now()
        
        result = await researcher_node(state, config)
        
        end_time = datetime.now()
        execution_time = (end_time - start_time).total_seconds()
        
        logger.info(f"researcher_node执行完成，耗时: {execution_time:.2f}秒")
        
        # 打印执行结果
        logger.info(f"\n执行结果类型: {type(result)}")
        logger.info(f"执行结果: {result}")
        
        # 如果结果是Command对象，提取更新的状态
        if isinstance(result, Command):
            logger.info(f"\nCommand详情:")
            logger.info(f"  goto: {result.goto}")
            logger.info(f"  update: {result.update}")
            
            # 应用更新到状态
            if result.update:
                for key, value in result.update.items():
                    state[key] = value
                
                # 打印更新后的状态
                print_state_info(state, "输出State信息")
        
        return {
            'success': True, 
            'result': result, 
            'execution_time': execution_time,
            'final_state': state
        }
        
    except Exception as e:
        error_msg = f"researcher_node执行异常: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


async def main():
    """
    主测试函数
    
    执行完整的测试流程：
    1. 加载环境配置
    2. 测试RAGFlow API直接调用
    3. 测试检索器构建
    4. 测试researcher_node节点运行
    """
    test_query = "什么是大模型微调"
    
    logger.info("开始RAGFlow和researcher_node综合测试")
    logger.info(f"测试查询: {test_query}")
    logger.info(f"测试时间: {datetime.now()}")
    
    # 1. 加载环境配置
    ragflow_config = load_environment()
    
    # 2. 获取RAGFlow资源列表
    resources_result = get_ragflow_resources(ragflow_config, test_query)
    
    # 3. 测试检索器构建并获取资源
    retriever_result = test_retriever_builder(None)
    
    # 从检索器结果中提取数据集ID
    dataset_ids = []
    resources = retriever_result.get('resources', [])
    for resource in resources:
        if resource.get('uri', '').startswith('rag://dataset/'):
            dataset_id = resource['uri'].replace('rag://dataset/', '')
            dataset_ids.append(dataset_id)
    
    logger.info(f"从检索器获取到{len(dataset_ids)}个数据集ID: {dataset_ids}")
    
    # 4. 测试RAGFlow API直接调用（使用获取到的数据集ID）
    api_result = test_ragflow_api_direct(test_query, ragflow_config, dataset_ids)
    
    # 5. 测试researcher_node节点运行
    resources = []
    if retriever_result['success']:
        resources = retriever_result.get('resources', [])
    
    researcher_result = await test_researcher_node(test_query, resources)
    
    # 6. 输出测试总结
    logger.info("\n" + "=" * 80)
    logger.info("测试总结")
    logger.info("=" * 80)
    
    logger.info(f"1. RAGFlow资源获取: {'成功' if resources_result['success'] else '失败'}")
    if not resources_result['success']:
        logger.error(f"   错误: {resources_result['error']}")
    else:
        logger.info(f"   数据集数量: {len(dataset_ids)}")
        logger.info(f"   数据集ID: {dataset_ids}")
    
    logger.info(f"2. 检索器构建: {'成功' if retriever_result['success'] else '失败'}")
    if not retriever_result['success']:
        logger.error(f"   错误: {retriever_result['error']}")
    else:
        logger.info(f"   资源数量: {len(retriever_result.get('resources', []))}")
        if retriever_result.get('retrieval_test'):
            logger.info(f"   检索测试: {'成功' if retriever_result['retrieval_test'].get('success') else '失败'}")
            logger.info(f"   检索结果数量: {retriever_result['retrieval_test'].get('results_count', 0)}")
    
    logger.info(f"3. RAGFlow API直接调用: {'成功' if api_result['success'] else '失败'}")
    if not api_result['success']:
        logger.error(f"   错误: {api_result['error']}")
    
    logger.info(f"4. researcher_node节点运行: {'成功' if researcher_result['success'] else '失败'}")
    if not researcher_result['success']:
        logger.error(f"   错误: {researcher_result['error']}")
    else:
        logger.info(f"   执行时间: {researcher_result['execution_time']:.2f}秒")
    
    # 7. 保存测试结果到文件
    test_results = {
        'timestamp': datetime.now().isoformat(),
        'query': test_query,
        'ragflow_config': ragflow_config,
        'resources_test': resources_result,
        'retriever_test': retriever_result,
        'api_test': api_result,
        'researcher_test': researcher_result
    }
    
    with open('test_results.json', 'w', encoding='utf-8') as f:
        json.dump(test_results, f, ensure_ascii=False, indent=2, default=str)
    
    logger.info("\n测试完成！详细结果已保存到 test_results.json")
    logger.info("日志文件: test_ragflow_researcher.log")


if __name__ == "__main__":
    # 运行异步主函数
    asyncio.run(main())